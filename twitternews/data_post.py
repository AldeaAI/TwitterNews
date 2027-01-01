"""
Images for the data posts in scheduled/ (1080x1350 JPEG: Instagram's portrait size, also fine on X).

Brand rules: Roboto, the brand blue #0B41DC with its tints, ink, greys and white; one headline per
image; both axes labelled on every chart; the source line on the image itself, because images
travel without their captions. Used locally to prepare posts; the workflow only publishes them.

    from twitternews.data_post import number_slide, bar_slide, line_slide
"""
import io
import os
from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter, MaxNLocator
from PIL import Image, ImageDraw

from twitternews.image_post import FONT_BOLD, FONT_REG, _font, _logo, _wrap

W, H = 1080, 1350
M = 80
BLUE = "#0B41DC"
BLUE_LIGHT = "#85A0EE"
INK = "#111827"
MUTED = "#6B7280"
GRID = "#E5E7EB"
GREY_BAR = "#9CA3AF"
BG = "#FFFFFF"

for path in (FONT_REG, FONT_BOLD):
    font_manager.fontManager.addfont(path)
plt.rcParams.update({
    "font.family": "Roboto", "font.size": 26, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "axes.labelsize": 24,
    "xtick.color": MUTED, "ytick.color": INK, "xtick.labelsize": 24, "ytick.labelsize": 26,
})


def es_number(value: float, decimals: int = 1) -> str:
    """Colombian format: thousands with dots, decimals with a comma."""
    s = f"{value:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _frame(kicker: str, title: str) -> Tuple[Image.Image, int]:
    """White slide with the logo, a blue kicker and the bold title. Returns the image and the y below the title."""
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    draw.text((M, M), kicker.upper(), font=_font(FONT_BOLD, 28), fill=BLUE)
    font = _font(FONT_BOLD, 58)
    y = M + 60
    for line in _wrap(title, font, W - 2 * M):
        draw.text((M, y), line, font=font, fill=INK)
        y += 70
    return img, y + 20


def _footer(img: Image.Image, source: str) -> None:
    """Source line(s) at the bottom, and the site."""
    draw = ImageDraw.Draw(img)
    font = _font(FONT_REG, 24)
    lines = _wrap(source, font, W - 2 * M)
    y = H - M - 70 - 32 * len(lines)
    draw.line((M, y - 24, W - M, y - 24), fill=GRID, width=2)
    for line in lines:
        draw.text((M, y), line, font=font, fill=MUTED)
        y += 32
    draw.text((M, H - M - 10), "AldeaAI.co", font=_font(FONT_BOLD, 26), fill=BLUE)
    logo = _logo(120)
    img.paste(logo, (W - M - 120 + 8, H - M - 75), logo)


def _paste_chart(img: Image.Image, fig, top: int, bottom: int) -> None:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, facecolor=BG)
    plt.close(fig)
    chart = Image.open(buf).convert("RGB")
    img.paste(chart, (M - 20, top + max(0, (bottom - top - chart.height) // 2)))


def _text(img: Image.Image, text: str, y: int, size: int = 32, color: str = INK, bold: bool = False) -> int:
    draw = ImageDraw.Draw(img)
    font = _font(FONT_BOLD if bold else FONT_REG, size)
    for line in _wrap(text, font, W - 2 * M):
        draw.text((M, y), line, font=font, fill=color)
        y += int(size * 1.35)
    return y


def number_slide(kicker: str, title: str, number: str, text: str, source: str) -> Image.Image:
    """One big number with a sentence under it (cover slide or single post; no chart)."""
    img, y = _frame(kicker, title)
    draw = ImageDraw.Draw(img)
    font = _font(FONT_BOLD, 190)
    y += 60
    draw.text((M - 6, y), number, font=font, fill=BLUE)
    y += 240
    _text(img, text, y, size=38)
    _footer(img, source)
    return img


def bar_slide(kicker: str, title: str, labels: Sequence[str], values: Sequence[float], value_label: str,
              category_label: str, source: str, note: str = "", highlight: Optional[Sequence[str]] = None,
              fmt=lambda v: es_number(v)) -> Image.Image:
    """Horizontal bars, largest on top, values written at the end of each bar. `highlight` bars in blue, others grey
    (all blue when no highlight is given)."""
    img, y = _frame(kicker, title)
    if note:
        y = _text(img, note, y, size=30, color=MUTED) + 10
    pairs = sorted(zip(labels, values), key=lambda p: p[1])
    n = len(pairs)
    room = (H - 230 - y) / 100  # inches between the title block and the source line
    fig, ax = plt.subplots(figsize=(9.6, min(room, 1.4 + (1.0 if n <= 6 else 0.62) * n)))
    colors = [BLUE if not highlight or lab in highlight else GREY_BAR for lab, _ in pairs]
    bars = ax.barh([p[0] for p in pairs], [p[1] for p in pairs], color=colors, height=0.62)
    top = max(v for _, v in pairs)
    for bar, (_, v) in zip(bars, pairs):
        ax.text(bar.get_width() + top * 0.015, bar.get_y() + bar.get_height() / 2, fmt(v),
                va="center", fontsize=24, color=INK, fontweight="bold")
    ax.set_xlim(0, top * 1.22)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))  # labels have no decimals
    ax.set_xlabel(value_label)
    ax.set_ylabel(category_label)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: es_number(v, 0)))
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    _paste_chart(img, fig, y, H - 230)
    _footer(img, source)
    return img


