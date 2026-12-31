# Compatibility and coverage · 兼容性与验证范围

This collection targets **Core 2.1, API 2, Addon SDK 1 and Python 3.12**.
See the [catalog](catalog.json) for exact package versions, declared effects and digests.
The [Core verification guide](https://github.com/yuriak/DCS-Harness/blob/main/docs/verification.md) explains the test scope.

| Capability | What has been checked | What to confirm locally |
| --- | --- | --- |
| Flight design | Indexed guidance without activation | The selected mission, available modules and pilot preferences |
| Authoring and replay data | Offline WSL runs with Agentic, Sortie, Aigle and DMS using independent tools | Pin each tool in a separate environment. Check the player's own inputs, model readback and clock mapping |
| Live components | Offline fixtures for the controller, timer and radio. A separate Core flight covered observation only | Actual menu visibility, script behavior, listeners and game effects need independent checks |
| Windows automation | Local configuration and command preparation | Actual simulator launch and configuration changes |
| Agent clients | A local, signed-out Codex App Server accepted a temporary idle thread. Claude Code and DSH are integration only | Authenticated reminders, host behavior and delivery during a flight remain unverified |

先在 Core 执行 `addons source` 核对目录，再用 `addons read ID` 查看技能或指南。已有安装快照可能与目录不同。启用扩展不会自动授权写入本局。

## Other projects

These are source-level design references. No connection to the applications in
this table has been tested for this candidate. The links identify the revision
behind each comparison. Verify upstream conditions and licenses independently
before distribution. Use the application's own environment, separate profile
and native exit controls. Core takeover only affects work submitted through Core.

### Authoring and Lua

| Project and source | Appropriate use and dependencies | Ownership, handoff and recovery |
| --- | --- | --- |
| [dcs-miz-planner-agentic](https://github.com/amalaguti/dcs-miz-planner-agentic/blob/3e1866f6dead8640fcfe03072a0443e62207bf18/src/dcs_miz_planner/compiler/pydcs_compiler.py#L128) | Compare a planner specification in Python 3.12–3.13. Its e20f328 pydcs conflicts with the c6e16c8 authoring environment. | Keep the old environment isolated. Give the planner an empty output directory, inspect the resulting copy and keep the source specification. On incompatibility retain the previous candidate. |
| [dcs-llm-mission-creator](https://github.com/GLeurquin/dcs-llm-mission-creator/blob/dd5099fa409d7f18a5459f6ed01e5c5a39b107cd/src/dcs_mission_creator/core/mission_builder.py) | Try GIS placement, briefing or audio generation in a separate Python environment with its own pydcs lock. | Let it write staging files only. Review untrusted text, script content, coordinates and media rights before import. Discard the staging output on failure. |
| [dcs-sms](https://github.com/nielsvaes/dcs-sms/blob/1341a4eed40208c5eda2596c54e872c1b72aa82d/tools/cmd/dcs-sms/install_me_mod.go#L63) | Use existing Mission Editor automation only when the editor context is needed. Installation can rewrite editor scripts. | The player alone controls installation, backup and removal. Close the editor before comparing its saved copy. For a running mission use typed queries instead. |
| [opsdcs](https://github.com/pschiel/opsdcs/blob/aec59558192c641288af7d071e3b1b9f894ed69b/skills/dcs/scripts/dcs_control.py#L105) | Compare environment selection and local HTTP tooling in a preconfigured deployment. | Choose one writer per group. For a unit lookup use Core UnitService.Get with the same exact name. Close the external tool separately and re-observe. |
| [dcs-lua-runner-mcp](https://github.com/sevenfifty777/dcs-lua-runner-mcp/blob/912ecea138d8abf3eb1bd82e6825fe8e7f2ad5a5/src/index.ts#L93) | Existing mission and GUI HTTP bridges use different execution contexts. A GUI result cannot establish mission state. | For equivalent mission inspection use a scoped Core Lua Eval reading Unit.getByName. Never forward unknown code. Stop the original service independently before changing writers. |
| [MoosePyBridge](https://github.com/funkyfranky/MoosePyBridge/blob/3e3ba7fcf847430a4e6acd7049aa1a51834ca9b2/python/moosebridge/server.py#L95) | Consider the dedicated Python SDK and local TCP bridge for MOOSE OPS with its mission library. | Allocate each group to a single controller. For ordinary lookups, check GROUP and its database via Eval. Stop the bridge and verify surviving mission callbacks before a handoff. |

### Voice and specialist services

| Project and source | Appropriate use and dependencies | Ownership, handoff and recovery |
| --- | --- | --- |
| [SkyEye](https://github.com/dharmab/skyeye/blob/1cd62b812c687e98bf04500727d0c7d3f2d3b448/cmd/skyeye/main.go#L107) | External GCI role with separate Tacview and SRS requirements. | Give it a dedicated role and frequency. On conflict mute the overlapping speaker and restore scoped text. Stop SkyEye through its own controls. |
| [Piper](https://github.com/OHF-Voice/piper1-gpl/blob/5c537beb366e6bec94f217a8a8953362d68b9922/src/piper_tts/voice.py#L584) | Render a local WAV briefing with a separately installed voice. Engine and voice terms are distinct. | Producer owns the staging file. Check voice authorization and listen locally before handoff. Remove only owned outputs or fall back to text. |
| [SRS ExternalAudio](https://github.com/ciribob/DCS-SimpleRadioStandalone/blob/c9d8288b5a3493acf4563d7ffebb5e4b7e1e4239/DCS-SR-ExternalAudio/Audio/AudioGenerator.cs#L323) | The referenced file branch accepts MP3 or OGG. A WAV path can instead be spoken as text. | Use an authorized conversion outside Core, allocate the frequency once and confirm with a real listener. Stop the external sender on failure. The voice.srs package uses SrsService directly. |

### Alternative control and review

| Project and source | Appropriate use and dependencies | Ownership, handoff and recovery |
| --- | --- | --- |
| [AEM Commander](https://github.com/darcaem-dcs/aem-commander/blob/956c17bd3271ef6817e71691e65298e40d4de1a1/utils/commanderEngine.js#L52-L89) | Study the engine's cooldowns, failure budget and order validation. It runs its own mission integration. | Choose only one mission writer. Pause the external director first, check its changes, then decide whether to attach. |
| [DCS Olympus](https://github.com/Pax1601/DCSOlympus/blob/58b4afb973f0fdf011273129cb2b67cc050b51a7/scripts/lua/hooks/OlympusHook.lua#L11) | Existing human console with a DLL and streamed unit data. | Let the human reserve groups explicitly. On takeover stop automation and inspect current state. No generic write-through is assumed. |
| [DCS Dungeon Master](https://github.com/M-Chimiste/DCS-Dungeon-Master/blob/cba09d921683dbb4c0391511b89adb6c8124e495/src/dcs_dungeon_master/integration/olympus.py#L87) | Compare action validation before deploying a separate director. Its JSON and POST expectations need a matching gateway and version. | Do not assume direct Olympus compatibility. Keep the external process disconnected until verified and cancel it before local takeover. |
| [vCSG-3 Director](https://github.com/abishek1788/campaign-builder-releases/blob/b3eb822f272cadbd40c07f880371b0b58da04b30/README.md) | Release notes only. Consider separate visibility budgets for opposing roles. No executable was run. | Keep saves under player control and use only player-approved exported evidence. Stop the external director before delegating control elsewhere. |
| [DCS Retribution](https://github.com/dcs-retribution/dcs-retribution/blob/c9e152de70a13da21619ca36ccb1b55953e22f06/game/sim/missionresultsprocessor.py#L26) | Review its staged post-flight file processing in a separate campaign environment. | Read exported copies only. The application and player retain the campaign commit. If evidence is incomplete, avoid committing a result. |
| [DCS AI Agent / George](https://github.com/dregmar/DCS_AI_Agent/blob/e8413464403c6586021bc6db76b60feb168922e8/instructor/quality.py) | Compare instructor quality checks with available aircraft telemetry and samples. | Let the coach own scoring and any cockpit inputs. Missing coverage leaves the score unknown. Stop instructor actions separately before handoff. |
| [local_llm_agent_eval](https://github.com/rocko/local_llm_agent_eval/blob/9285dd26e313ab9140fb4523bb782257f354ebcd/director/agent.py#L84) | Compare repeated call fingerprints and preparation budgets in an isolated evaluation harness. | Count normalized tool calls from redacted exports. Keep the evaluator's UDP client separate. End the run and preserve the original failure if its budget expires. |

DMS file summarization is a separate experimental integration in evidence.dms.
An ACMI export cannot establish complete event coverage or transfer ownership
of a campaign save. Keep both timelines when clock alignment is unknown.
