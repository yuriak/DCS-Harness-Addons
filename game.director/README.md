# Harbor liaison

Core 2.x, DCS-gRPC 9bb12cf, mission Eval, group F10 and the event collector.
A short cooperative directing example. A player can invite one cold courier aircraft,
hold it, or take the flight back. Use a player-selected Agent for judgment or make
the decisions manually. The package never generates extra aircraft.

## Quick start

In the Core checkout with the resident running, replace the source path and
use Python 3.12 with the c6e16c8 pydcs checkout for authoring.

```sh
python ../DCS-Harness-Addons/game.director/build.py HarborCandidate.miz
python tools/src/py/dcs_harness.py --args-json '{"path":"../DCS-Harness-Addons/game.director"}' addons link
python tools/src/py/dcs_harness.py --args-json '{"id":"game.director"}' addons plan
python tools/src/py/dcs_harness.py --args-json '{"id":"game.director","trust":"REVIEWED_DIGEST"}' addons enable
python tools/src/py/dcs_harness.py --args-json '{"id":"game.director","command":"brief"}' addons run
```

Check the candidate and save a separate ME final. Confirm Gudauta parking and
side, the Player role, both routes and the courier's late activation, uncontrolled
flag and cold ramp start. Load the approved final manually and occupy Harbor One.
Use the returned epoch, resident and generation in the following commands.
Resume only when the player authorizes control. Recheck the new generation
after resume. Each guarded request needs a unique operation ID.

```sh
python tools/src/py/dcs_harness.py --args-json '{"units":["Harbor One"],"expect":{"theatre":"Caucasus"}}' session attach
python tools/src/py/dcs_harness.py --args-json '{"session_epoch":"CURRENT","generation":1,"workspace_id":"WORKSPACE","resident_instance_id":"RESIDENT"}' control resume
python tools/src/py/dcs_harness.py --args-json '{"id":"game.director","command":"open","guard":{"session_epoch":"CURRENT","generation":2,"workspace_id":"WORKSPACE","resident_instance_id":"RESIDENT","operation_id":"harbor-01"}}' addons run
```

## One decision at a time

1. Review the open observation. Three initial probes are available. If the player,
   reserve or current session is ambiguous, stop and inspect the final mission.
2. The pilot uses F10 → Other → DCS-Harness → game.director/default → Harbor liaison.
   Invite courier requests support. Keep quiet replaces that intent. End assistance
   requests handoff on the next observation. For an immediate emergency use Core
   takeover. No LLM decision is required for takeover.
3. Use command observe in the last example with a fresh operation ID. Inputs are
   recorded by their session-qualified IDs before acknowledgement. The latest
   request expires at 300 real seconds from its original arrival or after 300 simulation seconds, whichever comes first. Reconsider the approach geometry,
   player situation and schedule. Declining to intervene is valid.
4. For a fresh invitation, choose activate with `"args":{"input_id":"42:2"}`,
   replacing that example with the actual invitation. Observe again. Require the
   original courier ID to be active, alive, unoccupied and stationary. If it is
   appropriate and the invitation still stands, use start with the same input ID
   and a fresh operation ID. A hold or later input blocks the pending choice.
   Each intervention is reserved before submission. Do not repeat an uncertain one.
5. Observe over time. Use the flight's bounded telemetry history and relevant
   events to assess taxi and takeoff. Report checks sampled displacement and a
   120-second event window. More than 20 m from the pre-start point counts as
   observed motion. It cannot establish cause, successful rendezvous or pilot intent.
   No credible movement evidence leaves the result unknown.
6. Run report, then stop with a fresh guard. Reports and run state remain under
   `runtime/v2/workspace/game.director/default/`. The latest 64 samples and
   100 choices are retained. Stopping releases the liaison menu and records any
   committed aircraft. DCS still owns its consequences. To release the lease and instance root, call `addons disable` with
   `{"id":"game.director","guard":{...}}` using the same fields as open
   and a fresh operation ID.

A new mission needs fresh attachment, authorization and menu setup. Do not replay a
prior choice. For an upgrade, disable first, edit scenario.json in a source copy,
regenerate the candidate, link with `replace:true` and review the new digest.
For a different implementation, use native GroupService.GetUnits and Activate plus
a separately authorized controller Start command. Check observed behavior again.

## Pause and return

Control pause suspends automation. It retains this instance's menu, probe budget
and reservations. It does not freeze DCS. Read control status, verify the same
session, original slot and current identities, then explicitly resume with those
identities. Renew the guard before another observation. A missing or stale guard
blocks writes. Never reuse an earlier invitation, including one clicked while
paused, even if model time did not advance. The menu uses the committed events
boundary at open and the new boundary at resume. A missing boundary on resume,
an invalid arrival time or lost host state blocks approval. Ask for a new click
after recovery. A hold supersedes an invite and handoff remains final.

A new F10 subscription without a cursor starts now. An explicit
`"cursor":{"after_id":0}` requests historical review. It grants no action.
A new binding does not create a new invitation. Check the actual input ID,
the current menu and authorization independently. Input ACK records receipt
by this instance. It does not acknowledge any connected inbox item.
