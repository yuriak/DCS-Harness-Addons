# Claude Code interactive bridge · 1.1.0rc1

Integration only for this release. Windows and WSL behavior is unverified. The ordinary Core CLI and passive inbox remain available.

Core 2.1 and Python 3.12 are required. Keep any active client work in a
dedicated player-selected Claude session. On first setup review the local
plugin scripts. The launcher starts an interactive terminal only when
explicitly run by the player. It never starts a headless inference process.

## Setup and pairing

Run from Core 2.1 on WSL with the matching `addons/` checkout. Check the selected source and installed snapshot. Review the plan before approving `use`. The player chooses the dedicated session and explicitly authorizes fixed reminders. Replace the owner below with the exact active instance.

~~~sh
sh start.sh addons source
sh start.sh use agent.claude
sh start.sh --args-json '{"provider":"agent.claude"}' agent probe
sh start.sh session attach
runtime/v2/venv/bin/python addons/agent.claude/scripts/interactive.py --owner OWNER/INSTANCE --approve-fixed-reminders
~~~

Use `--resume UUID` for an existing, explicitly selected interactive history.
Use `--legacy-hooks` if the installed version lacks PostToolBatch. This
substitutes PostToolUse only in a temporary copy. Windows uses the same
Python launcher in the Claude Code Git Bash environment. It sets a fixed
interpreter and workspace for the plugin only. The separate dcs-watch.cmd
entry is available for native wrapper use.

The launcher allocates a private per-terminal directory. SessionStart checks
the main session ID and workspace. A monitor without a session ID reads only
this launcher's hook registration. If the environment, workspace, owner,
client or policy cannot be confirmed, use Passive. The credential stays in
the temporary directory until exit. A clear requires a new interactive
launch and fresh pairing. Two terminals never share a pairing directory.

Run `agent status` to find the binding_id and generation, then follow Core's
operation/connected guide. A hook or monitor can only submit the fixed
reminder. An idle monitor pushes a native notification. During tool use
PostToolBatch or PostToolUse gets one reservation and returns additionalContext.
A long tool or model call can delay this path. A normal Stop returns to idle.
Permission requests suppress reminders. No hook approves actions.

A pause cancels pending grants, including a monitor pull awaiting confirmation.
The monitor can keep its binding alive. Resume after a fresh control check.
Expired or changed bindings need a new pairing. Muting leaves manual claims
available without replaying earlier reminders on unmute. Takeover and stop
revoke the session. Check `inbox list` for missed or uncertain deliveries.
Version 1.1.0rc1 requires review and trust of its new package digest.

## Optional Channels

Requires a client, account, policy and allowlist authorizing this exact MCP
server. Check support first. In a separate copy of this package run
`npm install --ignore-scripts --no-audit --no-fund @modelcontextprotocol/sdk@1.26.0`.
Register the following local stdio definition with the player's explicit
consent, using the absolute path of that copy and Node 24.

~~~json
{"mcpServers":{"dcs-inbox":{"command":"node","args":["ABSOLUTE_PATH/scripts/channel.mjs"]}}}
~~~

Launch with `--authorized-channel` only after the above authorization. This
selects the existing allowed server with `--channels server:dcs-inbox`. The
regular monitor stays silent. The SDK advertises only the one-way channel.
No permission relay is requested. Busy events wait for a tool boundary or
the next turn. Submitted means the local transfer started. It cannot prove
the model received anything. If policy blocks the handshake, disconnect and
return to Passive. There is no developer-mode bypass.

## Lifecycle

Hook and monitor support depends on the client version.
Check [monitor configuration](https://code.claude.com/docs/en/plugins/manifest-reference),
[hooks](https://code.claude.com/docs/en/hooks) and
[Channels](https://code.claude.com/docs/en/channels-reference) before relying on native delivery.
No native delivery or account test was run during development.

Run `agent disconnect` with binding_id and generation before disabling a
plugin or changing the terminal's purpose. `control takeover` also revokes
bindings. The monitor exits on revocation or resident loss. For removal use
`addons disable` then `addons remove` with id agent.claude. For upgrade
disable and link with replace=true, then approve the new digest. Delete
optional client registration only with the player's permission.
