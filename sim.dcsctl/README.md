# Windows test profile

For Core 2.x and [dcsctl 0.3.2](https://github.com/Rolln-dev/dcsctl-public/tree/d72156e8c960b097305ef98fa03199dcbef0ef9e).
The adapter invokes a player-installed Windows executable. No hook installation,
network changes, stop, kill, profile edits or desktop-wide capture commands are provided.
The upstream load command itself can interrupt a session, force a process restart and
write or back up serverSettings.lua, even without a restart flag.

## Quick start

From the Core checkout with the resident running, replace the source path and review the exact digest.

```sh
python tools/src/py/dcs_harness.py --args-json '{"path":"../DCS-Harness-Addons/sim.dcsctl"}' addons link
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl"}' addons plan
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl","trust":"REVIEWED_DIGEST"}' addons enable
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl","command":"manual"}' addons run
```

The player must have installed the hook in the chosen profile and started DCS with that
profile before hook status can be observed. Use a loopback hook with a unique token
configured directly in private dcsctl configuration. Never give the token to the Agent.
Put a local file named `dcsctl.json` in `runtime/v2/workspace/sim.dcsctl/default/`.
The following is a WSL example. On native Windows replace `exe` and `local_share`
with `D:/DcsLab/dcsctl.exe` and `D:/DcsLab/share`. Verify both directories map to the same
storage. A shared folder should contain only explicitly approved test copies.

```json
{"exe":"/mnt/d/DcsLab/dcsctl.exe","config":"D:/DcsLab/config.toml","profile":"lab",
 "test_profile":false,"local_share":"/mnt/d/DcsLab/share","windows_share":"D:/DcsLab/share"}
```

```sh
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl","command":"probe"}' addons run
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl","command":"profiles"}' addons run
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl","command":"status"}' addons run
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl","command":"wait-log","args":{"pattern":"mission loaded","seconds":15}}' addons run
python tools/src/py/dcs_harness.py --args-json '{"id":"sim.dcsctl","command":"plan"}' addons run
```

Native equivalents use `dcsctl.exe --version` and
`dcsctl.exe -p lab -c D:/DcsLab/config.toml --json status`. Replace status with
`profiles`, `wait-log "mission loaded" --from-end --timeout 15`,
`screenshot D:/DcsLab/share/check.png --method wgc`, `start` or
`mission load "D:/DcsLab/share/copy.miz"`. Version, process PID, reachable hook,
rendering window and live mission state are distinct. A headless server can lack
a capturable window. A log match can be absent if the message preceded the wait.

## Authorized test actions

Only the player should set `test_profile` to true for the isolated lab profile.
Cold startup remains manual. Managed process actions require an attached active
session. Check session attach, obtain the player's explicit authorization and use
control resume. Use the returned workspace, resident, epoch and new generation
in the outer guard. A missing or stale guard, pause or takeover blocks dispatch.
Read-only status and probe do not need this permission. The operation ID inside
args protects the local receipt independently. Use one authorized payload with
`--args-json … addons run`.
Use a fresh operation ID for each intentional action. Supply the inspected test copy's
SHA-256 and use an unused PNG filename. Stop if either side of the path mapping is uncertain.

```json
{"id":"sim.dcsctl","command":"start","guard":{"workspace_id":"WORKSPACE","resident_instance_id":"RESIDENT","session_epoch":"CURRENT","generation":2,"operation_id":"dispatch-start-01"},"args":{"profile":"lab","operation_id":"start-01","allow_restart_and_config_write":true}}
```
```json
{"id":"sim.dcsctl","command":"load","guard":{"workspace_id":"WORKSPACE","resident_instance_id":"RESIDENT","session_epoch":"CURRENT","generation":2,"operation_id":"dispatch-load-01"},"args":{"profile":"lab","copy":"copy.miz","sha256":"COPY_DIGEST","operation_id":"load-01","allow_restart_and_config_write":true}}
```
```json
{"id":"sim.dcsctl","command":"screenshot","guard":{"workspace_id":"WORKSPACE","resident_instance_id":"RESIDENT","session_epoch":"CURRENT","generation":2,"operation_id":"dispatch-capture-01"},"args":{"profile":"lab","png":"check.png","operation_id":"capture-01"}}
```

Missing consent or the wrong profile blocks the process command. For an empty load reply or timeout, check
status, the operation receipt and game UI before making any decision. Use manual load
when blocked. After either path run `session attach` with expected units, check the
new epoch, mission name, model time, pause flag and live objects. The hook boot ID
only identifies a hook instance. No automated restart follows an uncertain outcome.

Disable using `--args-json '{"id":"sim.dcsctl"}' addons disable`. This releases the
profile lease. The player retains DCS, the hook, configuration, test copies, receipts
and images. For updates disable first, link with `replace:true` and review the new plan.
