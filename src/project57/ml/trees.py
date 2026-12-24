"""Histogram-based regression trees and tree ensembles in pure Python.

* `DecisionTreeRegressor`, `RandomForestRegressor`, `ExtraTreesRegressor`,
  `GradientBoostingRegressor` (least-squares boosting).
* Features are quantised into at most `max_bins` bins using edges fitted on the TRAINING
  data only. Splits are chosen on the binned training data; prediction uses raw feature
  values compared with the stored thresholds, so no binning is needed at prediction time.
* Boosting uses histogram split search, which makes it a histogram-based gradient
  boosting model in design. It is not claimed to equal scikit-learn's implementation.
"""

from __future__ import annotations

import random
from bisect import bisect_left
from multiprocessing import get_context
from typing import Sequence


class Binner:
    def __init__(self, max_bins: int = 32):
        self.max_bins = max_bins

    def fit(self, columns: list[list[float]]) -> "Binner":
        self.edges_: list[list[float]] = []
        for col in columns:
            unique = sorted(set(col))
            if len(unique) <= self.max_bins:
                edges = unique[:-1]
            else:
                ordered = sorted(col)
                n = len(ordered)
                edges = sorted({ordered[q * n // self.max_bins] for q in range(1, self.max_bins)})
                if edges and edges[-1] >= unique[-1]:
                    edges.pop()
            self.edges_.append(edges)
        return self

    def transform_columns(self, columns: list[list[float]]) -> list[bytearray]:
        return [bytearray(bisect_left(edges, v) for v in col) for col, edges in zip(columns, self.edges_)]


class _Tree:
    """Array-based tree. `feature[i] < 0` marks a leaf."""

    def __init__(self):
        self.feature: list[int] = []
        self.threshold: list[float] = []
        self.left: list[int] = []
        self.right: list[int] = []
        self.value: list[float] = []

    def _add(self, value: float) -> int:
        self.feature.append(-1)
        self.threshold.append(0.0)
        self.left.append(-1)
        self.right.append(-1)
        self.value.append(value)
        return len(self.value) - 1

    def predict_row(self, row: Sequence[float]) -> float:
        node = 0
        feature, threshold, left, right = self.feature, self.threshold, self.left, self.right
        while feature[node] >= 0:
            node = left[node] if row[feature[node]] <= threshold[node] else right[node]
        return self.value[node]


def _grow(
    bins: list[bytearray],
    edges: list[list[float]],
    y: list[float],
    idx: list[int],
    max_depth: int,
    min_leaf: int,
    features_per_split: int | None,
    rng: random.Random,
    random_splits: bool,
    importances: list[float],
    allowed_features: list[int] | None = None,
) -> _Tree:
    tree = _Tree()
    n_features = len(bins)
    pool = allowed_features if allowed_features is not None else list(range(n_features))
    total = sum(y[i] for i in idx)
    root = tree._add(total / len(idx))
    stack = [(root, idx, total, 0)]
    while stack:
        node, rows, s_total, depth = stack.pop()
        n = len(rows)
        if depth >= max_depth or n < 2 * min_leaf:
            continue
        candidates = pool if features_per_split is None or features_per_split >= len(pool) \
            else rng.sample(pool, features_per_split)
        parent_score = s_total * s_total / n
        best_gain, best_f, best_b = 1e-12, -1, -1
        for f in candidates:
            col = bins[f]
            nb = len(edges[f]) + 1
            if nb < 2:
                continue
            sums = [0.0] * nb
            counts = [0] * nb
            for i in rows:
                b = col[i]
                sums[b] += y[i]
                counts[b] += 1
            if random_splits:
                present = [b for b in range(nb) if counts[b]]
                if len(present) < 2:
                    continue
                b = rng.randrange(present[0], present[-1])
                nl = sum(counts[: b + 1])
                nr = n - nl
                if nl < min_leaf or nr < min_leaf:
                    continue
                sl = sum(sums[: b + 1])
                gain = sl * sl / nl + (s_total - sl) ** 2 / nr - parent_score
                if gain > best_gain:
                    best_gain, best_f, best_b = gain, f, b
            else:
                sl, nl = 0.0, 0
                for b in range(nb - 1):
                    sl += sums[b]
                    nl += counts[b]
                    if nl < min_leaf:
                        continue
                    nr = n - nl
                    if nr < min_leaf:
                        break
                    gain = sl * sl / nl + (s_total - sl) ** 2 / nr - parent_score
                    if gain > best_gain:
                        best_gain, best_f, best_b = gain, f, b
        if best_f < 0:
            continue
        col = bins[best_f]
        left_rows = [i for i in rows if col[i] <= best_b]
        right_rows = [i for i in rows if col[i] > best_b]
        s_left = sum(y[i] for i in left_rows)
        left = tree._add(s_left / len(left_rows))
        right = tree._add((s_total - s_left) / len(right_rows))
        tree.feature[node], tree.threshold[node] = best_f, edges[best_f][best_b]
        tree.left[node], tree.right[node] = left, right
        importances[best_f] += best_gain
        stack.append((left, left_rows, s_left, depth + 1))
        stack.append((right, right_rows, s_total - s_left, depth + 1))
    return tree


def _columns(X: list[list[float]]) -> list[list[float]]:
    return [list(col) for col in zip(*X)]


def _resolve_max_features(spec: float | int | None, n_features: int) -> int | None:
    if spec is None:
        return None
    if isinstance(spec, float) and spec <= 1.0:
        return max(1, int(round(spec * n_features)))
    return max(1, min(int(spec), n_features))


class DecisionTreeRegressor:
    def __init__(self, max_depth: int = 6, min_samples_leaf: int = 30, max_bins: int = 32, random_state: int = 0):
        self.max_depth, self.min_samples_leaf, self.max_bins = max_depth, min_samples_leaf, max_bins
        self.random_state = random_state

    def fit(self, X: list[list[float]], y: list[float]) -> "DecisionTreeRegressor":
        cols = _columns(X)
        self.binner_ = Binner(self.max_bins).fit(cols)
        bins = self.binner_.transform_columns(cols)
        self.feature_importances_ = [0.0] * len(cols)
        self.tree_ = _grow(bins, self.binner_.edges_, y, list(range(len(y))), self.max_depth,
                           self.min_samples_leaf, None, random.Random(self.random_state), False,
                           self.feature_importances_)
        return self

    def predict(self, X: list[list[float]]) -> list[float]:
        return [self.tree_.predict_row(row) for row in X]


# Shared state for forked worker processes (set by the parent before the pool is created).
_SHARED: dict = {}


def _forest_worker(seed: int) -> tuple[_Tree, list[float]]:
    s = _SHARED
    rng = random.Random(seed)
    n = len(s["y"])
    rows = [rng.randrange(n) for _ in range(n)] if s["bootstrap"] else list(range(n))
    importances = [0.0] * len(s["bins"])
    tree = _grow(s["bins"], s["edges"], s["y"], rows, s["max_depth"], s["min_leaf"], s["mf"], rng,
                 s["random_splits"], importances)
    return tree, importances


class _Forest:
    bootstrap = True
    random_splits = False

    def __init__(self, n_estimators: int = 60, max_depth: int = 12, min_samples_leaf: int = 20,
                 max_features: float | int | None = 0.33, max_bins: int = 32, n_jobs: int = 1,
                 random_state: int = 0):
        self.n_estimators, self.max_depth, self.min_samples_leaf = n_estimators, max_depth, min_samples_leaf
        self.max_features, self.max_bins, self.n_jobs, self.random_state = max_features, max_bins, n_jobs, random_state

    def fit(self, X: list[list[float]], y: list[float]) -> "_Forest":
        cols = _columns(X)
        self.binner_ = Binner(self.max_bins).fit(cols)
        _SHARED.clear()
        _SHARED.update(bins=self.binner_.transform_columns(cols), edges=self.binner_.edges_, y=y,
                       max_depth=self.max_depth, min_leaf=self.min_samples_leaf,
                       mf=_resolve_max_features(self.max_features, len(cols)),
                       bootstrap=self.bootstrap, random_splits=self.random_splits)
        seeds = [self.random_state * 100003 + i for i in range(self.n_estimators)]
        if self.n_jobs > 1:
            with get_context("fork").Pool(self.n_jobs) as pool:
                results = pool.map(_forest_worker, seeds)
        else:
            results = [_forest_worker(s) for s in seeds]
        _SHARED.clear()
        self.trees_ = [t for t, _ in results]
        total = [sum(imp[j] for _, imp in results) for j in range(len(cols))]
        norm = sum(total) or 1.0
        self.feature_importances_ = [v / norm for v in total]
        return self

    def predict(self, X: list[list[float]]) -> list[float]:
        trees = self.trees_
        k = len(trees)
        return [sum(t.predict_row(row) for t in trees) / k for row in X]


class RandomForestRegressor(_Forest):
    """Bootstrap samples, best split among a random subset of features at every node."""
    bootstrap, random_splits = True, False


class ExtraTreesRegressor(_Forest):
    """No bootstrap; split points are drawn at random (extremely randomised trees)."""
    bootstrap, random_splits = False, True


class GradientBoostingRegressor:
    """Least-squares gradient boosting with shallow histogram trees, shrinkage, row and column
    subsampling. Initial prediction is the training mean."""

    def __init__(self, n_estimators: int = 100, learning_rate: float = 0.08, max_depth: int = 4,
                 min_samples_leaf: int = 40, subsample: float = 0.7, colsample: float = 0.6,
                 max_bins: int = 32, random_state: int = 0):
        self.n_estimators, self.learning_rate, self.max_depth = n_estimators, learning_rate, max_depth
        self.min_samples_leaf, self.subsample, self.colsample = min_samples_leaf, subsample, colsample
        self.max_bins, self.random_state = max_bins, random_state

    def fit(self, X: list[list[float]], y: list[float]) -> "GradientBoostingRegressor":
        rng = random.Random(self.random_state)
        cols = _columns(X)
        self.binner_ = Binner(self.max_bins).fit(cols)
        bins = self.binner_.transform_columns(cols)
        n, p = len(y), len(cols)
        self.init_ = sum(y) / n
        pred = [self.init_] * n
        self.trees_: list[_Tree] = []
        importances = [0.0] * p
        n_cols = max(1, int(round(self.colsample * p)))
        n_rows = max(2 * self.min_samples_leaf, int(self.subsample * n))
        for _ in range(self.n_estimators):
            residual = [a - b for a, b in zip(y, pred)]
            rows = rng.sample(range(n), n_rows)
            allowed = rng.sample(range(p), n_cols)
            tree = _grow(bins, self.binner_.edges_, residual, rows, self.max_depth, self.min_samples_leaf,
                         None, rng, False, importances, allowed_features=allowed)
            self.trees_.append(tree)
            # update predictions for all training rows using the tree on raw values
            for i in range(n):
                pred[i] += self.learning_rate * tree.predict_row(X[i])
        total = sum(importances) or 1.0
        self.feature_importances_ = [v / total for v in importances]
        return self

    def predict(self, X: list[list[float]]) -> list[float]:
        lr, trees = self.learning_rate, self.trees_
        return [self.init_ + lr * sum(t.predict_row(row) for t in trees) for row in X]
