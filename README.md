# DCS-Harness-Addons 1.0.1 · candidate

Independent local content for DCS-Harness Core API 2. Pick one folder from [the index](catalog.json). Every folder has an addon.json and its own README. Retain the [license](LICENSE). External programs, accounts, models, missions and upstream libraries are obtained separately under their own terms. No central registry or automatic update is used.

## First use · 初次使用

Run in the Core checkout. Replace the folder if this tree is elsewhere. For a single package ZIP use its file path. The complete source distribution must first be unpacked to a new directory. It contains multiple independent packages.

```sh
python3 tools/src/py/dcs_harness.py --args-json '{"path":"../DCS-Harness-Addons/examples.weather-remix"}' addons inspect
python3 tools/src/py/dcs_harness.py --args-json '{"path":"../DCS-Harness-Addons/examples.weather-remix"}' addons import
python3 tools/src/py/dcs_harness.py --args-json '{"id":"examples.weather-remix"}' addons plan
python3 tools/src/py/dcs_harness.py --args-json '{"id":"examples.weather-remix","trust":"REVIEWED_DIGEST"}' addons enable
python3 tools/src/py/dcs_harness.py examples list
python3 tools/src/py/dcs_harness.py --args-json '{"id":"examples.weather-remix","path":"README.md"}' examples show
```

1.0.1 的 11 个包均需按新摘要重新信任。暂停时保留同局有效对象，恢复后使用新代次和操作号。接管后先确认残留，单独授权清理。

先从 Core 根目录指定单包目录并阅读清单。核对来源、权限、依赖和文件，再用计划中对应摘要替换占位符。可执行包使用本机权限。更新前先退出玩法、断开绑定、检查残留并停用，重新导入时指定 replace=true。删除登记不会删除玩家源目录。

| Start here | Intended use | Fallback |
| --- | --- | --- |
| [Weather remix](examples.weather-remix/README.md) | Three local variants and human handoff | Read the guide without executing anything |
| [Harbor liaison](game.director/README.md) | F10 director and finite reserve | Manual decisions, [decision records](game.director/examples.md) |
| [Gate challenge](training.timer/README.md) | Independent Lua timer | Local results without an Agent or radio |
| [Codex](agent.codex/README.md) · [Claude Code](agent.claude/README.md) | Approve fixed reminders in one chosen native client | Passive inbox |
| [Agentic](author.agentic/README.md) · [Sortie](author.sortie/README.md) · [Aigle-2](author.aigle/README.md) | Strict generation, local weather edits, archive inspection | Core authoring and manual save-as |
| [dcsctl](sim.dcsctl/README.md) · [SRS](voice.srs/README.md) | Player-managed profile and voice | Manual load and text |
| [Tacview](evidence.dms/README.md) | File-only DMS extraction | Core factual debrief |

Each folder can be copied separately. For development use addons link. After changes disable, use import or link with replace=true and reapprove the new plan. Exit with the package's stop or cleanup command, agent disconnect as applicable and addons disable, then addons remove using the same ID. For emergency takeover use Core control takeover first. Check for independent Lua, launched processes and unresolved actions. A manual reload may be needed.

**Adaptation challenge.** Design a short cooperative activity with one shared observer and an optional timed bonus. Choose the evidence and exit conditions yourself. Demonstrate handoff to a new Agent and export a clean package without modifying Core.

See [compatibility notes](COMPATIBILITY.md) and [changes](CHANGELOG.md). Native client and live simulator behavior await verification.
