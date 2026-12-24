# -*- coding: utf-8 -*-
"""One strategy set, three markets, each tuned and tested on its own names.

The point of this module is to stop pretending that a rule calibrated on US
large caps transfers to Tadawul or the EGX. Each market has its own basket of
real symbols, its own liquidity floor (hs/markets.py) and its own strategy
parameters. The output is a table per market with the out-of-sample record, and
a verdict that is allowed to be "no measured edge in this market".

Nothing here is a recommendation. A market verdict summarises backtests.
"""
from __future__ import annotations

import copy
import statistics

from . import markets, prices, strategies

BASKETS = {
    "US": ["AAPL", "MSFT", "NVDA", "JPM", "XOM", "KO", "JNJ", "PG"],
    "SA": ["2222.SR", "2010.SR", "1120.SR", "1180.SR", "7010.SR", "2350.SR"],
    "EG": ["COMI.CA", "ETEL.CA", "HRHO.CA", "SWDY.CA", "ABUK.CA", "TMGH.CA"],
}


def _tuned(strategy, tuning: dict):
    clone = copy.deepcopy(strategy)
    if "atr_mult" in clone.params and "atr_mult" in tuning:
        clone.params["atr_mult"] = tuning["atr_mult"]
    if clone.id == "breakout_20d_volume" and "breakout_lookback" in tuning:
        lookback = tuning["breakout_lookback"]
        clone.params["breakout_lookback"] = lookback
    return clone


def _verdict(summary: list[dict]) -> str:
    """A market earns "measured edge" only if one strategy clears every bar."""
    tested = [row for row in summary if row.get("symbols_with_trades")]
    measured = any(
        (row["median_oos_return"] or 0) > 0
        and (row["share_positive"] or 0) >= 0.5
        and row["oos_trades"] >= 10
        for row in tested
    )
    return "measured edge in at least one strategy" if measured else "no measured edge in this market"


def run_market(code: str, range_: str = "10y", split: float = 0.7, offline: bool = False) -> dict:
    market = markets.MARKETS[code]
    tuning = market.strategy_tuning
    rows = []
    failures = []
    for symbol in BASKETS.get(code, []):
        try:
            series = prices.fetch(symbol, range_=range_, offline=offline)
        except Exception as exc:
            failures.append({"symbol": symbol, "error": f"{type(exc).__name__}: {exc}"})
            continue
        if len(series.bars) < 600:
            failures.append({"symbol": symbol, "error": f"only {len(series.bars)} bars"})
            continue
        for strategy in strategies.STRATEGIES:
            tuned = _tuned(strategy, tuning)
            result = strategies.evaluate(tuned, series, split=split)
            oos = result["out_of_sample"]["metrics"]
            rows.append(
                {
                    "symbol": symbol,
                    "strategy": strategy.id,
                    "kind": strategy.kind,
                    "oos_trades": oos["trades"],
                    "oos_return": oos["total_return"],
                    "oos_win_rate": oos["win_rate"],
                    "is_trades": result["in_sample"]["metrics"]["trades"],
                    "verdict": result["verdict"],
                    "bars": len(series.bars),
                }
            )

    by_strategy = {}
    for row in rows:
        by_strategy.setdefault(row["strategy"], []).append(row)

    summary = []
    for strategy_id, group in by_strategy.items():
        returns = [g["oos_return"] for g in group if g["oos_trades"]]
        trades = sum(g["oos_trades"] for g in group)
        winners = sum(1 for value in returns if value > 0)
        summary.append(
            {
                "strategy": strategy_id,
                "symbols": len(group),
                "symbols_with_trades": len(returns),
                "oos_trades": trades,
                "median_oos_return": statistics.median(returns) if returns else None,
                "mean_oos_return": (sum(returns) / len(returns)) if returns else None,
                "share_positive": (winners / len(returns)) if returns else None,
            }
        )

    verdict = _verdict(summary)

    return {
        "market": code,
        "market_name": market.name,
        "currency": market.currency,
        "session": market.session,
        "tuning": tuning,
        "rows": rows,
        "summary": summary,
        "failures": failures,
        "verdict": verdict,
        "caveats": [
            "Out-of-sample = the last 30% of each symbol's history; parameters were fixed per market, not fitted per symbol.",
            "Small samples: a few trades per symbol. Treat the share of positive symbols as a hint, not a result.",
            "No shorting, no leverage, costs charged per side; a suspended or illiquid name is simply skipped.",
            "This is a backtest summary, not a recommendation and not a promise of profit.",
        ],
    }
