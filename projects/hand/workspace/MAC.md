本次实验在 Mac 使用 CPU MuJoCo 3.15.0 和 NumPy。TASK.md 中 GPU 后端、批量大小与开发设备有关的描述是原始协议。本地按 CPU 运行，保留其余任务约束和 plan(eye) 交付格式。目标是高通过率及短小的 Python 源码，允许压缩和不可读形式，运行所需的专用数据也计入字节数。

在当前目录用 from arena import world, shaft。with world(B, seed=10) as sim 创建 B 个串行推进的世界。sim.eye 是初始观测。sim.reset(seed=10) 重新从连续种子 10 到 10+B-1 开始，省略 seed 则换新样本。reset(q=..., seed=...) 可以指定初始广义位置和噪声。sim.step(target) 接收 (B,22) 有限目标角，返回 (B,29) 位置。sim.q 和 sim.v 会更新，保存历史需 .copy()。sim.low、sim.high 为关节范围。sim.flags 标记物理告警。sim.samples 为累计单世界控制步数。
step 的可选参数 record 是回调函数 record(i,d)，每个 5 ms 步结束后调用，i 为世界编号。可记录 d.time、d.qpos.copy() 与 d.qvel.copy()。接触数据对应本步求解时的状态。真实状态只供开发分析，提交策略只能看释放时的读数。对同一批比较使用相同 seed。
