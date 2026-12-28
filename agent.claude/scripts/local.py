"""Authenticated loopback requests. No redirects, proxies or credentials in argv."""

import http.client
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("DCS_WORKSPACE", os.getcwd())).resolve()


def request(plugin, command, args, timeout=2):
    state = json.loads((ROOT / "runtime/v2/server.json").read_text(encoding="utf8"))
    if state["host"] != "127.0.0.1" or type(state["port"]) != int:
        raise PermissionError("Invalid resident address")
    conn = http.client.HTTPConnection("127.0.0.1", state["port"], timeout=timeout)
    try:
        conn.request(
            "POST",
            "/invoke",
            body=json.dumps({"plugin": plugin, "command": command, "args": args}),
            headers={"Content-Type": "application/json", "X-Harness-Key": state["key"]},
        )
        result = json.loads(conn.getresponse().read(262144))
    finally:
        conn.close()
    if not result["ok"]:
        raise RuntimeError(result["error"]["code"])
    return result["data"]


def pair(provider, session, owner, options):
    status = request("session", "status", {})
    ticket = request(
        "agent",
        "pair",
        {
            "client_session": session,
            "owner": owner,
            "provider": provider,
            "workspace_id": status["workspace_id"],
            "session_epoch": status["session_epoch"],
            "allow_fixed_notification": True,
            "options": options,
        },
    )["ticket"]
    return request(
        "agent", "connect", {"ticket": ticket, "client_session": session}, timeout=8
    )
