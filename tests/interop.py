"""A19 real upstream matrix. Opt-in only. Uses no DCS or coding clients."""

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Host:
    """Standalone public SDK client for this offline campaign."""

    def __init__(self, core, folder):
        self.core = core
        self.workspace = folder
        self.root = None
        self.revoked = False

    def fail(self, code, message, **details):
        raise RuntimeError(
            code + " " + message + " " + json.dumps(details, default=str)[:2200]
        )

    def call(self, plugin, command, args):
        response = self.run(
            [
                sys.executable,
                str(self.core / "tools/src/py/dcs_harness.py"),
                "--backend",
                "direct",
                "--args-json",
                json.dumps(args),
                plugin,
                command,
            ],
            self.workspace,
            timeout=120,
        )
        result = json.loads(response["stdout"])
        if response["returncode"] or not result["ok"]:
            raise RuntimeError(str(result.get("error"))[:700])
        return result["data"]

    def run(self, argv, cwd, timeout=30, env=None):
        environment = {
            key: v
            for key, v in os.environ.items()
            if key.upper()
            in {
                "HOME",
                "PATH",
                "LANG",
                "SYSTEMROOT",
                "TMPDIR",
                "TEMP",
                "TMP",
                "USERPROFILE",
                "LOCALAPPDATA",
                "APPDATA",
            }
        }
        proc = subprocess.run(
            argv,
            cwd=cwd,
            env={**environment, **(env or {})},
            timeout=timeout,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if len(proc.stdout) + len(proc.stderr) > 8 << 20:
            raise RuntimeError("Oversize adapter output")
        return {
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "returncode": proc.returncode,
        }

    def addon(self, addon, command, args):
        self.root = ROOT / addon
        spec = importlib.util.spec_from_file_location(
            "interop", self.root / "plugin.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.invoke(self, command, args)


TEMP = "/mission/weather/season/temperature"
SCRIPTS = ["first.lua", "second.lua"]
AIRCRAFT = {"J11": "J-11A", "S27": "Su-27", "S25": "Su-25T", "F16": "F-16C_50"}
ACMI = """FileType=text/acmi/tacview
FileVersion=2.2
0,ReferenceTime=2026-12-28T00:00:00Z
#0
1,T=40|43|4000,Type=Air+FixedWing,Name=Su-27,Pilot=TestFlight,Coalition=Red
#10
1,T=40.01|43|4000
#20
1,T=40.02|43|4000
"""


def stage(source, target):
    # No existing credentials, user artifacts, runtime state or live configuration.
    for item in (
        "tools/src/py",
        "tools/data/catalog",
        "skills/integration/assets/mission-authoring",
    ):
        shutil.copytree(
            source / item, target / item, ignore=shutil.ignore_patterns("__pycache__")
        )
    shutil.copyfile(source / ".gitmodules", target / ".gitmodules")


def require(condition, reason):
    if not condition:
        raise RuntimeError(str(reason))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(r, path, *, recorded=True):
    require(
        all(r["checks"][k] == "pass" for k in ("archive", "lua", "pydcs", "contract")),
        (r["checks"], r["violations"], r["objects"]),
    )
    require(
        r["output_digest"] == digest(path) and not r["unexpected"],
        "Digest or unexpected changes",
    )
    require(
        r["theatre"] == "Caucasus" and r["checks"]["live"] == "skipped",
        "Map or live status",
    )
    if recorded:
        require(
            json.loads(path.with_name(r["sidecar"]).read_bytes()) == r,
            "Sidecar mismatch",
        )
    return {
        k: r[k]
        for k in (
            "output_digest",
            "parent_digest",
            "checks",
            "slots",
            "objects",
            "derived_changes",
            "differences",
            "unexpected",
            "sidecar",
        )
        if k in r
    }


def contract(aircraft, source):
    return {
        "aircraft_groups": [
            {
                "name": "TestFlight",
                "unit_types": {aircraft: 1},
                "unit_count": 1,
                "route": {"point_count": 2 if source == "P" else 1},
            }
        ],
        "startup": {"resources": SCRIPTS},
    }


def generate(host, cfg, path, aircraft, source):
    args = {"output": str(path), "aircraft": aircraft, "markers": True}
    if source == "P":
        r = host.call("mission", "create", args)
    else:
        r = host.addon("author.agentic", "compile", {**cfg["author.agentic"], **args})[
            "artifact"
        ]
    evidence = verify(r, path)
    (slot,) = r["slots"]
    for k, v in dict(
        skill="Player",
        type=aircraft,
        side="blue" if aircraft == "F-16C_50" else "red",
        x=-280000,
        y=680000,
        alt=4000,
        speed=220,
    ).items():
        require(slot[k] == v, (k, v, slot))
    with zipfile.ZipFile(path) as archive:
        mission = archive.read("mission")
        require(
            re.search(rb'\["pylons"\]\s*=\s*\{\s*\}', mission),
            "Expected empty baseline pylons",
        )
        for name in SCRIPTS:
            require(
                archive.read("l10n/DEFAULT/" + name)
                == ("-- Order marker " + name + "\n").encode(),
                name,
            )
    checked = host.call(
        "mission",
        "verify",
        dict(
            path=str(path),
            output_digest=digest(path),
            contract=contract(aircraft, source),
            expect={TEMP: 20},
        ),
    )
    verify(checked, path, recorded=False)
    (group,) = checked["objects"]["contract"]["aircraft_groups"]
    require(
        all(
            pt["speed_mps"] == 220 and pt["altitude_m"] == 4000
            for pt in group["route_points"]
        ),
        group,
    )
    return dict(
        evidence, input=args, pylons=[], temperature=20, assembler=r["evidence"]
    )


def negative(host, path):
    results = []
    for bad in (
        {"aircraft_groups": [{"name": "TestFlight", "unit_types": ["wrong"]}]},
        {"startup": {"resources": SCRIPTS[::-1]}},
    ):
        r = host.call("mission", "verify", {"path": str(path), "contract": bad})
        require(r["checks"]["contract"] == "fail", bad)
        results.append(
            {
                "contract": bad,
                "checks": r["checks"],
                "violations": r["violations"],
                "objects": r["objects"],
            }
        )
    return results


def weather(host, cfg, path, target, aircraft, source, temperature=13):
    before = digest(path)
    rules = contract(aircraft, source)
    receipt = host.addon(
        "author.sortie",
        "weather",
        {
            **cfg["author.sortie"],
            "path": str(path),
            "output": str(target),
            "temperature": temperature,
            "contract": rules,
        },
    )
    r = receipt["artifact"]
    evidence = verify(r, target)
    require(
        before
        == digest(path)
        == r["parent_digest"]
        == receipt["edit"]["source_digest"],
        "Source mismatch",
    )
    require(r["output_digest"] == receipt["edit"]["digest"], "MCP save_as digest")
    (semantic,) = [d for d in r["differences"] if d["category"] == "semantic"]
    require(
        (semantic["path"], semantic["old"], semantic["new"]) == (TEMP, 20, temperature),
        semantic,
    )
    require(not r["waivers"] and r["changes_requested"] == [TEMP], "Review scope")
    ids = [d["change_id"] for d in r["differences"] if d["path"] == "/theatre"]
    require(ids == [d["change_id"] for d in r["derived_changes"]], "Theatre evidence")
    again = host.call(
        "mission",
        "verify",
        dict(
            base=str(path),
            path=str(target),
            parent_digest=before,
            output_digest=digest(target),
            derived_members=["theatre"],
            expect={TEMP: temperature},
            allow=[TEMP],
            contract=rules,
        ),
    )
    verify(again, target, recorded=False)
    for k in (
        "members",
        "slots",
        "differences",
        "derived_changes",
        "checks",
        "invariants",
    ):
        require(r[k] == again[k], k)
    return dict(
        evidence, independent=again["checks"], edit=receipt["edit"], path=str(target)
    )


def aigle(host, cfg, path):
    r = host.addon(
        "author.aigle", "inspect", {**cfg["author.aigle"], "path": str(path)}
    )
    require(r["output_digest"] == digest(path), "Aigle input changed")
    report = r["archive_report"]
    require("PASS" in (report.get("status"), report.get("verdict")), report)
    return r


def rejection(fn, match):
    try:
        fn()
    except RuntimeError as exc:
        require(match in str(exc), exc)
        return str(exc)
    raise RuntimeError("Unexpected acceptance of " + match)


def handoff(host, original, folder):
    # Deliberately independent edits. The only reviewed change is the unit's type.
    changed = folder / "handoff.miz"
    initial = digest(original)
    with zipfile.ZipFile(original) as src, zipfile.ZipFile(changed, "x") as dest:
        for name in src.namelist():
            raw = src.read(name)
            if name == "mission":
                for start, end in (
                    (b'["type"]="Su-27"', b'["type"]="J-11A"'),
                    (b'["version"]=20', b'["version"]=21'),
                    (b"Order markers", b"Modified trigger"),
                ):
                    if start not in raw:
                        start = start.replace(b"=", b" = ")
                    require(start in raw, start)
                    raw = raw.replace(start, end, 1)
            elif name.endswith("/first.lua"):
                raw += b"\n-- altered by hand\n"
            elif name == "options":
                raw = raw.replace(b'["labels"]=false', b'["labels"]=true')
            dest.writestr(name, raw)
    args = dict(base=str(original), path=str(changed), allow=[])
    diff = host.call("mission", "diff", args)
    changes = diff["differences"]
    slot = next(
        d for d in changes if d["path"].endswith("/type") and d["new"] == "J-11A"
    )
    approval = dict(
        args,
        change_id=slot["change_id"],
        parent_digest=initial,
        output_digest=digest(changed),
        reason="Pilot reviewed one slot",
    )
    wrong = rejection(
        lambda: host.call("mission", "accept", dict(approval, reason=" ")), "reason"
    )
    accepted = host.call("mission", "accept", approval)
    history = str(folder / accepted["sidecar"])
    reviewed = host.call("mission", "verify", dict(args, history=history))
    unexpected = [
        d["path"] for d in changes if d["change_id"] in reviewed["unexpected"]
    ]
    for field in ("trigrules", "first.lua", "version", "difficulty"):
        require(any(field in name for name in unexpected), unexpected)
    require(
        reviewed["waivers"][0]["change"] == slot
        and reviewed["waivers"][0]["reason"] == approval["reason"]
        and len(unexpected) == len(changes) - 1,
        reviewed["waivers"],
    )
    stale = {}
    for key, prior in (("base", original), ("path", changed)):
        edited = folder / (key + "-v2.miz")
        shutil.copyfile(prior, edited)
        with zipfile.ZipFile(edited, "a") as z:
            z.writestr("revision.txt", "revision 2")
        stale[key] = rejection(
            lambda: host.call(
                "mission", "verify", {**args, key: str(edited), "history": history}
            ),
            "different pair",
        )
    opaque = folder / "opaque.miz"
    with zipfile.ZipFile(opaque, "x") as z:
        z.writestr("mission", "mission=run()")
    check = host.call("mission", "verify", dict(args, path=str(opaque)))
    require(
        check["checks"]["lua"] == "unknown" and check["checks"]["contract"] != "pass",
        check["checks"],
    )
    require(digest(original) == initial, "Original changed")
    return dict(
        parent_digest=initial,
        output_digest=digest(changed),
        waivers=accepted["waivers"],
        unexpected=unexpected,
        missing_reason=wrong,
        stale=stale,
        opaque=check["checks"],
        changes=changes,
    )


def dms(host, cfg, path, facts):
    data = host.addon(
        "evidence.dms",
        "summarize",
        {**cfg["evidence.dms"], "path": str(path), "facts": facts, "session_id": "101"},
    )
    require(data["sha256"] == digest(path), "DMS input mismatch")
    if path.read_bytes() == ACMI.encode():
        if facts:
            r = data["facts"]
            require(
                r["tv_player_found"]
                and r["tv_duration_s"] == 20
                and r["tv_max_alt_m"] == 4000,
                r,
            )
        else:
            r = data["summary"]
            require(
                r["player"]["name"] == "Su-27"
                and r["player"]["pilot"] == "TestFlight"
                and r["start_time"] == 0
                and r["end_time"] == 20
                and r["object_counts"] == {"Air": 1},
                r,
            )
    return data


def check_probe(host, cfg, key):
    report = host.addon(key, "probe", cfg[key])
    field = {
        "author.aigle": "inspect_miz",
        "evidence.dms": "available",
        "author.sortie": "schemas",
        "author.agentic": "compiler",
    }[key]
    require(report.get(field), report)
    return report


def oversize(host, cfg, path, original):
    shutil.copyfile(original, path)
    with zipfile.ZipFile(path, "a") as z:
        z.writestr("large.dat", bytes(8 * 1024**2 + 1))
    r = host.addon(
        "author.aigle", "inspect", {**cfg["author.aigle"], "path": str(path)}
    )
    require(r["reason"] == "AIGLE_SIZE_LIMIT" and r["output_digest"] == digest(path), r)
    return r


def spec_control(host, cfg, fault, dst):
    spec = host.addon("author.agentic", "examples", {})["Su-27"]
    spec["flights"][0].update(
        {"modulation": "FM"} if fault == "FM" else {"unexpected_option": 35}
    )
    return rejection(
        lambda: host.addon(
            "author.agentic",
            "compile",
            {**cfg["author.agentic"], "spec": spec, "output": str(dst)},
        ),
        "ADDON_INCOMPATIBLE" if fault == "FM" else "UNKNOWN_SPEC_FIELDS",
    )


def weather_control(host, cfg, fault, original, dst):
    src = dst / (fault + ".miz")
    target = dst / (fault + "-edited.miz")
    old, new = {
        "speed": (b'["speed"]=220.0,', b""),
        "radio": (b'["modulation"]=0,', b'["modulation"]="AM",'),
        "fuel": (b'["fuel"]=8460,', b'["fuel"]="8460",'),
        "option": (
            b'["version"]=20,',
            b'["version"]=20, ["custom"]={["name"]=35,["value"]=true},',
        ),
    }[fault]
    with zipfile.ZipFile(original) as baseline, zipfile.ZipFile(src, "x") as z:
        for name in baseline.namelist():
            data = baseline.read(name)
            if name == "mission":
                require(old in data, old)
                data = data.replace(old, new)
            z.writestr(name, data)
    before = digest(src)

    def edit():
        return host.addon(
            "author.sortie",
            "weather",
            {
                **cfg["author.sortie"],
                "path": str(src),
                "output": str(target),
                "temperature": 13,
            },
        )["artifact"]

    if fault in ("speed", "radio"):
        reason = rejection(
            edit, "pydcs" if fault == "speed" else "RADIO_MODULATION_INVALID"
        )
        require(not target.exists() and before == digest(src), fault)
        return dict(sha256=before, reason=reason)
    result = edit()
    verify(result, target)
    key, value = ("fuel_raw", "8460") if fault == "fuel" else ("unknown_option", 35)
    require(
        digest(src) == before and any(w.get(key) == value for w in result["warnings"]),
        result["warnings"],
    )
    return {
        "source": before,
        "output": digest(target),
        "warnings": result["warnings"],
        "checks": result["checks"],
    }


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument(
        "--config", type=Path, required=True, help="Private JSON executable paths"
    )
    parser.add_argument("--output", type=Path, help="Fresh private output directory")
    return parser.parse_args()


def main():
    args = options()
    cfg = json.loads(args.config.read_bytes())
    results = []

    def run(label, fn, available=True):
        row = {"id": label}
        if not available:
            row.update(
                status="blocked",
                reason="Missing configuration or prerequisite artifact",
            )
        else:
            try:
                row.update(status="pass", evidence=fn())
            except Exception as exc:
                row.update(status="fail", reason=str(exc)[:1800])
        results.append(row)
        print(
            label,
            row["status"],
            row.get("reason", "")[:250],
            file=sys.stderr,
            flush=True,
        )
        return row["status"] == "pass"

    with tempfile.TemporaryDirectory() as tmp:
        folder = args.output.absolute() if args.output else Path(tmp) / "results"
        folder.mkdir(parents=True, exist_ok=False)
        core = Path(tmp) / "core"
        stage(args.core, core)
        host = Host(core, folder)
        for key in ("author.agentic", "author.sortie", "author.aigle", "evidence.dms"):
            run(key + ":probe", lambda: check_probe(host, cfg, key), key in cfg)
        for command in ("schema", "examples"):
            run(
                "agentic:" + command,
                lambda: host.addon("author.agentic", command, cfg["author.agentic"]),
                "author.agentic" in cfg,
            )
        for fault in ("FM", "unknown"):
            run(
                "agentic:" + fault,
                lambda: spec_control(host, cfg, fault, folder / (fault + ".miz")),
                "author.agentic" in cfg,
            )
        for source in ("P", "A"):
            for short, aircraft in AIRCRAFT.items():
                cell = source + "-" + short
                dst = folder / cell
                dst.mkdir()
                host.workspace = dst
                original = dst / "baseline.miz"
                cold = dst / "cold.miz"
                ok = run(
                    cell + ":create",
                    lambda: generate(host, cfg, original, aircraft, source),
                    source == "P" or "author.agentic" in cfg,
                )
                run(cell + ":negative", lambda: negative(host, original), ok)
                saved = run(
                    cell + ":weather",
                    lambda: weather(host, cfg, original, cold, aircraft, source),
                    ok and "author.sortie" in cfg,
                )
                run(
                    cell + ":aigle",
                    lambda: aigle(host, cfg, cold),
                    saved and "author.aigle" in cfg,
                )
                if ok and not saved:
                    run(
                        cell + ":aigle-original",
                        lambda: aigle(host, cfg, original),
                        "author.aigle" in cfg,
                    )
                if cell == "P-S27":
                    run(
                        "aigle:oversize",
                        lambda: oversize(host, cfg, dst / "oversize.miz", original),
                        ok and "author.aigle" in cfg,
                    )
                    for fault in ("speed", "radio", "fuel", "option"):
                        run(
                            "control:" + fault,
                            lambda: weather_control(host, cfg, fault, original, dst),
                            ok and "author.sortie" in cfg,
                        )
                    run("handoff", lambda: handoff(host, original, dst), ok)
                    for variant in json.loads(
                        (ROOT / "tests/fixtures/temperature-variants.json").read_bytes()
                    )["variants"]:
                        if variant["temperature"] == 13:
                            continue
                        run(
                            "variant:" + str(variant["temperature"]),
                            lambda: weather(
                                host,
                                cfg,
                                original,
                                dst / variant["output"],
                                aircraft,
                                source,
                                variant["temperature"],
                            ),
                            ok and "author.sortie" in cfg,
                        )
        host.workspace = folder
        sample = folder / "synthetic.txt.acmi"
        sample.write_bytes(ACMI.encode())
        if "evidence.dms" in cfg:
            configured = Path(cfg["evidence.dms"]["path"])
            for facts in (False, True):
                run("dms:" + str(facts), lambda: dms(host, cfg, configured, facts))
                if not configured.is_file() or digest(configured) != digest(sample):
                    run(
                        "synthetic:" + str(facts), lambda: dms(host, cfg, sample, facts)
                    )
            run(
                "dms:missing",
                lambda: rejection(
                    lambda: dms(host, cfg, folder / "missing.txt.acmi", False),
                    "INVALID_ARGUMENT",
                ),
            )
        else:
            for facts in (False, True):
                run("dms:" + str(facts), None, False)
        summary = {
            step: sum(
                row["status"] == "pass" and row["id"].endswith(":" + step)
                for row in results
            )
            for step in ("create", "weather", "aigle")
        }
        text = json.dumps(
            {"suite": "A19", "counts": summary, "results": results}, indent=2
        )
        (folder / "results.json").write_text(text, encoding="utf-8")
        print(text)
    return (
        1
        if any(r["status"] == "fail" for r in results)
        else 2
        if any(r["status"] == "blocked" for r in results)
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
