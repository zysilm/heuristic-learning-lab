# Dex5-S 自由转笔

GOAL.md 沿用作者首轮目标。workspace 包含 Mac CPU 接口和任务规则。运行 ./hl assets 后在本地生成 16 mm 模型。原始 GPU 材料和研究文档放在 references、docs，参考策略用 ./hl assets --docs 按需获取，启动时不复制到实验工作区。prompts 中保留两轮消息，补充要求不自动发送。

在仓库根目录执行以下命令使用已迁移的评测工具。开发模式仅运行可信代码。历史回放通过首页进入，端口 8766。

    ./hl hand list
    ./hl hand run projects/hand/examples/rest.py --trials 6 --duration 2

待策略定稿后，用独立的 Mac 评测器执行。仅支持包含全部数据的单一 Python 文件，入口 plan 或 play。每个 SHA-256 提交只允许完成一次评测，默认 1024 次。结果保存在 data/hand/private/ 下。正式成绩和开发记录分开。新会话只收集事件，评测和回放不会自动执行任意生成的代码。

    id=$(./hl judge freeze /absolute/path/to/policy.py)
    ./hl judge evaluate "$id" --workers 2

本地后端及随机种子与原实验不同。两秒接笔的开发测试无法代表一分钟转笔通过率。
