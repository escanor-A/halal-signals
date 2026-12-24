# -*- coding: utf-8 -*-
"""Can this stock be traded at all?

These are project defaults, not a published standard: nothing in AAOIFI or
MSCI says a stock needs a $1 price. The thresholds exist so the answer is
reproducible, and they are configurable in config.json (see docs/SOURCES.md,
section "Project defaults").

The filter answers four questions:
  1. Is there enough recent history to compute anything (>= 250 bars)?
  2. Is the price above the penny-stock floor?
  3. Is there real turnover (average daily traded value over 20 sessions)?
  4. Is the data current (last bar not older than a few sessions)?
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .prices import PriceSeries

DEFAULTS = {
    "min_history_bars": 250,
    "min_price": 1.0,
    "min_avg_volume_20d": 50_000,
    "min_avg_traded_value_20d": 1_000_000,
    "max_stale_days": 5,
}


@dataclass
class Check:
    name: str
    value: float | None
    rule: str
    passed: bool | None
    note: str = ""


@dataclass
class TradabilityResult:
    symbol: str
    currency: str
    exchange: str
    metrics: dict = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    verdict: str = ""

    @property
    def passed_all(self) -> bool:
        return all(c.passed is not False for c in self.checks)


def _returns(closes: list[float], days: int) -> float | None:
    if len(closes) <= days:
        return None
    past, now = closes[-days - 1], closes[-1]
    if past == 0:
        return None
    return now / past - 1.0


def _annualised_vol(closes: list[float], window: int = 252) -> float | None:
    series = closes[-window:]
    if len(series) < 30:
        return None
    rets = [series[i] / series[i - 1] - 1.0 for i in range(1, len(series)) if series[i - 1]]
    if not rets:
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / max(1, len(rets) - 1)
    return math.sqrt(var) * math.sqrt(252)


def _max_drawdown(closes: list[float], window: int = 252) -> float | None:
    series = closes[-window:]
    if len(series) < 30:
        return None
    peak = series[0]
    worst = 0.0
    for price in series:
        peak = max(peak, price)
        worst = min(worst, price / peak - 1.0)
    return worst


def evaluate(series: PriceSeries, config: dict | None = None, today: str | None = None,
             market_liquidity: dict | None = None) -> TradabilityResult:
    """Thresholds: project defaults, then the market profile, then config.json.

    The market profile wins over the project default because Tadawul and the EGX
    have different turnover and freshness realities; config.json wins over both,
    so a user can always override.
    """
    cfg = dict(DEFAULTS)
    if market_liquidity:
        cfg.update({k: v for k, v in market_liquidity.items() if k in DEFAULTS})
    if config:
        cfg.update({k: v for k, v in config.items() if k in DEFAULTS})

    bars = series.bars
    closes = [b.close for b in bars]
    volumes = [b.volume for b in bars]
    traded_values = [b.close * b.volume for b in bars]
    last20 = traded_values[-20:]
    vol20 = volumes[-20:]

    last_date = bars[-1].date
    stale_days = None
    if today:
        from datetime import date

        try:
            stale_days = (date.fromisoformat(today) - date.fromisoformat(last_date)).days
        except ValueError:
            stale_days = None

    metrics = {
        "last_date": last_date,
        "last_close": closes[-1],
        "ret_1m": _returns(closes, 21),
        "ret_3m": _returns(closes, 63),
        "ret_6m": _returns(closes, 126),
        "ret_12m": _returns(closes, 252),
        "volatility_1y": _annualised_vol(closes),
        "max_drawdown_1y": _max_drawdown(closes),
        "avg_volume_20d": sum(vol20) / len(vol20) if vol20 else None,
        "avg_traded_value_20d": sum(last20) / len(last20) if last20 else None,
        "zero_volume_days_60d": sum(1 for v in volumes[-60:] if v == 0),
        "high_52w": max(closes[-252:]) if len(closes) >= 30 else None,
        "bars": len(bars),
        "stale_days": stale_days,
    }
    if metrics["high_52w"]:
        metrics["distance_from_52w_high"] = closes[-1] / metrics["high_52w"] - 1.0

    checks = [
        Check(
            "history",
            len(bars),
            f">= {cfg['min_history_bars']} daily bars",
            len(bars) >= cfg["min_history_bars"],
            "Less history means the technical numbers are noise.",
        ),
        Check(
            "price floor",
            closes[-1],
            f">= {cfg['min_price']} {series.currency}",
            closes[-1] >= cfg["min_price"],
            "Penny-stock floor: a project default, not a market rule.",
        ),
        Check(
            "turnover",
            metrics["avg_traded_value_20d"],
            f">= {cfg['min_avg_traded_value_20d']:,.0f} {series.currency} per session (20-session average)",
            (metrics["avg_traded_value_20d"] or 0) >= cfg["min_avg_traded_value_20d"],
            "Thin turnover means you move the price when you enter or leave.",
        ),
        Check(
            "volume",
            metrics["avg_volume_20d"],
            f">= {cfg['min_avg_volume_20d']:,.0f} shares per session (20-session average)",
            (metrics["avg_volume_20d"] or 0) >= cfg["min_avg_volume_20d"],
            "Share count matters for odd lots and partial fills.",
        ),
        Check(
            "freshness",
            stale_days,
            f"last bar within {cfg['max_stale_days']} calendar days",
            None if stale_days is None else stale_days <= cfg["max_stale_days"],
            "A stale series is usually a delisting, a suspension or a broken symbol.",
        ),
    ]

    if not checks[0].passed:
        verdict = "NOT ENOUGH HISTORY"
    elif any(c.passed is False for c in checks):
        verdict = "NOT TRADEABLE for this account size"
    else:
        verdict = "TRADEABLE (liquidity filter passed)"

    return TradabilityResult(
        symbol=series.symbol,
        currency=series.currency,
        exchange=series.exchange,
        metrics=metrics,
        checks=checks,
        verdict=verdict,
    )
