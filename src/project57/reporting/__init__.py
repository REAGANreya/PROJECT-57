"""Dependency-free tables and SVG charts for notebooks and reports."""

from .svgplot import Figure, bar_chart, heatmap, histogram, line_chart
from .tables import Table

__all__ = ["Figure", "Table", "bar_chart", "heatmap", "histogram", "line_chart"]
