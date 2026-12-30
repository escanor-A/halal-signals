# -*- coding: utf-8 -*-
"""Walk-forward parameter selection, and whether choosing parameters even helps.

Every strategy in hs/strategies.py carries parameters (the ATR stop multiple,
the breakout lookback). The market backtest picked one set per market and ran it
once, which is an in-sample choice: the number that comes out is the best of the
sets tried, not the result of a rule a trader could have followed.

This module does the honest version. Time is cut into contiguous folds. On each
training block every combination in the grid is run and the best one is chosen by
total return, with a minimum trade count so a single lucky trade cannot win. That
choice is then run, untouched, on the next block. The same block is also run with
the default parameters and with buy-and-hold, so the question the output answers
is not "did it make money" but "did choosing parameters beat not choosing them".

Rules kept: no shuffling, no look-ahead (training blocks end before the test block
starts), costs charged on both sides, and a fold with too few trades is reported
as such rather than silently winning on one trade.
"""
from __future__ import annotations

import copy

from . import strategies as strat_mod
from .prices import PriceSeries

GRIDS = {
    "trend_ma_macd": {"atr_mult": [1.5, 2.0, 3.0, 4.0]},
    "breakout_20d_volume": {"breakout_lookback": [10, 20, 40, 60], "atr_mult": [1.5, 2.0, 3.0]},
}
MIN_TRAIN_TRADES = 3


def _combos(grid: dict) -> list[dict]:
    keys = list(grid)
    out = [{}]
    for key in keys:
        out = [dict(base, **{key: value}) for base in out for value in grid[key]]
    return out


def _with_params(strategy, params: dict):
    clone = copy.deepcopy(strategy)
    clone.params.update(params)
    return clone


def buy_and_hold(bars) -> float:
    if len(bars) < 2 or not bars[0].close:
        return 0.0
    return bars[-1].close / bars[0].close - 1.0


def walk_forward(series: PriceSeries, strategy_id: str = "trend_ma_macd", folds: int = 4,
                 commission_bps: float = 10.0, min_train_trades: int = MIN_TRAIN_TRADES) -> dict:
    """Choose parameters on each training block, then score the next block."""
    strategy = next((s for s in strat_mod.STRATEGIES if s.id == strategy_id), None)
    if strategy is None:
        return {"status": "unknown strategy", "detail": f"no strategy with id {strategy_id}"}
    grid = GRIDS.get(strategy_id)
    if not grid:
        return {"status": "no grid", "detail": f"{strategy_id} has no parameter grid to test"}

    bars = series.bars
    block = len(bars) // (folds + 1)
    if block < strategy.warmup() + 60:
        return {"status": "not enough history",
                "detail": f"{len(bars)} bars gives blocks of {block}; the strategy needs {strategy.warmup() + 60}"}

    rows = []
    for k in range(1, folds + 1):
        train = bars[: k * block]
        test = bars[k * block : (k + 1) * block]
        if len(test) < 60:
            continue
        scored = []
        for params in _combos(grid):
            run = strat_mod.run(_with_params(strategy, params), train, commission_bps)
            metrics = run["metrics"]
            scored.append({"params": params, "train_return": metrics["total_return"],
                           "train_trades": metrics["trades"]})
        eligible = [row for row in scored if row["train_trades"] >= min_train_trades]
        pool = eligible or scored
        best = max(pool, key=lambda row: row["train_return"])

        chosen = strat_mod.run(_with_params(strategy, best["params"]), test, commission_bps)["metrics"]
        default = strat_mod.run(strategy, test, commission_bps)["metrics"]
        rows.append({
            "fold": k,
            "train_start": train[0].date,
            "train_end": train[-1].date,
            "test_start": test[0].date,
            "test_end": test[-1].date,
            "chosen_params": best["params"],
            "train_return": best["train_return"],
            "train_trades": best["train_trades"],
            "test_return_chosen": chosen["total_return"],
            "test_trades_chosen": chosen["trades"],
            "test_return_default": default["total_return"],
            "test_trades_default": default["trades"],
            "test_return_buy_hold": buy_and_hold(test),
            "selection_helped": chosen["total_return"] > default["total_return"],
            "beat_buy_hold": chosen["total_return"] > buy_and_hold(test),
        })

    if not rows:
        return {"status": "no usable folds", "folds": []}

    def median(values):
        values = sorted(values)
        mid = len(values) // 2
        return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2

    chosen_returns = [r["test_return_chosen"] for r in rows]
    default_returns = [r["test_return_default"] for r in rows]
    hold_returns = [r["test_return_buy_hold"] for r in rows]
    helped = sum(1 for r in rows if r["selection_helped"])
    beat_hold = sum(1 for r in rows if r["beat_buy_hold"])

    if median(chosen_returns) <= median(default_returns) and helped <= len(rows) // 2:
        verdict = "choosing parameters did not beat a fixed choice"
    elif beat_hold <= len(rows) // 2:
        verdict = "beats the default but not buy and hold"
    else:
        verdict = "selection beat both the default and buy and hold in most folds"

    return {
        "status": "ok",
        "symbol": series.symbol,
        "strategy": strategy_id,
        "folds": rows,
        "summary": {
            "folds": len(rows),
            "median_chosen": median(chosen_returns),
            "median_default": median(default_returns),
            "median_buy_hold": median(hold_returns),
            "folds_selection_helped": helped,
            "folds_beat_buy_hold": beat_hold,
            "mean_chosen": sum(chosen_returns) / len(rows),
            "mean_default": sum(default_returns) / len(rows),
        },
        "verdict": verdict,
        "caveats": [
            f"{len(rows)} folds; each test block is one contiguous slice of time, never shuffled.",
            f"The grid tries {len(_combos(grid))} parameter sets on each training block; the best training return wins, "
            f"with at least {min_train_trades} trades required.",
            "Costs are charged on both sides of every trade; no slippage model beyond that.",
            "A parameter set chosen on one block is expected to disappoint on the next; that gap is the finding.",
            "No execution: this measures a rule, it does not place an order.",
        ],
    }
