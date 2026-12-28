# Codex interactive bridge · 1.0.0

Requires Core 2, Python 3.12 and a shared Codex App Server. The bridge uses
the existing interactive thread and account. Choose a main thread dedicated
to DCS. Pause or disconnect before giving this thread unrelated work.

## Local setup

Run in the Core checkout. Substitute the actual package directory for ADDONS
and the reviewed digest from plan. Install the isolated socket dependency in
the resident interpreter, then restart the resident when necessary.

~~~sh
runtime/v2/venv/bin/python -m pip install -r ADDONS/agent.codex/requirements.txt
python tools/src/py/dcs_harness.py --args-json '{"path":"ADDONS/agent.codex"}' addons link
python tools/src/py/dcs_harness.py --args-json '{"id":"agent.codex"}' addons plan
python tools/src/py/dcs_harness.py --args-json '{"id":"agent.codex","trust":"DIGEST"}' addons enable
python tools/src/py/dcs_harness.py --args-json '{"provider":"agent.codex"}' agent probe
python tools/src/py/dcs_harness.py session attach
~~~

Use a socket already serving this thread. If none exists, the player can
start a shared App Server and open their interactive TUI on it, in separate
terminals. Use an empty, private directory owned by the same user.

~~~sh
mkdir -m 700 "$HOME/.dcs-codex"
codex app-server --listen "unix://$HOME/.dcs-codex/app.sock"
codex --remote "unix://$HOME/.dcs-codex/app.sock"
~~~

From the selected DCS-only thread, after the player explicitly authorizes
fixed reminders, use the following. Supply `--thread UUID` if CODEX_THREAD_ID
is unavailable. The helper never selects a recent or closed thread.

~~~sh
python ADDONS/agent.codex/scripts/pair.py --owner game.director/default --socket "$HOME/.dcs-codex/app.sock" --approve-fixed-reminders
python tools/src/py/dcs_harness.py agent status
~~~

For Windows use `runtime\v2\venv\Scripts\python.exe` and a user-only ACL on
the directory holding a player-created high-entropy token file. On clients
supporting authenticated WebSockets, configure the same user-owned server
with `--listen ws://127.0.0.1:9081 --ws-auth capability-token --ws-token-file FILE`
and open the player's TUI on that exact authenticated endpoint. Version 0.180.0 accepts
`codex --remote ws://127.0.0.1:9081 --remote-auth-token-env DCS_APP_TOKEN`
with the matching token supplied in that terminal's private environment. Pair using
`--url ws://127.0.0.1:9081 --token-file FILE` instead of --socket. Use Passive
if the client cannot authenticate. Never place the token itself in argv.

## Evidence and exit

The local 0.180.0 CLI help and generated protocol specify a WebSocket Unix
socket, metadata-only thread/read, thread/loaded/list and thread/turns/list
with itemsView=notLoaded. Idle sends turn/start with toolOutput. Active sends
turn/steer with a newly checked expectedTurnId and only the approved fixed
reminder. Busy permission or input requests, subagents and ambiguous identity
are refused. Older schemas without these fields require Passive. A refusal
or lost reply remains in the inbox without automatic resubmission.
Acceptance only confirms the RPC. Native integration awaits L06.

Use Core's operation/connected guide for the subscription and claim sequence.
To exit, invoke `agent disconnect` with binding_id and generation. For an
emergency run `control takeover`. Disable or remove with `addons disable`
and `addons remove` using id agent.codex. To upgrade, disconnect, disable,
link again with replace=true and approve the new plan. Your TUI remains open.
The optional .codex-plugin manifest provides a connection Skill for clients
that accept local plugins. Pairing works directly from the helper.

[App Server protocol](https://developers.openai.com/codex/app-server)
