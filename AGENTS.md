# HL Lab 开发约定

通用软件直接放入 src/。任务专用代码放 projects/<id>/，不增加 src/hl_lab 层。创建任务应先确认研究问题、数据来源、权限与判据，按 README.md 提供三个入口。只把允许研究 Agent 访问的初始材料放进 workspace。研究方法和指标由实验 Agent 自定。数据库、生成的日志、轨迹、快照均在 data/，不要将答案放入初始工作目录。

创建或设计 HL Lab 项目时使用 .agents/skills/create-project/SKILL.md。对话默认协作，尊重用户指定的阶段。项目规范见 docs/project-guide.md。
