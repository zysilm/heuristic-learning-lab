# HL Lab

[English](README.md) · 简体中文

在 Mac 上用 Codex 做实验。选一个研究目标，让 Codex 编写代码、运行仿真、比较结果。你可以随时查看回放、暂停实验，或补充要求让它继续研究。

![HL Lab 会话概览示例，左侧播放 Dex5-S Pen Spinning仿真，右侧显示研究进展和目标](.github/readme/dashboard.png)

## 安装与启动

准备好 [uv](https://docs.astral.sh/uv/)、[Node.js](https://nodejs.org/)（含 npm）、curl 和 [FFmpeg](https://ffmpeg.org/)，并登录 [Codex CLI](https://developers.openai.com/codex/cli/)。

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
./hl setup
./hl
```

打开 [本地仪表盘](http://127.0.0.1:8765)。点击侧栏底部的 **中文** 切换语言，项目提示词与研究记录保留原文。首次安装会自动下载灵巧手模型，以后在仓库目录运行 `./hl` 即可。

## 第一次实验

1. 在左栏选择 **Dex5-S Pen Spinning**，点击 **新建会话**。
2. 填写会话名称，选择模型和推理强度。首次体验可以留空「本轮补充说明」，点击 **启动 Goal 研究**。
3. 在 **会话概览** 看仿真回放，在 **研究活动** 查看 Codex 正在尝试的方法和执行的命令。
4. 每轮结束后，可以在概览中预览或下载已保存的成果。打开 **文件与代码** 查看程序，或在 **研究报告** 中点击 **生成报告**。
5. 在会话的「交互试验台」选择轮次并确认信任项目。调整落笔位置、朝向和相机噪声种子，运行可信的控制程序并查看三维回放。试跑使用会话环境的独立副本，不计入正式评测。

同一项目或不同项目的多个会话可以并行研究。每个会话独立保存文件、回放和提交成果，共享本机算力和 Codex 额度。想中途停下，点击 **暂停研究**。下次打开同一会话，点击 **继续研究** 即可沿用之前的对话和文件。

## 换个研究目标

用 Codex 创建项目时，实验回放和交互试验台默认都开启。可以在网页中分别关闭，也可以直接告诉 `$create-project` 需要关闭哪一项。

在左栏点击 **新建项目**，填写研究目标。可以让 Codex 生成初始环境、复制已有环境，或从空白工作区开始。成果偏好默认选择极简程序，也可选择自由形式。

复杂项目可以在仓库中对 Codex 说 `$create-project 帮我设计自动泊车实验，先讨论模拟器。` 运行前请检查生成的代码。若项目提供安装脚本，检查后运行 `./hl setup <项目 ID>`。

[灵巧手评测与回放（英文）](projects/hand/README.md) · [项目与开发指南](docs/project-guide.md) · [自动泊车项目](projects/parking/README.md)
