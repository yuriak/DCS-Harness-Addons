# Timing a route · 自定义航线计时

Record split times for a player-selected route. The mission checks the aircraft’s position in simulation time. The pilot controls each attempt from the group menu. The extension needs Core 2.1, DCS-gRPC bindings, mission Eval and F10.

先确认任务中的编组、飞机、路线与计时意愿。判定区在空中不可见。可用组内 F10 的 **Next gate info** 重复查看下一段的网格方位、距离、海拔范围和半径。请先核实地形与高度基准。

## Bind your own route

Read [the timer skill](skills/timer/SKILL.md) or run `sh start.sh addons read training.timer` from Core. Use `.\start.bat` on Windows. Reading requires no activation. For live use, check `addons source`, review the effects of `use training.timer` and attach to the selected flight.

Prepare `args.course` for `addons run` with `id` set to `training.timer` and `command` set to `course`. Supply the same course on `install`. Omitting it selects the built-in regression data.

| Field | Value |
| --- | --- |
| `group`, `unit`, `aircraft` | Exact group name, unit name and DCS aircraft type from this mission |
| `gates` | Ordered list of 1–32 checkpoints whose horizontal footprints do not overlap or touch |
| `x`, `z` per checkpoint | DCS local metres. Mission file y maps to local z. Grid zero points along +x and can differ from a magnetic heading. |
| `radius` | Horizontal radius in metres, greater than zero and at most 10,000 |
| `low`, `high` | Lower and upper MSL altitude in metres, within −500 to 30,000. The upper bound must exceed the lower bound. |

## Start and monitor

Check the validated course against the actual occupied unit. With player permission follow [Core control and recovery](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/control.md). Include the current guard on `install`, using a fresh operation ID. Install once per unit and session. Each instance holds its own submenu and unit lease.

Use **F10 → Other → DCS-Harness → training.timer/default → Gate timer**. The checkpoints are virtual. **Next gate info** repeats bearing, distance, altitude band and radius. Start timing outside all checkpoints. Timing starts on the click. Use **Cancel timing** to retry or **End challenge** to stop the local callback and retain results.

## Evidence and exit

Use `addons run` with `read`, `save` or `stop` and a fresh guarded operation ID. Read after reconnecting to the same session. Save copies up to 16 rounds,
including split times and termination reasons, into a new timing JSON in the
instance workspace. The missed counter records older evictions. Capture before
a mission reload. The local state is mission-scoped. A failed RPC needs read-back
before any further action. Stop writes a final copy and removes the course.
Call `addons disable` with `{"id":"training.timer","guard":{...}}` using the
same fields as install and a fresh operation ID to remove the remaining instance
root and release leases. Without live permission, report any required cleanup.
For an emergency use Core takeover and End challenge. The independent callback
may survive a lost connection. Reload the mission if cleanup cannot be confirmed.

For a Connected or Passive finish notification register an emit subscription before
installation. Use the current epoch in this sample and attach the binding ID and
generation only when paired to that same owner.

```sh
sh start.sh --args-json '{"owner":"training.timer/default","source":"emit","session_epoch":"CURRENT","filter":{"action":"finish"}}' subscriptions add
```

Keep `args.course` on the install request and add `args.notify` set to `true`. A resident task then reads
one named user flag each second, with bounded backoff on disconnect. It emits a
pointer to the latest finish. If multiple rounds finish before a read, inspect the
history to recover earlier splits. A flag is an untrusted signal. Always read the
stored result before acting. The task stops on disable, stop or session rotation.
Independent manual delivery after a completed round uses the same guarded command shape.
Set command to publish and add `"args":{"round":1}` to emit one finish reference
to a previously registered emit subscription owned by training.timer/default.
For radio use command announce and add
`"args":{"round":1,"coalition":"red","frequency":251000000}` after independently
confirming the side and frequency. Enable voice.srs first. Publication and radio announcements have separate per-round reservations. No automatic retry follows an ambiguous submission. In-game text
and timing work independently of either path.

## Rules and changes

Course positions use local x and z in metres. pydcs maps z to the second
horizontal coordinate. The simulator clock freezes during pause. Every 50 ms
of intended simulation time, a segment test checks horizontal and vertical
entry together, even when both samples lie outside. Completed gates are ignored.
Skipping an outstanding gate, a gap over 0.5 s, loss of pilot, crash, death or
respawn ends the run without a score. A start inside a gate is refused.
For a new route, validate a new `args.course` and verify its terrain clearance.
For package upgrades, stop and disable before replacing the installed snapshot.
Review the new plan. Never edit a running snapshot.

## Pausing and recovering

`control pause` suspends automation. The simulator clock and installed course
remain independent. Only DCS pause freezes the score. Cancel timing and End
challenge are local player actions. Resume from current control status with
the same workspace, resident and session and the current generation. Renew the
guard before read, save, publish or stop. Do not reinstall. A missing or stale
guard blocks writes including mission Eval. Check round and installation IDs.

The same listener keeps reading the finish flag while automation is paused.
A muted or paused finish is never pushed automatically on return. The flag
carries no arrival timestamp, so the first reading after a generation change
sets a baseline. A finish just before that reading may require manual review.
Read the retained history and explicitly publish a verified, unsent round
only if wanted. An unknown submission stays reserved. On takeover use End
challenge yourself. If the course cannot be confirmed stopped, consider a
player-controlled reload. Never reauthorize automation merely for cleanup.
