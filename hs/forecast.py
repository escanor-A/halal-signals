# -*- coding: utf-8 -*-
"""Prediction, measured before it is printed.

Until the model in docs/ML-PLAN.md exists, the only honest forecast is a
**base rate**: out of every past day that looked like today, how often was the
price higher N sessions later by more than the trading cost? That is a
measured frequency with a sample size and a confidence interval, not a guess.

The rule for this module: no probability is printed without

* the number of historical cases it is based on,
* a 95% Wilson interval around it,
* the unconditional rate over the same window, so you can see whether the
  condition adds anything at all.

If the interval overlaps the unconditional rate, the report says "no edge
measured". That sentence is the point of the module.
"""
from __future__ import annotations

import math

from .prices import PriceSeries

CONDITIONS = {
    "trend_up": "close above the 200-session average and above the highest close of the previous 20 sessions",
    "trend_down": "close below the 200-session average",
    "above_sma200": "close above the 200-session average",
    "below_sma200": "close below the 200-session average",
}


def _sma(values: list[float], n: int, i: int):
    if i + 1 < n:
        return None
    return sum(values[i - n + 1 : i + 1]) / n


def wilson_interval(hits: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion. Honest about small samples."""
    if n == 0:
        return (0.0, 1.0)
    p = hits / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def _condition_holds(name: str, closes: list[float], i: int) -> bool:
    slow = _sma(closes, 200, i)
    if slow is None:
        return False
    if name == "trend_up":
        window = closes[max(0, i - 20) : i]
        return closes[i] > slow and bool(window) and closes[i] > max(window)
    if name == "trend_down":
        return closes[i] < slow
    if name == "above_sma200":
        return closes[i] > slow
    if name == "below_sma200":
        return closes[i] < slow
    raise ValueError(f"unknown condition {name!r}")


def base_rate(series: PriceSeries, horizon: int = 20, cost: float = 0.002, condition: str = "trend_up") -> dict:
    closes = [bar.close for bar in series.bars]
    if len(closes) <= horizon + 210:
        return {
            "condition": condition,
            "horizon": horizon,
            "status": "not enough history",
            "detail": f"{len(closes)} bars; need at least {horizon + 210} to test a 200-session condition",
        }

    hits = 0
    cases = 0
    unconditional_hits = 0
    unconditional_cases = 0
    for i in range(len(closes) - horizon):
        if i + 1 < 200:
            continue
        future = closes[i + horizon] / closes[i] - 1.0
        up = future > cost
        unconditional_cases += 1
        if up:
            unconditional_hits += 1
        if _condition_holds(condition, closes, i):
            cases += 1
            if up:
                hits += 1

    if cases < 30:
        return {
            "condition": condition,
            "horizon": horizon,
            "status": "sample too small",
            "cases": cases,
            "detail": f"only {cases} historical days matched this condition; a rate from that is noise",
        }

    rate = hits / cases
    low, high = wilson_interval(hits, cases)
    unconditional = unconditional_hits / unconditional_cases if unconditional_cases else None
    edge = None
    verdict = "no edge measured"
    if unconditional is not None:
        edge = rate - unconditional
        if low > unconditional:
            verdict = "measured edge"
        elif high < unconditional:
            verdict = "measured negative edge"
    return {
        "condition": condition,
        "condition_text": CONDITIONS.get(condition, condition),
        "horizon": horizon,
        "cost": cost,
        "cases": cases,
        "hits": hits,
        "probability": rate,
        "interval_95": (low, high),
        "unconditional_probability": unconditional,
        "edge_vs_unconditional": edge,
        "verdict": verdict,
        "status": "measured",
        "note": (
            "A base rate is not a model. It says: on the days that looked like this one, the price was "
            "higher after N sessions this often. The past frequency is the estimate; the interval shows "
            "how little a small sample can tell you."
        ),
    }


def current_state(series: PriceSeries) -> dict:
    closes = [bar.close for bar in series.bars]
    i = len(closes) - 1
    slow = _sma(closes, 200, i)
    window = closes[max(0, i - 20) : i]
    return {
        "above_sma200": (closes[i] > slow) if slow else None,
        "breakout_20d": (closes[i] > max(window)) if window else None,
        "sma200": slow,
        "last_close": closes[i],
        "last_date": series.bars[-1].date,
    }


def forecast(series: PriceSeries, horizons: tuple[int, ...] = (5, 20, 60), cost: float = 0.002) -> dict:
    """Probability of an up move for each horizon, under the matching condition."""
    state = current_state(series)
    if state["above_sma200"] and state["breakout_20d"]:
        condition = "trend_up"
    elif state["above_sma200"]:
        condition = "above_sma200"
    elif state["above_sma200"] is False:
        condition = "below_sma200"
    else:
        condition = "above_sma200"

    rows = [base_rate(series, horizon=h, cost=cost, condition=condition) for h in horizons]
    measured = [row for row in rows if row.get("status") == "measured"]
    edges = [row["verdict"] for row in measured]
    if not measured:
        headline = "No probability printed: not enough history to measure a base rate."
    elif "measured edge" in edges:
        headline = "Measured base rate exists for at least one horizon; read the interval before acting."
    else:
        headline = "No edge measured: the conditional rate is not better than the unconditional one."
    return {
        "state": state,
        "condition": condition,
        "condition_text": CONDITIONS.get(condition, condition),
        "horizons": rows,
        "headline": headline,
        "disclaimer": (
            "This is a probability from historical frequencies, not a recommendation and not a price target. "
            "Execution is manual, on a demo account."
        ),
    }
