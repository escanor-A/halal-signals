# -*- coding: utf-8 -*-
"""Walk-forward evaluation with purge and embargo, and a logistic baseline.

Rules, from docs/ML-PLAN.md:

* no shuffling: folds are contiguous blocks in time;
* **purge** = the label horizon. A training row whose label reaches into the
  test block is dropped;
* **embargo** = a few rows at the start of each test block, because features use
  trailing windows that overlap the training block;
* the test block is never used to choose anything;
* every result is printed per fold, with the baselines beside it.

The model is logistic regression, written here with numpy so the project keeps
its "standard library plus numpy" footprint. It is deliberately the simplest
model that can show whether there is signal at all.
"""
from __future__ import annotations

import math

import numpy as np


def _standardise(train_x: np.ndarray, test_x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mean = train_x.mean(axis=0)
    std = train_x.std(axis=0)
    std[std == 0] = 1.0
    return (train_x - mean) / std, (test_x - mean) / std


def fit_logistic(x: np.ndarray, y: np.ndarray, l2: float = 1.0, lr: float = 0.05, epochs: int = 800) -> np.ndarray:
    weights = np.zeros(x.shape[1] + 1)  # last element is the intercept
    design = np.hstack([x, np.ones((x.shape[0], 1))])
    for _ in range(epochs):
        logits = design @ weights
        preds = 1.0 / (1.0 + np.exp(-np.clip(logits, -30, 30)))
        gradient = design.T @ (preds - y) / len(y)
        gradient[:-1] += l2 * weights[:-1] / len(y)
        weights -= lr * gradient
    return weights


def predict(weights: np.ndarray, x: np.ndarray) -> np.ndarray:
    design = np.hstack([x, np.ones((x.shape[0], 1))])
    logits = design @ weights
    return 1.0 / (1.0 + np.exp(-np.clip(logits, -30, 30)))


def auc(y: list[int], scores: list[float]) -> float | None:
    """Rank-based AUC (Mann-Whitney). None when a class is missing."""
    positives = [s for s, label in zip(scores, y) if label == 1]
    negatives = [s for s, label in zip(scores, y) if label == 0]
    if not positives or not negatives:
        return None
    total = 0.0
    for p in positives:
        for n in negatives:
            total += 1.0 if p > n else (0.5 if p == n else 0.0)
    return total / (len(positives) * len(negatives))


def brier(y: list[int], scores: list[float]) -> float | None:
    if not y:
        return None
    return sum((s - label) ** 2 for s, label in zip(scores, y)) / len(y)


def walk_forward(
    X: list[list[float]],
    y: list[int],
    forward_returns: list[float],
    dates: list[str],
    n_folds: int = 5,
    horizon: int = 20,
    embargo: int = 5,
    l2: float = 1.0,
    names: list[str] | None = None,
) -> dict:
    """Purged, embargoed, forward-only walk-forward evaluation."""
    n = len(X)
    if n < 400:
        return {"status": "not enough rows", "detail": f"{n} rows; need at least 400", "folds": []}

    design = np.asarray(X, dtype=float)
    labels = np.asarray(y, dtype=float)
    fwd = np.asarray(forward_returns, dtype=float)

    block = n // (n_folds + 1)
    folds = []
    for k in range(1, n_folds + 1):
        train_end = k * block - horizon  # purge: labels must not reach the test block
        test_start = k * block + embargo
        test_end = min(n, (k + 1) * block)
        if train_end < 200 or test_start >= test_end:
            continue
        train_x, test_x = design[:train_end], design[test_start:test_end]
        train_y, test_y = labels[:train_end], labels[test_start:test_end]
        if len(set(train_y)) < 2 or len(set(test_y)) < 2:
            continue
        scaled_train, scaled_test = _standardise(train_x, test_x)
        weights = fit_logistic(scaled_train, train_y, l2=l2)
        probs = predict(weights, scaled_test).tolist()
        test_returns = fwd[test_start:test_end].tolist()

        # top decile of scores: the only part a strategy would act on
        order = sorted(range(len(probs)), key=lambda i: -probs[i])
        top_n = max(1, len(order) // 10)
        top_returns = [test_returns[i] for i in order[:top_n]]

        # Trend baseline on the same test block: hold only on days the price was
        # above its 200-day average. Without it, "the model beat the average day"
        # says nothing, because a simple trend filter can do that too.
        sma_return = None
        sma_share = None
        if names and "above_sma200" in names:
            col = names.index("above_sma200")
            mask = [i for i in range(len(test_returns)) if design[test_start + i, col] > 0.5]
            sma_share = len(mask) / len(test_returns) if test_returns else None
            if mask:
                sma_return = float(np.mean([test_returns[i] for i in mask]))

        folds.append(
            {
                "fold": k,
                "sma200_return": sma_return,
                "sma200_share": sma_share,
                "train_rows": int(train_end),
                "test_rows": int(test_end - test_start),
                "test_start": dates[test_start],
                "test_end": dates[test_end - 1],
                "auc": auc(test_y.tolist(), probs),
                "brier": brier(test_y.tolist(), probs),
                "base_rate_test": float(test_y.mean()),
                "predicted_mean": float(np.mean(probs)),
                "top_decile_precision": float(np.mean([test_y[i] for i in order[:top_n]])),
                "top_decile_return": float(np.mean(top_returns)),
                "unconditional_return": float(np.mean(test_returns)),
                "weights": dict(zip([f"w{i}" for i in range(design.shape[1])], weights[:-1].tolist())),
                "intercept": float(weights[-1]),
            }
        )

    if not folds:
        return {"status": "no usable folds", "folds": []}

    aucs = [f["auc"] for f in folds if f["auc"] is not None]
    median_auc = sorted(aucs)[len(aucs) // 2] if aucs else None
    mean_top = sum(f["top_decile_return"] for f in folds) / len(folds)
    mean_uncond = sum(f["unconditional_return"] for f in folds) / len(folds)
    sma_returns = [f["sma200_return"] for f in folds if f.get("sma200_return") is not None]
    mean_sma = (sum(sma_returns) / len(sma_returns)) if sma_returns else None
    beats_baseline = mean_top > mean_uncond

    if median_auc is None:
        verdict = "not measurable"
    elif median_auc <= 0.55:
        verdict = "no skill measured"
    elif not beats_baseline:
        verdict = "rank skill but no return edge"
    else:
        verdict = "skill measured"

    return {
        "status": "ok",
        "folds": folds,
        "median_auc": median_auc,
        "mean_top_decile_return": mean_top,
        "mean_unconditional_return": mean_uncond,
        "mean_sma200_return": mean_sma,
        "beats_unconditional": beats_baseline,
        "verdict": verdict,
        "rule": (
            "Skill requires the median out-of-sample AUC to exceed 0.55 AND the top-decile mean return to "
            "beat the unconditional mean return in the same blocks. The unconditional return is the "
            "always-up baseline (hold every day); the SMA200 baseline holds only above the 200-day average "
            "and is printed next to it, because a trend filter can beat the average day on its own."
        ),
        "caveats": [
            f"{len(folds)} folds, purge {horizon} rows (the label horizon), embargo {embargo} rows.",
            ("Price and volume features only: no filing, news or fundamental features until the snapshot store exists."
             if not names or "has_report" not in names else
             "Features come from the snapshot store as-of each day; a symbol with no report yet is flagged, not filled."),
            "AUC above 0.55 is a weak bar on purpose. A stronger claim needs more folds and more symbols.",
            "The model does not place orders. A score is a probability, not a recommendation.",
        ],
    }
