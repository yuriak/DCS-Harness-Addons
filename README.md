# ![DCS-Harness Addons](assets/addons.svg)

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="https://github.com/yuriak/DCS-Harness">DCS-Harness Core</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#all-addons">All addons</a> ·
  <a href="https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md">Addon SDK</a>
</p>

**Bring your own DCS World mission.** Give your agent a flight instructor’s guide, bring in a mission editor or add evidence from a Tacview recording. The 12 packages here work with [DCS-Harness Core](https://github.com/yuriak/DCS-Harness). Pick only what your flight needs.

[1.1.0rc1](CHANGELOG.md) · Core 2.1 · [Package catalog](catalog.json) · [Compatibility](COMPATIBILITY.md)

## What are you working on?

| Goal | Where to start |
| --- | --- |
| Brief a new crew | Open [flight design](knowledge.flight/skills/flight-design/SKILL.md). Ask which slots are playable, which groups start late and when the pilot first needs to make a decision. |
| Check a revised mission | [Compare the copies in Core](https://github.com/yuriak/DCS-Harness/blob/main/docs/authoring.md). For a second archive reader, use [Aigle](author.aigle/README.md) in a separate environment. |
| Review a flight together | Start with the [Core debrief](https://github.com/yuriak/DCS-Harness/blob/main/docs/workflows.md#finish). If you have a Tacview recording, [DMS](evidence.dms/README.md) can add an independent timeline. Check the clocks before aligning them. |

## Quick start

Start in the [Core folder](https://github.com/yuriak/DCS-Harness#start-offline). A joint distribution includes this collection. With a Git checkout, run `sh start.sh fetch` once. Replace `sh start.sh` with `.\start.bat` in PowerShell.

```sh
sh start.sh setup --profile offline
sh start.sh addons source
sh start.sh find debrief
sh start.sh addons read knowledge.flight
```

Reading a guide does not change its activation state. To keep the guide in this workspace, run `sh start.sh use knowledge.flight`. Review the source and plan. Type the package ID to approve or press Enter to cancel. Run `sh start.sh examples list` to see enabled skills and reference material.

An installed snapshot takes priority. **Executable packages run with your local user privileges.** Approve access to the current flight separately.

## All addons

Open any package for its instructions. External clients, tools and services are installed separately.

### Flight guidance and coordination

| Package | What it adds |
| --- | --- |
| [knowledge.flight](knowledge.flight/README.md) | Plan a flight, choose a cue the pilot can use and review the outcome. |
| [training.timer](training.timer/README.md) | Record split times along a route you define in your mission. |
| [game.director](game.director/README.md) | Read the directing skill or coordinate a player request with an existing friendly reserve group. |

### Mission files and evidence

| Package | What it adds |
| --- | --- |
| [author.agentic](author.agentic/README.md) | Compile a structured mission specification with an isolated Agentic installation. |
| [author.sortie](author.sortie/README.md) | Apply a weather edit through a local Sortie server and verify the copy in Core. |
| [author.aigle](author.aigle/README.md) | Cross-check an archive with the Aigle inspector. |
| [evidence.dms](evidence.dms/README.md) | Summarize a local Tacview ACMI export for a debrief. |

### Radio, Windows and agent clients

| Package | What it adds |
| --- | --- |
| [voice.srs](voice.srs/README.md) | Send short announcements with configured SRS and TTS, with optional group text. |
| [sim.dcsctl](sim.dcsctl/README.md) | Manage a dedicated Windows test profile. Loading can restart DCS or change server settings. |
| [agent.codex](agent.codex/README.md) | Pair fixed reminders with a selected Codex App Server thread. |
| [agent.claude](agent.claude/README.md) | Connect a player-launched Claude Code session through local hooks. |
| [agent.dsh](agent.dsh/README.md) | Use the Core CLI and passive inbox as a DSH project skill. |

The [passive inbox](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/connected.md) works without a bridge. This candidate includes untested Claude Code and DSH integrations. Codex has been checked with a local server. Authenticated wake-up remains unverified.

## Develop and disconnect

- [Using an independent checkout](https://github.com/yuriak/DCS-Harness/blob/main/docs/migration.md)? Point `DCS_HARNESS_ADDONS` at its absolute path, restart the resident and check `addons source`.
- [Build your own package](https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md) with `addons init`. Use `addons link` while developing and `addons pack` to share a single package. Rebuild the catalog and review the digest after edits.
- [When ending a flight](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/control.md), use the package’s exit steps to clean up menus and scripts. In an emergency take over immediately. Independent mission scripts and aircraft already dispatched may continue.

[Apache 2.0](LICENSE). Third-party software and assets retain their own licenses. This community project is independent of Eagle Dynamics.