def line_slide(kicker: str, title: str, series: Dict[str, Tuple[List, List[float]]], x_label: str, y_label: str,
               source: str, note: str = "", fmt=lambda v: es_number(v), percent: bool = False) -> Image.Image:
    """Lines over time. The first series is blue, the rest grey; each line is labelled at its last point."""
    img, y = _frame(kicker, title)
    if note:
        y = _text(img, note, y, size=30, color=MUTED) + 10
    fig, ax = plt.subplots(figsize=(9.6, min(7.6, (H - 230 - y) / 100)))
    for i, (name, (xs, ys)) in enumerate(series.items()):
        color = BLUE if i == 0 else GREY_BAR
        ax.plot(xs, ys, color=color, linewidth=4 if i == 0 else 3, marker="o", markersize=8)
        ax.annotate(f"{name}\n{fmt(ys[-1])}{'%' if percent else ''}", (xs[-1], ys[-1]), xytext=(12, 0),
                    textcoords="offset points", va="center", fontsize=22, color=INK, fontweight="bold")
    xs0 = list(series.values())[0][0]
    step = max(1, (len(xs0) + 5) // 6)  # at most about 6 labels on the time axis
    ax.set_xticks(range(len(xs0))[::step] if not isinstance(xs0[0], (int, float)) else xs0[::step])
    if not isinstance(xs0[0], (int, float)):
        ax.set_xticklabels(xs0[::step])
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]))
    ticks = [t for t in ax.get_yticks()]
    decimals = 0 if all(abs(t - round(t)) < 1e-9 for t in ticks) else 1
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: es_number(v, decimals) + ("%" if percent else "")))
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    ax.margins(x=0.22)
    fig.tight_layout()
    _paste_chart(img, fig, y, H - 230)
    _footer(img, source)
    return img


def save(img: Image.Image, path: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, "JPEG", quality=92)
    return path


def tiles_slide(kicker: str, title: str, tiles: Sequence[Tuple[str, str, str]], text: str, source: str,
                unit: str = "por m²") -> Image.Image:
    """Up to four stat tiles in a 2×2 grid (label, number, a short line under the number); report covers."""
    img, y = _frame(kicker, title)
    draw = ImageDraw.Draw(img)
    y += 20
    tw, th, gap = (W - 2 * M - 30) // 2, 300, 30
    for i, (label, number, line) in enumerate(tiles):
        x0, y0 = M + (i % 2) * (tw + gap), y + (i // 2) * (th + gap)
        draw.rounded_rectangle((x0, y0, x0 + tw, y0 + th), radius=18, fill="#EEF2FD")
        yy = y0 + 26
        for part in _wrap(label, _font(FONT_BOLD, 28), tw - 50):
            draw.text((x0 + 26, yy), part, font=_font(FONT_BOLD, 28), fill=INK)
            yy += 36
        draw.text((x0 + 22, y0 + 120), number, font=_font(FONT_BOLD, 76), fill=BLUE)
        draw.text((x0 + 26, y0 + 212), unit, font=_font(FONT_REG, 26), fill=MUTED)
        draw.text((x0 + 26, y0 + 248), line, font=_font(FONT_BOLD, 26), fill=INK)
    rows = (len(tiles) + 1) // 2
    _text(img, text, y + rows * (th + gap) + 10, size=32)
    _footer(img, source)
    return img


def dumbbell_slide(kicker: str, title: str, categories: Sequence[str], first: Sequence[float],
                   second: Sequence[float], first_name: str, second_name: str, value_label: str,
                   category_label: str, source: str, note: str = "") -> Image.Image:
    """Two values per row joined by a line: the first series in blue, the second in grey."""
    img, y = _frame(kicker, title)
    if note:
        y = _text(img, note, y, size=30, color=MUTED) + 10
    fig, ax = plt.subplots(figsize=(9.6, (H - 230 - y) / 100))
    rows = range(len(categories))
    for r, a, b in zip(rows, first, second):
        ax.plot([a, b], [r, r], color=GRID, linewidth=6, zorder=1)
    ax.scatter(first, rows, s=320, color=BLUE, zorder=2, label=first_name)
    ax.scatter(second, rows, s=320, color=GREY_BAR, zorder=2, label=second_name)
    ax.set_yticks(list(rows))
    ax.set_yticklabels(categories)
    ax.set_xlabel(value_label)
    ax.set_ylabel(category_label)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: es_number(v, 0)))
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0)
    ax.legend(loc="best", frameon=False, fontsize=24)  # away from the points
    fig.tight_layout()
    _paste_chart(img, fig, y, H - 230)
    _footer(img, source)
    return img
