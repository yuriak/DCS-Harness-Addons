# ![DCS-Harness Addons](assets/addons.svg)

<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md">DCS-Harness 核心</a> ·
  <a href="#快速上手">快速上手</a> ·
  <a href="#全部扩展">全部扩展</a> ·
  <a href="https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md">扩展开发指南</a>
</p>

**从你正在飞的 DCS World 任务出发。** 让 Agent 帮你准备联机简报，交叉检查改过的任务，或在落地后对照 Tacview 复盘。这里的 12 个扩展与 [DCS-Harness 核心](https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md)配合使用，按需选择即可。

[1.1.0rc1 候选版](CHANGELOG.md) · 配套 Core 2.1 · [扩展目录](catalog.json) · [兼容性说明](COMPATIBILITY.md)

## 你想解决什么问题？

| 当前需求 | 从哪里开始 |
| --- | --- |
| 给第一次参加的队友做简报 | 先读[飞行设计与教学指南](knowledge.flight/skills/flight-design/SKILL.md)，让 Agent 核对可选槽位、延迟激活条件，以及飞行员第一次需要做决定的时机。 |
| 检查改过的任务有没有误改 | 先用[核心对比两份任务](https://github.com/yuriak/DCS-Harness/blob/main/docs/authoring.md)。需要独立检查归档时，可在单独环境中使用 [Aigle](author.aigle/README.md)。 |
| 落地后一起回看这趟飞行 | 先看[本局复盘](https://github.com/yuriak/DCS-Harness/blob/main/docs/workflows.md#finish)。手头有 Tacview 记录时，可用 [DMS](evidence.dms/README.md) 补充另一条时间线，核对时钟后再对照。 |

## 快速上手

在 [Core 根目录](https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md#从空工作区开始)操作。联合发行包已包含扩展。用 Git 克隆 Core 时，先执行一次 `sh start.sh fetch`。PowerShell 用户把 `sh start.sh` 换成 `.\start.bat`。

```sh
sh start.sh setup --profile offline
sh start.sh addons source
sh start.sh find 复盘
sh start.sh addons read knowledge.flight
```

直接阅读指南即可，无需启用。若希望把这份指南留在工作区，运行 `sh start.sh use knowledge.flight`。核对来源和启用计划，输入完整包名确认，或直接回车取消。用 `sh start.sh examples list` 查看已启用的技能和参考资料。

已有快照会优先使用。**可执行扩展拥有你的本地用户权限。** 启用扩展与允许它操作当前任务需要分别授权。

## 全部扩展

点击包名查看使用说明。外部客户端、工具和服务需另行准备。

### 飞行指导与协作

| 扩展 | 用途 |
| --- | --- |
| [knowledge.flight](knowledge.flight/README.md) | 设计航程、规划提示时机，区分飞行事实与教员判断。 |
| [training.timer](training.timer/README.md) | 为自己的任务指定航线，记录分段用时。 |
| [game.director](game.director/README.md) | 阅读动态导演指南，或根据玩家请求协调任务中已有的友方待命编组。 |

### 任务文件与复盘

| 扩展 | 用途 |
| --- | --- |
| [author.agentic](author.agentic/README.md) | 用独立安装的 Agentic 把结构化任务描述编译成候选文件。 |
| [author.sortie](author.sortie/README.md) | 通过本机 Sortie 服务修改天气，用核心独立检查副本。 |
| [author.aigle](author.aigle/README.md) | 用 Aigle 独立检查任务归档。 |
| [evidence.dms](evidence.dms/README.md) | 汇总本机 Tacview 导出的 ACMI 文件，为复盘补充证据。 |

### 无线电、Windows 与 Agent 客户端

| 扩展 | 用途 |
| --- | --- |
| [voice.srs](voice.srs/README.md) | 通过已配置的 SRS 和语音合成播报短消息，可回退到组内文字。 |
| [sim.dcsctl](sim.dcsctl/README.md) | 管理 Windows 专用测试配置。加载任务可能重启 DCS 或改写服务器设置。 |
| [agent.codex](agent.codex/README.md) | 将固定提醒发往玩家选定的 Codex App Server 线程。 |
| [agent.claude](agent.claude/README.md) | 通过本地钩子接入玩家主动启动的 Claude Code 会话。 |
| [agent.dsh](agent.dsh/README.md) | 通过 DSH 项目技能调用核心命令行，主动查收消息。 |

不使用客户端桥接时，可以通过[被动收件箱](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/connected.md)主动查收。Claude Code 和 DSH 在本候选版仅提供接入，尚未验证。Codex 已验证本地连接，登录后的主动唤醒仍待验证。

## 开发与退出

- [用自己的扩展目录](https://github.com/yuriak/DCS-Harness/blob/main/docs/migration.md)时，把 `DCS_HARNESS_ADDONS` 设为该目录的绝对路径。重启驻留服务后执行 `addons source` 核实。
- [编写扩展](https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md)可从 `addons init` 开始。用 `addons link` 调试，最后用 `addons pack` 分享单个包。修改后重新生成目录并审阅新摘要。
- [停止与接管](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/control.md)前请了解各包的退出方式。正常结束时先清理自己的菜单和脚本。紧急情况下直接接管，已派出的飞机或独立任务脚本可能继续运行。

采用 [Apache 2.0](LICENSE)。第三方软件和素材适用各自的许可。本项目独立于 Eagle Dynamics。
