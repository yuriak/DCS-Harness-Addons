# Internal regression cases for the reserve controller

The following traces use synthetic inputs and expected excerpts for Core 2.x,
DCS-gRPC 9bb12cf and pydcs c6e16c8. Use these cases with the original test roles and the
legacy menu labels. They do not claim live verification. Use a fresh operation ID
and the current guard on every invocation involving Eval, F10 writes or activation.

## Success exercise

Use a disposable mission from `tests/fixtures/game_director.py` after player review. Call
`{"id":"game.director","command":"open"}`. Expect a live occupied Harbor One
and an inactive Courier One. An early unrelated F10 backlog is historical.
Select Invite courier and call `{"id":"game.director","command":"observe"}`.
An example excerpt is `{"last_request":[{"intent":"invite","input_id":"42:2"}]}`.
Confirm the request matches the current player group. Use
`{"id":"game.director","command":"activate","args":{"input_id":"42:2"}}`.
Expect `{"effect":"unverified"}`. Observe again and confirm the same active,
unoccupied stationary reserve. Use `{"id":"game.director","command":"start","args":{"input_id":"42:2"}}`.
Observe at least twice as model time advances. A 55 m displacement plus the same
unit identity yields `{"movement":"observed","attribution":"unknown"}` in report.
Check the actual route separately. Run stop and disable. Inspect the lingering
aircraft in DCS. No further launches are available.

## Failure and repair exercise

Issue Keep quiet after an invitation and attempt start with the earlier input ID.
Expect WRITE_REVOKED. Observe the new intent, leave the aircraft under DCS control
and ask whether to continue. A new invite can authorize an unspent step. A timed-out
launch consumes its intervention. Inspect the current unit and report, preserve an
unknown outcome when logs or samples are absent and end assistance without a retry.

## Related failures

| Symptom | Evidence to keep | Next decision |
| --- | --- | --- |
| Incompatible store | Type ID, pylon and rejected CLSID | Query catalog candidates, select a listed store and validate again |
| Repeated startup searches | Preparation counter and last diagnostic | Stop at the third probe and review offline |
| Events before a new invitation | Epoch, input ID and creation time | Start from a verified cursor and inspect pending inputs |
| Aircraft changed in ME | Both digests and exact type delta | Recheck slot and route, approve only the specific change |
| Courier accepted but stationary | Command ID, time and position samples | Check the separate cold-start step, report unknown if unsupported |
| No logs or sampled history | Collector health and uncovered interval | Leave causation and score unresolved |
| Residual object after stop | Current group and menu registrations | Remove owned menus and let the player manage the remaining aircraft |

## Handoff and uncertainty replay

For the same instance, select End assistance, then send
`{"id":"game.director","command":"observe"}` with the renewed guard. Expect a
reason of F10 handoff and, after any attempted intervention, a reminder that
the aircraft remains under DCS control. A later open returns WRITE_REVOKED.
Run `{"id":"game.director","command":"report"}` and
a guarded `addons disable` for `game.director` with a fresh operation ID. Record missing observations
as unknown. If an activation loses its reply, report retains
`{"actions":{"activate":{"result":"unknown"}}}`. The duplicate is blocked
even if its caller uses a fresh operation ID. The offline fixture injects
the lost reply before inspection. Never deliberately drop the real connection
to exercise this case during a player's flight.
