"""Independent archive-only check with no same-name imports from the parent."""

import hashlib
import json
import tempfile
from pathlib import Path

PLUGIN_NAME = "author.aigle"
PLUGIN_API_VERSION = 1
PIN = "3521489d4bc687b1d3432e3a9cc5772ee4f870ea"
WORKER = """
from dcs_harness.archives import inspect_miz
from pathlib import Path
import json,sys
if len(sys.argv)>1:
    print(json.dumps(inspect_miz(Path("copy.miz")),default=str))
else:
    print(json.dumps({"inspect_miz": callable(inspect_miz)}))
"""


def invoke(host, command, args):
    if command not in ("probe", "inspect"):
        host.fail("COMMAND_NOT_FOUND", "Use probe or inspect.")
    python = Path(args.get("python", ""))
    if not python.is_absolute() or not python.is_file():
        host.fail("CAPABILITY_UNAVAILABLE", "Supply Aigle's absolute Python path.")
    with tempfile.TemporaryDirectory(dir=host.workspace) as tmp:
        cwd = Path(tmp)
        argv = [str(python), "-I", "-c", WORKER]
        if command == "inspect":
            source = Path(args["path"])
            before = host.call(
                "mission", "inspect", {"path": str(source), "readback": False}
            )
            sizes = [i["bytes"] for i in before["members"].values()]
            if max(sizes, default=0) > 8 * 1024**2 or sum(sizes) > 64 * 1024**2:
                return {
                    "archive": "blocked",
                    "reason": "AIGLE_SIZE_LIMIT",
                    "runtime": "NOT_TESTED",
                    "output_digest": before["output_digest"],
                }
            raw = source.read_bytes()
            if hashlib.sha256(raw).hexdigest() != before["output_digest"]:
                host.fail("RESOURCE_BUSY", "Mission changed before inspection.")
            (cwd / "copy.miz").write_bytes(raw)
            argv.append("inspect")
        result = host.run(argv, cwd, timeout=40)
        if result["returncode"]:
            host.fail(
                "CAPABILITY_UNAVAILABLE",
                "Archive checker failed.",
                exit=result["returncode"],
                reason=result["stderr"][-240:],
            )
        data = json.loads(result["stdout"])
        if command == "probe":
            return data
        if hashlib.sha256(source.read_bytes()).hexdigest() != before["output_digest"]:
            host.fail("RESOURCE_BUSY", "Mission changed during inspection.")
        return {
            "archive_report": data,
            "expected_pin": PIN,
            "output_digest": before["output_digest"],
            "runtime": "NOT_TESTED",
        }
