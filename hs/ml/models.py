# -*- coding: utf-8 -*-
"""Two models on purpose, so a result can be compared instead of trusted.

`logistic` is the linear model already used by the single-symbol report.
`gbm` is a small gradient-boosted tree ensemble (depth 2 stumps by default),
written here in numpy because no scikit-learn is available in this project and
adding a dependency for one experiment is not worth it.

Both take the same design matrix and produce a probability. Neither is tuned on
the test block: the walk-forward in hs/ml/compare.py fits on the past and scores
the future, and the hyper-parameters below are fixed in advance, not chosen by
looking at the out-of-sample numbers.

The tree learner is deterministic: candidate splits are the quartiles of each
feature, so there is no random seed to chase and two runs agree exactly.
"""
from __future__ import annotations

import math

import numpy as np


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def fit_logistic(x: np.ndarray, y: np.ndarray, l2: float = 1.0, lr: float = 0.05,
                 epochs: int = 800) -> np.ndarray:
    n, d = x.shape
    weights = np.zeros(d + 1)
    design = np.hstack([x, np.ones((n, 1))])
    for _ in range(epochs):
        prob = _sigmoid(design @ weights)
        grad = design.T @ (prob - y) / n
        grad[:-1] += l2 * weights[:-1] / n
        weights -= lr * grad
    return weights


def predict_logistic(weights: np.ndarray, x: np.ndarray) -> np.ndarray:
    design = np.hstack([x, np.ones((len(x), 1))])
    return _sigmoid(design @ weights)


def _best_split(x: np.ndarray, grad: np.ndarray, min_leaf: int):
    """Split that reduces the squared error of the gradient the most."""
    n, d = x.shape
    best = (None, None, float("inf"))
    for j in range(d):
        column = x[:, j]
        for threshold in np.unique(np.quantile(column, [0.25, 0.5, 0.75])):
            left = column <= threshold
            nl = int(left.sum())
            if nl < min_leaf or n - nl < min_leaf:
                continue
            gl, gr = grad[left], grad[~left]
            sse = float(((gl - gl.mean()) ** 2).sum() + ((gr - gr.mean()) ** 2).sum())
            if sse < best[2]:
                best = (j, float(threshold), sse)
    return best


def _fit_tree(x: np.ndarray, grad: np.ndarray, depth: int, min_leaf: int) -> dict:
    node = {"leaf": float(grad.mean())}
    if depth <= 0 or len(grad) < 2 * min_leaf:
        return node
    j, threshold, _ = _best_split(x, grad, min_leaf)
    if j is None:
        return node
    left = x[:, j] <= threshold
    return {
        "j": j,
        "t": threshold,
        "left": _fit_tree(x[left], grad[left], depth - 1, min_leaf),
        "right": _fit_tree(x[~left], grad[~left], depth - 1, min_leaf),
    }


def _tree_predict(node: dict, x: np.ndarray) -> np.ndarray:
    out = np.empty(len(x))
    stack = [(node, np.arange(len(x)))]
    while stack:
        current, index = stack.pop()
        if "leaf" in current:
            out[index] = current["leaf"]
            continue
        mask = x[index, current["j"]] <= current["t"]
        stack.append((current["left"], index[mask]))
        stack.append((current["right"], index[~mask]))
    return out


def fit_gbm(x: np.ndarray, y: np.ndarray, n_trees: int = 80, depth: int = 2,
            lr: float = 0.08, min_leaf: int = 20) -> dict:
    base_rate = float(np.clip(y.mean(), 1e-3, 1 - 1e-3))
    base = math.log(base_rate / (1 - base_rate))
    score = np.full(len(y), base)
    trees = []
    for _ in range(n_trees):
        residual = y - _sigmoid(score)
        tree = _fit_tree(x, residual, depth, min_leaf)
        score = score + lr * _tree_predict(tree, x)
        trees.append(tree)
    return {"base": base, "trees": trees, "lr": lr}


def predict_gbm(model: dict, x: np.ndarray) -> np.ndarray:
    score = np.full(len(x), model["base"])
    for tree in model["trees"]:
        score = score + model["lr"] * _tree_predict(tree, x)
    return _sigmoid(score)


MODELS = {
    "logistic": (lambda x, y: fit_logistic(x, y), predict_logistic),
    "gbm": (lambda x, y: fit_gbm(x, y), predict_gbm),
}
