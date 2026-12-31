可直接阅读 pen-study.pdf。在仓库根目录执行 ./hl assets --docs 获取字体和原作者参考代码。
Noto Sans CJK SC 的许可见 LICENSE。进入本目录后可用 tectonic pen-study.tex 或两次 xelatex pen-study.tex 重新编译。

复核第六节时在本目录运行以下命令。输出的轨迹和结果仅保存在本机。
    bash compare.sh ../references/unitree
    ../../../.venv/bin/python trace_case.py ../references/unitree

上游版本见 ../assets.py。物理接触结果可能因设备而异。
