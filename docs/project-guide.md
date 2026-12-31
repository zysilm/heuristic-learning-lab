# HL Lab 项目与开发指南

[返回快速开始](../README.md)

以下命令均在仓库根目录运行。

## 可选安装

如果暂时不做灵巧手实验，可用 ./hl setup --minimal 跳过模型下载。之后运行 ./hl assets 补齐模型。./hl assets --docs 额外下载编译文档用的字体和复核论文所需的参考程序。

Git 只保存可复用的项目和软件。data/ 下的会话、数据库、录屏和报告，以及本机 Codex 对话均不随仓库迁移。请单独备份需要保留的记录。

## 创建项目

网页自主创建与 Codex 协作创建共用 [create-project](../.agents/skills/create-project/SKILL.md)。网页创建在离线草稿目录进行。对话中可先只讨论方案，或明确要求自主完成。project.toml 可设 `artifact = "compact"`（默认）或 `artifact = "free"`。两种模式都把最终提交放在工作目录的 `freeze/nominal/`。优先遵循用户明示的格式约束。

可信项目可以提供 prepare.py。默认安装内置灵巧手和复制模板的资源，其他项目需审核后用 `./hl setup <项目 ID>` 显式运行安装入口。渲染脚本和安装脚本都以本机用户身份运行。

每轮结束时，平台将现有提交保存为该轮的 artifact.zip。目录为空时无快照。字节数按未压缩文件合计，不包含 __pycache__ 和 .DS_Store。链接和特殊文件会阻止保存。快照代表当时的工作区，可能沿用上轮文件或包含暂停时的未完成内容。比较按相对路径匹配上一个有快照的版本。旧轮次不追溯重建。


网页可输入一段研究目标并选择 Codex 生成、复制现有灵巧手环境或空白模板。生成模式在 data/builds 中起草任务文件，使用本机额度，限时五分钟，不自动求解。新生成的模拟器和验收规则需要研究人员检查。复制模式只复制初始环境，不复制参考答案和旧实验。复杂项目可先通过独立 Codex 会话、查阅资料和讨论逐步建立。

也可以手动或委托 Codex 在 projects/<id>/ 下编写项目，至少提供 GOAL.md、workspace/ 和 project.toml。id 使用小写英文字母开头，允许小写字母、数字、连字符和下划线。如果 workspace/ 为空，放入 .gitkeep 以便 Git 保留该目录。配置示例

    id = "example"
    name = "项目名"

项目目录不保存实验数据库、历史、虚拟环境。只将可交给研究者的材料放在 workspace/，不使用符号链接。其他资料和评测器留在外部。网页轮询自动发现目录。

## 运行与记录

项目定义研究目标、任务和初始环境。进入项目后，点击「新建会话」从初始环境开始独立研究。每个会话有独立的 Codex 对话、工作目录和运行记录。可以按名称或编号查找，按状态筛选，重命名、归档或取消归档。旧版临时会话只能在归档中查看。

研究使用本机 Codex App Server 的原生 Goal 模式。每次新建或继续会话时，HL Lab 将项目 GOAL.md 的会话快照、轮次和本轮补充说明交给 thread/goal/set。无需在 workspace 再放一份目标文件。Goal 活跃期间 Codex 可在同一轮中自动推进多步，持续使用本机额度，无平台计时上限。目标完成由 Codex 自评，独立验收另行执行。受阻、额度受限、服务异常或人工暂停均停止本轮。继续研究会在原工作目录恢复同一 Codex 对话，使用新轮次编号。请保留对应的本机 Codex 记录。本机同时只运行一项研究。

新建和继续时可选择研究模型与推理强度，列表由本机 Codex 提供。新会话默认采用本机配置，继续会话优先采用上一轮配置。研究进程禁用联网搜索、插件、用户配置的 MCP 服务、记忆与多代理。模型与推理强度记录在每轮 agent.jsonl。项目创建与报告不使用持续 Goal。

会话保存在 data/sessions/<项目 ID>/<会话号>/ 下。

- initial 和 snapshot.json 保存初始项目副本与哈希。项目修改仅影响以后新建的会话。
- work 是各轮共用的工作目录。切换历史轮次可以查看当时的活动和回放，文件页展示当前文件。
- session.json 记录名称、归档状态、Codex 线程 ID 和各轮的时间、状态与补充说明。
- turns/0001 等目录分别保存实际指令 goal.md、公开事件 agent.jsonl、错误日志 stderr.log 和可选的回放数据。面板展示近期活动。

新建研究禁用搜索、记忆读取和子代理。workspace-write 只限制写入，不能保证上层材料不可读。严格盲测请使用独立账户或只挂载初始环境。

### 视频回放

每个项目都可以提供 visualization/render.py。启动研究时，HL Lab 会在独立进程中定期调用它，结束后再调用一次。只运行可信项目，脚本具有本机用户权限。运行日志保存在每轮的 render.log。渲染失败不会停止研究。也可在研究结束后手动重新渲染。

    .venv/bin/python -IB projects/<项目>/visualization/render.py <会话目录>/work <会话目录>/turns/0001/visualization

脚本接收工作目录、视频输出目录两个绝对路径。只读研究数据，将 MP4 写入输出目录，建议先写临时文件再原子替换。也可以直接放入已有 MP4，无需脚本或清单。概览按轮次从新到旧、轮内按文件名排序，默认播放首个视频。可用数字前缀控制顺序。

灵巧手项目会根据采样和已保存的兼容轨迹生成俯视回放。有明显旋转时优先展示一个 9 秒片段。视频菜单可切换到完整片段和其他轮次。展示的是开发样本，无法据此推断随机成功率或最终提交策略的表现。

研究 Agent 无需导入展示 SDK、编写视频脚本或输出特定格式的指标。回放不依赖 UI Agent。任务流程参见 projects/hand/docs/pen-study.pdf 第 4 节，以及 projects/hand/references/upstream 中的 prepare.py、prompt.txt 和 followup.txt。

data/hl_lab.db 是通用会话索引，./hl index 可重建。灵巧手原评测数据库独立存于 data/hand/research/，不由该命令重建。具体命令见 projects/hand/README.md。

## 检查

    .venv/bin/python -B -m unittest discover -s tests
    .venv/bin/python -B -m unittest projects.hand.evaluation.test_judge projects.hand.evaluation.test_lab

## 研究与界面隔离

研究会话由 src/runtime.py 独立运行。浏览器通过 SSE 只观察公开活动。UI Agent 由 src/analyst.py 单独启动，只允许分析已经结束的会话。点击「研究报告」后确认发送筛选的文本片段给独立 Codex，使用本机额度。文本可能截断，筛选不能保证移除所有敏感信息。不要提交含敏感资料的工作区。展示约定见 schemas/presentation.json。快照、输出、日志都在 data/presentations/<会话号>/<轮次> 下，不进入工作区。报告缓存后直接复用。UI Agent 无权修改实验结果，也不参与独立评分。研究 Agent 自身仍使用 workspace-write，严格盲测需要独立账户。

旧实验的详细对比保留在灵巧手独立回放页面。前端源码在 src/ui，使用 npm ci、npm run check、npm run build 构建，打包产物保存在 src/dist。原有独立回放页面仍在 8766。
