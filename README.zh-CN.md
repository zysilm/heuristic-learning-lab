<p align="center"><img src="src/ui/logo.svg" width="104" alt="HL Lab"></p>
<h1 align="center">HL Lab</h1>
<p align="center"><strong>Heuristic Learning Lab</strong><br>
给 Codex 一个研究目标，看它运行仿真，再亲手试试它写出的程序。</p>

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

灵巧手能接住随机落下的笔，连续转满一分钟吗？汽车能在侧方停车时与前后车保持间距，又尽量少占用旁边的道路吗？HL Lab 让你在本机运行这两个实验。从终端启动网页，之后的研究操作都在浏览器中完成。

- **观察实验**。查看 Codex 正在执行的命令，回看仿真过程。
- **调整目标**。暂停会话，补充新的要求，沿用同一份文件和对话继续研究。
- **比较不同轮次**。查看代码，下载已保存的程序，在交互试验台中用同一场景复测。
- **并行研究**。每个会话拥有独立工作区，共享本机算力和 Codex 额度。

<p align="center"><img src=".github/readme/dashboard.png" width="920" alt="HL Lab 会话概览，展示灵巧手转笔回放、研究目标和近期活动"></p>

## 内置实验

<!-- 有经过验证的实验片段后，在对应项目说明旁加入原速回放。 -->

| 项目 | 研究目标 | 在交互试验台里试一试 |
| --- | --- | --- |
| [Dex5-S 灵巧手转笔](projects/hand/README.md) | 用简短的控制程序接住随机落下的笔，持续完成整圈旋转，保持 60 秒。 | 改变释放姿态和相机噪声，转动三维视角观察笔的两端。 |
| [Autonomous Parallel Parking](projects/chrono/README.md) | 使用 Chrono 轿车模型侧方入位，避免车身和后视镜擦碰。需从源码运行 `./hl setup chrono`。 | 调整初始姿态，查看泊车轨迹和最小车距。 |
| [Autonomous Parallel Parking (old)](projects/parking/README.md) | 无碰撞入位，尽量与前后车辆保持间距，同时减少车身外摆。 | 拖动车辆、调整朝向或改变车位长度，查看最小车距和道路占用。 |

试跑使用会话环境的独立副本，结果不计入独立评测。

## 快速开始

安装 [uv](https://docs.astral.sh/uv/)、curl 和 [FFmpeg](https://ffmpeg.org/)。开始研究前，先登录 [Codex CLI](https://developers.openai.com/codex/cli/)。策略以你的本机权限运行，请仅运行可信代码。Linux 和 Windows 的网页与模拟器支持仍在测试中。

### 使用安装包

在 wheel 文件所在目录运行以下命令。安装包已包含编译好的前端，无需安装 Node.js。目前尚未发布到 PyPI。

```sh
uv tool install --python 3.12 ./hl_lab-0.1.0-py3-none-any.whl
hl setup
hl
```

首次安装会把两个内置项目放到 `~/.hl-lab/projects/`，并下载灵巧手模型。如果只想先试泊车，改用 `hl setup parking`。重复执行安装命令会复用已下载的模型，保留已有项目文件。会话保存在 `~/.hl-lab/data/`，升级工具时继续保留。

### 从源码运行

安装 [Node.js 和 npm](https://nodejs.org/) 用于构建前端。在 macOS 或 Linux 的终端运行以下命令。

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
./hl setup
./hl
```

Windows 用户可在仓库中依次运行 `npm ci`、`npm run build` 和 `uv build`，进入 `dist/` 后按上方的安装包流程操作。源码版的项目和数据保存在仓库内。用 `./hl setup --minimal` 可跳过模型下载。

### 开始实验

启动时会自动打开 [HL Lab](http://127.0.0.1:8765)。下次只需运行 `hl`，源码版则运行 `./hl`。使用 `--no-browser` 可只打印网址，用 `--port 8767` 可指定其他端口。

1. 选择项目，点击 **新建会话**。填写名称，选择模型和推理强度，点击 **启动 Goal 研究**。
2. 在 **会话概览** 看回放，在 **研究活动** 查看命令。需要调整目标时，点击 **暂停研究**，再通过 **继续研究** 补充要求。
3. 有轮次完成并保存成果后，打开 **交互试验台**。检查项目代码并确认信任，有多个可用轮次时可选择其中一轮试跑。
4. 打开 **文件与代码** 查看程序，下载已保存的成果，或在 **研究报告** 中生成报告。

点击侧栏的 **中文** 切换界面语言。项目指令和已有研究记录保留原文。

## 创建项目

点击 **新建项目**，可以让 Codex 生成实验环境、复制已有环境或从空白工作区开始。**极简程序** 优先单文件提交，**自由形式** 由项目定义交付格式。用 Codex 生成项目时，视频回放和交互试验台默认开启，可分别关闭。

复杂实验可以先在仓库中使用 Codex 的 [项目创建技能](.agents/skills/create-project/SKILL.md) 讨论方案。

> $create-project 帮我设计一个仓库机器人实验。先讨论仿真环境和成功标准，暂时不写文件。

运行前检查生成的代码。如果项目提供安装脚本，审核后执行 `hl setup <项目 ID>`（源码版用 `./hl setup <项目 ID>`）。工作区边界、评测与回放接口见 [开发指南](docs/project-guide.md)。
