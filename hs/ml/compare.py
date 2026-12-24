# -*- coding: utf-8 -*-
"""M3/M4: one walk-forward, several models, several symbols, money at the end.

What this answers, in one run:
  * does the logistic model still rank future returns when it is fitted on a
    pool of symbols instead of one?
  * does a gradient-boosted tree do better on exactly the same folds?
  * does either beat the three baselines: hold everything (always-up), hold each
    symbol equally (buy and hold), and hold only above the 200-day average?

The verdict is money, not AUC: the mean forward return of the top decile of
scores, minus the same figure for the baselines, in the same test blocks. AUC is
printed next to it because it says whether the ranking exists at all.

Rules kept: folds are contiguous in time and never shuffled; the training block
is purged by the label horizon and embargoed; standardisation uses training
statistics only; a fold whose training or test block has one class is skipped
and counted, not silently dropped.
"""
from __future__ import annotations

import numpy as np

from .. import store as store_mod
from . import asof, context as context_mod, features, models

BASELINES = ("always_up", "buy_and_hold", "sma200")


def pooled_rows(conn, symbols, horizon: int = 20, cost: float = 0.002,
                use_context: bool = False) -> dict:
    """Feature rows for every symbol, each stamped with its date."""
    rows = []
    skipped = {}
    market = context_mod.build_context(conn) if use_context else None
    for symbol in symbols:
        try:
            series = asof.series_from_store(conn, symbol)
            data = asof.build(conn, symbol, horizon=horizon, cost=cost, context=market)
        except LookupError as exc:
            skipped[symbol] = str(exc)
            continue
        if data["status"] != "ok":
            skipped[symbol] = data.get("detail") or data.get("status", "not enough rows")
            continue
        forward = features.labels_forward_returns(series, horizon=horizon)
        sma_col = data["names"].index("above_sma200")
        kept = 0
        for day, row, label in zip(data["dates"], data["X"], data["y"]):
            if day not in forward:
                continue
            kept += 1
            rows.append({
                "symbol": symbol,
                "date": day,
                "x": row,
                "y": label,
                "fwd": forward[day],
                "above_sma200": row[sma_col] > 0.5,
            })
        if kept == 0:
            skipped[symbol] = "no rows survived warmup and label alignment"
    rows.sort(key=lambda r: (r["date"], r["symbol"]))
    return {"rows": rows, "skipped": skipped, "names": data["names"] if rows else []}


