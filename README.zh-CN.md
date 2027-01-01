<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
亲手试试 Codex 写的控制程序，看看它一轮轮改进了什么。</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#试玩内置实验">试玩内置实验</a> ·
  <a href="#用-codex-做研究">用 Codex 做研究</a>
</p>

<p align="center">
  <img alt="本地网页" src="https://img.shields.io/badge/dashboard-local-24292f">
  <img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-3776ab">
  <a href="https://developers.openai.com/codex/cli/"><img alt="Codex CLI" src="https://img.shields.io/badge/agent-Codex_CLI-007361"></a>
</p>

HL Lab 自带两个可以直接在浏览器里玩的实验。试试**灵巧手转笔**，看笔从不同角度落下时能转多久。再试试**自动侧方停车**，看车从多远的地方还能停进车位。每轮都有回放、研究记录和可运行的策略。试玩无需写代码，也无需登录 Codex。

<p align="center"><img src=".github/readme/dashboard.png" width="920" alt="内置转笔实验第 3 轮，左侧是回放，右侧是实验结果"></p>

## 快速开始

先安装 Git、[uv](https://docs.astral.sh/uv/)、[Node.js 和 npm](https://nodejs.org/)、curl 和支持 libx264 的 [FFmpeg](https://ffmpeg.org/)。在 Windows PowerShell 中，将 `./hl` 换成 `.\hl.cmd`。

先试试转笔。下面的命令会安装模拟器，载入全部 3 轮实验，并打开浏览器。

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
./hl setup dex5s_pen_spinning
./hl
```

想先试停车，就把安装命令换成 `./hl setup chrono_parallel_parking`。想装齐三个项目，用 `./hl setup all`。[安装 Chrono](projects/chrono_parallel_parking/README.md#setup) 需要几 GB 磁盘空间，除 Apple 芯片的 Mac 外，其他平台还需先安装 micromamba。

## 试玩内置实验

点击侧栏的 **中文** 切换语言。① 选择 [Dex5-S 灵巧手转笔](projects/dex5s_pen_spinning/README.md)，② 打开已有的 **Sustained Horizontal Pen Spinning** 会话。概览会自动播放回放。

![在侧栏选择转笔项目，再点击下方标有 3 轮的会话](docs/img/open-session-zh.png)

进入 **交互试验台**，确认代码可信后点击 **信任项目并打开**。策略会以你的本机权限运行。

① 在 **提交版本** 中选一轮，② 用 **Azimuth** 调整落笔角度，③ 点击 **Run drop**。用相同的角度和种子试试全部 3 轮，看看哪一轮能转满一分钟。

![转笔试验台标出了轮次、落笔姿态和 Run drop 按钮，右侧正在回放第 3 轮](docs/img/spin-zh.png)

<details>
<summary>试玩 Chrono 自动侧方停车（2 轮）</summary>

打开 [Chrono 自动侧方停车](projects/chrono_parallel_parking/README.md) 的自带会话，进入 **交互试验台**。① 选择第 2 轮，② 拖动蓝车或用滑块调整起始位置，③ 点击 **Run parking trial**。换到第 1 轮后，记得重新设置相同的起点。

![停车试验台标出了轮次、起始位置和 Run parking trial 按钮，右侧是蓝车倒入车位的回放](docs/img/parking-zh.png)

</details>

- 在 **会话概览 → 已保存成果** 中选择轮次，点击 **下载 ZIP**，即可拿到该轮的控制程序。
- 在 **研究活动** 中查看每轮执行的命令和结果，或打开 **文件与代码** 阅读 Codex 写的实验脚本和报告。

## 用 Codex 做研究

**项目**定义研究任务、实验环境和成功标准。每个**会话**是这个项目下的一次独立实验。一次实验可以做很多轮，你可以根据上一轮的结果，让 Codex 继续测试、改进策略。

先登录 [Codex CLI](https://developers.openai.com/codex/cli/)。创建项目和运行研究都会使用你的 Codex 额度。

### 继续研究，改进现有策略

内置转笔实验中，第 1 轮让笔转了起来，笔身扫出一个圆锥。第 2 轮要求改成水平旋转。第 3 轮把目标定为在至少 80% 的随机落笔试验中保持水平旋转满一分钟。

打开 **Sustained Horizontal Pen Spinning** 会话，点击 **继续研究**。Codex 会沿用已有的代码、策略和历轮要求。① 填写本轮想改进的地方，② 点击 **启动 Goal 研究**，就能开始第 4 轮。

> 保留第 3 轮策略作为基线。把水平转满 60 秒的成功率提高到 90%。用同一批 256 次全新随机落笔比较两版策略。

<details>
<summary>查看第 4 轮的填写示例</summary>

<img src="docs/img/resume-zh.png" width="526" alt="继续研究窗口，标出了本轮补充说明和启动 Goal 研究按钮">

</details>

### 新建会话，换个思路从头做

在 **Chrono 自动侧方停车** 项目页点击 **新建会话**。Codex 会从项目的初始文件开始第 1 轮，使用独立的工作目录和对话。内置实验的两轮成果都会保留。

① 给会话取名「短车位停车」，② 写下想重点研究的问题（可选），③ 点击 **启动 Goal 研究**。

> 从零设计停车策略。重点研究短车位中的剐蹭，单独统计最短的 10% 车位的成功率。

<details>
<summary>查看新建停车会话的填写示例</summary>

<img src="docs/img/new-session-zh.png" width="526" alt="新建独立会话窗口，标出了会话名称、本轮补充说明和启动 Goal 研究按钮">

</details>

### 新建项目，研究另一个问题

**在仪表盘里**，点击侧栏的 **新建项目**，取名「仓库机器人避障」。① 在研究目标里写清机器人能看到什么、能做什么、怎样计分，② 点击 **使用 Codex 创建项目**。

> 在 10 × 10 的网格仓库里随机摆放货架，保证起点到出口有路。机器人每步只能看到相邻四格，向上下左右移动一格。比较 100 步内到达出口的成功率，成功率相同时步数越少越好。

Codex 会根据描述生成任务说明、实验环境和控制接口，期间不会下载资源或读取外部文件。检查项目后，点击 **新建会话** 才会开始研究。

<details>
<summary>查看仓库机器人项目的填写示例</summary>

<img src="docs/img/new-project-zh.png" width="526" alt="新建研究项目窗口，标出了研究目标和使用 Codex 创建项目按钮">

</details>

如果需要接入外部模拟器，可以**在 Codex 里**打开本仓库，用 [`$create-project` 技能](.agents/skills/create-project/SKILL.md)一起设计任务。比如想从侧方停车扩展到垂直车位，可以直接发送下面这段话。

> $create-project 我想用 Project Chrono 研究垂直车位倒车入库。先检查这台电脑能否运行模拟器，再和我讨论控制器能看到哪些信息、怎样评估碰撞和安全间距。等我们确认方案后再创建项目。

[内置会话](sessions/) · [分享会话](docs/sessions.md#分享会话) · [项目开发指南](docs/project-guide.md)
