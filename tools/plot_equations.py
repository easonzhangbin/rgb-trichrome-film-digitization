"""Render the three paper equations as static, language-independent figures."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


FIGURES = Path(__file__).resolve().parents[1] / "figures"

EQUATIONS = (
    (r"S_{ij}(p)\propto t\,g\int E_j(\lambda)\,T_p(\lambda)\,Q_i(\lambda)\,d\lambda",),
    (
        r"x=\frac{q-B}{W-B}",
        r"m_0=\mathrm{median}(m_R,m_G,m_B)",
        r"e=100\max_{i\in\{R,G,B\}}\left|m_i/m_0-1\right|",
    ),
    (r"\widehat{m}_i(c_i')=m_i(c_i)\left(c_i'/c_i\right)^{\alpha_i}",),
)


def render_equation(number, rows):
    width = 5.4
    row_height = 0.42
    height = 0.24 + row_height * len(rows)
    fig = plt.figure(figsize=(width, height), dpi=220, facecolor="white")
    for row, formula in enumerate(rows):
        y = 1 - (0.12 + row_height * (row + 0.5)) / height
        fig.text(0.055, y, "$" + formula + "$", ha="left", va="center", fontsize=20, color="#172438")
    fig.text(0.945, 0.5, f"({number})", ha="right", va="center", fontsize=16, color="#455870")
    fig.savefig(FIGURES / f"equation-{number}.png")
    plt.close(fig)


def main():
    FIGURES.mkdir(exist_ok=True)
    with plt.rc_context({"font.family": "STIXGeneral", "mathtext.fontset": "stix"}):
        for number, rows in enumerate(EQUATIONS, start=1):
            render_equation(number, rows)


if __name__ == "__main__":
    main()
