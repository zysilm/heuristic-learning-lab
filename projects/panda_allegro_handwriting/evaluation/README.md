# 独立验收

仅运行已审核的策略。从仓库根目录执行以下命令，传入仅含 `policy.py` 的绝对目录。子进程不会隔离恶意代码。盲测时隔离研究环境，勿向研究者挂载此目录或报告。

```sh
.venv/bin/python -IB projects/panda_allegro_handwriting/evaluation/judge.py /absolute/freeze/nominal --workers 2
.venv/bin/python -IB projects/panda_allegro_handwriting/evaluation/judge.py /absolute/freeze/nominal --workers 2 --generalization
```

第一条命令固定原始「新年好」图片，抽取 32 个独立不重复的随机种子。使用其他 `--trials` 数量仅作诊断。第二条单独生成新目标，交替用三个随机汉字和三个随机英文字母，汉字排除「新」「年」「好」，用交互试验台同款离线字体排版。仅向策略传入图像，输入清单和报告保留文本。随机抽样不能证明提交者从未见过个别文字。两种评分模式分组报告。每次将提交副本、输入清单、报告保存到仓库的 `data/panda_allegro_handwriting/private/` 下，超时和无效结果按零分计入分母。

[公开评分](../workspace/RUBRIC.md)之外，只有在整行字都具备参考时才计算笔顺方向。参考中心线按每个目标字的墨迹外接框缩放，笔画顺序跨整行保留。实写点按接触中断或大于 5 mm 的跳跃分段。每条线沿弧长等距采样 24 点。正向平均距离若不低于反向则匹配值为零，否则 2 mm 内满分，至 6 mm 线性降为零。用动态规划求保持顺序的一对一匹配最大总和，乘 200 并除以实写与参考笔画数之和。单点和多余笔画计入分母，实写超过参考笔画数四倍时此项直接归零。

笔顺数据 `hanzi_medians.json` 原样取自 [DexWriting 指定版本](https://github.com/WillChan9/DexWriting/blob/310689a72f3cc1e506493a8dbd1eab362c0f3aa5/dexcraft/data/hanzi_medians.json) 的 Make Me a Hanzi 子集，含 240 字。衍生自 Arphic PL KaitiM GB 和 PL UKai，Copyright 1999 Arphic Technology Co., Ltd. 参见 [Arphic Public License](../workspace/licenses/Arphic.txt)。匹配结果反映该数据源的笔画习惯，不能当作对所有字体和书写变体的规范性裁决。
