# DCS-Harness Addons changelog

## 1.1.0rc1 · 2027-01-01

- Discover package operations before activation and read independent flight design guidance.
- Supply your own role names and training gates. Recall next gate guidance from the group menu.
- Retire `examples.weather-remix` from the catalog. The old weather inputs, timer and liaison mission builders and synthetic decision records now live in `tests/fixtures/`. Use `args.course` and `args.roles` for your own missions. Installed snapshots stay unchanged.
- Support a selected private Codex socket link and a passive DSH skill. Client integration availability varies by host.
- The [catalog](catalog.json) now indexes 12 packages. Review updated digests before activation. Run `python tests/rebuild_catalog.py --check` from this repository to check the index without a Core checkout.

## 1.0.1 · 2026-12-28

This version updated all eleven original package digests.

- Check the exact scope of weather changes and preserve evidence across the authoring chain.
- Require a verified completion before switching a rejected steer to one same-thread start. Reject replayed F10 invitations across reconnects and pauses.
- Preserve eligible menu and timer owners during soft pause. Use a new guard for managed actions and authorized cleanup. Reconnect after takeover.
- Test actual offline programs separately from simulated client transports. Live support remains unverified.

## 1.0.0 · 2026-12-28

Initial independent collection for Core 2.x. Eleven local packages share manifest and entrypoint API 1. Includes two player-selected native bridges, three creation and inspection adapters, dcsctl, SRS, DMS, a content-only guide and two configurable activities. Offline fixtures and real upstream interop are separate. No release or live support claim.
