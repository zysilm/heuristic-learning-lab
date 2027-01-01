<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
给 AI 一个目标，看它在仿真中测试和改进控制程序。你可以在浏览器里亲自试跑，比较不同版本的表现。</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="#快速开始">快速开始</a> ·
  <a href="#试玩内置实验">试玩内置实验</a> ·
  <a href="#用-hl-lab-做研究">用 HL Lab 做研究</a> ·
  <a href="#引用本仓库">引用本仓库</a> ·
  <a href="#参考资料">参考资料</a>
</p>

<p align="center">
  <a href="https://pypi.org/project/hl-lab/"><img alt="PyPI 0.1.0" src="https://img.shields.io/badge/PyPI-v0.1.0-0073b7"></a>
  <a href="https://github.com/zysilm/heuristic-learning-lab/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/zysilm/heuristic-learning-lab/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-3776ab"></a>
  <a href="https://developers.openai.com/codex/cli/"><img alt="Codex CLI" src="https://img.shields.io/badge/agent-Codex_CLI-007361"></a>
</p>

HL Lab 是一个在本机运行的实验平台。你给出目标，AI 在独立工作区里编写策略、运行仿真，再根据结果修改代码。HL Lab 记录实验过程，保存每个提交的策略版本，让你随时回看、比较，或从已有成果继续研究。

仓库自带三组可以直接试玩的实验。无需写代码或登录 Codex，就能运行策略、观看回放、查看研究记录。

**灵巧手转笔**　笔从 474 毫米高处落下，Dex5-S 接住笔后持续转动，直到 60 秒试验结束。

<p align="center"><img src=".github/readme/pen-spinning.webp" width="920" alt="点击 Run drop 后，灵巧手在 0.26 秒时接触到笔，一分钟内有效旋转 10.40 圈。"></p>

**自动侧方停车**　随机生成起点后，保持 6.64 米的车位不变，再手动调整车辆位置和朝向，挑战两个超出常规评测范围的起点。−68° 时车头对准前车车尾，+62° 时车尾对准后车车头。看看同一套策略怎样调整方向、倒入车位。

<p align="center"><img src=".github/readme/parallel-parking.webp" width="920" alt="在交互试验台随机生成一个起点，再拖动蓝车、调整朝向，观察三次自动泊车和油门、刹车、转向变化"></p>

**Panda + Allegro 灵巧手书写**　机械手从桌面拾起笔，写下「新年好」。右侧纸面用浅灰色显示目标字形，黑色笔迹随笔尖移动逐渐显现。

<p align="center"><img src=".github/readme/handwriting.webp" width="920" alt="Panda 机械臂和 Allegro 灵巧手拾笔写下「新年好」的成功回放"></p>

## 快速开始

### 从 PyPI 安装

