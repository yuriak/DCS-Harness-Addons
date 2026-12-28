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
            return {"data": [{"id": self.turn, "status": "inProgress"}]}
        if self.failure:
            raise self.failure
        if method == "turn/steer":
            return {"turnId": "T"}
        if method == "turn/start":
            return {"turn": {"id": "T2"}}
        raise AssertionError(method)


class CodexProtocol(unittest.TestCase):
    def setUp(self):
        self.mod = module("codex_transport", "agent.codex/bridge.py")
        self.server = FakeAppServer()
        self.ep = self.mod.bind({"dedicated_thread": True}, "main", ROOT)
        self.mod._rpc = lambda ep: nullcontext(self.server)
        self.pointer = {"expires_at": time.time() + 30, "text": "[DCS] Inbox b1/d1."}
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
        with self.assertRaises(LookupError):
            self.send()

    def test_reply_lost_or_explicitly_rejected(self):
        self.server.failure = TimeoutError()
        self.assertEqual(self.send()["attempt"], "unknown")
        self.server.failure = self.mod.Refused()
        self.assertEqual(self.send()["attempt"], "failed")
        self.assertEqual(sum(m.startswith("turn/") for m, _ in self.server.calls), 2)

    def test_no_subagent_or_other_workspace(self):
        self.server.source = {"subAgent": {}}
        with self.assertRaises(PermissionError):
            self.send()
        self.server.source = "cli"
        self.ep["workspace"] = ROOT.parent
        with self.assertRaises(PermissionError):
            self.send()

    def test_client_does_not_answer_approval(self):
        socket = Mock()
        socket.recv.return_value = (
            '{"method":"item/commandExecution/requestApproval","id":2}'
        )
        with self.assertRaises(PermissionError):
            self.mod.Client(socket).call("thread/read", threadId="main")
        self.assertEqual(socket.send.call_count, 1)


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
