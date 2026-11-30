"""Render the printable RGB film digitization mind map at full paper width."""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties, fontManager
from matplotlib.patches import FancyBboxPatch, PathPatch
from matplotlib.path import Path as DrawingPath


ROOT = Path(__file__).resolve().parents[1]
INK = "#172438"
MUTED = "#34495D"
CONNECTOR = "#79899B"
STROKE = "#BAC8D7"
FILL = "#F4F7FA"
FONT_NAMES = ("Noto Sans CJK SC", "Source Han Sans SC", "PingFang SC", "Songti SC")

BRANCHES = {
    "zh": (
        ("计量依据", "柯达 D-min：同卷空白片基", "FADGI：采集质量独立核验"),
        ("灯板联动", "Mac 经 ST-LINK 读写 PWM", "快拍由灯板经快门线触发"),
        ("分拍与测光", "统一曝光，分拍 R、G、B", "三张 RW2 → 片基线性 CFA"),
        ("误差与调灯", "三路中值为共同参考", "最大偏差 → 有界整数 PWM"),
        ("标定与验收", "核查曝光余量，同档新拍", "精密 ≤1%，通过后保存"),
        ("翻拍与交付", "冻结灯档，三色翻拍与重建", "独立检查色彩、均匀性和配准"),
    ),
    "en": (
        ("Measurement basis", "Kodak D-min: same-roll base", "FADGI: verify capture quality"),
        ("Lamp and camera sync", "Read/write PWM via ST-LINK", "Lamp triggers camera by cable"),
        ("Capture and metering", "R, G, B at a shared exposure", "Three RW2s → linear base CFA"),
        ("Error and PWM update", "Median of three as reference", "Max. error → bounded PWM"),
        ("Calibration and acceptance", "Headroom and fixed-PWM retakes", "Precision ≤1%; save after pass"),
        ("Digitization and delivery", "Lock PWM; capture and merge", "Check color, uniformity, alignment"),
    ),
}
CENTER = {
    "zh": ("RGB 负片", "翻拍闭环"),
    "en": ("RGB negative", "digitization"),
}


def render(output, font_file, language):
    fig = plt.figure(figsize=(6.3, 3.52), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 6.3), ylim=(0, 3.52))
    ax.set_axis_off()
    family = FontProperties(fname=font_file) if font_file else FontProperties(family="DejaVu Sans")

    def draw_box(x, y, width, height, fill, edge):
        ax.add_patch(FancyBboxPatch((x, y), width, height,
                                   boxstyle="round,pad=0,rounding_size=0.08",
                                   facecolor=fill, edgecolor=edge, linewidth=0.95))

    def label(text, x, y, size, color=INK, align="left"):
        return ax.text(x, y, text, color=color, ha=align, va="center",
                       fontproperties=family, fontsize=size)

    box_width, box_height = 2.16, 0.96
    left_x, right_x = 0.07, 4.07
    center_x, center_y, center_width, center_height = 2.55, 1.33, 1.20, 0.86
    center_middle = center_y + center_height / 2

    title_size, detail_size, center_size = (9.8, 8.05, 10.1) if language == "en" else (11.4, 9.1, 13.2)
    for index, (title, line1, line2) in enumerate(BRANCHES[language]):
        left = index < 3
        row = index % 3
        x = left_x if left else right_x
        y = (2.47, 1.28, 0.09)[row]
        outer_x = x + box_width if left else x
        inner_x = center_x if left else center_x + center_width
        inner_y = center_middle + (1 - row) * 0.22
        outer_y = y + box_height / 2
        midpoint = (outer_x + inner_x) / 2
        connector = DrawingPath([(inner_x, inner_y), (midpoint, inner_y),
                                 (midpoint, outer_y), (outer_x, outer_y)],
                                [DrawingPath.MOVETO] + [DrawingPath.CURVE4] * 3)
        ax.add_patch(PathPatch(connector, fill=False, color=CONNECTOR, linewidth=0.95))
        draw_box(x, y, box_width, box_height, FILL, STROKE)
        label(title, x + 0.12, y + 0.73, title_size)
        label(line1, x + 0.12, y + 0.44, detail_size, MUTED)
        label(line2, x + 0.12, y + 0.21, detail_size, MUTED)

    draw_box(center_x, center_y, center_width, center_height, INK, INK)
    label(CENTER[language][0], 3.15, 1.90, center_size, "white", "center")
    label(CENTER[language][1], 3.15, 1.60, center_size, "white", "center")
    fig.savefig(output, dpi=350, facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=BRANCHES, default="zh")
    parser.add_argument("--font", type=Path, help="Path to a Simplified Chinese CJK font")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    font = args.font
    if font is None and args.lang == "zh":
        font = next((Path(entry.fname) for name in FONT_NAMES
                     for entry in fontManager.ttflist if entry.name == name), None)
        if font is None:
            parser.error("Install a Simplified Chinese CJK font or pass --font.")
    if font is not None and not font.is_file():
        parser.error(f"Font file not found: {font}")
    default_name = "mindmap.en.png" if args.lang == "en" else "mindmap.png"
    output = args.output or ROOT / "figures" / default_name
    output.parent.mkdir(parents=True, exist_ok=True)
    render(output, font, args.lang)


if __name__ == "__main__":
    main()
