# -*- coding: utf-8 -*-
"""Dated events around a stock: earnings, ex-dividend, macro releases.

Three sources, three different levels of reliability, and the output says
which is which:

1. **Company calendar** (earnings date, ex-dividend date, EPS and revenue
   estimate ranges) from Yahoo via `yfinance`. Yahoo flags its own earnings
   date as an estimate. It is not a licensed consensus feed.
2. **Macro series** from FRED, no key: DGS10 (10-year Treasury) and VIXCLS
   (VIX). This gives the current level, not a release schedule.
3. **A manual events file** (`--events`): the tool cannot read a dated
   economic calendar for free. Forex Factory, the reference Abdo uses for
   gold, has no free API. So you paste the dates that matter and the tool
   tells you how close they are.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime

from . import net

FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
# FRED hangs on a browser-looking User-Agent and answers a named client at once
# (tested 2026-12-24), so this request carries the tool's own name.
FRED_UA = "halal-signals/0.2 (research tool; contact: apdoo0x0@gmail.com)"

MACRO_SERIES = {
    "DGS10": "10-year US Treasury yield (%)",
    "VIXCLS": "CBOE volatility index",
    "DCOILBRENTEU": "Brent crude, USD per barrel",
}


def company_calendar(symbol: str, offline: bool = False) -> dict:
    if offline:
        return {"available": False, "reason": "offline mode"}
    try:
        import yfinance as yf
    except ImportError:
        return {"available": False, "reason": "yfinance is not installed"}
    try:
        raw = yf.Ticker(symbol).calendar or {}
    except Exception as exc:  # Yahoo can rate-limit
        return {"available": False, "reason": f"{type(exc).__name__}: {exc}"}
    if not raw:
        return {"available": False, "reason": "Yahoo returned no calendar for this symbol"}

    def as_list(value):
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return [str(v) for v in value]
        return [str(value)]

    return {
        "available": True,
        "source": "Yahoo Finance calendar via yfinance",
        "earnings_dates": as_list(raw.get("Earnings Date")),
        "earnings_is_estimate": bool(raw.get("Is Earnings Date Estimate")),
        "ex_dividend_date": str(raw.get("Ex-Dividend Date") or ""),
        "dividend_date": str(raw.get("Dividend Date") or ""),
        "eps_estimate_range": [raw.get("Earnings Low"), raw.get("Earnings Average"), raw.get("Earnings High")],
        "revenue_estimate_range": [raw.get("Revenue Low"), raw.get("Revenue Average"), raw.get("Revenue High")],
        "note": (
            "Yahoo's earnings date is flagged as an estimate. The estimate ranges are Yahoo's numbers, not a "
            "licensed consensus feed; treat them as a hint and check the company's own investor page."
        ),
    }


def macro_snapshot(offline: bool = False) -> dict:
    out = {"source": "FRED", "series": {}, "note": "Levels today, not a release schedule."}
    for series_id, label in MACRO_SERIES.items():
        try:
            text = net.get_text(
                FRED_CSV.format(series=series_id), ua=FRED_UA, ttl=6 * 3600, offline=offline, timeout=15
            )
            rows = list(csv.reader(io.StringIO(text)))
            last = None
            for row in reversed(rows[1:]):
                if len(row) >= 2 and row[1] not in ("", "."):
                    last = (row[0], float(row[1]))
                    break
            if last:
                out["series"][series_id] = {"label": label, "date": last[0], "value": last[1]}
        except (net.HttpError, ValueError):
            continue
    out["available"] = bool(out["series"])
    return out


def manual_events(path: str | None, today: date | None = None) -> dict:
    """Upcoming events from a CSV you maintain: date,event,importance."""
    if not path:
        return {
            "available": False,
            "reason": (
                "no events file supplied. A dated economic calendar (Forex Factory and similar) has no free "
                "API, so the tool does not invent one: keep a small CSV and pass it with --events."
            ),
        }
    today = today or date.today()
    events = []
    with open(path, "r", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            raw_date = (row.get("date") or "").strip()
            if not raw_date:
                continue
            try:
                when = datetime.strptime(raw_date, "%Y-%m-%d").date()
            except ValueError:
                continue
            events.append(
                {
                    "date": when.isoformat(),
                    "event": (row.get("event") or "").strip(),
                    "importance": (row.get("importance") or "").strip(),
                    "days_away": (when - today).days,
                }
            )
    events.sort(key=lambda item: item["date"])
    upcoming = [event for event in events if event["days_away"] >= 0]
    return {
        "available": True,
        "events": events,
        "upcoming": upcoming,
        "next": upcoming[0] if upcoming else None,
        "note": "Dates you maintain yourself. The tool only counts down to them.",
    }
