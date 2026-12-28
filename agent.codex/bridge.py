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
    "completion_handoff": True,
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

    def __init__(self, method=None, error=None):
        super().__init__(method)
        error = error or {}
        self.code = error.get("code")
        # rust-v0.180.0 turn_processor.rs returns invalid_request, no data,
        # for this NotSubmitted branch. This alone does not prove completion.
        self.reason = (
            "no_active_turn"
            if method == "turn/steer"
            and self.code == -32600
            and error.get("message") == "no active turn to steer"
            and error.get("data") is None
            and not set(error) - {"code", "message", "data"}
            else "explicit_rejection"
        )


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
            if type(reply.get("id")) is not int or reply["id"] != self.sequence:
                raise ValueError("Uncorrelated response")
            if "error" in reply:
                error = reply["error"]
                if (
                    "result" in reply
                    or not isinstance(error, dict)
                    or type(error.get("code")) is not int
                    or not isinstance(error.get("message"), str)
                ):
                    raise ValueError("Malformed error")
                raise Refused(method, error)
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
            clientInfo={"name": "dcs_inbox", "title": "DCS Inbox", "version": "1.0.1"},
        )
        ws.send(json.dumps({"method": "initialized", "params": {}}))
        yield client


def _observe(client, ep, expected=None):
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
    completed = False
    if (
        status.get("activeFlags")
        or state == "active"
        and status.get("activeFlags") != []
    ):
        state = "approval"
    elif state == "active" or state == "idle" and expected:
        entries = client.call(
            "thread/turns/list",
            threadId=tid,
            sortDirection="desc",
            limit=1,
            itemsView="notLoaded",
        )["data"]
        latest = entries[0] if len(entries) == 1 else {}
        if state == "active":
            if (
                latest.get("status") == "inProgress"
                and isinstance(latest.get("id"), str)
                and latest["id"]
            ):
                turn = latest["id"]
            else:
                state = "unknown"
        else:
            completed = (
                latest.get("id") == expected
                and latest.get("status") == "completed"
                and latest.get("error") is None
            )
    elif state != "idle":
        state = "unknown"
    if client.events.get(tid):
        state = "unknown"
    return {
        "state": state,
        "turn": turn,
        "completed": completed,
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
        return _observe(client, ep)


def deliver(ep, pointer, method, current):
    expected = pointer.get("expected_turn") if method == "native_steer" else None
    tid = ep["thread"]
    guarded = pointer.get("handoff") is True

    def valid():
        return (
            not ep["closed"]
            and ep["thread"] == tid
            and time.time() < pointer["expires_at"]
        )

    def send(client, operation, **params):
        permitted = valid() and (
            current(operation, pointer.get("expected_turn")) if guarded else current()
        )
        if not permitted:
            return {"attempt": "suppressed", "reason": "revoked"}
        steer = operation == "native_steer"
        try:
            response = client.call(
                "turn/steer" if steer else "turn/start", threadId=tid, **params
            )
            turn = (
                response.get("turnId") if steer else response.get("turn", {}).get("id")
            )
            if not isinstance(turn, str) or not turn or steer and turn != expected:
                return {"attempt": "unknown", "reason": "response_mismatch"}
            return {"attempt": "accepted", "turn_id": turn}
        except Refused as error:
            return {
                "attempt": "failed",
                "reason": error.reason,
                "refusal": error.reason,
                "code": error.code,
            }
        except Exception:  # noqa: BLE001 - after entering the write, never automatically retry
            return {"attempt": "unknown", "reason": "reply_lost"}

    with _rpc(ep) as client:
        try:
            status = _observe(client, ep, expected)
        except (LookupError, PermissionError) as exc:
            return {
                "attempt": "suppressed",
                "reason": "thread_unloaded"
                if isinstance(exc, LookupError)
                else "identity_or_approval",
            }
        except Exception:  # noqa: BLE001 - no write has yet been attempted
            return {"attempt": "suppressed", "reason": "observation_failed"}
        if method == "native_steer":
            cause = "not_sent"
            refusal = {}
            if expected and status["state"] == "active" and status["turn"] == expected:
                result = send(
                    client,
                    method,
                    expectedTurnId=expected,
                    input=[{"type": "text", "text": pointer["text"]}],
                )
                if result.get("refusal") != "no_active_turn":
                    return result
                cause = result["refusal"]
                refusal = result
                try:
                    status = _observe(client, ep, expected)
                except Exception:  # noqa: BLE001 - the rejection is conclusive even if observation fails
                    return dict(refusal, reason="completion_unverified")
            if status["state"] != "idle" or not status["completed"]:
                return {
                    "attempt": refusal.get("attempt", "suppressed"),
                    "reason": "turn_changed"
                    if status["state"] == "active"
                    else "completion_unverified"
                    if status["state"] == "idle"
                    else status["state"],
                    **{k: refusal[k] for k in ("refusal", "code") if k in refusal},
                }
            if not guarded or not valid() or not current(cause, expected):
                return refusal or {"attempt": "suppressed", "reason": "handoff_denied"}
        elif method != "native_start" or status["state"] != "idle":
            return {"attempt": "suppressed", "reason": "not_idle"}
        return send(
            client,
            "native_start",
            input=[],
            toolOutput={"namespace": "dcs", "name": "inbox", "output": pointer["text"]},
        )


def unbind(ep):
    ep["closed"] = True
