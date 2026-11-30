# 科学的RGB灯光配平和负片翻拍流程的研究

以冲洗后的同卷空白片基为参考，固定 ISO、光圈和共用快门，依次拍摄 R、G、B。以线性 RAW 的实拍偏差来调整 PWM，并用新拍的三张数据验收。

[中文论文](PAPER.md) · [English paper](PAPER.en.md) · [论文 PDF / Paper PDFs](https://github.com/easonzhangbin/rgb-trichrome-film-digitization/releases/tag/v1.0.1) · [查看实测数据](data/) · [查看源码与校验来源](CODE_PROVENANCE.md)

![RGB 负片翻拍与配平思维导图](figures/mindmap.png)

## 实测与复核

一次稳定快拍确认在同灯档下测得 0.7740%、0.6159% 和 0.3070%。下图也保留另一场诊断的超限结果。右图来自另一次同 PWM、1/25 s 条件下的逐张与快速对照。

![稳定性和拍摄时序对照](figures/evidence.png)

## 运行数值核心

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 -m rgb_balance_core
python3 tools/verify_evidence.py
```

示例使用合成输入。实拍记录位于 `data/`，数值摘要包含通过、超限、离线削顶重算与混光验证。用 `python3 tools/plot_figures.py --font /path/to/cjk-font` 重绘闭环及实测图，用 python3 tools/plot_mindmap.py --font /path/to/cjk-font 重绘思维导图。两者需安装 Matplotlib。英文图表可加 `--lang en` 重绘。用 `python3 tools/plot_equations.py` 重绘在线论文的三条公式。完整软件的硬件与测光入口、复用范围及许可证见 [CODE_PROVENANCE.md](CODE_PROVENANCE.md)。

[PURE RGB 项目](https://github.com/easonzhangbin/PURERGB)
