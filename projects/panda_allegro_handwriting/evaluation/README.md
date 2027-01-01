# 独立验收

仅运行已审核的策略。从仓库根目录执行以下命令，传入仅含 `policy.py` 的绝对目录。子进程不会隔离恶意代码。盲测时隔离研究环境，勿向研究者挂载此目录或报告。

```sh
.venv/bin/python -IB projects/panda_allegro_handwriting/evaluation/judge.py /absolute/freeze/nominal --workers 2
.venv/bin/python -IB projects/panda_allegro_handwriting/evaluation/judge.py /absolute/freeze/nominal --workers 2 --generalization
```

第一条命令固定原始「新年好」图片，抽取 32 个独立不重复的随机种子。使用其他 `--trials` 数量仅作诊断。

第二条对同一份位置控制提交做独立泛化验收。默认 32 次，中英文各 16 次。交替抽取随机字符组合和短句。汉字组合从 237 个常用字抽取 2、3、5 或 6 字，排除「新」「年」「好」。英文组合含 3、5、8 或 12 个大小写字母。短句包括四字中文和带空格的英文词组。使用与 Playground 相同的离线字体和排版函数，在排版前选择字号比例 0.8、1 或 1.1，字形加粗 0、2 或 4 个高分辨率像素，再按可用宽度缩放。整行在水平和垂直方向各随机平移 −15 到 +15 像素（1 像素对应 1 mm），右和下为正方向。所有灰度像素完整保留，字间分界线跟随文字移动，最外侧分区仍延伸至纸边。固定原图验收不平移。

仅向策略传入图像，泛化输入清单和报告保留文本、字号、加粗量及平移量。随机抽样不能证明提交者从未见过个别文字。泛化报告按中文 `han` 和英文 `latin` 分别统计次数、成功率和平均分。每次将提交副本、输入清单、报告保存到仓库的 `data/panda_allegro_handwriting/private/` 下，超时和无效结果按零分计入分母。所有目标使用相同的[公开评分](../workspace/RUBRIC.md)。
