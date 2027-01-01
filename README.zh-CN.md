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

想让 Codex 跑实验时，再登录 [Codex CLI](https://developers.openai.com/codex/cli/)。研究会使用你的 Codex 额度。

- 打开任一自带会话，点击 **继续研究**，给 Codex 提个新要求，例如“笔落在指尖附近时，也要让它保持水平旋转”。
- 想从头挑战 [DexWriting 灵巧手书写](projects/dexwriting_penmanship/README.md)，运行 `./hl setup dexwriting_penmanship`，在项目页点击 **新建会话**。这个项目尚无现成策略，目标是让灵巧手拾笔写出「新年好」。
- 有其他想法，可以点击 **新建项目** 描述任务，也可以在 Codex 里使用[项目创建技能](.agents/skills/create-project/SKILL.md)。

[内置会话](sessions/) · [分享会话](docs/sessions.md#分享会话) · [项目开发指南](docs/project-guide.md)
