"""Install a group-owned, simulator-clock timer. Validate and quote all data."""

import hashlib
import json
import math
import time
import uuid

PLUGIN_NAME = "training.timer"
PLUGIN_API_VERSION = 1
PAUSE_SAFE = True


def _literal(value):
    if isinstance(value, str):
        return '"' + "".join(f"\\{b:03d}" for b in value.encode("utf-8")) + '"'
    if isinstance(value, dict):
        return (
            "{"
            + ",".join(f"[{_literal(k)}]={_literal(v)}" for k, v in value.items())
            + "}"
        )
    if isinstance(value, list):
        return "{" + ",".join(map(_literal, value)) + "}"
    if type(value) in (int, float) and math.isfinite(value) and abs(value) < 1e7:
        return repr(value)
    raise ValueError("Unexpected course data.")


def _settings(host, custom=None):
    course = json.loads((host.root / "course.json").read_text(encoding="utf-8"))
    if custom is not None:
        if (
            not isinstance(custom, dict)
            or set(custom) != {"group", "unit", "aircraft", "gates"}
            or not all(
                isinstance(custom[k], str) and 0 < len(custom[k]) <= 128
                for k in ("group", "unit", "aircraft")
            )
        ):
            host.fail("INVALID_ARGUMENT", "Provide group, unit, aircraft and gates.")
        course = dict(custom)
    gates = course["gates"]
    if not isinstance(gates, list) or not all(
        isinstance(g, dict)
        and set(g) == {"x", "z", "radius", "low", "high"}
        and all(
            type(v) in (int, float) and math.isfinite(v) and abs(v) < 1e7
            for v in g.values()
        )
        for g in gates
    ):
        host.fail("INVALID_ARGUMENT", "Use finite x,z,radius,low,high in metres.")
    if not 1 <= len(gates) <= 32 or any(
        not (0 < g["radius"] <= 10000 and -500 <= g["low"] < g["high"] <= 30000)
        for g in gates
    ):
        host.fail(
            "INVALID_ARGUMENT",
            "Use 1–32 bounded gates with increasing altitude limits.",
        )
    for i, gate in enumerate(gates):
        for other in gates[:i]:
            if (
                math.hypot(gate["x"] - other["x"], gate["z"] - other["z"])
                <= gate["radius"] + other["radius"]
            ):
                host.fail(
                    "INVALID_ARGUMENT", "Horizontal gate footprints must be separate."
                )
    return course


def _lua(host, source):
    key = "HarnessTimer_" + hashlib.sha256(host.owner.encode()).hexdigest()
    return host.call(
        "lua", "eval", {"code": "local key=" + _literal(key) + "\n" + source}
    )["result"]


def _read(host):
    return _lua(
        host,
        'local a=rawget(_G,key); if a then return a.read() end; return {state="absent"}',
    )


def _record(host, state):
    filename = f"timing-{time.time_ns()}.json"
    with (host.workspace / filename).open("x", encoding="utf-8") as stream:
        json.dump(
            {
                "epoch": host.epoch,
                "source": "mission_lua",
                "clock": "simulation_seconds",
                "result": state,
            },
            stream,
            allow_nan=False,
        )
    return filename


def _flag(installation):
    return "DCSH_GATE_" + installation


def _marker(host, command, installation, number):
    key = str((host.epoch, host.owner, installation, number))
    return host.workspace / (command + "-" + hashlib.sha256(key.encode()).hexdigest())


def _listen(host, installation):
    epoch = host.epoch
    initial_generation = host.generation

    def worker(stop):
        last = 0
        previous = initial_generation
        delay = 1
        while not stop.wait(delay) and epoch == host.epoch:
            generation = host.generation
            muted = host.muted or host.paused
            try:
                data = host.call(
                    "grpc",
                    "call",
                    {
                        "service": "dcs.trigger.v0.TriggerService",
                        "method": "GetUserFlag",
                        "request": {"flag": _flag(installation)},
                        "timeout": 0.65,
                    },
                )
                delay = 1
            except Exception as exc:
                code = getattr(getattr(exc, "code", None), "value", None)
                if code in {"WRITE_REVOKED", "STALE_SESSION"}:
                    return
                if code not in {
                    "GRPC_CALL_FAILED",
                    "GRPC_CONNECTION_FAILED",
                    "CAPABILITY_UNAVAILABLE",
                }:
                    raise
                delay = min(delay * 2, 15)
                continue
            number = data.get("value", 0)
            if type(number) is not int or number < 0:
                continue
            # A flag has no receipt timestamp. First sample after a gap is
            # a baseline only, even if a finish happened between two polls.
            suppress = (
                muted
                or host.paused
                or host.muted
                or previous != generation
                or generation != host.generation
            )
            previous = generation
            if number <= last or stop.is_set() or epoch != host.epoch:
                continue
            last = number
            if suppress:
                continue
            marker = _marker(host, "publish", installation, number)
            try:
                marker.touch(exist_ok=False)
            except FileExistsError:
                continue
            try:
                host.call(
                    "subscriptions",
                    "emit",
                    {
                        "session_epoch": epoch,
                        "control_generation": generation,
                        "action": "finish",
                        "data": {
                            "round": number,
                            "source": "mission_flag",
                            "verify": "read",
                        },
                    },
                )
            except Exception as exc:
                code = getattr(exc, "code", None)
                if (
                    getattr(code, "value", code) != "WRITE_REVOKED"
                    or host.epoch != epoch
                ):
                    raise
                # Pause raced the final guard. Do not retry a reserved result.
                continue

    return host.start_background("finish-" + installation, worker)


