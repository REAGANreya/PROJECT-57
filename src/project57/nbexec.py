"""Execute a notebook's code cells in order and store their outputs in the .ipynb file.

This is a small stand-in for `jupyter nbconvert --execute`, for environments without a
Jupyter installation. It follows the Jupyter display protocol closely enough for this
project's notebooks: the value of a cell's last expression is displayed, `display()` is
available, and objects with `_repr_html_` or `_repr_svg_` are stored as rich output.
It does not support magics, widgets or interactive input.

    python -m project57.nbexec notebooks/01_exploratory_data_analysis.ipynb [more.ipynb ...]

Cells run with the repository root as working directory, in one shared namespace, from a
fresh interpreter state each time. A failing cell stops the run and is reported.
"""

from __future__ import annotations

import ast
import builtins
import contextlib
import io
import json
import os
import sys
import time
import traceback
from pathlib import Path
from typing import Any


class NotebookError(RuntimeError):
    """A code cell raised an exception."""


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def _rich(obj: Any) -> dict[str, Any]:
    data: dict[str, Any] = {"text/plain": _lines(repr(obj))}
    for method, mime in (("_repr_html_", "text/html"), ("_repr_svg_", "image/svg+xml")):
        fn = getattr(obj, method, None)
        if callable(fn):
            rendered = fn()
            if rendered:
                data[mime] = _lines(rendered)
    return data


def _run_cell(source: str, namespace: dict[str, Any], count: int, shown: list[dict]) -> list[dict]:
    outputs: list[dict] = []
    stdout, stderr = io.StringIO(), io.StringIO()
    tree = ast.parse(source, "<cell>")
    last_expr = None
    if tree.body and isinstance(tree.body[-1], ast.Expr) and not source.rstrip().endswith(";"):
        last_expr = ast.Expression(tree.body.pop().value)
    result = None
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exec(compile(tree, "<cell>", "exec"), namespace)
            if last_expr is not None:
                result = eval(compile(last_expr, "<cell>", "eval"), namespace)
    except Exception as exc:  # noqa: BLE001 - reported with the cell number
        raise NotebookError(f"cell failed: {type(exc).__name__}: {exc}\n{traceback.format_exc()}") from exc
    if stdout.getvalue():
        outputs.append({"output_type": "stream", "name": "stdout", "text": _lines(stdout.getvalue())})
    if stderr.getvalue():
        outputs.append({"output_type": "stream", "name": "stderr", "text": _lines(stderr.getvalue())})
    for obj in shown:
        outputs.append({"output_type": "display_data", "data": _rich(obj), "metadata": {}})
    shown.clear()
    if result is not None:
        outputs.append({"output_type": "execute_result", "execution_count": count,
                        "data": _rich(result), "metadata": {}})
    return outputs


def execute_notebook(path: str | Path, cwd: str | Path) -> dict[str, Any]:
    path = Path(path)
    nb = json.loads(path.read_text(encoding="utf-8"))
    shown: list[dict] = []
    namespace: dict[str, Any] = {"__name__": "__main__"}
    previous = {name: getattr(builtins, name, None) for name in ("display",)}
    builtins.display = lambda *objs: shown.extend(objs)  # type: ignore[attr-defined]
    old_cwd, old_path = os.getcwd(), list(sys.path)
    os.chdir(cwd)
    count = 0
    started = time.time()
    try:
        for index, cell in enumerate(nb["cells"]):
            if cell["cell_type"] != "code":
                continue
            source = "".join(cell["source"])
            count += 1
            if not source.strip():
                cell["outputs"], cell["execution_count"] = [], None
                continue
            try:
                cell["outputs"] = _run_cell(source, namespace, count, shown)
            except NotebookError as exc:
                raise NotebookError(f"{path.name}, cell {index}: {exc}") from None
            cell["execution_count"] = count
    finally:
        os.chdir(old_cwd)
        sys.path[:] = old_path
        if previous["display"] is None:
            del builtins.display  # type: ignore[attr-defined]
        else:
            builtins.display = previous["display"]  # type: ignore[attr-defined]
    nb["metadata"].setdefault("project57", {})["executed_with"] = "project57.nbexec"
    nb["metadata"]["project57"]["execution_seconds"] = round(time.time() - started, 1)
    path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return nb


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(__doc__)
        return 2
    root = Path(__file__).resolve().parents[2]
    for name in args:
        nb = execute_notebook(name, root)
        print(f"executed {name}: {sum(1 for c in nb['cells'] if c['cell_type'] == 'code')} code cells, "
              f"{nb['metadata']['project57']['execution_seconds']} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
