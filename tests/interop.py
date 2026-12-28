"""A19 real upstream matrix. Opt-in only. Uses no DCS or coding clients."""

import argparse
import importlib.util
import json
import os
import re
import zipfile
import shutil
import subprocess
import sys
import tempfile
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
            code + " " + message + " " + json.dumps(details, default=str)[:900]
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument(
        "--config",
        required=True,
        type=Path,
        help="Private JSON map from Addon IDs to executable arguments",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Fresh output directory. Otherwise use a temporary folder.",
    )
    args = parser.parse_args()
    cfg = json.loads(args.config.read_bytes())
    results = []

    def run(label, fn, available=True):
        if not available:
            results.append(
                dict(
                    id=label,
                    status="blocked",
                    reason="Missing external program configuration or prior artifact",
                )
            )
            return None
        try:
            result = fn()
            row = dict(id=label, status="pass", evidence=result)
        except Exception as exc:
            row = dict(id=label, status="fail", reason=str(exc)[:900])
        results.append(row)
        return row.get("evidence")

    with tempfile.TemporaryDirectory() as tmp:
        folder = args.output.absolute() if args.output else Path(tmp) / "evidence"
        folder.mkdir(parents=True, exist_ok=False)
        # Stage only reviewed source, catalogs and authoring assets. Never borrow
        # existing user indexes, event stores, logs or the resident endpoint.
        core = Path(tmp) / "core"
        for item in (
            "tools/src/py",
            "tools/data/catalog",
            "skills/integration/assets/mission-authoring",
        ):
            shutil.copytree(
                args.core / item,
                core / item,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        shutil.copyfile(args.core / ".gitmodules", core / ".gitmodules")
        host = Host(core, folder)

        def verify(receipt):
            if not all(
                receipt["checks"][k] == "pass"
                for k in ("archive", "lua", "pydcs", "contract")
            ):
                raise RuntimeError(str(receipt["checks"]))
            return {
                "sha256": receipt["output_digest"],
                "sidecar": receipt["sidecar"],
                "checks": receipt["checks"],
            }

        for aircraft in ("J-11A", "Su-27", "Su-25T", "F-16C_50"):
            direct = folder / (aircraft + ".miz")
            strict = folder / (aircraft + "-agentic.miz")
            edited = folder / (aircraft + "-cold.miz")
            native = run(
                "pydcs:" + aircraft,
                lambda: verify(
                    host.call(
                        "mission",
                        "create",
                        {"output": str(direct), "aircraft": aircraft, "markers": True},
                    )
                ),
            )
            made = run(
                "agentic:" + aircraft,
                lambda: verify(
                    host.addon(
                        "author.agentic",
                        "compile",
                        {
                            **cfg["author.agentic"],
                            "output": str(strict),
                            "aircraft": aircraft,
                            "markers": True,
                        },
                    )["artifact"]
                ),
                bool(cfg.get("author.agentic")),
            )
            source = strict if made else direct

            def handoff():
                # Keep the generated original. Simulate an ME slot edit and an
                # independent change to a startup resource on a new copy.
                changed = folder / "handoff.miz"
                before = sha256(direct.read_bytes()).hexdigest()
                altered = set()
                with (
                    zipfile.ZipFile(direct) as src,
                    zipfile.ZipFile(changed, "x") as dest,
                ):
                    for info in src.infolist():
                        raw = src.read(info)
                        if info.filename == "mission":
                            raw, count = re.subn(
                                rb'(\["type"\]\s*=\s*)"Su-27"',
                                rb'\1"J-11A"',
                                raw,
                                count=1,
                            )
                            if count:
                                altered.add("type")
                        elif info.filename.endswith("/first.lua"):
                            raw += b"\n-- altered in the editor\n"
                            altered.add("script")
                        dest.writestr(info.filename, raw)
                if len(altered) != 2:
                    raise RuntimeError("Could not locate both authored fields")
                args = {"base": str(direct), "path": str(changed), "allow": []}
                diff = host.call("mission", "diff", args)
                slot = next(
                    d
                    for d in diff["differences"]
                    if d["path"].endswith("/type") and d["new"] == "J-11A"
                )
                accepted = host.call(
                    "mission",
                    "accept",
                    dict(
                        args,
                        change_id=slot["change_id"],
                        parent_digest=before,
                        output_digest=diff["output_digest"],
                        reason="Pilot reviewed one slot",
                    ),
                )
                if (
                    not accepted["unexpected"]
                    or slot["change_id"] in accepted["unexpected"]
                    or before != sha256(direct.read_bytes()).hexdigest()
                ):
                    raise RuntimeError("Approval scope or original integrity mismatch")
                return {
                    "sha256": diff["output_digest"],
                    "sidecar": accepted["sidecar"],
                    "unexpected": accepted["unexpected"],
                }

            if aircraft == "Su-27":
                run("handoff:slot-and-script", handoff, bool(native))

            def weather():
                before = sha256(source.read_bytes()).hexdigest()
                receipt = host.addon(
                    "author.sortie",
                    "weather",
                    {
                        **cfg["author.sortie"],
                        "path": str(source),
                        "output": str(edited),
                        "temperature": 13,
                        "contract": {
                            "startup": {"resources": ["first.lua", "second.lua"]}
                        },
                    },
                )["artifact"]
                if (
                    before != sha256(source.read_bytes()).hexdigest()
                    or receipt["unexpected"]
                    or not any(
                        d["path"] == "/mission/weather/season/temperature"
                        and d["old"] == 20
                        and d["new"] == 13
                        for d in receipt["differences"]
                    )
                ):
                    raise RuntimeError("Original or temperature mismatch")
                return verify(receipt)

            saved = run(
                "sortie:" + aircraft,
                weather,
                bool(cfg.get("author.sortie") and (made or native)),
            )

            def archive():
                receipt = host.addon(
                    "author.aigle",
                    "inspect",
                    {**cfg["author.aigle"], "path": str(edited if saved else source)},
                )
                report = receipt["archive_report"]
                if report.get("status") != "PASS" and report.get("verdict") != "PASS":
                    raise RuntimeError("Review archive verdict " + str(report)[:400])
                return {
                    "sha256": receipt["output_digest"],
                    "archive": "PASS",
                    "runtime": "NOT_TESTED",
                }

            run(
                "aigle:" + aircraft,
                archive,
                bool(cfg.get("author.aigle") and (made or native)),
            )
        for facts in (False, True):

            def acmi():
                receipt = host.addon(
                    "evidence.dms", "summarize", {**cfg["evidence.dms"], "facts": facts}
                )
                return {
                    "sha256": receipt["sha256"],
                    "layer": "facts" if facts else "summary",
                }

            run("dms:" + str(facts), acmi, bool(cfg.get("evidence.dms")))
        sources = {
            path.parent.name: json.loads(path.read_text(encoding="utf8")).get(
                "upstream", {}
            )
            for path in ROOT.glob("*/addon.json")
            if path.parent.name in cfg
        }
        text = json.dumps(
            {"suite": "A19", "expected_sources": sources, "results": results}, indent=2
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