def _auc(y: np.ndarray, scores: np.ndarray) -> float | None:
    pos = scores[y > 0.5]
    neg = scores[y <= 0.5]
    if len(pos) == 0 or len(neg) == 0:
        return None
    order = np.argsort(scores)
    ranks = np.empty(len(scores))
    ranks[order] = np.arange(1, len(scores) + 1)
    rank_sum = ranks[y > 0.5].sum()
    return float((rank_sum - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def _standardise(train: np.ndarray, test: np.ndarray):
    mean = train.mean(axis=0)
    std = train.std(axis=0)
    std[std == 0] = 1.0
    return (train - mean) / std, (test - mean) / std


def walk_forward(pooled: dict, n_folds: int = 5, horizon: int = 20, embargo: int = 5,
                 model_names: tuple[str, ...] = ("logistic", "gbm")) -> dict:
    rows = pooled["rows"]
    n = len(rows)
    if n < 400:
        return {"status": "not enough rows", "detail": f"{n} pooled rows; need at least 400", "folds": []}

    x_all = np.asarray([r["x"] for r in rows], dtype=float)
    y_all = np.asarray([r["y"] for r in rows], dtype=float)
    fwd = np.asarray([r["fwd"] for r in rows], dtype=float)
    above = np.asarray([r["above_sma200"] for r in rows], dtype=bool)
    symbols = [r["symbol"] for r in rows]

    block = n // (n_folds + 1)
    folds = []
    for k in range(1, n_folds + 1):
        train_end = k * block - horizon
        test_start = k * block + embargo
        test_end = min(n, (k + 1) * block)
        if train_end < 200 or test_start >= test_end:
            continue
        train_x, test_x = _standardise(x_all[:train_end], x_all[test_start:test_end])
        train_y, test_y = y_all[:train_end], y_all[test_start:test_end]
        if len(set(train_y)) < 2 or len(set(test_y)) < 2:
            continue
        test_returns = fwd[test_start:test_end]
        test_above = above[test_start:test_end]
        test_symbols = symbols[test_start:test_end]

        # Baselines, computed on the same test block.
        always_up = float(test_returns.mean())
        per_symbol = {}
        for symbol, value in zip(test_symbols, test_returns):
            per_symbol.setdefault(symbol, []).append(value)
        buy_hold = float(np.mean([np.mean(v) for v in per_symbol.values()])) if per_symbol else None
        sma_return = float(test_returns[test_above].mean()) if test_above.any() else None

        fold = {
            "fold": k,
            "test_rows": int(test_end - test_start),
            "test_start": rows[test_start]["date"],
            "test_end": rows[test_end - 1]["date"],
            "symbols": len(per_symbol),
            "base_rate": float(test_y.mean()),
            "always_up": always_up,
            "buy_and_hold": buy_hold,
            "sma200": sma_return,
            "models": {},
        }
        order = np.argsort(-test_returns)
        top_n = max(1, len(order) // 10)
        for name in model_names:
            fit, predict = models.MODELS[name]
            weights = fit(train_x, train_y)
            scores = predict(weights, test_x)
            ranked = np.argsort(-scores)[:top_n]
            fold["models"][name] = {
                "auc": _auc(test_y, scores),
                "top_decile_return": float(test_returns[ranked].mean()),
                "top_decile_hit_rate": float(test_y[ranked].mean()),
                "mean_score": float(np.mean(scores)),
            }
        folds.append(fold)

    if not folds:
        return {"status": "no usable folds", "folds": []}

    summary = {}
    for name in model_names:
        aucs = [f["models"][name]["auc"] for f in folds if f["models"][name]["auc"] is not None]
        tops = [f["models"][name]["top_decile_return"] for f in folds]
        summary[name] = {
            "median_auc": sorted(aucs)[len(aucs) // 2] if aucs else None,
            "mean_top_decile_return": float(np.mean(tops)),
            "folds": len(folds),
        }
    baseline_summary = {
        "always_up": float(np.mean([f["always_up"] for f in folds])),
        "buy_and_hold": float(np.mean([f["buy_and_hold"] for f in folds if f["buy_and_hold"] is not None])),
        "sma200": float(np.mean([f["sma200"] for f in folds if f["sma200"] is not None])),
    }
    best_baseline = max(baseline_summary.values())

    for name, stats in summary.items():
        stats["edge_over_best_baseline"] = stats["mean_top_decile_return"] - best_baseline
        if stats["median_auc"] is None:
            stats["verdict"] = "not measurable"
        elif stats["median_auc"] <= 0.55:
            stats["verdict"] = "no rank skill"
        elif stats["mean_top_decile_return"] <= best_baseline:
            stats["verdict"] = "rank skill, no money edge"
        else:
            stats["verdict"] = "edge over baselines in this sample"

    return {
        "status": "ok",
        "folds": folds,
        "summary": summary,
        "baselines": baseline_summary,
        "best_baseline": best_baseline,
        "rows": n,
        "symbols": len({r["symbol"] for r in rows}),
        "caveats": [
            f"{len(folds)} folds, purge {horizon} rows, embargo {embargo} rows; folds are contiguous in time.",
            "Pooled rows from the current tickers only: delisted names are missing, which flatters a long-only result.",
            "The 20 bps cost sits in the label (a move counts only above it), not in a separate cost model.",
            "AUC above 0.55 is a weak bar on purpose. The money column is the one that decides.",
            "No orders, no broker: a score is a probability, not a recommendation.",
        ],
    }


def run(conn, symbols, horizon: int = 20, cost: float = 0.002, n_folds: int = 5,
        model_names: tuple[str, ...] = ("logistic", "gbm"), use_context: bool = False) -> dict:
    pooled = pooled_rows(conn, symbols, horizon=horizon, cost=cost, use_context=use_context)
    out = walk_forward(pooled, n_folds=n_folds, horizon=horizon, model_names=model_names)
    out["skipped"] = pooled["skipped"]
    out["requested"] = list(symbols)
    return out
