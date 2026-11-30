"""Generate the paper figures from the published empirical round summary."""

import argparse
import csv
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, fontManager
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
INK = "#172438"
MUTED = "#455870"
BLUE = "#2251A1"
OCHRE = "#9B461A"
LINE = "#C8D3E1"
PALE_BLUE = "#EAF2FE"
PALE_NEUTRAL = "#F2F5F9"

WORKFLOW_LABELS = {
    "zh": {
        "base": ("确认空白片基", "固定 ISO、光圈与共用快门"),
        "capture": ("逐色拍三张 RW2", "校验实拍灯档和文件顺序"),
        "meter": ("汇总线性 RAW", "检查选框曝光并计算中位数"),
        "verify": ("核对有效组偏差", "按当前模式检查同档复测"),
        "adjust": ("调整 PWM 再拍", "框内削顶时先降对应灯路"),
        "save": ("保存已验证灯档", "保留实拍条件和复测记录"),
        "repeat": "新一轮",
        "retune": "需试调",
        "pass": "实拍通过后，保存当前档位",
    },
    "en": {
        "base": ("Select blank film base", "Fix ISO, aperture, and shutter"),
        "capture": ("Capture three RW2s", "Check lamp settings and order"),
        "meter": ("Measure linear RAW", "Check ROI; compute medians"),
        "verify": ("Assess triplet error", "Verify same-PWM repeats"),
        "adjust": ("Adjust PWM and repeat", "For ROI clipping, dim that lamp"),
        "save": ("Save accepted PWM", "Keep conditions and test results"),
        "repeat": "Repeat",
        "retune": "Retune",
        "pass": "Save the current settings after verification",
    },
}

EVIDENCE_LABELS = {
    "zh": {
        "repeat_title": "A  同灯档独立复拍",
        "repeat_subtitle": "1/20 s，PWM 843 / 694 / 932，各 3 组",
        "threshold": "1% 门槛",
        "verification": "稳定验证",
        "diagnostic": "另一次诊断",
        "repeat_x": "复拍组序号",
        "repeat_y": "最大相对偏差（%）",
        "time_title": "B  两种拍摄时序",
        "time_subtitle": "独立对照，1/25 s，同 PWM，各 3 组",
        "fast": "快速 RGB",
        "sequential": "逐张",
        "time_x": "整轮耗时（s）",
    },
    "en": {
        "repeat_title": "A  Independent repeats at fixed PWM",
        "repeat_subtitle": "1/20 s, PWM 843 / 694 / 932, 3 triplets per run",
        "threshold": "1% threshold",
        "verification": "Verification run",
        "diagnostic": "Separate diagnostic",
        "repeat_x": "Triplet number",
        "repeat_y": "Max. relative deviation (%)",
        "time_title": "B  Capture timing comparison",
        "time_subtitle": "Separate test at 1/25 s, fixed PWM, 3 per mode",
        "fast": "Fast RGB",
        "sequential": "Sequential",
        "time_x": "Time per triplet (s)",
    },
}


def write(fig, name, language):
    suffix = ".en" if language == "en" else ""
    fig.savefig(ROOT / "figures" / f"{name}{suffix}.png", dpi=245, facecolor="white")
    plt.close(fig)


def workflow(language):
    labels = WORKFLOW_LABELS[language]
    fig, ax = plt.subplots(figsize=(10, 3.28))
    fig.subplots_adjust(left=.016, right=.984, top=.97, bottom=.04)
    ax.set(xlim=(0, 10), ylim=(0, 3.28))
    ax.axis("off")

    def box(x, y, heading, detail, fill=PALE_NEUTRAL, width=2.80):
        shape = FancyBboxPatch((x, y), width, .82, boxstyle="round,pad=0.018,rounding_size=.06",
                               facecolor=fill, edgecolor=LINE, linewidth=1)
        ax.add_patch(shape)
        ax.text(x+.17, y+.55, heading, color=INK, fontsize=13 if language == "en" else 15,
                fontweight="bold", va="center")
        ax.text(x+.17, y+.25, detail, color=MUTED, fontsize=11.1, va="center")

    def arrow(a, b, bend=0.):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=12, linewidth=1.35,
                                     color=MUTED, connectionstyle=f"arc3,rad={bend}", shrinkA=0, shrinkB=0))

    box(.20, 2.28, *labels["base"])
    box(3.60, 2.28, *labels["capture"])
    box(7.00, 2.28, *labels["meter"])
    arrow((3.02, 2.70), (3.57, 2.70))
    arrow((6.42, 2.70), (6.97, 2.70))
    box(7.00, .97, *labels["verify"], PALE_BLUE)
    box(3.60, .97, *labels["adjust"])
    box(.20, .97, *labels["save"], PALE_BLUE)
    arrow((8.40, 2.25), (8.40, 1.81))
    arrow((6.97, 1.38), (6.44, 1.38))
    arrow((5.00, 1.82), (5.00, 2.25))
    ax.text(5.14, 2.03, labels["repeat"], color=MUTED, fontsize=10, va="center")
    ax.text(6.70, .73, labels["retune"], ha="center", color=MUTED, fontsize=10)
    ax.plot([8.40, 8.40, 1.60], [.95, .51, .51], color=BLUE, linewidth=1.25)
    ax.annotate("", xy=(1.60, .95), xytext=(1.60, .51),
                arrowprops=dict(arrowstyle="-|>", lw=1.25, color=BLUE))
    ax.text(4.98, .29, labels["pass"], ha="center", color=BLUE, fontsize=11)
    write(fig, "workflow", language)


