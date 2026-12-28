"""File-only Tacview evidence, isolated from the simulator and campaign state."""

import hashlib
import json
import math
import tempfile
import zipfile
from pathlib import Path

PLUGIN_NAME = "evidence.dms"
PLUGIN_API_VERSION = 1
PIN = "ca26138cc47aeb6c3ec37e3e6b2436b4df9a6672"


def invoke(host, command, args):
    if command not in ("probe", "summarize"):
        host.fail("COMMAND_NOT_FOUND", "Use probe or summarize.")
    exe = Path(args.get("executable", ""))
    if not exe.is_absolute() or not exe.is_file():
        host.fail(
            "CAPABILITY_UNAVAILABLE",
            "Select the isolated dms-tacview executable. Harness-only summaries remain available.",
        )
    with tempfile.TemporaryDirectory(dir=host.workspace) as tmp:
        cwd = Path(tmp)
        if command == "probe":
            out = host.run([str(exe), "summarize", "--help"], cwd, timeout=10)
            return {
                "available": out["returncode"] == 0 and "--json" in out["stdout"],
                "expected_pin": PIN,
            }
        src = Path(args["path"])
        if (
            not src.is_file()
            or not src.name.endswith((".txt.acmi", ".zip.acmi"))
            or src.stat().st_size > 128 * 1024**2
        ):
            host.fail(
                "INVALID_ARGUMENT", "Choose a .txt.acmi or .zip.acmi under 128 MiB."
            )
        raw = src.read_bytes()
        copy = cwd / (
            "flight.zip.acmi" if src.name.endswith(".zip.acmi") else "flight.txt.acmi"
        )
        copy.write_bytes(raw)
        if copy.name.endswith("zip.acmi"):
            with zipfile.ZipFile(copy) as archive:
                if len(archive.infolist()) != 1 or any(
                    i.file_size > 256 * 1024**2
                    or "/" in i.filename
                    or "\\" in i.filename
                    or ":" in i.filename
                    for i in archive.infolist()
                ):
                    host.fail("INVALID_ARGUMENT", "Use one bounded ACMI member.")
        argv = [str(exe), "summarize", str(copy), "--json"]
        if args.get("player"):
            argv.extend(["--player", args["player"]])
        if "points" in args:
            for point in args["points"]:
                if (
                    not point["name"]
                    or not -180 <= point["lon"] <= 180
                    or not -90 <= point["lat"] <= 90
                    or not 0 < point["radius_m"] < 1e7
                ):
                    host.fail("INVALID_ARGUMENT", "Invalid reference point.")
            points = cwd / "points.json"
            points.write_text(
                json.dumps(args["points"], allow_nan=False), encoding="utf-8"
            )
            argv.extend(["--points", str(points)])
        for key in ("sample_dt", "track_sample"):
            if key in args:
                n = args[key]
                if not math.isfinite(n) or n < 0 or (key == "track_sample" and n == 0):
                    host.fail(
                        "INVALID_ARGUMENT",
                        "Use finite nonnegative sample_dt and positive track_sample.",
                    )
                argv.extend(["--" + key.replace("_", "-"), str(n)])
        if args.get("facts"):
            argv.append("--facts")
        out = host.run(argv, cwd, timeout=60)
        if out["returncode"]:
            host.fail(
                "CAPABILITY_UNAVAILABLE",
                "DMS parse failed. Keep Harness events.",
                exit=out["returncode"],
                reason=out["stderr"][-240:],
            )
        data = json.loads(out["stdout"])
        if src.read_bytes() != raw:
            host.fail("RESOURCE_BUSY", "ACMI changed while being read.")
        return {
            "status": "pass",
            "sha256": hashlib.sha256(raw).hexdigest(),
            "algorithm": "DMS summarize",
            "expected_pin": PIN,
            "timebase": "ACMI native",
            "session_id": args.get("session_id"),
            "identity_source": "operator",
            "sample_dt": args.get("sample_dt", 0.0),
            "track_sample": args.get("track_sample", 10.0),
            "facts" if args.get("facts") else "summary": data,
        }
