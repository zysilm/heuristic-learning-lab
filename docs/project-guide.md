# HL Lab 项目与开发指南

[返回快速开始](../README.md)

以下命令均在仓库根目录运行。

## 可选安装

运行 `./hl setup` 查看环境组。选择 `dex5s_pen_spinning` 准备 Dex5-S 灵巧手的 MuJoCo 模型和摩擦数据，`./hl setup panda_allegro_handwriting` 准备 Panda + Allegro 桌面拾笔和书写模型，`chrono_parallel_parking` 安装车辆动力学和驾驶仿真环境，`all` 安装全部已登记的环境。例如 `./hl setup all`。

在 `pyproject.toml` 的 `[tool.hl-lab.groups]` 下按环境列出安装脚本所属的项目 ID。共用同一安装脚本的环境只会执行一次该脚本。`all` 自动汇总全部组。

仓库的 `sessions/` 目录保存随项目分发的会话压缩包。安装对应项目时，平台将它们解压到 `data/sessions/`，跳过本机已有的会话。详见[分享会话](sessions.md#分享会话)。

## 创建项目

网页自主创建与 Codex 协作创建共用 [create-project](../.agents/skills/create-project/SKILL.md)。网页创建在离线草稿目录进行。对话中可先只讨论方案，或明确要求自主完成。project.toml 可设 `artifact = "compact"`（默认）或 `artifact = "free"`。两种模式都把最终提交放在工作目录的 `freeze/nominal/`。优先遵循用户明示的格式约束。

可信项目可以提供独立的 `prepare.py`。按组安装只运行该组登记的安装脚本。其他项目需审核后用 `./hl setup <项目 ID>` 显式运行安装入口。渲染脚本和安装脚本都以本机用户身份运行。

每轮结束时，平台将现有提交保存为该轮的 artifact.zip。目录为空时无快照。字节数按未压缩文件合计，不包含 __pycache__ 和 .DS_Store。链接和特殊文件会阻止保存。快照代表当时的工作区，可能沿用上轮文件或包含暂停时的未完成内容。比较按相对路径匹配上一个有快照的版本。旧轮次不追溯重建。


网页可输入一段研究目标并选择 Codex 生成、复制已有环境或空白模板。生成模式在 data/builds 中起草任务文件，使用本机额度，限时五分钟，不自动求解。新生成的模拟器和验收规则需要研究人员检查。复制模式复制 workspace/、可选的 visualization/、prepare.py 和 .gitignore。评测器、交互台、参考答案与历史实验均留在原处。复杂项目可先通过独立 Codex 会话、查阅资料和讨论逐步建立。

也可以手动或委托 Codex 在 projects/<id>/ 下编写项目，至少提供 GOAL.md、workspace/ 和 project.toml。id 使用小写英文字母开头，允许小写字母、数字、连字符和下划线。如果 workspace/ 为空，放入 .gitkeep 以便 Git 保留该目录。配置示例

    id = "example"
    name = "项目名"

在 project.toml 中设置 `copyable = true` 可以将环境列入复制选项。请确保渲染器与安装脚本可独立运行。可用 `required_files = ["model.bin"]` 声明相对 workspace/ 的必需文件，复制或新建会话前会检查。

项目目录不保存实验数据库、历史、虚拟环境。只将可交给研究者的材料放在 workspace/，不使用符号链接。其他资料和评测器留在外部。网页轮询自动发现目录。

## 运行与记录

项目定义研究目标、任务和初始环境。进入项目后，点击「新建会话」从初始环境开始独立研究。每个会话有独立的 Codex 对话、工作目录和运行记录。可以按名称或编号查找，按状态筛选，重命名、归档或取消归档。旧版临时会话只能在归档中查看。

研究使用本机 Codex App Server 的原生 Goal 模式。每次新建或继续会话时，HL Lab 将项目 GOAL.md 的会话快照、轮次和本轮补充说明交给 thread/goal/set。无需在 workspace 再放一份目标文件。Goal 活跃期间 Codex 可在同一轮中自动推进多步，持续使用本机额度，无平台计时上限。目标完成由 Codex 自评，独立验收另行执行。受阻、额度受限、服务异常或人工暂停均停止本轮。继续研究会在原工作目录恢复同一 Codex 对话，使用新轮次编号。请保留对应的本机 Codex 记录。同项目或不同项目可以并行运行多个会话，共享本机算力和 Codex 额度。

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

研究 Agent 无需导入展示 SDK、编写视频脚本或输出特定格式的指标。回放不依赖 UI Agent。有渲染器的会话可用工作目录下的 .hl-preview/ 暂存样本，轮次结束后由平台移入该轮的 samples/。灵巧手示例参见[项目说明](../projects/dex5s_pen_spinning/README.md)。

`data/hl_lab.db` 保存会话索引，可通过 `./hl index` 重建。

## 检查

    .venv/bin/python -B -m unittest discover -s tests
    .venv/bin/python -B -m unittest discover -s projects/dex5s_pen_spinning/tests
    .venv/bin/python -B -m unittest discover -s projects/panda_allegro_handwriting/tests

## 研究与界面隔离

研究会话由 src/runtime.py 独立运行。浏览器通过 SSE 只观察公开活动。UI Agent 由 src/analyst.py 单独启动，只允许分析已经结束的会话。点击「研究报告」后确认发送筛选的文本片段给独立 Codex，使用本机额度。文本可能截断，筛选不能保证移除所有敏感信息。不要提交含敏感资料的工作区。展示约定见 schemas/presentation.json。快照、输出、日志都在 data/presentations/<会话号>/<轮次> 下，不进入工作区。报告缓存后直接复用。UI Agent 无权修改实验结果，也不参与独立评分。研究 Agent 自身仍使用 workspace-write，严格盲测需要独立账户。

前端源码在 src/ui，使用 npm ci、npm run check、npm run build 构建，打包产物保存在 src/dist。

## 生成项目的界面选项

网页和 `$create-project` 创建新项目时，实验回放（`visualization`）与交互试验台（`playground`）默认都开启（`required`）。用户可在网页分别关闭（`off`），或直接告诉 Codex，例如「只关闭回放」。开启的功能必须提供对应入口，关闭的功能不生成对应目录。空白和复制模板不调用生成器。创建选项不写入 GOAL.md。

提供 `playground/index.html` 即可在会话内显示「交互试验台」。平台负责选择轮次、全屏、同端口路由和临时目录管理。每次打开或切换轮次都会复制本会话的初始环境到 `workspace/`，把该轮的 `artifact.zip` 安全解压到 `submission/`。没有完成并保存成果的轮次时，标签页只显示状态，不提供启动按钮。有一个可用轮次时直接展示轮次名称，多个时才显示选择框。复用原模拟器，不修改研究文件或评测记录。

页面运行在只允许脚本的沙盒 iframe 中。资源和请求用相对地址，静态页面可读取 `./workspace/` 和 `./submission/` 下的数据。需要模拟等动态操作时，提供 `playground/server.py` 中的标准 WSGI 函数 `application(environ, start_response)`。例如 `fetch("./scene")` 对应 `PATH_INFO` 为 `/scene`。每次请求在临时目录中启动独立 Python 进程，接口由项目自行设计。无需指定项目编号、端口、环境变量或会话路径。

请先审查项目代码再确认信任。Python 项目程序具有本地用户权限，浏览器沙盒不限制 Python 进程。页面加载时不得运行提交，仅在用户明确操作后通过子进程执行可信提交，设置超时并校验输出。
