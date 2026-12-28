"""Claude lifecycle + monitor. stdout is exclusively for the native protocol."""

import json
import os
import sys
import time
from pathlib import Path

from local import ROOT, pair, request


def emit(auth, method, timeout):
    row = request(
        "agent",
        "deliver",
        {**auth, "method": method, "timeout_s": timeout},
        timeout=timeout + 0.4,
    )
    if row.get("reason") == "timeout":
        return
    if row["expires_at"] <= time.time():
        return
    # Re-check lease, approval state and revocation immediately before printing.
    try:
        return request(
            "agent",
            "deliver",
            {**auth, "method": method, "confirm": row["delivery_id"]},
            timeout=0.35,
        )
    except RuntimeError as exc:
        if str(exc) != "STALE_BINDING":
            raise
        # A suspended grant is not permission to print. The next heartbeat
        # independently terminates a genuinely disconnected monitor.
        return None


def hook(private, info, method):
    data = json.load(sys.stdin)
    sid = data["session_id"]
    if (
        data.get("agent_id")
        or data.get("agent_type")
        or Path(data["cwd"]).resolve() != ROOT
    ):
        return
    event = data["hook_event_name"]
    announced = os.getenv("CLAUDE_CODE_SESSION_ID")
    if announced and announced != sid:
        return
    if event == "SessionStart":
        if info.exists():
            previous = json.loads(info.read_text(encoding="utf8"))
            if previous["session"] != sid:
                info.unlink(missing_ok=True)
                request("agent", "disconnect", previous["auth"], timeout=0.5)
            return
        if data.get("source") not in {"startup", "resume"}:
            return
        # A new terminal instance is mandatory after a clear or reload.
        with (private / "one-session").open("x", encoding="utf8") as sentinel:
            sentinel.write(sid)
        row = pair(
            "agent.claude",
            sid,
            os.environ["DCS_AGENT_OWNER"],
            {"instance": os.environ["DCS_AGENT_INSTANCE"], "transport": method},
        )
        auth = {k: row[k] for k in ("binding_id", "generation", "credential")}
        temp = private / "pair.tmp"
        temp.write_text(json.dumps({"session": sid, "auth": auth}), encoding="utf8")
        temp.replace(info)
        request("agent", "heartbeat", {**auth, "state": "idle"}, timeout=0.4)
        return
    record = json.loads(info.read_text(encoding="utf8"))
    if record["session"] != sid:
        return
    auth = record["auth"]
    if event == "SessionEnd":
        info.unlink(missing_ok=True)
        request("agent", "disconnect", auth, timeout=0.4)
        return
    state = {
        "Stop": "idle",
        "PermissionRequest": "approval",
        "UserPromptSubmit": "active",
        "PreToolUse": "active",
        "PostToolUse": "active",
        "PostToolBatch": "active",
    }.get(event, "unknown")
    request("agent", "heartbeat", {**auth, "state": state}, timeout=0.4)
    if event not in {"PostToolBatch", "PostToolUse"}:
        return
    # Skip own CLI requests. No tool body or response leaves the plugin.
    for tool in data.get("tool_calls", [data]):
        command = tool.get("tool_input", {}).get("command", "")
        if any(
            key in command
            for key in (
                "dcs_harness.py",
                "dcs-harness",
                "client.py",
                "inbox ack",
                "inbox claim",
            )
        ):
            return
    row = emit(auth, "tool_boundary", 0)
    if row:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": event,
                        "additionalContext": row["text"],
                    }
                }
            ),
            flush=True,
        )


def watch(info, method):
    until = time.monotonic() + 30
    while not info.is_file() and time.monotonic() < until:
        time.sleep(0.2)
    raw = info.read_bytes()
    record = json.loads(raw)
    if os.getenv("CLAUDE_CODE_SESSION_ID", record["session"]) != record["session"]:
        return
    auth = record["auth"]
    while info.read_bytes() == raw:
        request("agent", "heartbeat", {**auth, "keepalive": True}, timeout=1)
        row = emit(auth, method, 12)
        if row and info.read_bytes() == raw:
            print(row["text"], flush=True)
            request(
                "agent",
                "receipt",
                {**auth, "delivery_id": row["delivery_id"], "result": "submitted"},
                timeout=0.8,
            )


def main():
    if (
        not os.environ.get("DCS_PAIR_DIR")
        or os.getcwd() != str(ROOT)
        and Path.cwd().resolve() != ROOT
    ):
        return
    private = Path(os.environ["DCS_PAIR_DIR"])
    info = private / "bound.json"
    method = os.environ["DCS_AGENT_METHOD"]
    if sys.argv[1] == "hook":
        hook(private, info, method)
    elif sys.argv[1] == method:
        watch(info, method)


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - never block a native hook
        # Hooks must remain nonblocking on daemon loss. No request data in logs.
        if sys.argv[1] != "hook":
            print(
                "DCS inbox stopped (" + type(exc).__name__ + "). Check agent status.",
                file=sys.stderr,
            )
