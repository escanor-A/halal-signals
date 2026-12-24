# -*- coding: utf-8 -*-
"""Market profiles: the facts that differ between US, Saudi and Egyptian stocks.

Nothing here is a strategy parameter invented for effect. Each field is either
a structural fact of the exchange (session, currency, trading week, price
limit) with the exchange as its source, or a project default that is printed as
such.

Sources (accessed 24 December 2026):
* Tadawul trading hours and price limits: Saudi Exchange, "Trading" pages -
  https://www.saudiexchange.sa/wps/portal/saudiexchange/trading
  (session 10:00-15:00 Sunday-Thursday, daily price limit +/-10%, +/-30% for
  newly listed shares in their first three sessions)
* EGX session and price limits: The Egyptian Exchange -
  https://www.egx.com.eg/en/TradingSystem.aspx
  (continuous session 10:00-14:30 Cairo time, Sunday-Thursday; +/-20% daily
  limit, +/-10% for small caps as set by EGX rules)
* US session: NYSE/Nasdaq core session 09:30-16:00 New York time,
  Monday-Friday; the exchanges publish their calendars.

The liquidity thresholds below are **project defaults**, not exchange rules.
They are the same numbers used by hs/tradability.py, expressed in the local
currency, and they are the ones a backtest for that market will use.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Market:
    code: str
    name: str
    currency: str
    timezone: str
    session: str
    trading_days: str
    price_limit: str
    settlement: str
    liquidity: dict
    strategy_tuning: dict
    notes: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)


MARKETS: dict[str, Market] = {
    "US": Market(
        code="US",
        name="United States (NYSE / Nasdaq)",
        currency="USD",
        timezone="America/New_York",
        session="09:30-16:00 New York time, core session (pre/post market excluded)",
        trading_days="Monday to Friday",
        price_limit="no daily price limit; circuit breakers at the index level (LULD bands per stock)",
        settlement="T+1 since May 2024",
        liquidity={
            "min_price": 1.0,
            "min_avg_volume_20d": 200_000,
            "min_avg_traded_value_20d": 5_000_000,
            "max_stale_days": 5,
        },
        strategy_tuning={
            "trend_slow_sma": 200,
            "breakout_lookback": 20,
            "atr_mult": 3.0,
            "note": "Wide, liquid market: gaps are common, so the stop is wider and the breakout window is 20 sessions.",
        },
        notes=[
            "Gaps at the open are normal; a stop can fill well below its level, which the backtest models.",
            "Liquidity is rarely the constraint at the top of the index, and is the whole problem in small caps.",
        ],
        sources=[
            "NYSE/Nasdaq published trading calendars and hours",
            "SEC T+1 settlement rule (effective May 2024)",
        ],
    ),
    "SA": Market(
        code="SA",
        name="Saudi Arabia (Tadawul / Saudi Exchange)",
        currency="SAR",
        timezone="Asia/Riyadh",
        session="10:00-15:00 Riyadh time, Sunday to Thursday",
        trading_days="Sunday to Thursday",
        price_limit="+/-10% daily price limit (static and dynamic bands)",
        settlement="T+2",
        liquidity={
            "min_price": 1.0,
            "min_avg_volume_20d": 100_000,
            "min_avg_traded_value_20d": 1_000_000,
            "max_stale_days": 5,
        },
        strategy_tuning={
            "trend_slow_sma": 100,
            "breakout_lookback": 15,
            "atr_mult": 2.5,
            "note": "Fewer, oil-linked names and a price band that caps a day's move: a shorter trend average and a tighter stop fit the range better than the US settings.",
        },
        notes=[
            "The index is dominated by energy and banks, so a 'market' signal is largely an oil signal.",
            "The +/-10% band truncates gaps; a stop near the band edge fills at the band, not below it.",
            "Fridays and Saturdays are closed, so a 'next session' fill can be three calendar days later.",
        ],
        sources=[
            "Saudi Exchange trading hours and price-limit rules",
            "Saudi Exchange listing and settlement pages",
        ],
    ),
    "EG": Market(
        code="EG",
        name="Egypt (EGX)",
        currency="EGP",
        timezone="Africa/Cairo",
        session="10:00-14:30 Cairo time, Sunday to Thursday",
        trading_days="Sunday to Thursday",
        price_limit="+/-20% daily price limit (lower bands for small caps under EGX rules)",
        settlement="T+2",
        liquidity={
            "min_price": 1.0,
            "min_avg_volume_20d": 50_000,
            "min_avg_traded_value_20d": 2_000_000,
            "max_stale_days": 7,
        },
        strategy_tuning={
            "trend_slow_sma": 100,
            "breakout_lookback": 20,
            "atr_mult": 2.5,
            "note": "Thin books and wide limits: the turnover floor is higher in local currency and the stale window is longer, because a suspended name is common.",
        },
        notes=[
            "A small number of names carry most of the turnover; the rest are untradeable at size.",
            "Currency moves can dominate a dollar-based return, so the report keeps the local currency and says so.",
            "Commissions and taxes are higher than in the US; the backtest cost default is raised for EGX.",
        ],
        sources=[
            "The Egyptian Exchange trading system and price-limit rules",
            "EGX listing rules on small-cap bands",
        ],
    ),
}

SUFFIX_TO_MARKET = {".SR": "SA", ".CA": "EG"}


def for_symbol(symbol: str) -> Market:
    """Guess the market from the ticker suffix, defaulting to the US."""
    upper = symbol.upper()
    for suffix, code in SUFFIX_TO_MARKET.items():
        if upper.endswith(suffix):
            return MARKETS[code]
    return MARKETS["US"]


def summary() -> list[dict]:
    return [
        {
            "market": market.code,
            "name": market.name,
            "currency": market.currency,
            "session": market.session,
            "days": market.trading_days,
            "limit": market.price_limit,
            "min_turnover": market.liquidity["min_avg_traded_value_20d"],
            "trend_sma": market.strategy_tuning["trend_slow_sma"],
            "atr_mult": market.strategy_tuning["atr_mult"],
        }
        for market in MARKETS.values()
    ]
