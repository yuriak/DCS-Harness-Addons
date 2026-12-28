"""Codex App Server client. No model APIs, implicit resume or PTY access."""

import json
import os
import stat
import time
from contextlib import contextmanager
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import urlparse

CAPS = {
    "idle_wake": True,
    "busy_steer": True,
    "tool_boundary": False,
    "next_turn": False,
    "can_observe_busy": True,
    "receipt_kind": "app_server_response",
    "pull": False,
}


def probe(options):
    installed = find_spec("websockets") is not None
    return {
        "installed": installed,
        "configured": bool(options.get("socket") or options.get("url")),
        "verified": False,
        "requires": "websockets==15.0.1, private shared App Server and an explicit loaded DCS-only thread",
        "schema_reference": "codex-cli 0.180.0",
        "capabilities": CAPS,
    }


class Refused(Exception):
    """An explicit RPC error, as distinct from a lost reply."""


class Client:
    def __init__(self, ws):
        self.ws = ws
        self.sequence = 0
        self.deadline = time.monotonic() + 3
        self.events = {}

    def call(self, method, **params):
        self.sequence += 1
        self.ws.send(
            json.dumps({"method": method, "params": params, "id": self.sequence})
        )
        for _ in range(128):
            reply = json.loads(
                self.ws.recv(timeout=max(0.01, self.deadline - time.monotonic()))
            )
            if "method" in reply:
                # Never answer user-input, elicitation, or command approval requests.
                if "id" in reply:
                    raise PermissionError("Client interaction pending")
                if reply["method"] in {
                    "turn/started",
                    "turn/completed",
                    "thread/status/changed",
                }:
                    p = reply.get("params", {})
                    self.events[p.get("threadId")] = reply["method"]
                continue
            if reply.get("id") != self.sequence:
                continue
            if "error" in reply:
                raise Refused(method)
            return reply["result"]
        raise TimeoutError("Notification limit exceeded")


def _private(path):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError("Use an absolute, non-symlink endpoint")
    if os.name == "posix":
        info = path.stat()
        parent = path.parent.stat()
        if (
            info.st_uid != os.getuid()
            or parent.st_uid != os.getuid()
            or parent.st_mode & 0o077
        ):
            raise PermissionError("Private socket / token directory required")
    return path


@contextmanager
def _rpc(ep):
    from websockets.sync.client import connect, unix_connect

    opts = {"open_timeout": 2, "close_timeout": 0.25, "max_size": 2**20, "proxy": None}
    if ep.get("socket"):
        path = _private(ep["socket"])
        if not stat.S_ISSOCK(path.stat().st_mode):
            raise ValueError("Expected an App Server socket")
        ws = unix_connect(str(path), **opts)
    else:
        parsed = urlparse(ep["url"])
        if (
            parsed.scheme != "ws"
            or parsed.hostname != "127.0.0.1"
            or not parsed.port
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise PermissionError("Expected an authenticated loopback WebSocket")
        token = _private(ep["token_file"])
        if (
            not token.is_file()
            or token.stat().st_size > 4096
            or (os.name == "posix" and token.stat().st_mode & 0o077)
        ):
            raise PermissionError("Private token file required")
        bearer = token.read_text(encoding="utf8").strip()
        if not bearer or any(c.isspace() for c in bearer):
            raise ValueError("Malformed bearer token")
        ws = connect(
            ep["url"], additional_headers={"Authorization": "Bearer " + bearer}, **opts
        )
    with ws:
        client = Client(ws)
        client.call(
            "initialize",
            clientInfo={"name": "dcs_inbox", "title": "DCS Inbox", "version": "1.0.0"},
        )
        ws.send(json.dumps({"method": "initialized", "params": {}}))
        yield client


def _observe(client, ep):
    tid = ep["thread"]
    cursor = None
    for _ in range(8):
        page = client.call("thread/loaded/list", cursor=cursor, limit=100)
        if tid in page["data"]:
            break
        cursor = page.get("nextCursor")
        if not cursor:
            raise LookupError("Thread is not loaded")
    else:
        raise LookupError("Thread outside loaded-list bounds")
    thread = client.call("thread/read", threadId=tid, includeTurns=False)["thread"]
    if (
        thread.get("id") != tid
        or thread.get("source") not in ("cli", "vscode", "appServer")
        or thread.get("parentThreadId")
        or thread.get("agentRole")
        or Path(thread["cwd"]).resolve() != ep["workspace"]
    ):
        raise PermissionError("Not the selected interactive workspace thread")
    status = thread["status"]
    state = status["type"]
    turn = None
    if state == "active":
        if status.get("activeFlags") != []:
            state = "approval"
        else:
            entries = client.call(
                "thread/turns/list",
                threadId=tid,
                sortDirection="desc",
                limit=1,
                itemsView="notLoaded",
            )["data"]
            if entries and entries[0].get("status") == "inProgress":
                turn = entries[0]["id"]
            else:
                state = "unknown"
    elif state != "idle":
        state = "unknown"
    if client.events.get(tid):
        state = "unknown"
    return {
        "state": state,
        "turn": turn,
        "transport": "app_server",
        "capabilities": CAPS,
        "warning": None
        if state in {"active", "idle"}
        else "waiting_for_confirmed_thread_state",
    }


def bind(options, client_session, workspace):
    if options.get("dedicated_thread") is not True:
        raise PermissionError("Use an explicit DCS-only main thread")
    return dict(
        options,
        thread=client_session,
        workspace=Path(workspace).resolve(),
        closed=False,
    )


def heartbeat(ep):
    with _rpc(ep) as client:
        status = _observe(client, ep)
        ep["expected"] = status["turn"]
        return status


def deliver(ep, pointer, method, current):
    with _rpc(ep) as client:
        status = _observe(client, ep)
        tid = ep["thread"]
        if (
            method == "native_steer"
            and status["state"] == "active"
            and status["turn"] == ep["expected"]
            and status["turn"]
        ):
            params = {
                "threadId": tid,
                "expectedTurnId": status["turn"],
                "input": [{"type": "text", "text": pointer["text"]}],
            }
            rpc = "turn/steer"
        elif method == "native_start" and status["state"] == "idle":
            params = {
                "threadId": tid,
                "input": [],
                "toolOutput": {
                    "namespace": "dcs",
                    "name": "inbox",
                    "output": pointer["text"],
                },
            }
            rpc = "turn/start"
        else:
            return {"attempt": "suppressed", "reason": "turn_changed_or_approval"}
        if ep["closed"] or not current() or time.time() >= pointer["expires_at"]:
            return {"attempt": "suppressed", "reason": "revoked"}
        try:
            result = client.call(rpc, **params)
        except Refused:
            return {"attempt": "failed", "reason": "explicit_rejection"}
        except Exception:  # noqa: BLE001 - any lost acknowledgement is unknown
            return {"attempt": "unknown", "reason": "reply_lost"}
        turn = (
            result.get("turnId")
            if rpc == "turn/steer"
            else result.get("turn", {}).get("id")
        )
        if not turn or rpc == "turn/steer" and turn != status["turn"]:
            return {"attempt": "unknown", "reason": "response_mismatch"}
        return {"attempt": "accepted", "turn_id": turn}


def unbind(ep):
    ep["closed"] = True
