---
name: connect
description: Pair this dedicated main DCS thread with the player's shared local App Server.
---

Ask the player to select this thread and allow only fixed inbox reminders.
Follow the package README. Check session attach, endpoint and current owner.
Use `scripts/pair.py` only for the selected App Server and thread. On Unix,
add `--resolve-socket` only for a player-selected link in a private directory.
Pair again if the endpoint changes. Keep the returned
binding generation with subscriptions. Claim, reread the current world,
then acknowledge. A reminder does not grant game writes. On uncertainty
use Passive. Revoke through agent disconnect or control takeover.
