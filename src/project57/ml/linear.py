"""Linear models in pure Python: ridge, ordinary least squares (tiny ridge) and lasso.

All models standardise features with statistics computed on the training data only,
centre the target, and solve on the standardised problem. Coefficients are reported on the
standardised scale (comparable across features).
"""

from __future__ import annotations

import math
from operator import mul
from typing import Sequence


class StandardScaler:
    def fit(self, columns: list[list[float]]) -> "StandardScaler":
        self.mean_, self.scale_ = [], []
        for col in columns:
            n = len(col)
            m = sum(col) / n
            var = sum((v - m) ** 2 for v in col) / n
            self.mean_.append(m)
            self.scale_.append(math.sqrt(var) if var > 1e-18 else 1.0)
        return self

    def transform_columns(self, columns: list[list[float]]) -> list[list[float]]:
        return [[(v - m) / s for v in col] for col, m, s in zip(columns, self.mean_, self.scale_)]

    def transform_row(self, row: Sequence[float]) -> list[float]:
        return [(v - m) / s for v, m, s in zip(row, self.mean_, self.scale_)]


def _gram(columns: list[list[float]], y: list[float]) -> tuple[list[list[float]], list[float]]:
    p = len(columns)
    gram = [[0.0] * p for _ in range(p)]
    for a in range(p):
        for b in range(a, p):
            gram[a][b] = gram[b][a] = sum(map(mul, columns[a], columns[b]))
    xty = [sum(map(mul, columns[a], y)) for a in range(p)]
    return gram, xty


def _solve_spd(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    """Cholesky solve of a symmetric positive-definite system."""
    n = len(matrix)
    lower = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = matrix[i][j] - sum(lower[i][k] * lower[j][k] for k in range(j))
            if i == j:
                if s <= 0:
                    raise ValueError("matrix is not positive definite")
                lower[i][j] = math.sqrt(s)
            else:
                lower[i][j] = s / lower[j][j]
    z = [0.0] * n
    for i in range(n):
        z[i] = (rhs[i] - sum(lower[i][k] * z[k] for k in range(i))) / lower[i][i]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (z[i] - sum(lower[k][i] * x[k] for k in range(i + 1, n))) / lower[i][i]
    return x


class RidgeRegression:
    """Minimises ||y - Xw||^2 / n + alpha * ||w||^2 on standardised features."""

    def __init__(self, alpha: float = 1.0):
        self.alpha = alpha

    def fit(self, X: list[list[float]], y: list[float]) -> "RidgeRegression":
        n, p = len(X), len(X[0])
        raw_cols = [[row[j] for row in X] for j in range(p)]
        self.scaler_ = StandardScaler().fit(raw_cols)
        cols = self.scaler_.transform_columns(raw_cols)
        self.intercept_ = sum(y) / n
        yc = [v - self.intercept_ for v in y]
        gram, xty = _gram(cols, yc)
        for j in range(p):
            gram[j][j] += self.alpha * n
        self.coef_ = _solve_spd(gram, xty)
        return self

    def predict(self, X: list[list[float]]) -> list[float]:
        w, b = self.coef_, self.intercept_
        out = []
        for row in X:
            z = self.scaler_.transform_row(row)
            out.append(b + sum(wi * zi for wi, zi in zip(w, z)))
        return out


class LinearRegression(RidgeRegression):
    """Ordinary least squares. A negligible ridge term (1e-8) keeps the system solvable
    when columns are collinear, as the commodity indicators are with the intercept."""

    def __init__(self):
        super().__init__(alpha=1e-8)


class Lasso:
    """Coordinate descent for (1/2n)||y - Xw||^2 + alpha * ||w||_1 on standardised features."""

    def __init__(self, alpha: float = 0.001, max_iter: int = 2000, tol: float = 1e-7):
        self.alpha, self.max_iter, self.tol = alpha, max_iter, tol

    def fit(self, X: list[list[float]], y: list[float]) -> "Lasso":
        n, p = len(X), len(X[0])
        raw_cols = [[row[j] for row in X] for j in range(p)]
        self.scaler_ = StandardScaler().fit(raw_cols)
        cols = self.scaler_.transform_columns(raw_cols)
        self.intercept_ = sum(y) / n
        yc = [v - self.intercept_ for v in y]
        gram, xty = _gram(cols, yc)
        g = [[v / n for v in row] for row in gram]
        c = [v / n for v in xty]
        w = [0.0] * p
        for sweep in range(self.max_iter):
            largest = 0.0
            for j in range(p):
                if g[j][j] <= 1e-12:
                    continue
                rho = c[j] - sum(g[j][k] * w[k] for k in range(p) if k != j and w[k] != 0.0)
                new = math.copysign(max(abs(rho) - self.alpha, 0.0), rho) / g[j][j]
                largest = max(largest, abs(new - w[j]))
                w[j] = new
            if largest < self.tol:
                break
        self.n_iter_ = sweep + 1
        self.coef_ = w
        return self

    def predict(self, X: list[list[float]]) -> list[float]:
        w, b = self.coef_, self.intercept_
        nz = [(j, wj) for j, wj in enumerate(w) if wj != 0.0]
        out = []
        for row in X:
            z = self.scaler_.transform_row(row)
            out.append(b + sum(wj * z[j] for j, wj in nz))
        return out