先安装 [uv](https://docs.astral.sh/uv/)、curl 和支持 libx264 的 [FFmpeg](https://ffmpeg.org/)。

```bash
uv tool install --python 3.12 hl-lab
```

选择要安装的仿真环境。

| 命令 | 安装内容 |
| --- | --- |
| `hl setup dex5s_pen_spinning` | MuJoCo 仿真环境，模拟 Dex5-S 灵巧手接笔和转笔 |
| `hl setup chrono_parallel_parking` | Project Chrono 自动侧方停车仿真环境，含 3D 查看器 |
| `hl setup panda_allegro_handwriting` | MuJoCo 仿真环境，模拟 [Panda 机械臂与 Allegro 灵巧手拾笔和书写](projects/panda_allegro_handwriting/) |
| `hl setup all` | 安装以上全部环境 |

如果项目附带开发者测试过的实验会话，安装时会自动将其恢复到 `~/.hl-lab/data/sessions/`，你可以直接在交互试验台运行实验成果。重复安装会保留本地进度。

[Chrono](projects/chrono_parallel_parking/README.md#setup) 需要几 GB 磁盘空间。除 Apple 芯片的 Mac 外，其他平台需先安装 micromamba。

在任意目录运行以下命令，浏览器会自动打开本机仪表盘。

```bash
hl
```

<details>
<summary>从源码在本机运行</summary>

如需修改 HL Lab 本身，请额外安装 Git、[Node.js 和 npm](https://nodejs.org/)。

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
```

```bash
cd heuristic-learning-lab
```

在仓库目录里，将上表命令中的 `hl` 换成 `./hl`，Windows PowerShell 用 `.\hl.cmd`。以转笔为例，运行以下两条命令。

```bash
./hl setup dex5s_pen_spinning
./hl
```

首次安装会构建网页并创建虚拟环境。源码版的项目和会话保存在仓库目录中，与 PyPI 版分开存储。

</details>

## 试玩内置实验

点击侧栏的 **中文** 切换语言。① 选择 [Dex5-S 灵巧手转笔](projects/dex5s_pen_spinning/README.md)，② 打开已有的 **Sustained Horizontal Pen Spinning** 会话。概览会自动播放回放。

![在侧栏选择转笔项目，再点击下方标有 3 轮的会话](docs/img/open-session-zh.png)

这次转笔实验共进行了三轮，每轮都保存了一版策略。你可以在同样的落笔条件下比较这三个版本。

进入 **交互试验台**，确认代码可信后点击 **信任项目并打开**。策略会以你的本机权限运行。

① 在 **提交版本** 中选一轮，② 用 **Azimuth** 调整落笔角度，③ 点击 **Run drop**。用相同的角度和种子试试全部 3 轮，看看哪一轮能转满一分钟。

![转笔试验台标出了轮次、落笔姿态和 Run drop 按钮，右侧正在回放第 3 轮](docs/img/spin-zh.png)

<details>
<summary>试玩 Chrono 自动侧方停车（2 轮）</summary>

打开 [Chrono 自动侧方停车](projects/chrono_parallel_parking/README.md) 的自带会话，进入 **交互试验台**。① 选择第 2 轮，② 拖动蓝车或用滑块调整起始位置，③ 点击 **Run parking trial**。换到第 1 轮后，记得重新设置相同的起点。

![停车试验台标出了轮次、起始位置和 Run parking trial 按钮，右侧是蓝车倒入车位的回放](docs/img/parking-zh.png)

</details>

在 **Panda + Allegro** 中打开 **Writing Astra Max**，观看机械手拾笔写下「新年好」。在交互试验台中可以输入其他文字，也可以移动笔的位置。为减小下载体积，会话只保留报告引用的 12 条关节轨迹。

- 在 **会话概览 → 已保存成果** 中选择轮次，点击 **下载 ZIP**，即可拿到该轮的控制程序。
- 在 **研究活动** 中查看每轮执行的命令和结果，或打开 **文件与代码** 阅读 Codex 写的实验脚本和报告。

## 用 HL Lab 做研究

转笔策略换了一版，转得更久是因为控制得更好，还是这次落笔的角度碰巧更容易？在 HL Lab 里，你可以用同一个起点复测两版策略，找到容易失败的姿态，再把它交给下一轮研究。

| 你想做什么 | HL Lab 提供什么 |
| --- | --- |
| 了解策略是怎么得来的 | 在**研究活动**里跟踪命令和输出，在**文件与代码**里查看实验脚本、分析和报告。 |
| 检验改动有没有用 | 在**交互试验台**切换各轮保存的策略，用相同条件复测。也可以下载某一轮的提交，在本地分析。 |
| 根据失败案例调整方向 | 暂停研究，补充下一轮目标。HL Lab 保留会话的工作文件和历史记录，方便接着改。 |
| 让别人复查和接着做 | [分享会话](docs/sessions.md#分享会话)，把初始工作文件、研究记录、策略和回放一起交给对方。 |

一个**项目**定义任务、环境和成功标准。一个**会话**是该项目下的一次独立实验，可以持续多**轮**。改进已有策略就继续原会话，想独立尝试另一种方法就新建会话，换研究任务才需要新建项目。

HL Lab 通过 [Codex CLI](https://developers.openai.com/codex/cli/) 调用研究智能体。首次启动研究前请先登录。运行研究轮次和使用 Codex 生成项目会消耗你的 Codex 额度。

### 继续研究，改进现有策略

内置转笔实验中，第 1 轮让笔转了起来，笔身扫出一个圆锥。第 2 轮要求改成水平旋转。第 3 轮把目标定为在至少 80% 的随机落笔试验中保持水平旋转满一分钟。

打开 **Sustained Horizontal Pen Spinning** 会话，点击 **继续研究**。HL Lab 会把当前工作区和历轮要求交给 Codex，让它在第 3 轮策略上继续改进。① 填写本轮想改进的地方，② 点击 **启动 Goal 研究**，就能开始第 4 轮。

> 保留第 3 轮策略作为基线。把水平转满 60 秒的成功率提高到 90%。用同一批 256 次全新随机落笔比较两版策略。

<details>
<summary>查看第 4 轮的填写示例</summary>

<img src="docs/img/resume-zh.png" width="526" alt="继续研究窗口，标出了本轮补充说明和启动 Goal 研究按钮">

</details>

### 新建会话，换个思路从头做

在 **Chrono 自动侧方停车** 项目页点击 **新建会话**。HL Lab 会用项目的初始文件创建独立工作区，并为第 1 轮开启新的 Codex 对话。内置实验的两轮成果都会保留。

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

## 引用本仓库

如果你的研究使用了 HL Lab，可将以下条目加入 `.bib` 文件，在 LaTeX 正文中使用 `\cite{song2026hllab}` 引用。为方便复现，请在实验说明中注明 Git 提交号、会话和评测轮次。

```bibtex
@misc{song2026hllab,
  author       = {Song, Ziyang},
  title        = {{HL Lab}: {Heuristic Learning Lab}},
  year         = {2026},
  howpublished = {GitHub repository},
  url          = {https://github.com/zysilm/heuristic-learning-lab}
}
```

## 参考资料

### 启发式学习与灵巧手转笔

HL Lab 的研究思路来自 Jiayi Weng 的文章 [Learning Beyond Gradients](https://trinkle23897.github.io/learning-beyond-gradients/)。智能体通过反复试验和修改程序来学习任务。在后续文章 [Beating Neural Nets with Code](https://trinkle23897.github.io/beating-neural-nets/) 中，他用这个方法让灵巧手接住掉落的笔，持续转动一分钟。

[宇树科技的转笔项目](https://github.com/unitreerobotics/unitree_dex5s_pen_spin/tree/c94e1e8496f743f469d14475475166b14923747c)提供了 Dex5-S 灵巧手和笔的模型。HL Lab 沿用 [Weng 的转笔实验](https://github.com/Trinkle23897/beating-neural-nets/tree/0a8b3111993b4d71584fcee4a73641dab42c0d54/unitree)中的仿真场景和关节摩擦参数，笔杆直径为 16 mm。内置会话中的三个控制器均由智能体在 HL Lab 中开发。

### 仿真环境与任务模型

- **机器人仿真**。两个灵巧手项目均使用 [MuJoCo](https://github.com/google-deepmind/mujoco) 求解动力学与接触。相关论文为 Todorov、Erez 和 Tassa 的 [MuJoCo: A Physics Engine for Model-Based Control](https://doi.org/10.1109/IROS.2012.6386109)。
- **自动泊车（ADAS）**。[Chrono::Vehicle](https://doi.org/10.1504/IJVP.2019.097096) 提供 [Sedan 车辆模型](https://github.com/projectchrono/chrono/tree/10.0.0/src/chrono_models/vehicle/sedan)和 [TMeasy 轮胎模型](https://api.projectchrono.org/10.0.0/wheeled_tire.html)。Playground 和回放使用 [Three.js](https://threejs.org/) 渲染泊车场景。
- **灵巧手书写**。Panda 机械臂与 Allegro 右手的装配模型来自 [Wu 等人](https://arxiv.org/abs/2605.21811)的 [SafePBDS](https://github.com/Stanford-TML/SafePBDS/tree/a15e85b735caa0d0f9af485bba241dfc2e9e0fa1)。桌面、纸张和随压力变化的落墨模型参考了 [DexWriting](https://github.com/WillChan9/DexWriting/tree/310689a72f3cc1e506493a8dbd1eab362c0f3aa5) 及 Chen 等人的论文 [Grip, Trace, Write](https://arxiv.org/abs/2611.10451)。
- **书写目标**。固定目标图使用 DexWriting 收录的 [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) 数据。Playground 使用[霞鹜文楷 Lite](https://github.com/lxgw/LxgwWenKai-Lite/releases/tag/v1.530) 生成自定义目标图。
