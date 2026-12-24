# -*- coding: utf-8 -*-
"""Cross-asset and seasonal context, read as-of the same day as the row.

A single symbol's own history cannot say whether the whole market is falling.
This module adds, for each trading day in the store:

  * `market_ret_21` and `market_ret_63`: the equal-weight mean of every stored
    symbol's own 21- and 63-day return, using only closes up to that day.
  * `market_breadth`: the share of stored symbols trading above their own
    200-day average that day. A trend that only exists in half the market is a
    different thing from a broad one.
  * `month_sin` and `month_cos`: seasonality as a smooth pair, not twelve
    dummies, so a fold with few rows does not get twelve sparse columns.

Not built, and said so rather than faked:
  * sector context. The store has no sector map, and inventing one from tickers
    would be a guess. When fundamentals carry a sector for every symbol, this is
    where it goes.
  * anything from outside the store (index membership, macro prints). Those
    need a daily collector that does not exist yet.

Every value here is computed from closes at or before the day it is stamped
with, so appending future prices cannot change a past context row. The test in
tests/test_context.py checks exactly that.
"""
from __future__ import annotations

import math
from datetime import date as _date

import numpy as np

from .. import store as store_mod

CONTEXT_NAMES = ["market_ret_21", "market_ret_63", "market_breadth", "month_sin", "month_cos"]


def _series(conn) -> dict[str, list[tuple[str, float]]]:
    """Every stored symbol's dated closes, oldest first."""
    symbols = [row["symbol"] for row in conn.execute("SELECT DISTINCT symbol FROM price_snapshot ORDER BY symbol")]
    return {symbol: [(r["date"], r["close"]) for r in store_mod.load_prices(conn, symbol)] for symbol in symbols}


def build_context(conn) -> dict[str, list[float]]:
    """One context vector per trading day present in the store."""
    series = _series(conn)
    if not series:
        return {}
    dates = sorted({day for rows in series.values() for day, _ in rows})
    by_date = {symbol: dict(rows) for symbol, rows in series.items()}
    index = {symbol: {day: i for i, (day, _) in enumerate(rows)} for symbol, rows in series.items()}

    out: dict[str, list[float]] = {}
    for day in dates:
        rets21, rets63, above = [], [], 0
        counted = 0
        for symbol, rows in series.items():
            if day not in by_date[symbol]:
                continue
            i = index[symbol][day]
            close = rows[i][1]
            if i >= 21 and rows[i - 21][1]:
                rets21.append(close / rows[i - 21][1] - 1.0)
            if i >= 63 and rows[i - 63][1]:
                rets63.append(close / rows[i - 63][1] - 1.0)
            if i >= 200:
                window = [value for _, value in rows[i - 199 : i + 1]]
                if window and close > float(np.mean(window)):
                    above += 1
            counted += 1
        month = _date.fromisoformat(day).month
        out[day] = [
            float(np.mean(rets21)) if rets21 else 0.0,
            float(np.mean(rets63)) if rets63 else 0.0,
            (above / counted) if counted else 0.0,
            math.sin(2 * math.pi * month / 12.0),
            math.cos(2 * math.pi * month / 12.0),
        ]
    return out


def zero_vector() -> list[float]:
    return [0.0] * len(CONTEXT_NAMES)
