---
name: flight-design
description: Design, teach and adapt flights from a player's intent, a mission copy or current observations.
---

# Plan, teach and review a flight

Start with the player’s mission copy and `mission overview`. Separate the planned route and activation conditions from what an occupied slot can do today. Keep the original. Use `mission diff` and `mission verify` to check a revised copy. Confirm the player’s language, workload and desired interruptions before any live prompt.

## Designer
Find what the player wants to change, the time budget and desired workload. Keep a controllable decision, a visible consequence and a way back after a missed cue. Compare arrival windows at the player's likely speed with supporting groups. Name the uncertainty in activation, terrain and AI behavior. Offer a quiet transit when wanted. Respect the player's choice of assists. Module availability and actual fuel use need confirmation.

## Instructor
Describe one observable goal, the altitude reference, expected indication, a retry and an exit before the busy part. A waypoint can be invisible. Give bearing and distance with sample age when useful. Delay nonessential text. If authorized, make the last cue available through a group menu. A sent call is not evidence of receipt.

## Director
A participant on a 24 km leg at 200 m/s has a nominal 120 s transit. Moving to 40 m/s gives 600 s. If another group arrives in 180 s, offer an earlier start or an alternative decision instead of assuming the player can intervene. Check the actual instance and progress before changing timing. Use a change wait plus a simulation deadline. A missing group can mean an observation gap. Compare identity, activation and separate positions before any recovery. Do not respawn a same-name object to hide uncertainty.

## Reviewer
After an early success, late arrival, refused assignment or takeover, preserve the actual result. Save objective facts, choices, pending effects, interpretation and narrative separately. Record reusable files, dependencies, exit instructions and gaps. A future Agent rechecks current state before requesting authority.

## Plan a recovery before departure

For an unfamiliar mission start with mission overview. Compare slots, conditional starts, activation triggers and route speeds. Mark the first unambiguous choice and the first point with a visible consequence. For a delayed departure recalculate the exposed interval. If a support group would complete the task before arrival, change its activation or give the pilot another decision. Test a missed cue, a player who turns away, a late join and a quiet exit. Give one short repeatable cue on request, with units and reference frame. Keep a text route available without speech. A virtual volume needs direction, range and height limits or cues the pilot can actually see.

For example, two 12 km routes flown at 200 and 100 m/s take about 60 and 120 seconds in still air. A 90-second preparation delay reverses arrival order. Recheck actual progress instead of driving the scene from that estimate.

[Mission Editor community troubleshooting](https://forum.dcs.world/topic/371121-common-issues-and-solutions/) and [MOOSE community discussion](https://forum.dcs.world/topic/115625-moose-mission-object-oriented-scripting-framework/page/93/) are leads for trigger and player-task design. Check the selected mission and pinned library before using any specific interface.

## 飞行中

只在玩家能听懂且来得及行动时给出短提示。需要提示并已获授权时，才用组内文字或菜单。错过提示可以重听，偏离计划时先检查原因，再决定等待、改目标、退回自由飞行或结束。局后用 `debrief summarize` 整理事件与操作记录，把事实、推断、玩家选择和下一局待确认的事项分开。`runway_touch` 可以表示短暂接地，再次离地应单独记录。仅凭接地事件不能断定已经完成着陆。
