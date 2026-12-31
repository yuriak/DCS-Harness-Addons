"""A12 and A13. Everything below stays in process and cannot reach a real client."""

import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeAppServer:
    def __init__(self, state="active"):
        self.state = state
        self.events = {}
        self.calls = []
        self.flags = []
        self.loaded = True
        self.turn = "T"
        self.source = "cli"
        self.failure = None
        self.finish = "inProgress"
        self.on_steer = None

    def call(self, method, **params):
        self.calls.append((method, params))
        if method == "thread/loaded/list":
            return {"data": ["main"] if self.loaded else []}
        if method == "thread/read":
            return {
                "thread": {
                    "id": "main",
                    "source": self.source,
                    "cwd": str(ROOT),
                    "status": {"type": self.state, "activeFlags": self.flags},
                }
            }
        if method == "thread/turns/list":
            return {"data": [{"id": self.turn, "status": self.finish}]}
        if method == "turn/steer" and self.on_steer:
            return self.on_steer()
        if self.failure:
            raise self.failure
        if method == "turn/steer":
            return {"turnId": "T"}
        if method == "turn/start":
            return {"turn": {"id": "T2"}}
        raise AssertionError(method)


class CodexProtocol(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "Unix socket links require POSIX")
    def test_explicit_private_link(self):
        import socket

        local = module("codex_local", "agent.codex/scripts/local.py")
        with (
            tempfile.TemporaryDirectory() as tmp,
            socket.socket(socket.AF_UNIX) as sock,
        ):
            root = Path(tmp)
            target = root / "app"
            sock.bind(str(target))
            link = root / "chosen.sock"
            link.symlink_to(target)
            self.assertEqual(local.resolve_socket(str(link)), str(target))
            root.chmod(0o755)
            with self.assertRaises(PermissionError):
                local.resolve_socket(str(link))

    def setUp(self):
        self.mod = module("codex_transport", "agent.codex/bridge.py")
        self.server = FakeAppServer()
        self.ep = self.mod.bind({"dedicated_thread": True}, "main", ROOT)
        self.mod._rpc = lambda ep: nullcontext(self.server)
        self.pointer = {
            "expected_turn": "T",
            "expires_at": time.time() + 30,
            "text": "[DCS] Inbox b1/d1.",
        }
        self.mod.heartbeat(self.ep)

    def send(self, method="native_steer"):
        return self.mod.deliver(self.ep, self.pointer, method, lambda: True)

    def test_steer_start(self):
        self.assertEqual(self.send(), {"attempt": "accepted", "turn_id": "T"})
        self.assertEqual(
            self.server.calls[-1],
            (
                "turn/steer",
                {
                    "threadId": "main",
                    "expectedTurnId": "T",
                    "input": [{"type": "text", "text": self.pointer["text"]}],
                },
            ),
        )
        self.server.state = "idle"
        self.assertEqual(self.send("native_start")["turn_id"], "T2")
        method, args = self.server.calls[-1]
        self.assertEqual(
            (method, set(args)), ("turn/start", {"threadId", "input", "toolOutput"})
        )

    def test_approval_reload_turn_change_and_stop(self):
        self.server.flags = ["waitingOnApproval"]
        self.assertEqual(self.send()["attempt"], "suppressed")
        self.server.flags = []
        self.server.turn = "another"
        self.assertEqual(self.send()["attempt"], "suppressed")
        self.server.turn = "T"
        self.mod.unbind(self.ep)
        self.assertEqual(self.send()["attempt"], "suppressed")
        self.assertFalse(any(m.startswith("turn/") for m, _ in self.server.calls))
        self.server.loaded = False
        self.assertEqual(self.send()["reason"], "thread_unloaded")

    def test_reply_lost_or_explicitly_rejected(self):
        self.server.failure = TimeoutError()
        self.assertEqual(self.send()["attempt"], "unknown")
        self.server.failure = self.mod.Refused()
        self.assertEqual(self.send()["attempt"], "failed")
        self.assertEqual(sum(m.startswith("turn/") for m, _ in self.server.calls), 2)

    def test_no_subagent_or_other_workspace(self):
        self.server.source = {"subAgent": {}}
        self.assertEqual(self.send()["reason"], "identity_or_approval")
        self.server.source = "cli"
        self.ep["workspace"] = ROOT.parent
        self.assertEqual(self.send()["reason"], "identity_or_approval")

    def test_client_does_not_answer_approval(self):
        socket = Mock()
        socket.recv.return_value = (
            '{"method":"item/commandExecution/requestApproval","id":2}'
        )
        with self.assertRaises(PermissionError):
            self.mod.Client(socket).call("thread/read", threadId="main")
        self.assertEqual(socket.send.call_count, 1)

    def guarded(self, decision=True):
        self.steps = []

        def permit(step, turn):
            self.steps.append((step, turn))
            return decision or step == "native_steer"

        return self.mod.deliver(
            self.ep, dict(self.pointer, handoff=True), "native_steer", permit
        )

    def test_only_exact_correlated_refusal(self):
        error = {"code": -32600, "message": "no active turn to steer"}
        for candidate in [
            error,
            dict(error, code=-32601),
            dict(error, data={"other": True}),
            dict(error, message="no active turn to steer."),
            dict(error, message="unknown"),
        ]:
            with self.subTest(candidate=candidate):
                socket = Mock()
                socket.recv.return_value = json.dumps({"id": 1, "error": candidate})
                with self.assertRaises(self.mod.Refused) as cm:
                    self.mod.Client(socket).call("turn/steer")
                self.assertEqual(
                    cm.exception.reason == "no_active_turn", candidate == error
                )
        for response in [
            {"id": True, "error": error},
            {"id": 2, "error": error},
            {"id": 1, "error": error, "result": {}},
            {"id": 1, "error": {"code": -32600}},
        ]:
            socket = Mock()
            socket.recv.return_value = json.dumps(response)
            with self.assertRaises(ValueError):
                self.mod.Client(socket).call("turn/steer")

    def test_refusal_and_bounded_start_failure(self):
        def refuse():
            self.server.state = "idle"
            self.server.finish = "completed"
            self.server.failure = self.mod.Refused()
            raise self.mod.Refused(
                "turn/steer", {"code": -32600, "message": "no active turn to steer"}
            )

        self.server.on_steer = refuse
        self.assertEqual(self.guarded()["attempt"], "failed")
        self.assertEqual(
            self.steps,
            [("native_steer", "T"), ("no_active_turn", "T"), ("native_start", "T")],
        )
        self.assertEqual(
            [m for m, _ in self.server.calls if m.startswith("turn/")],
            ["turn/steer", "turn/start"],
        )
        self.assertEqual(sum(m == "thread/read" for m, _ in self.server.calls), 3)

    def test_completed_turn_or_deny(self):
        self.server.state = "idle"
        for last, turn, flags, events in [
            ("interrupted", "T", [], {}),
            ("failed", "T", [], {}),
            ("completed", "T2", [], {}),
            ("completed", "T", ["waitingOnUserInput"], {}),
            ("completed", "T", [], {"main": "turn/started"}),
            ("inProgress", "T", [], {}),
            (None, "T", [], {}),
        ]:
            (
                self.server.finish,
                self.server.turn,
                self.server.flags,
                self.server.events,
            ) = last, turn, flags, events
            self.assertEqual(self.guarded()["attempt"], "suppressed")
            self.assertFalse(self.steps)
        self.server.finish = "completed"
        self.assertEqual(self.guarded(False)["attempt"], "suppressed")
        self.assertEqual(self.steps, [("not_sent", "T")])
        self.assertEqual(self.guarded()["attempt"], "accepted")
        self.assertEqual(
            [m for m, _ in self.server.calls if m.startswith("turn/")], ["turn/start"]
        )

    def test_wrong_or_missing_turn_never_retried(self):
        for reply in ({}, {"turnId": "other"}, None, {"turnId": 1}):
            self.server.on_steer = lambda reply=reply: reply
            self.assertEqual(self.guarded()["attempt"], "unknown")
            self.assertEqual(self.steps, [("native_steer", "T")])
        self.assertNotIn("turn/start", [m for m, _ in self.server.calls])


