# -*- coding: utf-8 -*-
"""Point-in-time feature rows built from the snapshot store (M2 in docs/ML-PLAN.md).

`hs/ml/features.py` reads price and volume only, because everything else needs a
date to be read as-of. The store now supplies those dates, so this module adds
the wider features the plan asked for:

  * fundamentals as of the day (interest income share of revenue, debt to cash,
    and a flag saying whether any report was public yet)
  * filing activity in the trailing 90 days (all forms, and 8-K/6-K alone)
  * headline count in the trailing 30 days

Every extra value comes from `hs/store.py`, whose lookups are already bounded by
`as_of <= date`. Nothing here reads a row from the future, and the test in
tests/test_asof.py appends future prices, a later report, later filings and
later news, then asserts that no feature value for a past date moved.

Two things this module deliberately does not do:
  * it does not fill a missing report with invented numbers. A symbol with no
    report yet gets 0 for the ratio columns and `has_report = 0`, so the model
    can see the difference between "no report" and "a report with a zero".
  * it does not claim a longer history than the store holds. If the store has
    250 days, the rows stop there.
"""
from __future__ import annotations

import math

from .. import store as store_mod
from ..prices import Bar, PriceSeries
from . import context as context_mod
from . import features

EXTRA_NAMES = [
    "has_report",
    "interest_income_share",
    "debt_to_cash",
    "filings_90d",
    "filings_8k_90d",
    "news_30d",
    "insider_buy_90d",
    "insider_sell_90d",
    "insider_net_90d",
    "formd_count_90d",
    "formd_amount_90d",
]

# Filings that usually carry news the price has not priced in yet.
EVENT_FORMS = ("8-K", "6-K")


def series_from_store(conn, symbol: str) -> PriceSeries:
    """Rebuild a PriceSeries from stored days so the price features can run.

    The store keeps close and volume only, so open/high/low/adjclose equal the
    close. That is enough for the features here (they use closes and volumes)
    and it is stated rather than hidden: intraday-range features cannot be
    computed from this store, and `features._row` does not ask for them.
    """
    rows = store_mod.load_prices(conn, symbol)
    if not rows:
        raise LookupError(f"store holds no price days for {symbol}")
    bars = [
        Bar(date=r["date"], open=r["close"], high=r["close"], low=r["close"],
            close=r["close"], adjclose=r["close"], volume=r["volume"] or 0.0)
        for r in rows
    ]
    return PriceSeries(symbol=symbol.upper(), currency="", exchange="", timezone="", bars=bars, dividends=[])


def _trailing(dated_values: list[tuple[str, float]], row_dates: list[str], window_days: int) -> list[float]:
    """Sum of values inside the trailing window, for each row date.

    Two pointers over sorted inputs, so a 140k-row build does not run 140k
    queries. A value counts only if its date is on or before the row date: that
    is the whole point of the exercise.
    """
    from datetime import date as _date, timedelta

    if not dated_values:
        return [0.0] * len(row_dates)
    points = sorted(dated_values)
    out = []
    start = 0
    for row_day in row_dates:
        row_date = _date.fromisoformat(row_day)
        cutoff = (row_date - timedelta(days=window_days)).isoformat()
        while start < len(points) and points[start][0] < cutoff:
            start += 1
        total = 0.0
        for day, value in points[start:]:
            if day > row_day:
                break
            total += value
        out.append(total)
    return out


def _extras(conn, symbol: str, day: str) -> list[float]:
    report = store_mod.fundamentals_as_of(conn, symbol, day)
    if report:
        revenue = report.get("revenue") or 0.0
        interest = report.get("interest_income")
        debt = report.get("total_debt")
        cash = report.get("cash")
        has_report = 1.0
        interest_share = (interest / revenue) if (interest is not None and revenue) else 0.0
        debt_to_cash = (debt / cash) if (debt is not None and cash) else 0.0
    else:
        has_report = 0.0
        interest_share = 0.0
        debt_to_cash = 0.0
    filings = store_mod.filings_as_of(conn, symbol, day, window_days=90)
    events = sum(1 for f in filings if str(f["form"]).upper() in EVENT_FORMS)
    news = store_mod.news_as_of(conn, symbol, day, window_days=30)
    values = [has_report, interest_share, debt_to_cash, float(len(filings)), float(events), float(news)]
    return [v if math.isfinite(v) else 0.0 for v in values]


def build(conn, symbol: str, horizon: int = 20, cost: float = 0.002,
          context: dict | None = None) -> dict:
    """Feature rows for one symbol, each row using only what was public that day.

    `context` is an optional date -> vector map from hs/ml/context.py. When it is
    given, its columns are appended to every row; a date missing from the map
    gets zeros rather than a neighbour's value.
    """
    series = series_from_store(conn, symbol)
    base = features.build(series, horizon=horizon, cost=cost)
    if base["status"] != "ok":
        base["note"] = base.get("note", "") + " (store series too short for the price features)"
        return base
    row_dates = list(base["dates"])
    insider = store_mod.insider_days(conn, symbol)
    buys = _trailing([(r["date"], r["buy_value"]) for r in insider], row_dates, 90)
    sells = _trailing([(r["date"], r["sell_value"]) for r in insider], row_dates, 90)
    rounds = store_mod.market_filings(conn, form="D")
    formd_count = _trailing([(r["filed_at"], 1.0) for r in rounds], row_dates, 90)
    formd_amount = _trailing([(r["filed_at"], r["offering_amount"] or 0.0) for r in rounds], row_dates, 90)

    X, dates = [], []
    extra_names = list(EXTRA_NAMES)
    if context is not None:
        extra_names += list(context_mod.CONTEXT_NAMES)
    zero = context_mod.zero_vector()
    for index, (day, row) in enumerate(zip(base["dates"], base["X"])):
        values = row + _extras(conn, symbol, day) + [
            buys[index], sells[index], buys[index] - sells[index],
            formd_count[index], formd_amount[index],
        ]
        if context is not None:
            values = values + list(context.get(day, zero))
        X.append(values)
        dates.append(day)
    return {
        **base,
        "X": X,
        "dates": dates,
        "names": list(base["names"]) + extra_names,
        "note": (
            "Price and volume features plus as-of fundamentals, filings and headline counts read from "
            "the snapshot store. A missing report is has_report=0 with zero ratios, never an invented "
            "figure. Intraday range features are unavailable because the store keeps closes only."
        ),
    }
