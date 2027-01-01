# Sharing a session

[中文](#分享会话) · [Back to HL Lab](../README.md)

The [included sessions](../sessions/) use the same format as your own exports. To share a run from a source checkout, pause it or wait for the round to finish. Find its ID under **Activity → Session details**.

1. Run `./hl pack <session-id>` from the repository root.
2. Review `sessions/<project-id>/<session-id>.zip` before sharing. The archive includes raw commands and their output, which can contain local paths or credentials.
3. Commit the ZIP alongside its project. In another checkout, `./hl setup <project-id>` installs the environment and restores the session into `data/sessions/`. On Windows use `.\hl.cmd` in place of `./hl`.

Setup skips an existing session ID to protect local progress. To replace an earlier **export**, run `./hl pack <session-id> --force`. This leaves the working session intact.

## What travels with the session

The archive contains the initial environment snapshot, working files, goals, round logs, submissions and videos. It skips render samples, caches and generated `.npy` and `.npz` files outside the initial assets and frozen submission. Some analyses need those arrays regenerated. For a full backup, keep the original directory under `data/sessions/`.

**Resume** uses the local Codex thread when available. A restored session starts a new thread with the original goal, earlier round requests, excerpts from the final replies and access to the restored workspace. Check the code before running a shared project or submission.

# 分享会话

[返回 HL Lab](../README.zh-CN.md)

仓库[自带的会话](../sessions/)与自己导出的会话格式相同。在源码仓库里分享一次研究时，先暂停或等本轮结束，再到 **研究活动 → 会话信息** 查看会话 ID。

1. 在仓库根目录运行 `./hl pack <会话 ID>`。
2. 分享前检查 `sessions/<项目 ID>/<会话 ID>.zip`。原始命令和输出可能包含本机路径或凭据。
3. 把 ZIP 与项目一起提交。其他人运行 `./hl setup <项目 ID>` 时，会自动安装环境，并将会话恢复到 `data/sessions/`。Windows 下请将 `./hl` 换成 `.\hl.cmd`。

安装时会跳过已有的会话 ID，保留本机进度。用 `./hl pack <会话 ID> --force` 可以替换旧的**导出包**，本机工作目录保持不变。

## 导出范围

压缩包保留初始环境快照、工作文件、研究目标、各轮日志、提交和视频。渲染采样、缓存以及初始资产和冻结提交之外的 `.npy`、`.npz` 文件会省略。部分分析需要重新生成数组。完整备份请保留 `data/sessions/` 下的原始会话目录。

点击 **继续研究** 时，平台优先沿用本机 Codex 对话。从压缩包恢复的会话会开启新对话，使用原始目标、历轮要求、最后回复的摘录和恢复后的工作目录。运行他人分享的项目和策略前，请先检查代码。