def empirical(rows, language):
    labels = EVIDENCE_LABELS[language]
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 3.70), gridspec_kw={"wspace":.42})
    fig.subplots_adjust(left=.09, right=.978, top=.77, bottom=.17)
    for ax in (left, right):
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["bottom", "left"]].set_color(LINE)
        ax.tick_params(colors=MUTED, length=0, pad=5)
        ax.set_facecolor("white")

    title_size = 12.5 if language == "en" else 15
    left.set_title(labels["repeat_title"], loc="left", fontweight="bold",
                   y=1.14, fontsize=title_size, color=INK)
    left.text(0, 1.075, labels["repeat_subtitle"], transform=left.transAxes,
              fontsize=10.4, color=MUTED)
    left.axhline(1., color="#5B6675", linestyle=(0,(4,3)), linewidth=1.1)
    threshold_x, threshold_align = (.76, "left") if language == "en" else (3.52, "right")
    left.text(threshold_x, 1.015, labels["threshold"], fontsize=9, color=MUTED,
              ha=threshold_align, va="bottom")
    for case, label, color, mark, offset in [
        ("B", labels["verification"], BLUE, "o", -.08),
        ("C", labels["diagnostic"], OCHRE, "^", .08),
    ]:
        points = [float(row["max_relative_deviation_pct"]) for row in rows
                  if row["case"] == case and row["phase"] != "tuning"]
        x = [i + offset for i in (1, 2, 3)]
        left.plot(x, points, label=label, marker=mark, color=color, linewidth=1.55, markersize=6)
    left.set(xlim=(.63,3.61), ylim=(0,1.35), xticks=[1,2,3], yticks=[0,.25,.5,.75,1.,1.25],
             xlabel=labels["repeat_x"], ylabel=labels["repeat_y"])
    left.grid(axis="y", color="#EDF1F5")
    left.legend(loc="lower left", frameon=False, fontsize=9.1, labelcolor=INK)

    right.set_title(labels["time_title"], loc="left", fontweight="bold",
                    y=1.14, fontsize=title_size, color=INK)
    right.text(0, 1.075, labels["time_subtitle"], transform=right.transAxes,
               fontsize=10.4, color=MUTED)
    for j, method, color in [(1, "sequential", MUTED), (0, "fast_rgb", BLUE)]:
        raw = [float(row["round_seconds"]) for row in rows if row["case"] == "A"
               and row["capture_method"] == method]
        value = median(raw)
        right.barh(j, value, height=.39, color=PALE_BLUE if j==0 else PALE_NEUTRAL)
        right.scatter(raw, [j-.115,j,j+.115], color=color, s=24, zorder=3)
        right.text(value+.43, j, f"{value:.2f} s", va="center", fontsize=11.2, color=INK)
    right.set(xlim=(0,16.9), ylim=(-.48,1.48), yticks=[0,1],
              yticklabels=[labels["fast"], labels["sequential"]],
              xticks=[0,4,8,12,16], xlabel=labels["time_x"])
    right.grid(axis="x", color="#EDF1F5")
    write(fig, "evidence", language)


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--lang", choices=WORKFLOW_LABELS, default="zh")
    arg.add_argument("--font", type=Path, help="Path to a CJK font such as Noto Sans CJK SC.")
    options = arg.parse_args()
    fallback = ("Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Songti SC")
    if options.font:
        font = options.font
    elif options.lang == "zh":
        candidates = [f.fname for name in fallback for f in fontManager.ttflist if f.name == name]
        if not candidates:
            arg.error("Install a CJK font or pass --font.")
        font = Path(candidates[0])
    else:
        font = None
    family = "DejaVu Sans"
    if font:
        fontManager.addfont(font)
        family = FontProperties(fname=font).get_name()
    plt.rcParams.update({"font.family": family, "axes.unicode_minus": False,
                         "font.size": 11, "axes.labelcolor": MUTED, "text.color": INK})
    (ROOT / "figures").mkdir(exist_ok=True)
    with (ROOT / "data" / "rounds.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    workflow(options.lang)
    empirical(rows, options.lang)


if __name__ == "__main__":
    main()
