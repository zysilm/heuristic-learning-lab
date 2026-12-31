# HL Lab

本地研究工作台。一个项目定义研究问题和实验环境。会话保存独立的研究过程，每次继续研究会增加一轮。首次检出包含 Dex5-S 项目，初始会话数为零。

## 快速开始

在 Mac 上准备 uv、Node.js（含 npm）和 curl。研究需要已登录的 Codex CLI，视频回放需要 FFmpeg。首次运行以下命令。

    ./hl setup
    ./hl

打开 http://127.0.0.1:8765 。灵巧手独立回放服务使用 8766。安装命令根据 uv.lock 和 package-lock.json 创建 Python 3.12 环境、构建前端，并从固定的上游版本下载和校验场景。再次启动只需 ./hl 。

如果暂时不做灵巧手实验，可用 ./hl setup --minimal 跳过模型下载。之后运行 ./hl assets 补齐模型。./hl assets --docs 额外下载编译文档用的字体和复核论文所需的参考程序。

Git 只保存可复用的项目和软件。data/ 下的会话、数据库、录屏和报告，以及本机 Codex 对话均不随仓库迁移。请单独备份需要保留的记录。

## 创建项目

网页可输入一段研究目标并选择 Codex 生成、复制现有灵巧手环境或空白模板。生成模式在 data/builds 中起草任务文件，使用本机额度，限时五分钟，不自动求解。新生成的模拟器和验收规则需要研究人员检查。复制模式只复制初始环境，不复制参考答案和旧实验。复杂项目可先通过独立 Codex 会话、查阅资料和讨论逐步建立。

也可以手动或委托 Codex 在 projects/<id>/ 下编写项目，至少提供 GOAL.md、workspace/ 和 project.toml。id 使用小写英文字母开头，允许小写字母、数字、连字符和下划线。如果 workspace/ 为空，放入 .gitkeep 以便 Git 保留该目录。配置示例

    id = "example"
    name = "项目名"

项目目录不保存实验数据库、历史、虚拟环境。只将可交给研究者的材料放在 workspace/，不使用符号链接。其他资料和评测器留在外部。网页轮询自动发现目录。

## 运行与记录

项目定义研究目标、任务和初始环境。进入项目后，点击「新建会话」从初始环境开始独立研究。每个会话有独立的 Codex 对话、工作目录和运行记录。可以按名称或编号查找，按状态筛选，重命名、归档或取消归档。旧版临时会话只能在归档中查看。

研究不设时限。一次「继续研究」在同一会话中增加一轮，可输入补充说明。服务用原始线程 ID 调用 codex exec resume，沿用工作目录和本机 Codex 保存的对话。请保留对应的本机 Codex 记录。暂停会向进程组发送 SIGINT，只能恢复已保存的内容。Codex 正常退出只代表本轮结束，未自动验收或自动续跑。本机同时只运行一项研究。

会话保存在 data/sessions/<项目 ID>/<会话号>/ 下。

- initial 和 snapshot.json 保存初始项目副本与哈希。项目修改仅影响以后新建的会话。
- work 是各轮共用的工作目录。切换历史轮次可以查看当时的活动和回放，文件页展示当前文件。
- session.json 记录名称、归档状态、Codex 线程 ID 和各轮的时间、状态与补充说明。
- turns/0001 等目录分别保存实际指令 goal.md、公开事件 agent.jsonl、错误日志 stderr.log 和可选的回放数据。面板展示近期活动。

新建研究禁用搜索、记忆读取和子代理。workspace-write 只限制写入，不能保证上层材料不可读。严格盲测请使用独立账户或只挂载初始环境。

### 灵巧手开发回放

模板提供的 arena 在会话工作副本中启用被动采样。观察器只读取通过 arena 的 MuJoCo 步进产生的状态，按 200 Hz 保存单个环境最近最多 10 秒的 29 维 qpos 到 .hl-preview/preview.bin。并行时展示近期抽样，可能来自不同候选。页面打开时按需在独立进程中渲染 25 fps 视频。每轮结束保留最后写入的轨迹，每轮最多缓存三个片段。跳过 arena 直接调用原生 MuJoCo、尚未仿真或未写出片段时，无法保证有新画面。没有从视频向研究者返回奖励或测试集信息。

研究 Agent 无需导入展示 SDK、编写视频脚本或输出特定格式的指标。回放不依赖 UI Agent。任务流程参见 projects/hand/docs/pen-study.pdf 第 4 节，以及 projects/hand/references/upstream 中的 prepare.py、prompt.txt 和 followup.txt。

data/hl_lab.db 是通用会话索引，./hl index 可重建。灵巧手原评测数据库独立存于 data/hand/research/，不由该命令重建。具体命令见 projects/hand/README.md。

## 检查

    .venv/bin/python -B -m unittest discover -s tests
    .venv/bin/python -B -m unittest projects.hand.evaluation.test_judge projects.hand.evaluation.test_lab

## 研究与界面隔离

研究会话由 src/runtime.py 独立运行。浏览器通过 SSE 只观察公开活动。UI Agent 由 src/analyst.py 单独启动，只允许分析已经结束的会话。点击「研究报告」后确认发送筛选的文本片段给独立 Codex，使用本机额度。文本可能截断，筛选不能保证移除所有敏感信息。不要提交含敏感资料的工作区。展示约定见 schemas/presentation.json。快照、输出、日志都在 data/presentations/<会话号>/<轮次> 下，不进入工作区。报告缓存后直接复用。UI Agent 无权修改实验结果，也不参与独立评分。研究 Agent 自身仍使用 workspace-write，严格盲测需要独立账户。

旧 pilot 的曲线和回放由归档数据直接计算。前端源码在 src/ui，使用 npm ci、npm run check、npm run build 构建，打包产物保存在 src/dist。原有独立回放页面仍在 8766。
