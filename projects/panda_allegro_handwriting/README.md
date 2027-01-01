# Panda + Allegro 灵巧手书写

在一次连续的 60 秒 MuJoCo 仿真中，让空手的机器人从桌上捡起随机摆放的笔，在固定纸上照图写完整行文字并提笔。固定验收用「新年好」，另用未参与调试的中文和英文目标检验同一控制器能否适应新的字形与排版。项目不附带控制器或内置会话。

## 在 HL Lab 中开始

在仓库根目录安装模型网格和离线字体，再启动仪表盘。

```sh
./hl setup panda_allegro_handwriting
./hl
```

选择 **Panda + Allegro 灵巧手书写**，新建会话并查看[实验目标](GOAL.md)。研究者只拿到 [workspace](workspace/TASK.md) 的副本。HL Lab 可以展示试验回放，保存提交后可在 Playground 改变笔的位置和朝向并重新运行。只运行可信的项目和提交。

- 留空使用原始目标图。输入文字则用霞鹜文楷 Lite 重新排版，最多 8 个汉字或 16 个英文字母，也支持数字、空格和混排，以字体实际收录为限。即使输入「新年好」，排版也可能与原图不同。
- 控制器只收到灰度图、关节位置与速度，以及有噪声、延迟和遮挡的笔位姿估计。没有字符编码、标准笔画、墨迹或压力反馈。
- [评分规则](workspace/RUBRIC.md)先看是否真实拾起、持笔落墨、逐字达标并提笔，再评估字形（50%）、握姿（20%）、压力（15%）和运动平稳度（15%）。原图、自定义文字和泛化验收共用这四项权重。
- [独立验收](evaluation/README.md)固定原图，抽取 32 个新场景。其他中文和英文目标分别统计。自定义试写不能代替正式验收。

公开开发图包括重新排版的「新年好」、「事事平安」和 Happy New Year。逐字检查笔画中心线覆盖，允许字迹比目标细。重描、双线走笔和失压会影响质量分。笔顺由研究者结合落墨过程复核。

## 控制接口

`reset(target)` 接收一次灰度图。`act(obs)` 每 10 ms 返回 23 个绝对关节目标角度（rad），依次为机械臂 7 轴、食指、中指、无名指和拇指各 4 轴。仿真以 2 ms 为步长限制参考速度和加速度，再通过有力矩限制的位置伺服执行。观测中的关节角可能跟不上参考轨迹。

[Franka FCI](https://frankarobotics.github.io/docs/overview.html) 支持关节位置指令，实时接口为 1 kHz。[Allegro V4 ROS 2 驱动](https://github.com/Wonikrobotics-git/allegro_hand_ros2_v4/blob/main/allegro_hand_bringup/getting_started_v4.md) 提供位置和力矩接口。本项目的插值器、伺服参数和补偿模型由仿真环境实现。实机还需要适配各自驱动的时序和安全限制，验证关节顺序、响应及接触表现。

请新建会话使用这套接口。旧会话保留创建时的工作区快照。旧版归一化速度提交与当前接口不兼容，跨版本分数不可直接比较。

## 模型依据与限制

沿用 [SafePBDS 的 Panda 与 Allegro 右手组合模型](https://github.com/Stanford-TML/SafePBDS/tree/a15e85b735caa0d0f9af485bba241dfc2e9e0fa1)及固定安装关系。7 个机械臂关节和 16 个手指关节由位置伺服驱动，没有额外腕轴。桌面、纸、笔和落墨模型借鉴 [DexWriting](https://github.com/WillChan9/DexWriting/tree/310689a72f3cc1e506493a8dbd1eab362c0f3aa5)。采用正常重力，笔是自由刚体，无吸附或直接施力。接触求解由 MuJoCo 完成。

| 参数 | 依据和假设 |
|---|---|
| 关节限制 | 参照 [Panda 规格](https://frankarobotics.github.io/docs/robot_specifications.html)和 [Allegro Hand V4](https://www.allegrohand.com/sub/product/p.php?idx=1)。臂关节力矩上限分别为 87 N·m 和 12 N·m，手指每轴取 0.7 N·m 峰值，未模拟持续负载热限制。 |
| 物体与接触 | 140 × 18 mm 粗杆笔，每回合质量 20–30 g。手指、桌面、纸面滑动摩擦系数分别采自 0.5–1.2、0.45–0.75、0.3–0.5。补偿比例 95%–100%。这些范围用于测鲁棒性，缺少实物标定。 |
| 感知 | 三个视点检查可见性，10 Hz 位姿估计延迟 20 ms。直接对可见的模拟位姿加噪，未实现图像识别。编码器理想化，无触觉阵列。 |

[原研究](https://tml.stanford.edu/safe-pbds/)展示了机械臂与手的组合。这里的伺服、笔纸接触、握姿评分和视觉误差是假设，手部惯性也沿用公开模型。仿真成绩不能证明实机能完成书写。来源与许可证见 [NOTICE](workspace/licenses/NOTICE.md) 和 [字体许可](playground/OFL.txt)。

安装后可在仓库根目录检查环境、评测和回放。测试不会启动研究会话。

```sh
.venv/bin/python -B -m unittest discover -s projects/panda_allegro_handwriting/tests
```
