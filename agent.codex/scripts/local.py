"""Authenticated loopback requests. No redirects, proxies or credentials in argv."""

import http.client
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("DCS_WORKSPACE", os.getcwd())).resolve()


def resolve_socket(value):
    """Resolve only the link explicitly selected by the user, into a private endpoint."""
    import stat

    link = Path(value)
    if os.name != "posix" or not link.is_absolute() or not link.is_symlink():
        raise ValueError("Select the absolute Unix socket link.")
    target = link.resolve(strict=True)
    for file in (link, target):
        parent = file.parent.stat()
        if (
            parent.st_uid != os.getuid()
            or parent.st_mode & 0o077
            or file.lstat().st_uid != os.getuid()
        ):
            raise PermissionError("Private directories required.")
    if not stat.S_ISSOCK(target.stat().st_mode):
        raise ValueError("Select an App Server socket.")
    return str(target)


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
