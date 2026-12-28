"""A19/X1. Real loopback resident and external programs, synthetic simulator responses only."""

import http.client
import json
import shutil
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

from interop import (
    ACMI,
    ROOT,
    aigle,
    digest,
    dms,
    generate,
    handoff,
    options,
    rejection,
    require,
    stage,
    weather,
)


class Resident:
    def __init__(self, server, output):
        self.server = server
        self.output = output
        self.timeline = []
        self.counts = Counter()

    def call(self, plugin, command, args):
        request = {"plugin": plugin, "command": command, "args": args}
        started = time.monotonic()
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=120)
        try:
            conn.request(
                "POST",
                "/invoke",
                json.dumps(request),
                {"X-Harness-Key": self.server.key, "Content-Type": "application/json"},
            )
            response = json.loads(conn.getresponse().read())
        finally:
            conn.close()
        label = plugin + "." + command
        if label == "addons.run":
            label += "." + args["id"] + "." + args["command"]
        self.counts[label] += 1
        row = dict(
            sequence=len(self.timeline) + 1,
            command=label,
            ok=response["ok"],
            elapsed_ms=round((time.monotonic() - started) * 1000),
            request_id=response["request_id"],
        )
        self.timeline.append(row)
        with (self.output / "calls.jsonl").open("a", encoding="utf8") as out:
            out.write(json.dumps(dict(row, request=request, response=response)) + "\n")
        if not response["ok"]:
            raise RuntimeError(str(response["error"])[:950])
        return response["data"]

    def addon(self, key, command, args):
        return self.call("addons", "run", dict(id=key, command=command, args=args))


def campaign(host, cfg, output, tmp):
    rt = host.server.runtime

    def addons(command, **kwargs):
        return host.call("addons", command, kwargs)

    audited = {}
    for key in ("author.agentic", "author.sortie", "author.aigle", "evidence.dms"):
        path = str(ROOT / key)
        inspect = addons("inspect", path=path)
        pinned = inspect["digest"]
        require(addons("import", path=path)["digest"] == pinned, key)
        plan = addons("plan", id=key)
        require(plan["packages"][-1]["digest"] == pinned, plan)
        enabled = addons("enable", id=key, trust=pinned)
        require(enabled["package"]["trusted"], enabled)
        snapshot = Path(rt.addons.modules[key].__file__)
        require(
            snapshot.parent.name == pinned
            and digest(snapshot) == digest(ROOT / key / "plugin.py"),
            snapshot,
        )
        audited[key] = {
            "digest": pinned,
            "entry": digest(snapshot),
            "providers": plan["providers"],
        }

    cases = {}
    for source in ("A", "P"):
        src = output / (source + ".miz")
        target = output / (source + "-cold.miz")
        cases[source] = dict(
            create=generate(host, cfg, src, "Su-27", source),
            weather=weather(host, cfg, src, target, "Su-27", source),
            archive=aigle(host, cfg, target),
        )
    review = handoff(host, output / "P-cold.miz", output)

    sample = output / "synthetic.txt.acmi"
    sample.write_bytes(ACMI.encode())
    summary = dms(host, cfg, sample, False)
    facts = dms(host, cfg, sample, True)
    for key in audited:
        addons("disable", id=key)
        if key == "author.sortie":
            updated = tmp / key
            shutil.copytree(
                ROOT / key, updated, ignore=shutil.ignore_patterns("__pycache__")
            )
            with (updated / "README.md").open("a", encoding="utf8") as f:
                f.write("\nUpdated test copy.\n")
            replacement = addons("import", path=str(updated), replace=True)
            require(replacement["digest"] != audited[key]["digest"], replacement)
            audited[key]["denial"] = rejection(
                lambda: addons("enable", id=key, trust=audited[key]["digest"]),
                "TRUST_REQUIRED",
            )
        addons("remove", id=key)
    require(not addons("list")["addons"], "Residual packages")

    # Fixture RPC never connects to a DCS instance. A stale grant must be
    # refused before the operation callback can issue a write.
    epoch = "101"
    reads = Counter()

    def rpc(service, method, **kwargs):
        reads[method] += 1
        return {
            "GetSessionId": {"session_id": epoch},
            "GetTime": {"time": 12.5},
            "GetPaused": {"paused": False},
            "GetMissionName": {"name": "Authoring fixture"},
            "GetTheatre": {"theatre": "Caucasus"},
            "GetMissionFilename": {"name": "P-cold.miz"},
            "GetPlayerUnits": {"units": []},
        }[method]

    rt.control.rpc = rpc
    criteria = {"expect": {"theatre": "Caucasus", "mission": "Authoring fixture"}}
    first = host.call("session", "attach", criteria)
    require(first["ready"] and not first["file_digest_verified"], first)
    grant = host.call("control", "resume", first)
    epoch = "102"
    second = host.call("session", "attach", criteria)
    require(second["mode"] == "observe" and second["session_epoch"] == epoch, second)
    refused = rejection(lambda: host.call("control", "resume", grant), "STALE_SESSION")
    writes = []
    from dcs_harness_runtime.result import HarnessError

    try:
        rt.control.write(
            "lua",
            "eval",
            {"guard": dict(grant, operation_id="old")},
            lambda: writes.append("sent"),
        )
    except HarnessError as exc:
        denial = exc.code.value
    else:
        raise RuntimeError("Stale callback authorized")
    require(not writes and denial in {"STALE_SESSION", "WRITE_REVOKED"}, denial)

    debrief = {}
    for name, acmi in (
        ("matching", summary),
        ("wrong-session", facts),
        ("missing", None),
    ):
        event = dict(
            id=1,
            event_type="birth",
            session_id="101" if name == "matching" else "102",
            mission_time=0,
            source="fixture",
        )
        args = {"events": [event], "operations": [], "output": str(output / name)}
        if acmi:
            args["acmi"] = acmi
        result = host.call("debrief", "summarize", args)["summary"]
        require(
            result["timeline"] and result["session_id"] == event["session_id"], result
        )
        require(bool(result["conflicts"]) == (name == "wrong-session"), result)
        if not acmi:
            require(result["gaps"], result)
        else:
            require(result["acmi"]["sha256"] == digest(sample), result)
        debrief[name] = result
    return dict(
        suite="X1 / A19",
        packages=audited,
        cases=cases,
        handoff=review,
        debrief=debrief,
        reads=reads,
        writes=writes,
        stale_grant=refused,
        stale_write=denial,
        live="NOT_TESTED",
        final_mode=second["mode"],
        session_epochs=[first["session_epoch"], epoch],
        counts=host.counts,
        timeline=host.timeline,
    )


def main():
    args = options()
    cfg = json.loads(args.config.read_bytes())
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        output = args.output.absolute() if args.output else tmp / "results"
        output.mkdir(parents=True, exist_ok=False)
        stage(args.core, tmp / "core")
        sys.path.insert(0, str(tmp / "core/tools/src/py"))
        from dcs_harness_runtime.server import CapabilityHTTPServer

        with CapabilityHTTPServer(tmp / "core", 0, ()) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                result = campaign(Resident(server, output), cfg, output, tmp)
                (output / "results.json").write_text(
                    json.dumps(result, indent=2), encoding="utf-8"
                )
                print(json.dumps(result["counts"]))
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
