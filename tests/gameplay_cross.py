"""Legacy opt-in cross-module check. Requires an isolated client fixture."""

import json
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
OWNER = "training.timer/default"
SCOPE = {"owner": OWNER, "session_epoch": "42"}


def wait_until(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError("Local bridge did not reach expected state")
        time.sleep(0.02)


def rpc(service, method, **args):
    return {
        "GetSessionId": {"session_id": "42"},
        "GetTime": {"time": 10.35},
        "GetPaused": {"paused": False},
        "GetMissionName": {"name": "X4"},
        "GetMissionFilename": {"name": "X4.miz"},
        "GetTheatre": {"theatre": "Caucasus"},
        "GetPlayerUnits": {"units": []},
        "Get": {"unit": {"name": "Lead", "id": 9, "type": "Su-25T"}},
    }[method]


def claude(root, rt, call):
    private = root / "offline"
    private.mkdir(mode=0o700)
    client = [sys.executable, str(ROOT / "agent.claude/scripts/client.py")]
    env = {
        "DCS_WORKSPACE": str(root),
        "DCS_PAIR_DIR": str(private),
        "DCS_AGENT_OWNER": OWNER,
        "DCS_AGENT_METHOD": "native_notification",
        "DCS_AGENT_INSTANCE": uuid4().hex,
        "HOME": str(root),
        "PYTHONDONTWRITEBYTECODE": "1",
    }

    def hook(name):
        event = {
            "session_id": "offline-trial",
            "hook_event_name": name,
            "cwd": str(root),
            "source": "startup",
            "tool_input": {"command": "python dcs_harness.py inbox ack"},
        }
        return subprocess.run(
            [*client, "hook"],
            cwd=root,
            env=env,
            timeout=5,
            check=True,
            input=json.dumps(event),
            text=True,
            capture_output=True,
        ).stdout

    hook("SessionStart")
    record = json.loads((private / "bound.json").read_text())
    scope = {**SCOPE, **{k: record["auth"][k] for k in ("binding_id", "generation")}}
    call("subscriptions", "add", **scope, source="emit")
    call(
        "subscriptions",
        "emit",
        **SCOPE,
        action="signal",
        data={"text": "private-event"},
    )
    assert hook("PostToolUse") == ""
    row = next(
        r for r in rt.connected.box.values() if r["binding_id"] == scope["binding_id"]
    )
    assert row["attempt"] == "queued"
    hook("Stop")
    with subprocess.Popen(
        [*client, "native_notification"],
        cwd=root,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as child:
        try:
            wait_until(lambda: row.get("transport_at") is not None)
            hook("SessionEnd")
            out, _ = child.communicate(timeout=4)
            assert (
                child.returncode == 0
                and len(out.splitlines()) == 1
                and "[DCS] Inbox " in out
            )
            assert (
                "private-event" not in out and not rt.connected.snapshot()["bindings"]
            )
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=3)
    print(
        "Claude local monitor: 1 fixed pointer, 0 recursive hook outputs, disconnected"
    )


def debrief(call, out, state, radio):
    course = state["history"][0]
    event = {
        "session_id": "42",
        "id": 1,
        "event_type": "finish",
        "mission_time": course["ended"],
        "source": "timer_fixture.lua",
        "attribution": "unknown",
        "normalized": {"initiator": {"unit_name": "Lead"}},
    }
    op = {
        "operation_id": "radio-1",
        "session_epoch": "42",
        "owner": OWNER,
        "command": "announce",
        "accepted": radio["text_accepted"],
        "effect": radio["effect"],
        "evidence_refs": ["radio.json"],
    }
    for case in ("missing", "conflict"):
        args = {
            "session_id": "42",
            "events": [event],
            "operations": [op],
            "gaps": [
                "No SRS hearing evidence. F10 visibility unverified. Pilot attribution unknown.",
                "Offline Lua fixture only. See timing.json and radio.json.",
            ],
            "stop_reason": "End challenge",
        }
        if case == "conflict":
            args.update(
                acmi={
                    "status": "pass",
                    "session_id": "42",
                    "algorithm": "synthetic comparison fixture",
                },
                alignment={
                    "basis": "synthetic test clock",
                    "offset_s": 0,
                    "error_s": 0.1,
                    "objects": {"Lead": "obj1"},
                    "comparisons": [
                        {
                            "event_id": 1,
                            "unit": "Lead",
                            "acmi_unit": "obj1",
                            "event_type": "finish",
                            "acmi_s": 3.0,
                        }
                    ],
                },
            )
        (out / (case + "-input.json")).write_text(json.dumps(args, indent=2))
        summary = call("debrief", "summarize", **args, output=str(out / case))[
            "summary"
        ]
        assert summary["timeline"][0]["attribution"] == "unknown" and summary[
            "unresolved"
        ] == ["radio-1"]
        assert summary == json.loads((out / case / "summary.json").read_text())
        assert "radio-1" in (out / case / "summary.md").read_text()
        if case == "missing":
            assert not summary["conflicts"] and any(
                "No ACMI" in g for g in summary["gaps"]
            )
        else:
            assert abs(summary["conflicts"][0]["delta_s"] - 7.35) < 1e-6


def listener_continuity(rt, call):
    """Real background task and Core transitions. Only DCS endpoints are doubles."""
    from dcs_harness_runtime.result import ResultEnvelope

    dispatch = rt.dispatch
    owner = "training.timer/paused"
    scope = dict(SCOPE, owner=owner)
    flag = 0
    polls = []
    menus = set()
    state = {"state": "absent"}

    def guard():
        return dict(rt.control.snapshot(), operation_id=uuid4().hex)

    def mission_call(plugin, command, args):
        if plugin == "f10":
            item = args.get("item_id", "DCS-Harness")
            if command == "add-menu":
                assert item not in menus
                menus.add(item)
            elif command == "remove":
                menus.remove(item)
            return {"registration": {"item_id": item, "path": ["DCS-Harness", item]}}
        code = args["code"]
        if "local config,menu=" in code:
            state["state"] = "ready"
        if "a.stop()" in code:
            state["state"] = "absent"
        return {"result": state.copy()}

    def simulate(plugin, command, args=None, **kwargs):
        if plugin == "grpc" and args["method"] == "GetUserFlag":
            data = {"value": flag}
            polls.append((rt.control.mode, flag))
        elif plugin == "events" and command == "boundary":
            data = {"session_id": "42", "after_id": 5}
        elif (
            plugin == "lua"
            or plugin == "f10"
            and command in {"init", "add-menu", "remove"}
        ):
            data = rt.control.write(
                plugin, command, args, lambda: mission_call(plugin, command, args)
            )
        else:
            return dispatch(plugin, command, args, **kwargs)
        return ResultEnvelope.success(
            request_id="listener", plugin=plugin, command=command, data=data
        )

    rt.dispatch = simulate
    try:
        run = {"id": "training.timer", "instance": "paused"}
        call("subscriptions", "add", **scope, source="emit")
        call(
            "addons",
            "run",
            **run,
            guard=guard(),
            command="install",
            args={"notify": True},
        )
        host = rt.addons.hosts[owner]
        worker = host.state
        assert len(menus) == 2 and worker is not None
        call("control", "pause")
        flag = 1
        wait_until(lambda: ("paused", 1) in polls)
        call("control", "resume", **rt.control.snapshot())
        wait_until(lambda: ("active", 1) in polls)
        assert rt.addons.hosts[owner] is host and worker is host.state
        assert call(
            "addons",
            "run",
            **run,
            guard=guard(),
            command="install",
            args={"notify": True},
        )["already_installed"]
        assert (
            host.state is worker and not call("inbox", "claim", **scope)["deliveries"]
        )
        flag = 2
        rows = call("inbox", "wait", **scope, timeout_s=4)["deliveries"]
        assert len(rows) == 1 and rows[0]["count"] == 1
        call("inbox", "ack", **dict(rows[0], receipt="handled"))
        call("addons", "run", **run, guard=guard(), command="stop")
        done = call("addons", "cleanup", **run, guard=guard())
        assert (
            done["state"] == "disabled" and not menus and owner not in rt.addons.hosts
        ), (done, rt.addons.residuals, menus)
        assert not any(t["alive"] for t in rt.background.status(owner).values())
        assert not rt.connected.snapshot()["subscriptions"]
        print(
            "Resident pause: 1 preserved task, no backlog, 1 fresh finish. Menu, lease and listener removed."
        )
    finally:
        rt.dispatch = dispatch


def exercise(root, rt, out):
    from dcs_harness_runtime.result import ResultEnvelope

    rt.control.rpc = rpc
    dispatch = rt.dispatch
    messages = []
    state = {}

    def fake_dcs(plugin, command, args=None, **kw):
        if plugin not in {"grpc", "lua", "f10"}:
            return dispatch(plugin, command, args, **kw)
        if plugin == "grpc":
            assert args["method"] == "GetClients"
            data = {"clients": []}
        else:
            rt.control.check(args["guard"])
            if plugin == "lua":
                assert "a.read()" in args["code"]
                data = {"result": state}
            else:
                assert command == "send" and args["scope"] == "group"
                messages.append(args["group_id"])
                data = {}
        return ResultEnvelope.success(
            request_id="fixture", plugin=plugin, command=command, data=data
        )

    rt.dispatch = fake_dcs

    def call(p, c, **args):
        result = rt.dispatch(p, c, args)
        if not result.ok:
            raise AssertionError(
                (p, c, result.error.code, result.error.message, result.error.details)
            )
        return result.data

    run = {"id": "training.timer"}

    def timer(cmd, **args):
        return call(
            "addons",
            "run",
            **run,
            command=cmd,
            args=args,
            guard=dict(rt.control.snapshot(), operation_id=uuid4().hex),
        )

    for package in ("training.timer", "voice.srs", "agent.claude"):
        linked = call("addons", "link", path=str(ROOT / package))
        call("addons", "enable", id=package, trust=linked["digest"])
    session = call("session", "attach", units=["Lead"], expect={"theatre": "Caucasus"})
    assert session["paused"] is False and session["ready"] is True
    call("control", "resume", **session)
    call("subscriptions", "add", **SCOPE, source="emit")
    call("subscriptions", "emit", **SCOPE, action="signal")
    received = call("inbox", "wait", **SCOPE, timeout_s=1)["deliveries"]
    assert len(received) == 1
    call("inbox", "ack", **dict(received[0], receipt="handled"))
    call("subscriptions", "remove", **SCOPE)
    print("Passive: 1 claim and ACK, subscription removed. GetPaused(false) retained.")
    listener_continuity(rt, call)
    claude(root, rt, call)
    assert not rt.connected.snapshot()["subscriptions"]
    raw = subprocess.check_output(
        [
            "lua5.1",
            str(ROOT / "tests/timer_fixture.lua"),
            str(ROOT / "training.timer/course.lua"),
            "readback",
        ],
        timeout=5,
    )
    state.update(json.loads(raw))
    assert state["ended"] and state["history"][0]["seconds"] == 0.35
    assert timer("read") == state and timer("save")["result"] == state
    (out / "timing.json").write_bytes(raw)
    call("subscriptions", "add", **SCOPE, source="emit", filter={"action": "finish"})
    call("control", "mute", muted=True)
    radio_args = {"round": 1, "frequency": 251000000, "coalition": "red"}
    muted = rt.dispatch(
        "addons",
        "run",
        dict(
            run,
            command="announce",
            args=radio_args,
            guard=dict(rt.control.snapshot(), operation_id=uuid4().hex),
        ),
    )
    assert not muted.ok and muted.error.code == "WRITE_REVOKED" and not messages
    call("control", "mute", muted=False)
    timer("publish", round=1)
    finishes = call("inbox", "wait", **SCOPE, timeout_s=1)["deliveries"]
    assert len(finishes) == 1 and finishes[0]["count"] == 1
    call("inbox", "ack", **dict(finishes[0], receipt="handled"))
    radio = timer("announce", **radio_args)
    assert (
        radio["heard"] == "unverified"
        and radio["reason"] == "no_clients"
        and messages == [5]
    )
    (out / "radio.json").write_text(json.dumps(radio, indent=2))
    for cmd, args in [("announce", radio_args), ("publish", {"round": 1})]:
        again = rt.dispatch(
            "addons",
            "run",
            dict(
                run,
                command=cmd,
                args=args,
                guard=dict(rt.control.snapshot(), operation_id=uuid4().hex),
            ),
        )
        assert not again.ok and again.error.code == "RESOURCE_BUSY"
    assert messages == [5] and not call("inbox", "claim", **SCOPE)["deliveries"]
    debrief(call, out, state, radio)
    assert timer("read") == state
    guard = dict(rt.control.snapshot(), operation_id=uuid4().hex)
    result = call("control", "takeover")
    assert result["mode"] == "takeover"
    revoked = rt.dispatch(
        "addons", "run", dict(run, command="announce", args=radio_args, guard=guard)
    )
    assert not revoked.ok and messages == [5]
    for package in ("training.timer", "voice.srs", "agent.claude"):
        assert call("addons", "disable", id=package)["state"] == "disabled"
    assert not rt.connected.snapshot()["subscriptions"] and not rt.addons.hosts
    print(
        "Disconnected Lua 5.1: 1 finish at 0.35s, 1 manual publication, 1 group fallback, 0 duplicates."
    )
    print(
        "Missing/conflict JSON+Markdown checked. Mute/takeover blocked. All owned hosts removed."
    )


def main():
    core, output = (Path(arg).resolve() for arg in sys.argv[1:])
    sys.path.insert(0, str(core / "tools/src/py"))
    from dcs_harness_runtime.control import Control
    from dcs_harness_runtime.server import CapabilityServer

    output.mkdir(parents=True, exist_ok=False)
    with (
        tempfile.TemporaryDirectory() as temp,
        patch.object(Control, "monitor", lambda self, stop: None),
    ):
        root = Path(temp)
        server = CapabilityServer(root, port=0, autostart_plugins=())
        server.publish_state()
        thread = threading.Thread(target=server.httpd.serve_forever, args=(0.05,))
        thread.start()
        try:
            exercise(root, server.httpd.runtime, output)
        finally:
            server.shutdown()
            thread.join(3)
            server.close()
        assert not thread.is_alive() and not server.state_path.exists()
    print("Isolated resident and monitor closed. Real DCS and Claude not accessed.")


if __name__ == "__main__":
    main()
