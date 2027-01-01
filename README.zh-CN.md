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

<p align="center"><img src=".github/readme/dashboard.png" width="920" alt="HL Lab 会话概览，展示灵巧手转笔回放、研究目标和近期活动"></p>

## 内置实验

<!-- 有经过验证的实验片段后，在对应项目说明旁加入原速回放。 -->

| 项目 | 研究目标 | 在交互试验台里试一试 |
| --- | --- | --- |
| [Dex5-S 灵巧手转笔](projects/hand/README.md) | 用简短的控制程序接住随机落下的笔，持续完成整圈旋转，保持 60 秒。 | 改变释放姿态和相机噪声，转动三维视角观察笔的两端。 |
| [灵巧手写「新年好」](projects/handwriting/README.md) | 空手拾起随机摆放的笔，在固定纸上连续完成三个字。 | 拖动和旋转圆珠笔，对照目标图检查实际墨迹。 |
| [自动侧方泊车](projects/chrono/README.md) | 控制 Chrono 轿车无碰撞入位，尽量停在前后车正中间，减少急转和急刹。 | 拖动车辆、调整朝向，在 3D 回放中观察转向、踏板和挡位变化。 |

交互试验台使用会话环境的独立副本，试跑结果不计入独立评测。

## 快速开始

从源码运行 HL Lab。请先安装 Git、[uv](https://docs.astral.sh/uv/)、[Node.js 和 npm](https://nodejs.org/)、curl 和支持 libx264 的 [FFmpeg](https://ffmpeg.org/)。开始研究前，先登录 [Codex CLI](https://developers.openai.com/codex/cli/)。策略以你的本机权限运行，请仅运行可信代码。

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
```

任选一条安装命令。Windows PowerShell 下将 `./hl` 换成 `.\hl.cmd`。

- `./hl setup dex5s` 配置基于 MuJoCo 的 Dex5-S 灵巧手仿真环境
- `./hl setup handwriting` 准备基于 MuJoCo 的 DexWriting 书写环境
- `./hl setup chrono` 安装用于车辆动力学和驾驶仿真的 Project Chrono 环境
- `./hl setup all` 安装全部环境

运行 `./hl` 启动网页。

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
