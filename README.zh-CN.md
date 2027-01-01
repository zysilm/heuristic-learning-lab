<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
你来定研究目标，看 Codex 自主设计实验、分析结果，一轮轮改进方案。</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="#内置实验">内置实验</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#创建项目">创建项目</a> ·
  <a href="docs/project-guide.md">开发指南</a>
</p>

<p align="center">
  <img alt="本地网页" src="https://img.shields.io/badge/dashboard-local-24292f">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776ab">
  <a href="https://developers.openai.com/codex/cli/"><img alt="Codex CLI" src="https://img.shields.io/badge/agent-Codex_CLI-007361"></a>
</p>

灵巧手能接住随机落下的笔，连续转满一分钟吗？汽车能在侧方停车时与前后车保持间距，又尽量少占用旁边的道路吗？机械手能从桌上捡起笔，写出「新年好」吗？HL Lab 让你在本机运行这些实验。从终端启动网页，之后的研究操作都在浏览器中完成。

- **在交互试验台里试一试**。换个角度落笔，或把车挪得离路缘更远。在同一场景下切换不同轮次的策略，看看它们各自如何应对。
- **观察实验**。查看 Codex 正在执行的命令，回看仿真过程。
- **调整目标**。暂停会话，补充新的要求，沿用同一份文件和对话继续研究。
- **下载策略**。选择已提交成果的轮次，下载当时的程序，配合项目模拟器在本地运行。

<p align="center"><img src=".github/readme/dashboard.png" width="920" alt="HL Lab 会话概览，展示灵巧手转笔第 3 轮回放与研究进展"></p>

## 内置实验

源码仓库附带两份[会话](sessions/)，可以直接查看 **3 轮转笔** 和 **2 轮停车** 的研究过程。书写项目从新工作目录开始。

| 项目 | 研究目标 | 在交互试验台里试一试 |
| --- | --- | --- |
| [Dex5-S 灵巧手转笔](projects/dex5s_pen_spinning/README.md) | 用简短的控制程序接住随机落下的笔，持续完成整圈旋转，保持 60 秒。 | 改变释放姿态和相机噪声，转动三维视角观察笔的两端。 |
| [DexWriting 灵巧手书写](projects/dexwriting_penmanship/README.md) | 空手拾起随机摆放的笔，在固定纸上连续完成三个字。 | 输入一行中英文，自定义目标，逐字比较墨迹。 |
| [Chrono 自动侧方停车](projects/chrono_parallel_parking/README.md) | 控制 Chrono 轿车无碰撞入位，尽量停在前后车正中间，减少急转和急刹。 | 拖动车辆、调整朝向，在 3D 回放中观察转向、踏板和挡位变化。 |

交互试验台使用会话环境的独立副本，试跑结果不计入独立评测。

## 快速开始

从源码运行 HL Lab。请先安装 Git、[uv](https://docs.astral.sh/uv/)、[Node.js 和 npm](https://nodejs.org/)、curl 和支持 libx264 的 [FFmpeg](https://ffmpeg.org/)。开始研究前，先登录 [Codex CLI](https://developers.openai.com/codex/cli/)。策略以你的本机权限运行，请仅运行可信代码。

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
```

任选一条安装命令。Windows PowerShell 下将 `./hl` 换成 `.\hl.cmd`。

- `./hl setup dex5s_pen_spinning` 配置基于 MuJoCo 的 Dex5-S 灵巧手仿真环境
- `./hl setup dexwriting_penmanship` 准备基于 MuJoCo 的 DexWriting 书写环境
- `./hl setup chrono_parallel_parking` 安装用于车辆动力学和驾驶仿真的 Project Chrono 环境
- `./hl setup all` 安装全部环境

运行 `./hl` 启动网页。安装时会自动恢复所选项目附带的会话。浏览文件、播放视频、下载策略和使用交互试验台都无需登录 Codex。

### 接着已有实验继续研究

打开 **Dex5-S 灵巧手转笔 → Sustained Horizontal Pen Spinning**，在相同落笔条件下切换三轮策略。打开 **Chrono 自动侧方停车**，将车移到离车位更远的地方，比较两轮策略的表现。两份会话共含 12 段视频和 664 个可浏览的文件。在 **研究活动** 中可以逐页查看每轮记录的全部命令、输出和消息。

点击 **继续研究**，转笔会进入第 4 轮，停车会进入第 3 轮。已有本机 Codex 对话时沿用原对话。首次从克隆恢复时，平台会新建本地对话，使用保存的工作目录、原始目标、历轮要求和各轮最后回复的摘录。原始 Codex 对话仍留在创建者的电脑上。续跑会使用你的 Codex 额度。

### 分享会话

在会话停止后运行 `./hl pack <会话 ID>`，生成 `sessions/<项目 ID>/<会话 ID>.zip`。分享前请检查压缩包。包内含原始日志，可能出现本机路径或敏感输出。初始快照、工作文件、每轮提交和视频都会保留。初始资产和冻结提交之外的 NumPy 数组、渲染采样和缓存会省略，部分分析可能需要重新生成输入数据。

将 ZIP 与项目一起提交。其他人运行 `./hl setup <项目 ID>` 时，会话会解压到 `data/sessions/`。已有相同 ID 就会跳过，重复安装会保留本机进度。需要替换旧导出包时，给 `pack` 加上 `--force`。完整备份请保留本机会话目录。

### 开始实验

启动后会自动打开 [HL Lab](http://127.0.0.1:8765)。加上 `--no-browser` 可只打印网址，用 `--port 8767` 可指定其他端口。

项目位于 `projects/`，会话、提交的策略和视频保存在 `data/sessions/`。需要备份实验时，请保留会话目录。单独复制 SQLite 索引无法恢复回放。

1. 选择项目，点击 **新建会话**。填写名称，选择模型和推理强度，点击 **启动 Goal 研究**。
2. 在 **会话概览** 看回放，在 **研究活动** 查看命令。需要调整目标时，点击 **暂停研究**，再通过 **继续研究** 补充要求。
3. 有轮次完成并保存成果后，打开 **交互试验台**。检查项目代码并确认信任，有多个可用轮次时可选择其中一轮试跑。
4. 在 **会话概览** 的 **已保存成果** 中选择轮次并点击 **下载 ZIP**，或在 **研究报告** 中生成报告。

点击侧栏的 **中文** 切换界面语言。项目指令和已有研究记录保留原文。

## 创建项目

点击 **新建项目**，填写研究目标，再点击 **使用 Codex 创建项目**。**极简程序** 优先单文件提交，**自由形式** 由项目定义交付格式。视频回放和交互试验台默认开启，可分别关闭。

复杂实验可以先在仓库中使用 Codex 的 [项目创建技能](.agents/skills/create-project/SKILL.md) 讨论方案。

> $create-project 帮我设计一个仓库机器人实验。先讨论仿真环境和成功标准，暂时不写文件。

运行前检查生成的代码。如果项目提供 `prepare.py` 安装脚本，审核后执行 `./hl setup <项目 ID>`。工作区边界、评测与回放接口见 [开发指南](docs/project-guide.md)。

各项目可以独立管理依赖。收录为内置项目前，维护者会检查安装脚本，并评估能否复用已有的仿真环境。
