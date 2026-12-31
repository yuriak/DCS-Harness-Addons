# Dynamic directing and reserve coordination · 动态导演与待命编组

Read the [directing skill](skills/directing/SKILL.md) for pacing, observation, pilot choices and handoff in any mission. From Core use `sh start.sh addons read game.director` or `.\start.bat addons read game.director`. Reading the skill requires no activation.

The optional runtime coordinates a request from one player group with a friendly reserve already authored in the flight. It cannot create a new flight. It requires Core 2.1, DCS-gRPC bindings, mission Eval, group F10 and the event collector.

只想让 Agent 观察飞行、把握节奏或准备复盘时，直接阅读技能即可。确实需要协调待命编组时，先核对己方编组、席位、机型和激活条件。开放菜单与批准派机是两个独立决定。

## Choose the roles

Inspect the mission copy with `mission overview`. Check parking, routes, side, late activation and the reserve's uncontrolled cold start. Verify identities again after the player takes the seat. Check `addons source` and review the plan for `use game.director`. Before opening a menu follow [Core control and recovery](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/control.md).

On the first `addons run` request use `id` = `game.director`, `command` = `open` and an `args.roles` object with exactly these six strings.

| Role | Group name | Unit name | Aircraft type |
| --- | --- | --- | --- |
| Occupied player slot | `player` | `player_unit` | `player_type` |
| Friendly reserve | `reserve` | `reserve_unit` | `reserve_type` |

Choose distinct groups and units. The instance keeps the binding. `brief` returns the packaged defaults. Omitting `roles` selects the legacy test configuration. Use a fresh operation ID and current guard for every managed call.

## One decision at a time

1. Review the open observation. Three initial probes are available. If the player,
   reserve or current session is ambiguous, stop and inspect the final mission.
2. The pilot uses F10 → Other → DCS-Harness → game.director/default → Flight liaison.
   Invite courier requests support. Keep quiet replaces that intent. End assistance
   requests handoff on the next observation. For an immediate emergency use Core
   takeover. No LLM decision is required for takeover.
3. Call `observe` with a fresh operation ID. Inputs are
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
prior choice. To upgrade, clean up and disable first, import the replacement
and review the new plan.
For a custom implementation, use native GroupService.GetUnits and Activate plus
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
