"""Run only the strict compiler from an explicitly selected Python environment."""

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path

PLUGIN_NAME = "author.agentic"
PLUGIN_API_VERSION = 1
PIN = "fea296ab99698ff5ab0461cce3b13296d09fe7a4"
BASELINES = {"Su-27": "Russia", "Su-25T": "Russia", "J-11A": "China", "F-16C_50": "USA"}


def example(aircraft):
    country = BASELINES[aircraft]
    return {
        "name": "Airborne",
        "theatre": "Caucasus",
        "flights": [
            {
                "name": "TestFlight",
                "aircraft_type": aircraft,
                "country": country,
                "side": "blue" if country == "USA" else "red",
                "position": {"x": -280000, "y": 680000},
                "altitude": 4000,
                "speed": 792,
                "skill": "Player",
                "group_size": 1,
                "modulation": None,
            }
        ],
    }


def unknown_fields(raw, parsed, path=""):
    if isinstance(raw, dict) and isinstance(parsed, dict):
        for k, v in raw.items():
            if k not in parsed:
                yield path + "/" + k
            else:
                yield from unknown_fields(v, parsed[k], path + "/" + k)
    elif isinstance(raw, list) and isinstance(parsed, list):
        for i, (a, b) in enumerate(zip(raw, parsed)):
            yield from unknown_fields(a, b, path + "/" + str(i))


def worker():
    from importlib.metadata import version

    from dcs_agentic.pipeline.assembler import MissionAssembler
    from dcs_agentic.schemas import MissionSpec

    versions = {"compiler": version("dcs-agentic"), "pydcs": version("pydcs")}
    if sys.argv[1] == "probe":
        return versions
    if sys.argv[1] == "schema":
        return MissionSpec.model_json_schema()
    raw = json.loads(Path("spec.json").read_bytes())
    spec = MissionSpec.model_validate(raw)
    unknown = list(unknown_fields(raw, spec.model_dump(mode="json")))
    if unknown:
        return {"error": "UNKNOWN_SPEC_FIELDS", "fields": unknown}
    builder = MissionAssembler(spec, strict=True, validate=True)
    path = Path.cwd() / "candidate.miz"
    try:
        if sys.argv[1] == "markers":
            import dcs

            # The upstream custom_scripts field only stores a single init file.
            # Assemble exactly once, then append two inert resource-backed actions.
            mission = builder.assemble()
            trigger = dcs.triggers.TriggerStart(comment="Order markers")
            for name in ("first.lua", "second.lua"):
                marker = Path(name)
                marker.write_text("-- Order marker " + name + "\n", encoding="utf-8")
                trigger.actions.append(
                    dcs.action.DoScriptFile(
                        mission.map_resource.add_resource_file(marker)
                    )
                )
            mission.triggerrules.triggers.append(trigger)
            if not mission.save(str(path)):
                raise ValueError("Save failed")
        elif Path(builder.save(str(path))) != path:
            raise ValueError("Unexpected compiler output")
    except Exception as exc:
        return {
            "error": type(exc).__name__,
            "issues": [str(x)[:320] for x in builder.report.issues][:48],
        }
    return {**versions, "issues": [str(x)[:320] for x in builder.report.issues][:48]}


def invoke(host, command, args):
    if command == "examples":
        return {k: example(k) for k in BASELINES}
    if command not in ("probe", "schema", "compile"):
        host.fail("COMMAND_NOT_FOUND", "Use probe, examples, schema or compile.")
    python = Path(args.get("python", ""))
    if not python.is_absolute() or not python.is_file():
        host.fail(
            "CAPABILITY_UNAVAILABLE",
            "Supply the absolute isolated dcs-agentic Python executable.",
        )
    with tempfile.TemporaryDirectory(dir=host.workspace) as tmp:
        cwd = Path(tmp)
        contract = args.get("contract")
        markers = args.get("markers", False)
        if command == "compile":
            output = Path(args["output"])
            if (
                not output.is_absolute()
                or output.suffix.lower() != ".miz"
                or output.exists()
            ):
                host.fail("RESOURCE_BUSY", "Choose a new absolute .miz output path.")
            raw = args["spec"] if "spec" in args else example(args["aircraft"])
            if any(f.get("modulation") == "FM" for f in raw.get("flights") or []):
                host.fail(
                    "ADDON_INCOMPATIBLE",
                    "FM encoding has not been verified with this editor. Retain the source.",
                )
            if any(s.get("file_path") for s in raw.get("custom_scripts") or []):
                host.fail(
                    "INVALID_ARGUMENT",
                    "External script references require native authoring.",
                )
            (cwd / "spec.json").write_text(
                json.dumps(raw, allow_nan=False), encoding="utf-8"
            )
            if "spec" not in args:
                contract = {
                    "aircraft_groups": [
                        {"name": "TestFlight", "unit_types": [args["aircraft"]]}
                    ]
                }
            if markers:
                contract = {
                    **(contract or {}),
                    "startup": {"resources": ["first.lua", "second.lua"]},
                }
        out = host.run(
            [
                str(python),
                "-I",
                str(host.root / "plugin.py"),
                "markers" if command == "compile" and markers else command,
            ],
            cwd,
            timeout=60,
        )
        if out["returncode"]:
            host.fail(
                "CAPABILITY_UNAVAILABLE",
                "Compiler process failed.",
                exit=out["returncode"],
            )
        report = json.loads(out["stdout"])
        if report.get("error"):
            host.fail("INVALID_ARGUMENT", "Agentic rejected input.", report=report)
        if command != "compile":
            return report
        candidate = cwd / "candidate.miz"
        if not candidate.is_file() or candidate.is_symlink():
            host.fail("INVALID_ARGUMENT", "Compiler did not save the expected file.")
        check = host.call(
            "mission", "verify", {"path": str(candidate), "contract": contract}
        )
        if any(check["checks"][k] != "pass" for k in ("archive", "lua", "pydcs")) or (
            contract and check["checks"]["contract"] != "pass"
        ):
            host.fail(
                "INVALID_ARGUMENT",
                "Candidate failed readback.",
                checks=check["checks"],
                objects=check["objects"],
            )
        if "spec" not in args:
            players = check["slots"]
            if len(players) != 1 or any(
                players[0].get(k) != v
                for k, v in {
                    "skill": "Player",
                    "type": args["aircraft"],
                    "x": -280000,
                    "y": 680000,
                    "alt": 4000,
                    "speed": 220,
                    "side": raw["flights"][0]["side"],
                }.items()
            ):
                host.fail(
                    "INVALID_ARGUMENT", "Raw player baseline mismatch.", slots=players
                )
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output.parent) as stage:
            staged = Path(stage) / "candidate.miz"
            staged.write_bytes(candidate.read_bytes())
            os.link(staged, output)
        receipt = host.call(
            "mission",
            "record",
            {
                "path": str(output),
                "output_digest": check["output_digest"],
                "tool": PLUGIN_NAME,
                "version": PIN,
                "contract": contract,
                "evidence": [{"spec": raw, "compiler": report}],
            },
        )
        return {"artifact": receipt, "compiler": report}


if __name__ == "__main__":
    try:
        with contextlib.redirect_stdout(sys.stderr):
            result = worker()
    except Exception as exc:
        result = {"error": type(exc).__name__, "cause": str(exc)[:256]}
    print(json.dumps(result, default=str))