class ClaudeProtocol(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.info = self.root / "bound.json"
        self.info.write_text(
            json.dumps({"session": "sid", "auth": {}}), encoding="utf8"
        )
        with patch.dict(sys.modules, {"local": Mock(ROOT=self.root)}):
            self.client = module("claude_client", "agent.claude/scripts/client.py")
        self.client.request = Mock(
            return_value={
                "text": "[DCS] Inbox b1/d1.",
                "expires_at": time.time() + 10,
                "delivery_id": "d1",
            }
        )

    def hook(self, event, **extra):
        data = {
            "session_id": "sid",
            "cwd": str(self.root),
            "hook_event_name": event,
            **extra,
        }
        out = io.StringIO()
        with (
            patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "sid"}),
            patch.object(sys, "stdin", io.StringIO(json.dumps(data))),
            redirect_stdout(out),
        ):
            self.client.hook(self.root, self.info, "native_notification")
        return out.getvalue()

    def test_tool_boundary_idle_and_recursion(self):
        result = json.loads(self.hook("PostToolBatch", tool_calls=[]))
        self.assertEqual(
            result["hookSpecificOutput"]["additionalContext"], "[DCS] Inbox b1/d1."
        )
        self.assertFalse(self.hook("PostToolUse", tool_input={"command": "inbox ack"}))
        self.assertFalse(self.hook("Stop"))
        self.assertEqual(self.client.request.call_args.args[2]["state"], "idle")
        self.assertTrue(self.info.exists())

    def test_wrong_session_and_subagent_rejected(self):
        self.assertFalse(self.hook("PostToolBatch", session_id="other"))
        self.assertFalse(self.hook("PostToolBatch", agent_id="child"))
        self.client.request.assert_not_called()

    def test_monitor_only_writes_pointer_and_stops_on_revoke(self):
        pointer = {
            "text": "[DCS] Inbox b1/d1.",
            "expires_at": time.time() + 5,
            "delivery_id": "d1",
        }
        self.client.request.side_effect = [
            {},
            pointer,
            pointer,
            {},
            RuntimeError("STALE_BINDING"),
        ]
        out = io.StringIO()
        with (
            patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "sid"}),
            redirect_stdout(out),
            self.assertRaises(RuntimeError),
        ):
            self.client.watch(self.info, "native_notification")
        self.assertEqual(out.getvalue(), "[DCS] Inbox b1/d1.\n")

    def test_channel_is_explicit_only(self):
        plugin = json.loads(
            (ROOT / "agent.claude/.claude-plugin/plugin.json").read_text()
        )
        self.assertNotIn("mcpServers", plugin)
        self.assertNotIn("channels", plugin)
        self.assertIn(
            "PostToolBatch",
            json.loads((ROOT / "agent.claude/hooks/hooks.json").read_text())["hooks"],
        )

    def test_approval_stop_and_revoked_confirmation(self):
        self.assertFalse(self.hook("PermissionRequest"))
        self.assertEqual(self.client.request.call_args.args[2]["state"], "approval")
        self.client.request.side_effect = [
            {},
            {"expires_at": time.time() + 10, "delivery_id": "d"},
            RuntimeError("STALE_BINDING"),
        ]
        self.assertFalse(self.hook("PostToolUse"))
        self.assertEqual(self.client.request.call_args.args[2]["confirm"], "d")
        self.client.request.side_effect = None
        self.assertFalse(self.hook("Stop"))
        self.assertEqual(self.client.request.call_args.args[2]["state"], "idle")
