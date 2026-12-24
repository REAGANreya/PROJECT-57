"""Small table object that renders as text (terminals) and HTML (Jupyter)."""

from __future__ import annotations

from html import escape
from typing import Any, Callable, Iterable, Sequence


def _format(value: Any, digits: int) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.{digits}f}"
    return str(value)


class Table:
    """Rows are dicts. `formats` maps a column to a format string ('{:.1%}') or a callable."""

    def __init__(
        self,
        rows: Iterable[dict],
        columns: Sequence[str] | None = None,
        title: str | None = None,
        max_rows: int | None = 60,
        digits: int = 2,
        formats: dict[str, str | Callable[[Any], str]] | None = None,
    ):
        self.rows = list(rows)
        self.columns = list(columns) if columns else (list(self.rows[0]) if self.rows else [])
        self.title = title
        self.max_rows = max_rows
        self.digits = digits
        self.formats = formats or {}

    def _cell(self, column: str, value: Any) -> str:
        fmt = self.formats.get(column)
        if fmt is not None and value is not None:
            return fmt(value) if callable(fmt) else fmt.format(value)
        return _format(value, self.digits)

    def _shown(self) -> list[dict]:
        return self.rows if self.max_rows is None else self.rows[: self.max_rows]

    def __len__(self) -> int:
        return len(self.rows)

    def __repr__(self) -> str:
        body = [[self._cell(c, r.get(c)) for c in self.columns] for r in self._shown()]
        widths = [max([len(c)] + [len(row[i]) for row in body]) for i, c in enumerate(self.columns)]
        lines = []
        if self.title:
            lines.append(self.title)
        lines.append("  ".join(c.ljust(w) for c, w in zip(self.columns, widths)))
        lines.append("  ".join("-" * w for w in widths))
        for row in body:
            lines.append("  ".join(v.rjust(w) if v.replace(",", "").replace(".", "").replace("-", "").replace("%", "").isdigit() else v.ljust(w)
                                   for v, w in zip(row, widths)))
        if self.max_rows is not None and len(self.rows) > self.max_rows:
            lines.append(f"... {len(self.rows) - self.max_rows} more rows")
        return "\n".join(lines)

    def _repr_html_(self) -> str:
        parts = ["<table>"]
        if self.title:
            parts.append(f"<caption style='text-align:left;font-weight:bold'>{escape(self.title)}</caption>")
        parts.append("<thead><tr>" + "".join(f"<th>{escape(c)}</th>" for c in self.columns) + "</tr></thead><tbody>")
        for r in self._shown():
            cells = "".join(f"<td style='text-align:right'>{escape(self._cell(c, r.get(c)))}</td>" for c in self.columns)
            parts.append(f"<tr>{cells}</tr>")
        parts.append("</tbody></table>")
        if self.max_rows is not None and len(self.rows) > self.max_rows:
            parts.append(f"<p><em>{len(self.rows) - self.max_rows} more rows not shown</em></p>")
        return "".join(parts)
