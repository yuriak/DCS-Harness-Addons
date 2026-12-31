# ![DCS-Harness Addons](assets/addons.svg)

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="https://github.com/yuriak/DCS-Harness">DCS-Harness Core</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#all-11-addons">All 11 addons</a> ·
  <a href="https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md">Addon SDK</a>
</p>

**Optional tools and flying challenges for DCS World.** Build a mission, fly a timed course or bring a Tacview recording into your debrief. Pick the packages you want and use them from the command line or with a coding agent.

[DCS-Harness](https://github.com/yuriak/DCS-Harness) provides the CLI, mission inspection and live connection to DCS. This collection adds activities and integrations you can install individually. You decide which packages to trust and when to grant control of a flight.

## Where to start

| Experience | What you can try |
| --- | --- |
| **[Gate timer](training.timer/README.md)**<br>Solo training | Take a Su-25T through three invisible gates over the Caucasus. Start from F10, fly the waypoints in order at 2,100–2,700 m MSL and compare split times. Mission Lua keeps score even without an agent. |
| **[Harbor liaison](game.director/README.md)**<br>Cooperative flying | A courier is waiting at Gudauta. Use F10 to invite the courier, put the request on hold or end assistance. A human or an agent can act on your request. |
| **[Weather remix](examples.weather-remix/README.md)**<br>Mission editing | Make three temperature variants from one Su-27 mission. Compare each copy with the original and catch accidental changes to the aircraft or startup scripts. |

Both flights include a mission builder. Use Core’s [full profile](https://github.com/yuriak/DCS-Harness#start-offline) to build and fly them. The weather guide is [readable on GitHub](examples.weather-remix/README.md) without any setup.

## Quick start

Try **Weather remix** to learn how packages work. This walkthrough opens the example data locally. You need Git, Python 3.12 or newer, and internet access for setup. You can leave DCS closed and skip the agent account.

### 1. Get Core and Addons

In a POSIX shell such as WSL, start with two sibling checkouts. Already using Core 2.x? Clone only Addons next to Core, keep your existing profile and run step 2 from the Core root. For native Windows setup see the [Core instructions](https://github.com/yuriak/DCS-Harness#start-offline).

```sh
git clone https://github.com/yuriak/DCS-Harness.git
git clone https://github.com/yuriak/DCS-Harness-Addons.git
cd DCS-Harness
sh setup.sh --profile offline
```

### 2. Inspect one package

Read the [manifest](examples.weather-remix/addon.json), import a local copy, then review its plan. If you downloaded a source ZIP, unpack it first and point to the individual package folder.

```sh
cli=tools/src/py/dcs_harness.py
package='{"path":"../DCS-Harness-Addons/examples.weather-remix"}'
python3 "$cli" --args-json "$package" addons inspect
python3 "$cli" --args-json "$package" addons import
python3 "$cli" --args-json '{"id":"examples.weather-remix"}' addons plan
```

### 3. Enable and explore

Check the source, dependencies and effects in the plan. This example contains only a guide and data. Executable addons run with your local user permissions. If you trust this copy, replace `REVIEWED_DIGEST` with its full `data.packages[0].digest` from the plan.

```sh
python3 "$cli" --args-json '{"id":"examples.weather-remix","trust":"REVIEWED_DIGEST"}' addons enable
python3 "$cli" examples list
python3 "$cli" --args-json '{"id":"examples.weather-remix","path":"variants.json"}' examples show
```

Look for **13°C, 5°C and 30°C** in `data.text`. To turn the recipe into three new `.miz` files, follow the [weather guide](examples.weather-remix/README.md) with Core’s author profile and Mission Editor or Sortie.

## All 11 addons

Each package links to its setup guide. External clients, tools and services are installed separately.

| Use | Package | What it does |
| --- | --- | --- |
| Training | [training.timer](training.timer/README.md) | Time a three-gate course and save rounds with splits. |
| Cooperative play | [game.director](game.director/README.md) | Coordinate an aircraft held in reserve through group F10 menus. |
| Tutorial | [examples.weather-remix](examples.weather-remix/README.md) | Learn how to review mission changes one field at a time. |
| Creation | [author.agentic](author.agentic/README.md) | Compile a structured mission spec into a candidate with Agentic. |
| Editing | [author.sortie](author.sortie/README.md) | Use Sortie to edit weather in a new mission copy. |
| Inspection | [author.aigle](author.aigle/README.md) | Inspect a mission archive independently with Aigle-2. |
| Debrief | [evidence.dms](evidence.dms/README.md) | Summarize a local Tacview ACMI recording with DMS. |
| Radio | [voice.srs](voice.srs/README.md) | Send short announcements through DCS-gRPC and a configured SRS server. |
| Windows | [sim.dcsctl](sim.dcsctl/README.md) | Manage a dedicated test profile with dcsctl. Loading may restart DCS or change server settings. |
| Agent | [agent.codex](agent.codex/README.md) | Route approved reminders to a selected Codex thread. |
| Agent | [agent.claude](agent.claude/README.md) | Deliver reminders to an interactive Claude Code session. |

**Before flying**, review [control and recovery](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/control.md). Takeover revokes Harness automation. An independent mission script or an aircraft already dispatched can continue. Follow the package’s exit steps. If you prefer to check messages yourself, the [Passive inbox](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/connected.md) works without a bridge.

## Build your own

Start with the [Addon SDK](https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md) and the [weather manifest](examples.weather-remix/addon.json). Use `addons link` while developing and `addons pack` to share one package. Document the required software, permissions, expected result and how to stop it. Review the new digest whenever the package changes.

[**1.0.1 candidate**](CHANGELOG.md) · [Core API 2](https://github.com/yuriak/DCS-Harness) · [Package catalog](catalog.json) · [Compatibility notes](COMPATIBILITY.md) · [Apache 2.0](LICENSE)

Live behavior depends on your simulator and client versions. Third-party software and assets retain their own licenses. DCS-Harness is an independent community project unaffiliated with Eagle Dynamics.
