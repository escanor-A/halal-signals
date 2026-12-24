# -*- coding: utf-8 -*-
"""Point-in-time features and labels for the trend-score model.

The rule this module exists to enforce: a feature row for date `t` may only use
bars up to and including `t`. Everything is computed with causal operations
(rolling means, causal EMAs, past windows), and `build()` returns rows in order
with the date attached, so the evaluator can purge around the label horizon.

Features are price and volume only for now. Filing dates, news counts and
fundamentals need the daily snapshot store (M1 in docs/ML-PLAN.md) before they
can be added without look-ahead; the plan says so and this file repeats it.
"""
from __future__ import annotations

import math

from ..prices import PriceSeries
from ..technical import ema_series

FEATURE_NAMES = [
    "ret_21",
    "ret_63",
    "ret_126",
    "ret_252",
    "dist_52w_high",
    "above_sma200",
    "sma50_over_sma200",
    "volatility_63",
    "max_drawdown_126",
    "rsi_14",
    "macd_hist_pct",
    "atr_pct",
    "volume_ratio_20_60",
    "gap_freq_20",
]


def _rolling_mean(values: list[float], window: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    total = 0.0
    for i, value in enumerate(values):
        total += value
        if i >= window:
            total -= values[i - window]
        if i >= window - 1:
            out[i] = total / window
    return out


def _rsi_series(closes: list[float], period: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(closes)
    if len(closes) <= period:
        return out
    gains = [0.0] * len(closes)
    losses = [0.0] * len(closes)
    for i in range(1, len(closes)):
        change = closes[i] - closes[i - 1]
        gains[i] = max(0.0, change)
        losses[i] = max(0.0, -change)
    avg_gain = sum(gains[1 : period + 1]) / period
    avg_loss = sum(losses[1 : period + 1]) / period
    out[period] = 100.0 if avg_loss == 0 else 100.0 - 100.0 / (1 + avg_gain / avg_loss)
    for i in range(period + 1, len(closes)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        out[i] = 100.0 if avg_loss == 0 else 100.0 - 100.0 / (1 + avg_gain / avg_loss)
    return out


def _atr_series(bars, period: int = 14) -> list[float | None]:
    out: list[float | None] = [None] * len(bars)
    if len(bars) <= period:
        return out
    trs = [0.0] * len(bars)
    for i in range(1, len(bars)):
        prev_close = bars[i - 1].close
        trs[i] = max(bars[i].high - bars[i].low, abs(bars[i].high - prev_close), abs(bars[i].low - prev_close))
    value = sum(trs[1 : period + 1]) / period
    out[period] = value
    for i in range(period + 1, len(bars)):
        value = (value * (period - 1) + trs[i]) / period
        out[i] = value
    return out


def _stdev(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
    return math.sqrt(var)


def build(series: PriceSeries, horizon: int = 20, cost: float = 0.002, warmup: int = 260) -> dict:
    """Return X, y, dates and feature names. Row t uses bars[0..t] only."""
    bars = series.bars
    closes = [b.close for b in bars]
    volumes = [float(b.volume) for b in bars]
    n = len(bars)
    if n < warmup + horizon + 30:
        return {
            "status": "not enough history",
            "detail": f"{n} bars; need at least {warmup + horizon + 30}",
            "X": [],
            "y": [],
            "dates": [],
            "names": FEATURE_NAMES,
        }

    sma50 = _rolling_mean(closes, 50)
    sma200 = _rolling_mean(closes, 200)
    rsi_series = _rsi_series(closes, 14)
    atr_series = _atr_series(bars, 14)
    fast = ema_series(closes, 12)
    slow = ema_series(closes, 26)
    fast = [None] * (n - len(fast)) + fast
    slow = [None] * (n - len(slow)) + slow
    macd_line = [
        (fast[i] - slow[i]) if (fast[i] is not None and slow[i] is not None) else None for i in range(n)
    ]
    macd_valid = [v for v in macd_line if v is not None]
    signal_raw = ema_series(macd_valid, 9) if len(macd_valid) >= 9 else []
    signal = [None] * (n - len(signal_raw)) + signal_raw

    X: list[list[float]] = []
    y: list[int] = []
    dates: list[str] = []
    for i in range(warmup, n - horizon):
        row = _row(i, bars, closes, volumes, sma50, sma200, rsi_series, atr_series, macd_line, signal)
        if row is None:
            continue
        forward = closes[i + horizon] / closes[i] - 1.0
        X.append(row)
        y.append(1 if forward > cost else 0)
        dates.append(bars[i].date)

    return {
        "status": "ok",
        "X": X,
        "y": y,
        "dates": dates,
        "names": FEATURE_NAMES,
        "horizon": horizon,
        "cost": cost,
        "positive_rate": (sum(y) / len(y)) if y else None,
        "note": (
            "Price and volume features only. Filing, news and fundamental features need the daily "
            "snapshot store first, otherwise their as-of dates would leak."
        ),
    }


def _row(i, bars, closes, volumes, sma50, sma200, rsi_series, atr_series, macd_line, signal):
    def ret(days):
        if i - days < 0 or closes[i - days] == 0:
            return None
        return closes[i] / closes[i - days] - 1.0

    window_252 = closes[max(0, i - 251) : i + 1]
    window_63 = closes[max(0, i - 62) : i + 1]
    window_126 = closes[max(0, i - 125) : i + 1]
    returns_63 = [window_63[k] / window_63[k - 1] - 1.0 for k in range(1, len(window_63)) if window_63[k - 1]]
    vol63 = _stdev(returns_63)
    peak = window_126[0]
    worst = 0.0
    for value in window_126:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1.0)
    gaps = 0
    for k in range(max(1, i - 19), i + 1):
        if bars[k - 1].close and abs(bars[k].open / bars[k - 1].close - 1.0) > 0.02:
            gaps += 1
    vol20 = sum(volumes[max(0, i - 19) : i + 1]) / len(volumes[max(0, i - 19) : i + 1])
    vol60 = sum(volumes[max(0, i - 59) : i + 1]) / len(volumes[max(0, i - 59) : i + 1])

    values = [
        ret(21),
        ret(63),
        ret(126),
        ret(252),
        (closes[i] / max(window_252) - 1.0) if window_252 else None,
        1.0 if (sma200[i] is not None and closes[i] > sma200[i]) else 0.0,
        ((sma50[i] - sma200[i]) / sma200[i]) if (sma50[i] and sma200[i]) else None,
        vol63,
        worst,
        (rsi_series[i] / 100.0) if rsi_series[i] is not None else None,
        ((macd_line[i] - signal[i]) / closes[i]) if (macd_line[i] is not None and signal[i] is not None) else None,
        (atr_series[i] / closes[i]) if atr_series[i] else None,
        (vol20 / vol60) if vol60 else None,
        gaps / 20.0,
    ]
    if any(value is None or not math.isfinite(value) for value in values):
        return None
    return [float(value) for value in values]


def labels_forward_returns(series: PriceSeries, horizon: int = 20) -> dict:
    """Forward returns aligned with build(), for the trading simulation."""
    closes = [b.close for b in series.bars]
    out = {}
    for i in range(len(closes) - horizon):
        out[series.bars[i].date] = closes[i + horizon] / closes[i] - 1.0
    return out
