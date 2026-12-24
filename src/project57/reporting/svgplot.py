"""Minimal SVG charts with no dependencies.

The charts are deterministic text, so notebooks that use them reproduce byte for byte and
render in any Jupyter front end through the `_repr_svg_` protocol. They cover what the
project's notebooks need (line, bar, heatmap, histogram), not general plotting.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, Mapping, Sequence
from xml.sax.saxutils import escape

PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#7F7F7F", "#8C564B",
           "#17BECF", "#BCBD22", "#AEC7E8", "#FFBB78", "#98DF8A", "#FF9896", "#C5B0D5", "#C49C94"]
FONT = "font-family='Helvetica, Arial, sans-serif'"


class Figure:
    def __init__(self, svg: str, title: str = ""):
        self.svg = svg
        self.title = title

    def _repr_svg_(self) -> str:
        return self.svg

    def __repr__(self) -> str:
        return f"<Figure: {self.title}>"

    def save(self, path: str | Path) -> None:
        Path(path).write_text(self.svg, encoding="utf-8")


def _nice_ticks(lo: float, hi: float, target: int = 6, integer: bool = False) -> list[float]:
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / max(target, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = min((s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw), default=10 * mag)
    if integer:
        step = max(1.0, round(step))
    start = math.ceil(lo / step) * step
    ticks, v = [], start
    while v <= hi + step * 1e-9:
        ticks.append(round(v, 10))
        v += step
    return ticks


def _fmt(v: float) -> str:
    if v == 0:
        return "0"
    if abs(v) >= 1000 or abs(v) < 0.01:
        return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.2g}"
    return f"{v:.3g}"


def _frame(width: int, height: int, title: str, body: str) -> str:
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
            f"viewBox='0 0 {width} {height}' role='img' {FONT}><title>{escape(title)}</title>"
            f"<rect width='{width}' height='{height}' fill='white'/>"
            f"<text x='{width / 2}' y='20' text-anchor='middle' font-size='14' font-weight='bold'>{escape(title)}</text>"
            f"{body}</svg>")


def _legend(names: Sequence[str], x: float, y: float) -> str:
    out = []
    for i, name in enumerate(names):
        color = PALETTE[i % len(PALETTE)]
        out.append(f"<rect x='{x}' y='{y + i * 16 - 9}' width='12' height='12' fill='{color}'/>"
                   f"<text x='{x + 17}' y='{y + i * 16 + 1}' font-size='11'>{escape(str(name))}</text>")
    return "".join(out)


def line_chart(
    series: Mapping[str, Sequence[tuple[float, float | None]]],
    title: str,
    xlabel: str = "",
    ylabel: str = "",
    x_format: Callable[[float], str] | None = None,
    width: int = 900,
    height: int = 400,
    hline: float | None = None,
    y_min: float | None = None,
    x_integer_ticks: bool = False,
) -> Figure:
    """Lines over a numeric x axis. Points with y=None break the line (gaps are not bridged)."""
    legend_w = 190 if len(series) > 1 else 0
    left, right, top, bottom = 70, 20 + legend_w, 36, 52
    pts = [(x, y) for s in series.values() for x, y in s if y is not None]
    if not pts:
        return Figure(_frame(width, height, title, ""), title)
    x_lo, x_hi = min(p[0] for p in pts), max(p[0] for p in pts)
    y_lo, y_hi = min(p[1] for p in pts), max(p[1] for p in pts)
    if hline is not None:
        y_lo, y_hi = min(y_lo, hline), max(y_hi, hline)
    if y_min is not None:
        y_lo = min(y_lo, y_min) if y_min < y_lo else y_min
    pad = (y_hi - y_lo) * 0.05 or 1.0
    y_lo, y_hi = y_lo - (0 if y_min is not None else pad), y_hi + pad
    pw, ph = width - left - right, height - top - bottom
    sx = lambda x: left + (x - x_lo) / ((x_hi - x_lo) or 1) * pw
    sy = lambda y: top + ph - (y - y_lo) / ((y_hi - y_lo) or 1) * ph
    body = [f"<rect x='{left}' y='{top}' width='{pw}' height='{ph}' fill='none' stroke='#999'/>"]
    for t in _nice_ticks(y_lo, y_hi):
        y = sy(t)
        body.append(f"<line x1='{left}' x2='{left + pw}' y1='{y:.1f}' y2='{y:.1f}' stroke='#e5e5e5'/>"
                    f"<text x='{left - 6}' y='{y + 4:.1f}' text-anchor='end' font-size='11'>{_fmt(t)}</text>")
    for t in _nice_ticks(x_lo, x_hi, 8, integer=x_integer_ticks):
        x = sx(t)
        label = x_format(t) if x_format else _fmt(t)
        body.append(f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{top}' y2='{top + ph}' stroke='#f0f0f0'/>"
                    f"<text x='{x:.1f}' y='{top + ph + 16}' text-anchor='middle' font-size='11'>{escape(label)}</text>")
    if hline is not None:
        body.append(f"<line x1='{left}' x2='{left + pw}' y1='{sy(hline):.1f}' y2='{sy(hline):.1f}' "
                    f"stroke='#555' stroke-dasharray='4 3'/>")
    for i, (name, data) in enumerate(series.items()):
        color = PALETTE[i % len(PALETTE)]
        path, pen_down = [], False
        for x, y in data:
            if y is None:
                pen_down = False
                continue
            path.append(f"{'L' if pen_down else 'M'}{sx(x):.1f},{sy(y):.1f}")
            pen_down = True
        body.append(f"<path d='{' '.join(path)}' fill='none' stroke='{color}' stroke-width='1.6'/>")
    body.append(f"<text x='{left + pw / 2}' y='{height - 10}' text-anchor='middle' font-size='12'>{escape(xlabel)}</text>")
    body.append(f"<text transform='translate(16,{top + ph / 2}) rotate(-90)' text-anchor='middle' font-size='12'>{escape(ylabel)}</text>")
    if legend_w:
        body.append(_legend(list(series), left + pw + 14, top + 12))
    return Figure(_frame(width, height, title, "".join(body)), title)


def bar_chart(
    labels: Sequence[str],
    values: Sequence[float] | Mapping[str, Sequence[float]],
    title: str,
    xlabel: str = "",
    horizontal: bool = True,
    width: int = 900,
    row_height: int = 20,
    value_labels: bool = True,
) -> Figure:
    """Horizontal (default) or vertical bars. A mapping of name -> values draws grouped bars."""
    groups = dict(values) if isinstance(values, Mapping) else {"": list(values)}
    names = list(groups)
    n, g = len(labels), len(groups)
    vmax = max([v for vals in groups.values() for v in vals if v is not None] + [0]) or 1.0
    vmin = min([v for vals in groups.values() for v in vals if v is not None] + [0])
    if horizontal:
        left = 20 + 7 * max([len(str(l)) for l in labels] + [4])
        left = min(left, 300)
        right = 190 if g > 1 else 70
        top, bottom = 34, 44
        bar_h = max(row_height / g - 2, 5)
        height = top + bottom + n * (bar_h * g + 6)
        pw = width - left - right
        span = (vmax - vmin) or 1.0
        sx = lambda v: left + (v - min(vmin, 0)) / (vmax - min(vmin, 0) or 1) * pw
        body = []
        for t in _nice_ticks(min(vmin, 0), vmax, 6):
            x = sx(t)
            body.append(f"<line x1='{x:.1f}' x2='{x:.1f}' y1='{top}' y2='{height - bottom}' stroke='#e5e5e5'/>"
                        f"<text x='{x:.1f}' y='{height - bottom + 14}' text-anchor='middle' font-size='11'>{_fmt(t)}</text>")
        for i, label in enumerate(labels):
            y0 = top + i * (bar_h * g + 6)
            body.append(f"<text x='{left - 6}' y='{y0 + bar_h * g / 2 + 4:.1f}' text-anchor='end' font-size='11'>{escape(str(label))}</text>")
            for j, name in enumerate(names):
                v = groups[name][i]
                if v is None:
                    continue
                x0, x1 = sx(min(0, v)), sx(max(0, v))
                color = PALETTE[j % len(PALETTE)]
                body.append(f"<rect x='{x0:.1f}' y='{y0 + j * bar_h:.1f}' width='{max(x1 - x0, 0.5):.1f}' height='{bar_h - 1:.1f}' fill='{color}'/>")
                if value_labels and g == 1:
                    body.append(f"<text x='{x1 + 4:.1f}' y='{y0 + j * bar_h + bar_h - 3:.1f}' font-size='10'>{_fmt(v)}</text>")
        body.append(f"<text x='{left + pw / 2}' y='{height - 8}' text-anchor='middle' font-size='12'>{escape(xlabel)}</text>")
        if g > 1:
            body.append(_legend(names, left + pw + 14, top + 12))
        return Figure(_frame(width, int(height), title, "".join(body)), title)
    height, left, right, top, bottom = 380, 60, 20 + (170 if g > 1 else 0), 36, 90
    pw, ph = width - left - right, height - top - bottom
    slot = pw / max(n, 1)
    bar_w = max(slot / g - 3, 3)
    sy = lambda v: top + ph - (v - min(vmin, 0)) / ((vmax - min(vmin, 0)) or 1) * ph
    body = []
    for t in _nice_ticks(min(vmin, 0), vmax, 6):
        y = sy(t)
        body.append(f"<line x1='{left}' x2='{left + pw}' y1='{y:.1f}' y2='{y:.1f}' stroke='#e5e5e5'/>"
                    f"<text x='{left - 6}' y='{y + 4:.1f}' text-anchor='end' font-size='11'>{_fmt(t)}</text>")
    for i, label in enumerate(labels):
        x0 = left + i * slot
        body.append(f"<text transform='translate({x0 + slot / 2:.1f},{top + ph + 10}) rotate(-40)' text-anchor='end' font-size='10'>{escape(str(label))}</text>")
        for j, name in enumerate(names):
            v = groups[name][i]
            if v is None:
                continue
            y0, y1 = sy(max(0, v)), sy(min(0, v))
            body.append(f"<rect x='{x0 + j * bar_w + 1.5:.1f}' y='{y0:.1f}' width='{bar_w:.1f}' height='{max(y1 - y0, 0.5):.1f}' fill='{PALETTE[j % len(PALETTE)]}'/>")
    body.append(f"<text transform='translate(14,{top + ph / 2}) rotate(-90)' text-anchor='middle' font-size='12'>{escape(xlabel)}</text>")
    if g > 1:
        body.append(_legend(names, left + pw + 14, top + 12))
    return Figure(_frame(width, height, title, "".join(body)), title)


def heatmap(
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    matrix: Sequence[Sequence[float | None]],
    title: str,
    cell_text: bool = False,
    vmin: float | None = None,
    vmax: float | None = None,
    cell_w: int = 22,
    cell_h: int = 16,
    color: str = "blue",
    text_format: Callable[[float], str] = _fmt,
) -> Figure:
    """Colour grid. None cells are drawn grey (no data)."""
    flat = [v for row in matrix for v in row if v is not None]
    lo = min(flat) if vmin is None and flat else (vmin or 0.0)
    hi = max(flat) if vmax is None and flat else (vmax or 1.0)
    left = min(20 + 7 * max([len(str(l)) for l in row_labels] + [4]), 280)
    top, bottom, right = 56, 30, 90
    width = left + cell_w * len(col_labels) + right
    height = top + cell_h * len(row_labels) + bottom
    body = []

    def shade(v: float) -> str:
        t = 0.0 if hi == lo else min(max((v - lo) / (hi - lo), 0.0), 1.0)
        if color == "diverging":
            if t < 0.5:
                k = t / 0.5
                r, g, b = 33 + (255 - 33) * k, 102 + (255 - 102) * k, 172 + (255 - 172) * k
            else:
                k = (t - 0.5) / 0.5
                r, g, b = 255 + (178 - 255) * k, 255 + (24 - 255) * k, 255 + (43 - 255) * k
        else:
            r, g, b = 247 - 239 * t, 251 - 203 * t, 255 - 147 * t
        return f"rgb({int(r)},{int(g)},{int(b)})"

    for j, c in enumerate(col_labels):
        x = left + j * cell_w + cell_w / 2
        body.append(f"<text transform='translate({x:.1f},{top - 6}) rotate(-60)' font-size='10'>{escape(str(c))}</text>")
    for i, label in enumerate(row_labels):
        y = top + i * cell_h
        body.append(f"<text x='{left - 5}' y='{y + cell_h - 4}' text-anchor='end' font-size='10'>{escape(str(label))}</text>")
        for j, v in enumerate(matrix[i]):
            fill = "#e8e8e8" if v is None else shade(v)
            body.append(f"<rect x='{left + j * cell_w}' y='{y}' width='{cell_w - 1}' height='{cell_h - 1}' fill='{fill}'/>")
            if cell_text and v is not None:
                body.append(f"<text x='{left + j * cell_w + cell_w / 2 - 0.5:.1f}' y='{y + cell_h - 4}' text-anchor='middle' font-size='9'>{escape(text_format(v))}</text>")
    gx = left + cell_w * len(col_labels) + 14
    for k in range(5):
        t = k / 4
        v = lo + (hi - lo) * t
        body.append(f"<rect x='{gx}' y='{top + k * 14}' width='14' height='14' fill='{shade(v)}'/>"
                    f"<text x='{gx + 19}' y='{top + k * 14 + 11}' font-size='10'>{_fmt(v)}</text>")
    body.append(f"<text x='{gx}' y='{top + 5 * 14 + 14}' font-size='10' fill='#666'>grey: none</text>")
    return Figure(_frame(width, height, title, "".join(body)), title)


def histogram(
    values: Sequence[float],
    title: str,
    xlabel: str = "",
    bins: int = 30,
    log_x: bool = False,
    width: int = 760,
    height: int = 340,
) -> Figure:
    vals = [math.log10(v) for v in values if v > 0] if log_x else list(values)
    if not vals:
        return Figure(_frame(width, height, title, ""), title)
    lo, hi = min(vals), max(vals)
    step = (hi - lo) / bins or 1.0
    counts = [0] * bins
    for v in vals:
        counts[min(int((v - lo) / step), bins - 1)] += 1
    left, right, top, bottom = 60, 20, 36, 50
    pw, ph = width - left - right, height - top - bottom
    cmax = max(counts)
    body = []
    for t in _nice_ticks(0, cmax, 5):
        y = top + ph - t / cmax * ph
        body.append(f"<line x1='{left}' x2='{left + pw}' y1='{y:.1f}' y2='{y:.1f}' stroke='#e5e5e5'/>"
                    f"<text x='{left - 6}' y='{y + 4:.1f}' text-anchor='end' font-size='11'>{_fmt(t)}</text>")
    bw = pw / bins
    for i, c in enumerate(counts):
        h = c / cmax * ph
        body.append(f"<rect x='{left + i * bw:.1f}' y='{top + ph - h:.1f}' width='{bw - 1:.1f}' height='{h:.1f}' fill='{PALETTE[0]}'/>")
    for t in _nice_ticks(lo, hi, 7):
        x = left + (t - lo) / ((hi - lo) or 1) * pw
        label = _fmt(10 ** t) if log_x else _fmt(t)
        body.append(f"<text x='{x:.1f}' y='{top + ph + 16}' text-anchor='middle' font-size='11'>{escape(label)}</text>")
    body.append(f"<text x='{left + pw / 2}' y='{height - 8}' text-anchor='middle' font-size='12'>{escape(xlabel)}</text>")
    body.append(f"<text transform='translate(14,{top + ph / 2}) rotate(-90)' text-anchor='middle' font-size='12'>count</text>")
    return Figure(_frame(width, height, title, "".join(body)), title)
