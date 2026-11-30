"""Editorial chart template: square, social-ready PNGs with title, subtitle, source footer and brand."""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import matplotlib.transforms as mtransforms  # noqa: E402

BRAND = "EconometricsPO"

BG = "#FAF7F2"
INK = "#1D2430"
MUTED = "#6B7280"
GRID = "#E5DED3"
NEUTRAL = "#B8C0CC"
HIGHLIGHT = "#D7263D"   # Colombia
REGION = "#2E4057"      # Latin America aggregate / averages
ACCENT = "#F2A541"

SERIES = {
    "COL": HIGHLIGHT, "BRA": "#1B998B", "MEX": "#3F88C5", "CHL": "#F2A541",
    "PER": "#7B5EA7", "ARG": "#8C6D46", "LCN": "#2E4057", "OED": "#9AA5B1",
}

FONT = ["Segoe UI", "Helvetica Neue", "Arial", "Liberation Sans", "DejaVu Sans"]  # Liberation on the CI runner

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": FONT,
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "axes.edgecolor": GRID,
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "xtick.color": MUTED,
    "ytick.color": INK,
    "xtick.labelsize": 13,
    "ytick.labelsize": 13,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 1,
    "savefig.facecolor": BG,
})

SIZE_IN = 8      # 8in x 8in
DPI = 200        # -> 1600 x 1600 px


def figure(title: str, subtitle: str, left: float = 0.08, bottom: float = 0.11, gap: float = 0.03):
    """Header block (wrapped title + subtitle) and an axes filling the rest. Returns (fig, ax)."""
    fig = plt.figure(figsize=(SIZE_IN, SIZE_IN), dpi=DPI)
    t_lines = textwrap.wrap(title, 40)
    s_lines = textwrap.wrap(subtitle, 62)
    y = 0.955
    fig.text(0.05, y, "\n".join(t_lines), fontsize=24, fontweight="bold", color=INK, va="top", linespacing=1.15)
    y -= 0.0555 * len(t_lines) + 0.012
    fig.text(0.05, y, "\n".join(s_lines), fontsize=14, color=MUTED, va="top", linespacing=1.3)
    y -= 0.034 * len(s_lines)
    top = y - gap
    ax = fig.add_axes([left, bottom, 0.95 - left, top - bottom])
    ax.set_axisbelow(True)
    return fig, ax


def finish(fig, path: Path, source: str, note: str | None = None):
    fig.add_artist(plt.Line2D([0.05, 0.95], [0.055, 0.055], color=GRID, lw=1.2, transform=fig.transFigure))
    footer = f"Source: {source}" + (f"  ·  {note}" if note else "")
    fig.text(0.05, 0.03, footer, fontsize=10.5, color=MUTED, va="center")
    fig.text(0.95, 0.03, BRAND, fontsize=12, color=HIGHLIGHT, fontweight="bold", va="center", ha="right")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def fmt_num(v: float, decimals: int = 1, prefix: str = "", suffix: str = "") -> str:
    return f"{prefix}{v:,.{decimals}f}{suffix}"


# ------------------------------------------------------------------ chart types
def hbar(title, subtitle, labels, values, colors, path, source, value_fmt, note=None,
         ref_value=None, ref_label=None, xlim=None, tick_fmt=None):
    """Horizontal ranked bar chart, values labelled at bar ends."""
    fig, ax = figure(title, subtitle, left=0.24)
    tick_fmt = tick_fmt or value_fmt
    y = range(len(labels))[::-1]
    ax.barh(list(y), values, color=colors, height=0.72)
    ax.set_yticks(list(y), labels)
    for t, c in zip(ax.get_yticklabels(), colors[: len(labels)]):
        if c == HIGHLIGHT:
            t.set_fontweight("bold"); t.set_color(HIGHLIGHT)
    span = (xlim[1] if xlim else max(values)) - min(0, min(values))
    for yi, v, c in zip(y, values, colors):
        ax.text(v + span * 0.01 if v >= 0 else v - span * 0.01, yi, value_fmt(v), va="center",
                ha="left" if v >= 0 else "right", fontsize=12,
                color=HIGHLIGHT if c == HIGHLIGHT else INK, fontweight="bold" if c == HIGHLIGHT else "normal")
    if ref_value is not None:
        ax.axvline(ref_value, color=REGION, lw=1.6, ls=(0, (4, 3)))
        ax.text(ref_value, len(labels) - 0.35, f" {ref_label}", color=REGION, fontsize=11.5, va="bottom",
                fontweight="bold")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.6, len(labels) - 0.1)
    if xlim:
        ax.set_xlim(*xlim)
    else:
        ax.set_xlim(min(0, min(values) * 1.45), max(values) * 1.16)  # room for labels on negative bars
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: tick_fmt(v)))
    finish(fig, path, source, note)


