---
name: timer
description: Prepare, run, interrupt and review an ordered DCS gate challenge in simulation time.
---

Read course.json and check the Human-approved slot, aircraft, route and altitude datum.
Use the package README for activation and the guard requirements. Install only once
per unit and mission epoch. Ask the pilot to select Start timing outside the gates.
The local callback owns adjudication while the Agent is away. On return, recheck the
epoch and use read before save, publish or announce. A cancelled, out-of-order,
respawned or under-sampled run has no valid elapsed score. Use End challenge in F10
for immediate local shutdown. Use stop and disable for cleanup and inspect residuals.
