# DexWriting 灵巧手书写

研究同一个闭环控制器能否空手起步，从桌上拾起随机摆放的圆珠笔，在固定纸上照图写完三个字并提笔。每次尝试最多 60 秒仿真时间。项目提供研究环境、验收程序和回放工具，未提供现成的写字策略。

## 在仓库根目录启动

```sh
./hl setup dexwriting_penmanship
./hl
```

首次安装用 curl 下载并校验 20 个 UR5e 网格和 Playground 字体。物理仿真用 CPU，视频需要可用的 OpenGL 和支持 libx264 的 FFmpeg。选择「DexWriting 灵巧手书写」项目创建会话。初始指令见 [GOAL.md](GOAL.md)，观测、动作、物理约束、提交和评分细则见 [TASK.md](workspace/TASK.md)。

在本机验证安装可运行以下命令，无需启动研究会话。

```sh
.venv/bin/python -B -m unittest discover -s projects/dexwriting_penmanship/tests
```

## 一次尝试的输入和输出

- 策略的 `reset(target)` 只收到 400 × 300 灰度图。随后 `act(obs)` 每秒收到 100 次关节角、角速度、合成力矩、带误差的笔中心和轴向以及控制步数，返回 34 个归一化控制量。摄像头估计假设无遮挡、无延迟。合成力矩没有用真实传感器标定。
- MuJoCo 计算接触和运动。笔尖与纸的接触产生墨迹。正式评估先看三字全部合格的成功率，再比较逐字 F1 的平均分，最后比较文件字节数。没有笔顺输入，也没有每步奖励。
- 会话运行时，预览模块向工作目录的 `.hl-preview/` 更新进行中、成功和失败样本。平台在轮次结束后归档到 `samples/`。渲染器读取数值轨迹生成视频。独立调试时可用 `World(seed=42, record=True)`，步进后调用 `w.finish()` 和 `w.preview.save("replay.bin")`，再运行 `.venv/bin/python -IB projects/dexwriting_penmanship/visualization/render.py /absolute/work /absolute/output`。

## Playground

选中有 `policy.py` 的已结束轮次。可随机摆笔、手动修改位置和朝向、设置视觉误差种子，切换桌面、俯视和跟笔视角。每次试跑使用该轮提交和会话初始工作目录的副本。限制为 64 MiB 提交和 45 秒墙钟时间。

留空使用原始目标图。自由输入使用本地 [霞鹜文楷轻便版 v1.530](https://github.com/lxgw/LxgwWenKai-Lite/releases/tag/v1.530)（[OFL](playground/OFL.txt)）单行排版，总宽度预算为 16，汉字占 2，英文字母、数字和内部空格各占 1。缺字会提示。手动输入「新年好」也会重新排版。预览、策略、评分和回放共用同一目标图，空格不独立计分。自定义结果只用于探索泛化能力。专门针对固定目标开发的策略可能忽略新图。

## 独立验收

仅对审查过的可信 Python 提交使用 Playground 或验收程序。子进程会继承本机权限。请隔离盲测环境和研究工作目录。在源码仓库根目录运行，参数指向只含 `policy.py` 的冻结目录。

```sh
.venv/bin/python -IB projects/dexwriting_penmanship/evaluation/judge.py /absolute/freeze/nominal --workers 2
```

正式验收固定原始「新年好」图和 32 个新随机种子，每次最多 90 秒墙钟时间。其他 `--trials` 数量只用于诊断。程序将策略副本、输入清单和逐次报告写入 `data/handwriting/private/<hash>/<run>/`，请勿向实验 Agent 提供这些文件。

## 模型来源和改动

基于 [DexWriting 指定版本](https://github.com/WillChan9/DexWriting/tree/310689a72f3cc1e506493a8dbd1eab362c0f3aa5) 的 UR5e、机械手、纸笔和接触模型，使用 MuJoCo 3.15.0。将随机桌面起步和三字图像任务串在同一个自由笔场景，另行定义观测噪声、控制接口、拾笔判定和字形评分。保留完整机械臂，未引入预握、固定笔、示范、字库轨迹或参考解。结果不能直接和[原论文](https://arxiv.org/abs/2611.10451)的分数比较。真实机械臂安装和实机迁移尚未验证。

正式目标由上游选取的 [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) 字形栅格化生成。模型、素材和目标图的来源及许可见 [NOTICE.md](workspace/licenses/NOTICE.md)。自由输入字体安装在研究工作目录之外。