def lines(title, subtitle, series: dict, path, source, value_fmt, note=None, label_names=None,
          highlight="COL", shade_from=None, end_labels=True, ylim=None, tick_fmt=None):
    """Multi-line time series with direct end labels. series: {code: pd.Series(index=year/date)}."""
    fig, ax = figure(title, subtitle, left=0.10)
    tick_fmt = tick_fmt or value_fmt
    label_names = label_names or {}
    ends = []
    for code, s in series.items():
        if s.empty:
            continue
        c = SERIES.get(code, NEUTRAL)
        lw = 3.6 if code == highlight else 2.0
        ax.plot(s.index, s.values, color=c, lw=lw, zorder=3 if code == highlight else 2,
                alpha=1 if code == highlight else 0.9)
        ends.append((s.values[-1], label_names.get(code, code), c, code == highlight, s.index[-1]))
    if shade_from is not None:
        ax.axvspan(shade_from, ax.get_xlim()[1], color=GRID, alpha=0.5, zorder=0)
    if ylim:
        ax.set_ylim(*ylim)
    if end_labels and ends:
        pos = ax.get_position()
        ax.set_position([pos.x0, pos.y0, 0.67, pos.height])  # room on the right for labels
        lo, hi = ax.get_ylim()
        gap = (hi - lo) * 0.05
        ends.sort(key=lambda e: e[0])
        placed: list[float] = []
        for v, _, _, _, _ in ends:  # push labels up so they never overlap
            placed.append(max(v, placed[-1] + gap) if placed else v)
        shift = max(0.0, placed[-1] - hi)  # pull back down if pushed off the top
        offset = mtransforms.offset_copy(ax.transData, fig=fig, x=8, y=0, units="points")
        for (v, lab, c, hl, x), yv in zip(ends, placed):
            ax.text(x, yv - shift, f"{lab}  {value_fmt(v)}", transform=offset, va="center", fontsize=12,
                    color=c, fontweight="bold" if hl else "normal", clip_on=False)
    ax.grid(axis="x", visible=False)
    ax.spines["bottom"].set_color(INK)
    ax.tick_params(axis="x", colors=INK)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: tick_fmt(v)))
    finish(fig, path, source, note)


def dumbbell(title, subtitle, labels, v0, v1, colors, path, source, value_fmt, label0, label1, note=None):
    """Before/after dot plot, sorted by caller."""
    fig, ax = figure(title, subtitle, left=0.24, gap=0.085)
    ly = ax.get_position().y1 + 0.045
    y = list(range(len(labels)))[::-1]
    for yi, a, b, c in zip(y, v0, v1, colors):
        ax.plot([a, b], [yi, yi], color=c if c == HIGHLIGHT else NEUTRAL, lw=3, zorder=1)
        ax.scatter([a], [yi], s=90, color=BG, edgecolor=c if c == HIGHLIGHT else MUTED, lw=2, zorder=2)
        ax.scatter([b], [yi], s=110, color=c if c == HIGHLIGHT else REGION, zorder=3)
        ax.text(max(a, b), yi, "   " + value_fmt(b), va="center", fontsize=11.5,
                color=HIGHLIGHT if c == HIGHLIGHT else INK, fontweight="bold" if c == HIGHLIGHT else "normal")
    ax.set_yticks(y, labels)
    for t, c in zip(ax.get_yticklabels(), colors):
        if c == HIGHLIGHT:
            t.set_fontweight("bold"); t.set_color(HIGHLIGHT)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    hi = max(max(v0), max(v1))
    ax.set_xlim(0, hi * 1.18)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: value_fmt(v)))
    # legend
    fig.text(0.24, ly, "○", fontsize=15, color=MUTED, va="center")
    fig.text(0.265, ly, label0, fontsize=12.5, color=MUTED, va="center")
    fig.text(0.36, ly, "●", fontsize=15, color=REGION, va="center")
    fig.text(0.385, ly, label1, fontsize=12.5, color=INK, va="center")
    finish(fig, path, source, note)