def cleanup(host, explicit=False):
    if not explicit and not host.menu and host.state is None:
        return {"state": "no_owned_timer"}
    if host.state is not None:
        host.state.stop_event.set()
        host.state = None
    state = _lua(
        host,
        'local a=rawget(_G,key); if a then return a.stop() end; return {state="absent"}',
    )
    if state["state"] != "absent":
        return {"result": state, "file": _record(host, state)}
    return state


def invoke(host, command, args):
    if command == "course":
        return _settings(host, args.get("course"))
    if command in {"install", "stop", "publish", "announce"}:
        host.require_active()
    if command == "install":
        config = _settings(host, args.get("course"))
        host.reserve("timer:" + config["unit"])
        prior = _read(host)
        if prior["state"] != "absent":
            return {
                "already_installed": True,
                "state": prior,
                "next": "Use stop to remove retained results.",
            }
        host.call(
            "f10",
            "init",
            {"scope": "group", "group_name": config["group"], "player_ping": False},
        )
        menu = host.call(
            "f10",
            "add-menu",
            {"parent_id": "root", "item_id": "course", "name": "Gate timer"},
        )
        path = menu["registration"]["path"]
        if not path:
            host.fail(
                "CAPABILITY_UNAVAILABLE", "No group menu path. Check F10 registrations."
            )
        config["installation"] = uuid.uuid4().hex
        if args.get("notify") is True:
            config["flag"] = _flag(config["installation"])
        body = (host.root / "course.lua").read_text(encoding="utf-8")
        result = _lua(
            host, f"local config,menu={_literal(config)},{_literal(path)}\n" + body
        )
        if result["state"] == "no_player":
            host.call("f10", "remove", {"item_id": "course"})
            host.fail(
                "CAPABILITY_UNAVAILABLE",
                "Check the occupied player slot, aircraft, unit and group.",
            )
        if config.get("flag"):
            host.state = _listen(host, config["installation"])
            result["listener"] = "requested"
        return result
    if command == "stop":
        summary = cleanup(host, explicit=True)
        if host.menu:
            host.call("f10", "remove", {"item_id": "course"})
        return summary
    if command not in {"read", "save", "publish", "announce"}:
        host.fail(
            "COMMAND_NOT_FOUND",
            "Use course, install, read, save, publish, announce or stop.",
        )
    generation = host.generation
    state = _read(host)
    if command == "read":
        return state
    if command == "save":
        return {"file": _record(host, state), "result": state}
    rows = state.get("history")
    if not rows or rows[-1]["reason"] != "finished" or state.get("current"):
        host.fail("INVALID_ARGUMENT", "No current completed timing to announce.")
    latest = rows[-1]
    if args.get("round") != latest["round"]:
        host.fail("INVALID_ARGUMENT", "Recheck the latest completed round.")
    if command == "announce" and (
        args.get("coalition") not in ("red", "blue")
        or type(args.get("frequency")) is not int
        or not 1_000_000 <= args["frequency"] <= 1_000_000_000
    ):
        host.fail(
            "INVALID_ARGUMENT",
            "Check team and tuned frequency in Hz before announcing.",
        )
    if host.paused or host.muted or host.generation != generation:
        host.fail(
            "WRITE_REVOKED", "Recheck the result and control state before publishing."
        )
    marker = _marker(host, command, state.get("installation"), latest["round"])
    try:
        with marker.open("x", encoding="utf-8") as stream:
            stream.write("Dispatch reserved. Check status before manual correction.")
    except FileExistsError:
        host.fail("RESOURCE_BUSY", "This result was already submitted or is uncertain.")
    if command == "publish":
        return host.call(
            "subscriptions",
            "emit",
            {
                "session_epoch": host.epoch,
                "control_generation": generation,
                "action": "finish",
                "data": {"round": latest["round"], "seconds": latest["seconds"]},
            },
        )
    return host.call(
        "addons",
        "run",
        {
            "id": "voice.srs",
            "instance": "timer",
            "command": "say",
            "args": {
                "text": f"Finish. {latest['seconds']:.2f} seconds.",
                "coalition": args.get("coalition"),
                "frequency": args.get("frequency"),
                "group_id": state["group_id"],
            },
        },
    )
