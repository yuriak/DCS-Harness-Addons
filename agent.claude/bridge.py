"""Native pull transport. The interactive plugin owns the monitor and hooks."""

import re


def probe(options):
    return {
        "verified": False,
        "requires": "Interactive Claude Code with monitors and PostToolBatch or PostToolUse enabled",
        "channels": "optional, separately authorized; next turn",
        "busy_steer": False,
    }


def bind(options, client_session, workspace):
    if not re.fullmatch("[0-9a-f]{32}", options.get("instance", "")):
        raise ValueError("Missing launcher instance")
    transport = options["transport"]
    if transport not in {"native_notification", "next_turn"}:
        raise ValueError("Unknown Claude transport")
    return {"transport": transport, "closed": False}


def heartbeat(endpoint):
    return {
        "state": "unknown",
        "transport": endpoint["transport"],
        "warning": "waiting_for_plugin",
        "capabilities": {
            "pull": True,
            "busy_steer": False,
            "idle_wake": True,
            "tool_boundary": True,
            "next_turn": endpoint["transport"] == "next_turn",
            "can_observe_busy": True,
            "receipt_kind": "transport_only",
        },
    }


def deliver(endpoint, pointer, method, current):
    # Client-owned notification paths use agent deliver to compete for one lease.
    if (
        endpoint["closed"]
        or not current()
        or method not in ("tool_boundary", endpoint["transport"])
    ):
        return {"attempt": "suppressed"}
    return {"attempt": "submitted", "text": pointer["text"]}


def unbind(endpoint):
    endpoint["closed"] = True
