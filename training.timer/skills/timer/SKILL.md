---
name: timer
description: Record and review split times on a player-defined DCS route in simulation time.
---

# Time an existing flight

1. Check the mission copy and confirmed slot. Identify the group, unit and aircraft type. Agree on the route, altitude datum and cues the pilot can actually use. The checkpoints are virtual. No rings appear in the sky.
2. Review the package plan. Use `addons run` with `id` set to `training.timer` and `command` set to `course`. Set `args.course` to an object with `group`, `unit`, `aircraft` and `gates`. Each of the 1–32 disjoint checkpoints takes local `x`, `z`, `radius` and MSL `low` and `high` in metres. Check terrain separately. Omitting the course selects legacy test data.
3. Recheck the live session and occupied unit. With permission, use a fresh guard and pass the same course to `install` once per unit and epoch. Tell the player how to use **Next gate info** in the F10 group menu and start outside the checkpoints.
4. The installed callback keeps time during a pause in automation. Only simulator pause freezes its clock. On return check identity, read the result and inspect gaps. A cancellation, missed checkpoint, respawn or sampling gap over 0.5 s invalidates the time.
5. Save before a reload. While authorized, use `stop` and disable the instance. On takeover cease writes immediately. The pilot can choose **End challenge** locally. Report any residual callback or menu. Publish only a verified result when requested.
