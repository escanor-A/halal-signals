# -*- coding: utf-8 -*-
"""Daily price series.

Source: Yahoo Finance chart endpoint (public, no API key).
  https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=2y&interval=1d

The endpoint is undocumented and can rate-limit (HTTP 429) or change shape.
That is stated in docs/SOURCES.md; a run that cannot get prices reports the
failure instead of inventing bars.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import net

CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    "?range={range_}&interval={interval}&includePrePost=false&events=div%2Csplit"
)


@dataclass
class Bar:
    date: str
    open: float
    high: float
    low: float
    close: float
    adjclose: float
    volume: float


@dataclass
class Dividend:
    date: str
    amount: float


@dataclass
class PriceSeries:
    symbol: str
    currency: str
    exchange: str
    timezone: str
    bars: list[Bar] = field(default_factory=list)
    dividends: list["Dividend"] = field(default_factory=list)
    source: str = "Yahoo Finance chart API"
    source_url: str = ""
    fetched_at: str = ""

    @property
    def closes(self) -> list[float]:
        return [b.close for b in self.bars]

    @property
    def last(self) -> Bar:
        return self.bars[-1]

    def last_n(self, n: int) -> list[Bar]:
        return self.bars[-n:] if n > 0 else []


def fetch(symbol: str, range_: str = "2y", interval: str = "1d", offline: bool = False) -> PriceSeries:
    url = CHART_URL.format(symbol=symbol, range_=range_, interval=interval)
    payload = net.get_json(url, ttl=3 * 3600, offline=offline)
    chart = payload.get("chart") or {}
    if chart.get("error"):
        raise net.HttpError(f"Yahoo chart error for {symbol}: {chart['error']}")
    results = chart.get("result") or []
    if not results:
        raise net.HttpError(f"Yahoo chart returned no result for {symbol}")
    result = results[0]
    meta = result.get("meta") or {}
    ts = result.get("timestamp") or []
    quote = (result.get("indicators", {}).get("quote") or [{}])[0]
    adj = (result.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or []
    offset = int(meta.get("gmtoffset") or 0)
    dividends = _dividends(result.get("events") or {}, offset)
    bars: list[Bar] = []
    for i, stamp in enumerate(ts):
        close = _at(quote.get("close"), i)
        if close is None:
            continue  # holidays and halted sessions come back as null
        day = datetime.fromtimestamp(stamp + offset, tz=timezone.utc).date().isoformat()
        bars.append(
            Bar(
                date=day,
                open=_at(quote.get("open"), i) or close,
                high=_at(quote.get("high"), i) or close,
                low=_at(quote.get("low"), i) or close,
                close=close,
                adjclose=_at(adj, i) or close,
                volume=_at(quote.get("volume"), i) or 0.0,
            )
        )
    if not bars:
        raise net.HttpError(f"Yahoo chart returned no usable bars for {symbol}")
    # Yahoo quietly downgrades range=max to monthly bars, which would make every
    # daily feature meaningless (170 bars covering 40 years). Refuse it instead of
    # returning something that looks like history.
    if interval == "1d" and len(bars) >= 3:
        from datetime import date as _date

        first = _date.fromisoformat(bars[0].date)
        last = _date.fromisoformat(bars[-1].date)
        spacing = (last - first).days / (len(bars) - 1)
        if spacing > 10:
            raise net.HttpError(
                f"Yahoo returned {len(bars)} bars over {(last - first).days} days for {symbol} "
                f"(about one every {spacing:.0f} days): that is not daily data. Use range 20y or shorter."
            )
    return PriceSeries(
        symbol=symbol,
        currency=meta.get("currency") or "",
        exchange=meta.get("fullExchangeName") or meta.get("exchangeName") or "",
        timezone=meta.get("exchangeTimezoneName") or "",
        bars=bars,
        dividends=dividends,
        source_url=url,
        fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def _dividends(events: dict, offset: int) -> list["Dividend"]:
    """Cash dividends from the chart events block (amount per share)."""
    out = []
    for node in (events.get("dividends") or {}).values():
        stamp = node.get("date")
        amount = node.get("amount")
        if stamp is None or amount is None:
            continue
        day = datetime.fromtimestamp(int(stamp) + offset, tz=timezone.utc).date().isoformat()
        out.append(Dividend(date=day, amount=float(amount)))
    out.sort(key=lambda d: d.date)
    return out


def _at(seq, i):
    if not seq or i >= len(seq):
        return None
    value = seq[i]
    return float(value) if isinstance(value, (int, float)) else None
