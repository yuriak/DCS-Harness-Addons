# ![DCS-Harness Addons](assets/addons.svg)

<p align="center">
  <a href="README.md">English</a> ·
  <a href="https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md">DCS-Harness 核心</a> ·
  <a href="#快速上手">快速上手</a> ·
  <a href="#全部扩展">全部扩展</a> ·
  <a href="https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md">扩展开发指南</a>
</p>

**为 DCS World 准备的任务工具和飞行挑战。** 你可以改编一份任务，驾驶苏-25T 挑战计时航线，或把 Tacview 记录带进飞行复盘。扩展按需安装，既能通过命令行使用，也能交给编程 Agent 协助操作。

[DCS-Harness 核心](https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md)提供命令行、任务检查和 DCS 实时连接。本仓库提供独立的玩法和工具。安装哪些扩展、何时允许它们操作当前任务，都由你决定。

## 从这里开始

| 体验 | 你可以做什么 |
| --- | --- |
| **[三门计时挑战](training.timer/README.md)**<br>单人训练 | 在高加索驾驶 Su-25T，用 F10 开始计时，保持海拔 2100–2700 米，依次穿过三个航路点上的隐形计时门。任务内的 Lua 会记录分段成绩，无需 Agent 在线。 |
| **[港口联络](game.director/README.md)**<br>协作飞行 | 古达乌塔机场有一架待命的联络机。你可以用 F10 邀请它出发、暂缓请求或结束协助，由真人或 Agent 响应。 |
| **[天气改编](examples.weather-remix/README.md)**<br>任务编辑 | 从同一份 Su-27 任务制作三种气温版本。逐个对比原件，找出意外改动的机型或启动脚本。 |

前两项都附带任务生成脚本。要自己制作并实飞，建议使用[核心的 full 安装选项](https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md#从空工作区开始)。如果只想了解任务编辑流程，可以直接阅读[天气改编教程](examples.weather-remix/README.md)。

## 快速上手

用**天气改编**体验一次扩展安装，在本地打开示例数据。准备好 Git、Python 3.12 或更新版本，首次安装需要联网。无需启动 DCS 或登录 Agent 账号。

### 1. 获取两个仓库

以下命令适用于 WSL 等 POSIX Shell。两个仓库放在同一父目录下。已有 Core 2.x 的用户只需在旁边克隆 Addons，保留原有安装配置，从核心仓库根目录执行第 2 步。Windows 原生环境请参考[核心安装说明](https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md#从空工作区开始)。

```sh
git clone https://github.com/yuriak/DCS-Harness.git
git clone https://github.com/yuriak/DCS-Harness-Addons.git
cd DCS-Harness
sh setup.sh --profile offline
```

### 2. 检查一个扩展

阅读[扩展清单](examples.weather-remix/addon.json)，导入本地副本，再查看启用计划。如果下载了整个仓库的 ZIP，请先解压，并把路径指向要安装的单个扩展目录。

```sh
cli=tools/src/py/dcs_harness.py
package='{"path":"../DCS-Harness-Addons/examples.weather-remix"}'
python3 "$cli" --args-json "$package" addons inspect
python3 "$cli" --args-json "$package" addons import
python3 "$cli" --args-json '{"id":"examples.weather-remix"}' addons plan
```

### 3. 启用并查看内容

核对计划中的来源、依赖和操作权限。天气示例只包含教程和数据，其他可执行扩展会以当前用户权限运行。确认信任这份副本后，用计划里 `data.packages[0].digest` 的完整值替换 `REVIEWED_DIGEST`。

```sh
python3 "$cli" --args-json '{"id":"examples.weather-remix","trust":"REVIEWED_DIGEST"}' addons enable
python3 "$cli" examples list
python3 "$cli" --args-json '{"id":"examples.weather-remix","path":"variants.json"}' examples show
```

最后一条命令的 `data.text` 中应当能看到 **13°C、5°C、30°C** 三组气温。要实际生成三份 `.miz` 文件，请按[天气教程](examples.weather-remix/README.md)准备核心的 author 环境，配合任务编辑器或 Sortie 操作。

## 全部扩展

11 个扩展可以独立安装。点击包名查看各自的使用说明。外部客户端、工具和服务需另行准备。

| 用途 | 扩展 | 功能 |
| --- | --- | --- |
| 飞行训练 | [training.timer](training.timer/README.md) | 挑战三道计时门，保存每轮成绩和分段用时。 |
| 协作飞行 | [game.director](game.director/README.md) | 通过本组 F10 菜单协调一架待命飞机。 |
| 入门教程 | [examples.weather-remix](examples.weather-remix/README.md) | 学习逐个字段核对任务修改。 |
| 任务生成 | [author.agentic](author.agentic/README.md) | 用 Agentic 把结构化任务描述编译为候选任务。 |
| 天气编辑 | [author.sortie](author.sortie/README.md) | 用 Sortie 在新的任务副本中修改天气。 |
| 文件检查 | [author.aigle](author.aigle/README.md) | 用 Aigle-2 独立检查任务归档。 |
| 飞行复盘 | [evidence.dms](evidence.dms/README.md) | 用 DMS 提取本地 Tacview ACMI 记录摘要。 |
| 无线电 | [voice.srs](voice.srs/README.md) | 通过 DCS-gRPC 和已配置的 SRS 服务器发送简短语音通报。 |
| Windows | [sim.dcsctl](sim.dcsctl/README.md) | 用 dcsctl 管理专用测试配置。加载任务可能重启 DCS 或修改服务器设置。 |
| Agent | [agent.codex](agent.codex/README.md) | 将获准的提醒发送到你选定的 Codex 对话。 |
| Agent | [agent.claude](agent.claude/README.md) | 将提醒送到交互式 Claude Code 会话。 |

**实飞前**请先阅读[控制与恢复指南](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/control.md)。接管会撤销 Harness 的自动化权限，独立运行的任务脚本和已经出发的飞机仍可能继续行动。请按各扩展的说明退出。若只想主动查收消息，[Passive 收件箱](https://github.com/yuriak/DCS-Harness/blob/main/skills/operation/references/connected.md)无需安装桥接扩展。

## 制作自己的扩展

从[扩展开发指南](https://github.com/yuriak/DCS-Harness/blob/main/docs/addons.md)和[天气示例清单](examples.weather-remix/addon.json)开始。开发时可用 `addons link` 关联本地目录，分享时用 `addons pack` 打包单个扩展。请写明依赖、权限、预期结果和退出方法。每次更新后都要重新核对摘要。

[**1.0.1 候选版**](CHANGELOG.md) · [核心 API 2](https://github.com/yuriak/DCS-Harness/blob/main/README.zh-CN.md) · [机器可读目录](catalog.json) · [兼容性说明](COMPATIBILITY.md) · [Apache 2.0](LICENSE)

实机表现取决于模拟器和客户端版本。第三方软件和素材遵循各自的许可。DCS-Harness 是独立的社区项目，与 Eagle Dynamics 无隶属关系。
