# Gate timer

Core 2.x with DCS-gRPC 9bb12cf, enabled mission Eval and group F10.
The optional candidate generator uses Python 3.12 and pydcs c6e16c8.
Each running instance owns its course, its group submenu and one unit lease.
No external model is involved in scoring.

## Quick start

From Core run the generator with your authoring interpreter. Set the path to
the independent checkout. Choose a new output location and keep the original.

```sh
python ../DCS-Harness-Addons/training.timer/build.py GateCandidate.miz
python tools/src/py/dcs_harness.py --args-json '{"path":"../DCS-Harness-Addons/training.timer"}' addons link
python tools/src/py/dcs_harness.py --args-json '{"id":"training.timer"}' addons plan
python tools/src/py/dcs_harness.py --args-json '{"id":"training.timer","trust":"REVIEWED_DIGEST"}' addons enable
python tools/src/py/dcs_harness.py --args-json '{"id":"training.timer","command":"course"}' addons run
```

Inspect the candidate, have the player save a separate final in ME and compare it
with the candidate. Check the Player slot, three waypoints, altitude, group and unit.
Load the approved final manually. Occupy Course Lead. Pause while setting up.
With the resident active run the following. Replace the sample identities with
**actual** values from attach. Resume only with permission. Use the new generation
returned by resume and a fresh operation ID for each invocation involving Lua.

```sh
python tools/src/py/dcs_harness.py --args-json '{"units":["Course Lead"],"expect":{"theatre":"Caucasus"}}' session attach
python tools/src/py/dcs_harness.py --args-json '{"session_epoch":"CURRENT","generation":1,"resident_instance_id":"RESIDENT"}' control resume
python tools/src/py/dcs_harness.py --args-json '{"id":"training.timer","command":"install","guard":{"session_epoch":"CURRENT","generation":2,"workspace_id":"WORKSPACE","resident_instance_id":"RESIDENT","operation_id":"gate-01"}}' addons run
```

Use F10 → Other → DCS-Harness → training.timer/default → Gate timer. Start timing
outside every gate. Fly north through the three navigation points in order,
keeping 2100–2700 m MSL. Each gate has a 600 m horizontal radius. Time begins
on the pilot's start click. Crossing the last cylinder finishes the run. Use
Cancel timing to abandon a round, then Start timing for a fresh attempt. End
challenge immediately disables the independent Lua callback and retains results.

## Evidence and exit

Replace install in the last command with read, save or stop, using new operation
IDs. Read after reconnecting to the same session. Save copies up to 16 rounds,
including split times and termination reasons, into a new timing JSON in the
instance workspace. The missed counter records older evictions. Capture before
a mission reload. The local state is mission-scoped. A failed RPC needs read-back
before any further action. Stop writes a final copy and removes the course.
Disable with `--args-json '{"id":"training.timer"}' addons disable` to release leases.
For an emergency use Core takeover and End challenge. The independent callback
may survive a lost connection. Reload the mission if cleanup cannot be confirmed.

For a Connected or Passive finish notification register an emit subscription before
installation. Use the current epoch in this sample and attach the binding ID and
generation only when paired to that same owner.

```sh
python tools/src/py/dcs_harness.py --args-json '{"owner":"training.timer/default","source":"emit","session_epoch":"CURRENT","filter":{"action":"finish"}}' subscriptions add
```

Set `"args":{"notify":true}` on the install request. A resident task then reads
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
Edit course.json in your own copy, regenerate and verify the flight and gate
heights. For a replacement plane change aircraft to its exact catalog ID.
For updates disable, relink with `replace:true`, review the new digest and use
a new session. Never change the files of a running snapshot.

Open challenge for another author: devise a two-person relay with a missed
handover, preserving the evidence needed to decide when a result is inconclusive.
