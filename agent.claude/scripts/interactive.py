"""Explicit launcher for the player's interactive Claude Code session."""

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import UUID

from local import ROOT, request

parser = argparse.ArgumentParser()
parser.add_argument("--owner", required=True)
parser.add_argument("--approve-fixed-reminders", action="store_true", required=True)
parser.add_argument(
    "--legacy-hooks",
    action="store_true",
    help="Use PostToolUse instead of PostToolBatch.",
)
parser.add_argument(
    "--authorized-channel",
    action="store_true",
    help="Only with an allowed, preconfigured dcs-inbox MCP server",
)
parser.add_argument(
    "--resume", type=UUID, help="Explicit interactive session UUID only"
)
args = parser.parse_args()
directory = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix="dcs-native-") as private:
    env = dict(
        os.environ,
        DCS_PAIR_DIR=private,
        DCS_WORKSPACE=str(ROOT),
        DCS_AGENT_INSTANCE=secrets.token_hex(16),
        DCS_AGENT_OWNER=args.owner,
        DCS_AGENT_METHOD="next_turn"
        if args.authorized_channel
        else "native_notification",
        DCS_BRIDGE_PYTHON=sys.executable,
    )
    # A temporary copy keeps the player's configuration and installed plugin intact.
    if args.legacy_hooks:
        temp = Path(private) / "plugin"
        shutil.copytree(
            directory,
            temp,
            ignore=shutil.ignore_patterns("node_modules", "__pycache__"),
        )
        hooks = temp / "hooks/hooks.json"
        hooks.write_text(
            hooks.read_text(encoding="utf8").replace("PostToolBatch", "PostToolUse"),
            encoding="utf8",
        )
        directory = temp
    cli = ["claude", "--plugin-dir", str(directory)]
    if args.resume:
        cli.extend(["--resume", str(args.resume)])
    if args.authorized_channel:
        cli.extend(["--channels", "server:dcs-inbox"])
    try:
        result = subprocess.call(cli, env=env, cwd=ROOT)
    finally:
        try:
            auth = json.loads((Path(private) / "bound.json").read_text(encoding="utf8"))
            request("agent", "disconnect", auth["auth"], timeout=0.6)
        except (RuntimeError, OSError, ValueError, KeyError):
            pass
    raise SystemExit(result)
