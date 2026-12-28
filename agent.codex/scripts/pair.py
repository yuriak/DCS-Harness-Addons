"""Run from the Harness checkout after explicit user selection."""

import argparse
import json
import os

from local import pair

parser = argparse.ArgumentParser()
parser.add_argument("--thread", default=os.getenv("CODEX_THREAD_ID"))
parser.add_argument("--owner", required=True)
parser.add_argument("--approve-fixed-reminders", action="store_true", required=True)
transport = parser.add_mutually_exclusive_group(required=True)
transport.add_argument("--socket")
transport.add_argument("--url")
parser.add_argument("--token-file")
args = parser.parse_args()
if not args.thread or args.url and not args.token_file:
    parser.error("Specify the selected main thread and private endpoint.")
try:
    result = pair(
        "agent.codex",
        args.thread,
        args.owner,
        {
            "socket": args.socket,
            "url": args.url,
            "token_file": args.token_file,
            "dedicated_thread": True,
        },
    )
except Exception as exc:  # noqa: BLE001 - avoid credential-bearing client errors
    parser.exit(
        1,
        "Pairing unavailable. Check session attach, agent probe and private App Server ("
        + type(exc).__name__
        + ").\n",
    )
result.pop("credential", None)
print(json.dumps(result))
