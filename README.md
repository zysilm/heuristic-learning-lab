# HL Lab

在 Mac 上用 Codex 做实验。选一个研究目标，让 Codex 编写代码、运行仿真、比较结果。你可以随时查看回放、暂停实验，或补充要求让它继续研究。

![HL Lab 会话概览示例，左侧播放 Dex5-S 灵巧手转笔仿真，右侧显示研究进展和目标](.github/readme/dashboard.png)

## 安装与启动

准备好 [uv](https://docs.astral.sh/uv/)、[Node.js](https://nodejs.org/)（含 npm）、curl 和 [FFmpeg](https://ffmpeg.org/)，并登录 [Codex CLI](https://developers.openai.com/codex/cli/)。

```bash
git clone https://github.com/zysilm/heuristic-learning-lab.git
cd heuristic-learning-lab
./hl setup
./hl
```

打开 [本地仪表盘](http://127.0.0.1:8765)。首次安装会自动下载灵巧手模型，以后在仓库目录运行 `./hl` 即可。

## 第一次实验

1. 在左栏选择 **Dex5-S 灵巧手转笔**，点击 **新建会话**。
2. 填写会话名称，选择模型和推理强度。首次体验可以留空「本轮补充说明」，点击 **启动 Goal 研究**。
3. 在 **会话概览** 看仿真回放，在 **研究活动** 查看 Codex 正在尝试的方法和执行的命令。
4. 实验结束后，打开 **文件与代码** 查看程序，或在 **研究报告** 中点击 **生成报告**。

研究会持续使用本机 Codex 额度。想中途停下，点击 **暂停研究**。下次打开同一会话，点击 **继续研究** 即可沿用之前的对话和文件。

## 换个研究目标

在左栏点击 **新建项目**，填写研究目标。可以让 Codex 生成初始环境、复制灵巧手环境，或从空白工作区开始。创建后，在新项目中点击 **新建会话** 启动实验。

[灵巧手评测与回放](projects/hand/README.md) · [项目与开发指南](docs/project-guide.md)
