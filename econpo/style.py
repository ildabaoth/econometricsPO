"""Editorial chart template: square, social-ready PNGs with title, subtitle, source footer and brand.

Visual identity follows portafolio.co: white background, teal (#029581) accent, navy (#05365B) secondary,
Noto Serif headlines and Open Sans / Noto Sans text.
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402
import matplotlib.transforms as mtransforms  # noqa: E402

BRAND = "Grupo P"

BG = "#FFFFFF"
INK = "#111111"
MUTED = "#555555"
GRID = "#E0E0E0"
NEUTRAL = "#C5CDD3"
HIGHLIGHT = "#029581"   # Colombia (Portafolio teal)
REGION = "#05365B"      # Latin America aggregate / averages (Portafolio navy)

SERIES = {
    "COL": HIGHLIGHT, "BRA": "#5B9BD5", "MEX": "#DB2023", "CHL": "#F0A202",
    "PER": "#7A5195", "ARG": "#8C6D46", "LCN": REGION, "OED": "#9AA5B1",
    # company sizes (credit chart)
    "PEQ": HIGHLIGHT, "MED": REGION, "MIC": "#5B9BD5", "GRA": "#9AA5B1",
}

SANS = ["Open Sans", "Noto Sans", "Segoe UI", "Arial", "DejaVu Sans"]
SERIF = ["Noto Serif", "Georgia", "DejaVu Serif"]

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": SANS,
    "font.serif": SERIF,
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "axes.edgecolor": GRID,
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "xtick.color": MUTED,
    "ytick.color": INK,
    "xtick.labelsize": 12.5,
    "ytick.labelsize": 12.5,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 1,
    "savefig.facecolor": BG,
})

SIZE_IN = 8      # 8in x 8in
DPI = 200        # -> 1600 x 1600 px


def figure(title: str, subtitle: str, left: float = 0.08, bottom: float = 0.11, gap: float = 0.03):
    """Header block (accent bar, wrapped serif title, subtitle) and an axes filling the rest. Returns (fig, ax)."""
    fig = plt.figure(figsize=(SIZE_IN, SIZE_IN), dpi=DPI)
    fig.add_artist(plt.Rectangle((0.05, 0.962), 0.06, 0.008, color=HIGHLIGHT, transform=fig.transFigure))
    t_lines = textwrap.wrap(title, 36)
    s_lines = textwrap.wrap(subtitle, 66)
    y = 0.945
    fig.text(0.05, y, "\n".join(t_lines), fontsize=23, fontweight="bold", family="serif", color=INK, va="top",
             linespacing=0.98)
    y -= 0.05 * len(t_lines) + 0.02
    fig.text(0.05, y, "\n".join(s_lines), fontsize=13.5, color=MUTED, va="top", linespacing=1.05)
    y -= 0.035 * len(s_lines)
    top = y - gap
    ax = fig.add_axes([left, bottom, 0.95 - left, top - bottom])
    ax.set_axisbelow(True)
    return fig, ax


def finish(fig, path: Path, source: str, note: str | None = None):
    fig.add_artist(plt.Line2D([0.05, 0.95], [0.058, 0.058], color=GRID, lw=1.2, transform=fig.transFigure))
    footer = f"Fuente: {source}" + (f"\nNota: {note}" if note else "")  # note on its own line, clear of the brand
    fig.text(0.05, 0.032, footer, fontsize=10, color=MUTED, va="center", linespacing=1.25)
    fig.text(0.95, 0.032, BRAND, fontsize=13, color=HIGHLIGHT, fontweight="bold", family="serif", va="center",
             ha="right")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def _style_country_labels(ax, colors):
    for t, c in zip(ax.get_yticklabels(), colors):
        if c == HIGHLIGHT:
            t.set_fontweight("bold")
            t.set_color(HIGHLIGHT)


# ------------------------------------------------------------------ chart types
def hbar(title, subtitle, labels, values, colors, path, source, value_fmt, note=None,
         ref_value=None, ref_label=None, xlim=None, tick_fmt=None):
    """Horizontal ranked bar chart, values labelled at bar ends."""
    fig, ax = figure(title, subtitle, left=0.26)
    tick_fmt = tick_fmt or value_fmt
    y = list(range(len(labels)))[::-1]
    ax.barh(y, values, color=colors, height=0.72)
    ax.set_yticks(y, labels)
    _style_country_labels(ax, colors)
    span = (xlim[1] if xlim else max(values)) - min(0, min(values))
    for yi, v, c in zip(y, values, colors):
        hl = c == HIGHLIGHT
        ax.text(v + span * 0.01 if v >= 0 else v - span * 0.01, yi, value_fmt(v), va="center",
                ha="left" if v >= 0 else "right", fontsize=12, color=HIGHLIGHT if hl else INK,
                fontweight="bold" if hl else "normal", zorder=4,
                bbox=dict(facecolor=BG, edgecolor="none", pad=0.5))  # stay legible over the reference line
    if ref_value is not None:
        ax.axvline(ref_value, color=REGION, lw=1.6, ls=(0, (4, 3)), zorder=3)
        ax.text(ref_value, len(labels) - 0.35, f" {ref_label}", color=REGION, fontsize=11.5, va="bottom",
                fontweight="bold")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.6, len(labels) - 0.1)
    if xlim:
        ax.set_xlim(*xlim)
    else:
        ax.set_xlim(min(0, min(values) * 1.45), max(values) * 1.18)  # room for labels on negative bars
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: tick_fmt(v)))
    finish(fig, path, source, note)


def lines(title, subtitle, series: dict, path, source, value_fmt, note=None, label_names=None,
          highlight="COL", end_labels=True, ylim=None, tick_fmt=None):
    """Multi-line time series with direct end labels. series: {code: pd.Series(index=year/date)}."""
    fig, ax = figure(title, subtitle, left=0.10)
    tick_fmt = tick_fmt or value_fmt
    label_names = label_names or {}
    ends = []
    for code, s in series.items():
        if s.empty:
            continue
        c = SERIES.get(code, NEUTRAL)
        hl = code == highlight
        ax.plot(s.index, s.values, color=c, lw=3.6 if hl else 2.0, zorder=3 if hl else 2, alpha=1 if hl else 0.9)
        ends.append((s.values[-1], label_names.get(code, code), c, hl, s.index[-1]))
    if ylim:
        ax.set_ylim(*ylim)
    if end_labels and ends:
        pos = ax.get_position()
        ax.set_position([pos.x0, pos.y0, 0.66, pos.height])  # room on the right for labels
        lo, hi = ax.get_ylim()
        gap = (hi - lo) * 0.05
        ends.sort(key=lambda e: e[0])
        placed: list[float] = []
        for v, *_ in ends:  # push labels up so they never overlap
            placed.append(max(v, placed[-1] + gap) if placed else v)
        shift = max(0.0, placed[-1] - hi)  # pull back down if pushed off the top
        offset = mtransforms.offset_copy(ax.transData, fig=fig, x=8, y=0, units="points")
        for (v, lab, c, hl, x), yv in zip(ends, placed):
            ax.text(x, yv - shift, f"{lab}  {value_fmt(v)}", transform=offset, va="center", fontsize=12,
                    color=c, fontweight="bold" if hl else "normal", clip_on=False)
    ax.grid(axis="x", visible=False)
    ax.spines["bottom"].set_color(INK)
    ax.tick_params(axis="x", colors=INK)
    _date_axis(ax, series)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: tick_fmt(v)))
    finish(fig, path, source, note)


def _date_axis(ax, series: dict) -> None:
    """Short date ranges (< 4 years): half-year ticks with Spanish labels, e.g. 'ene 2025'."""
    idx = [s.index for s in series.values() if len(s)]
    if not idx or not hasattr(idx[0], "to_pydatetime"):
        return
    start, end = min(i.min() for i in idx), max(i.max() for i in idx)
    if (end - start).days >= 4 * 365:
        return
    meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(
        lambda v, _: f"{meses[mdates.num2date(v).month - 1]} {mdates.num2date(v).year}"))


def dumbbell(title, subtitle, labels, v0, v1, colors, path, source, value_fmt, label0, label1, note=None,
             tick_fmt=None):
    """Before/after dot plot, sorted by caller."""
    fig, ax = figure(title, subtitle, left=0.26, gap=0.085)
    tick_fmt = tick_fmt or value_fmt
    ly = ax.get_position().y1 + 0.045
    y = list(range(len(labels)))[::-1]
    for yi, a, b, c in zip(y, v0, v1, colors):
        hl = c == HIGHLIGHT
        ax.plot([a, b], [yi, yi], color=c if hl else NEUTRAL, lw=3, zorder=1)
        ax.scatter([a], [yi], s=90, color=BG, edgecolor=c if hl else MUTED, lw=2, zorder=2)
        ax.scatter([b], [yi], s=110, color=c if hl else REGION, zorder=3)
        ax.text(max(a, b), yi, "   " + value_fmt(b), va="center", fontsize=11.5,
                color=HIGHLIGHT if hl else INK, fontweight="bold" if hl else "normal")
    ax.set_yticks(y, labels)
    _style_country_labels(ax, colors)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, max(max(v0), max(v1)) * 1.18)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: tick_fmt(v)))
    x0 = ax.get_position().x0
    fig.add_artist(plt.Line2D([x0 + 0.008], [ly], marker="o", ms=9, mfc=BG, mec=MUTED, mew=2,
                              transform=fig.transFigure))
    fig.text(x0 + 0.025, ly, label0, fontsize=12.5, color=MUTED, va="center")
    fig.add_artist(plt.Line2D([x0 + 0.128], [ly], marker="o", ms=10, mfc=REGION, mec=REGION,
                              transform=fig.transFigure))
    fig.text(x0 + 0.145, ly, label1, fontsize=12.5, color=INK, va="center")
    finish(fig, path, source, note)
