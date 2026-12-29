# -*- coding: utf-8 -*-
"""Purification: the part of a dividend you give away.

Two published definitions are implemented, both already used by the screen:

* MSCI Islamic Index Series Methodology (Dec 2025), section 2.3:
  dividend adjustment factor = (Total Income - (Revenue from prohibited
  activities + Interest Income)) / Total Income.
* AAOIFI Shari'ah Standard No. 21, para 3/4/6: the owner must eliminate the
  prohibited income attached to the shares held.

What this module can measure: interest income, from the income statement.
What it cannot: revenue from a prohibited activity, which companies do not
disclose per activity in XBRL. If you know that share (for example from a
10-K segment note), pass it in with `--override` and it is added to the
numerator with its citation. Otherwise the figure here is a floor on what is
owed, and the report says so.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .fundamentals import Fundamentals
from .prices import PriceSeries

MSCI_URL = "https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf"
AAOIFI_URL = "https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds"


@dataclass
class PurificationRatio:
    interest_income: float | None
    prohibited_revenue: float | None
    total_income: float | None
    ratio: float | None
    status: str
    detail: str
    sources: dict = field(default_factory=dict)


def non_permissible_ratio(fund: Fundamentals, prohibited_revenue: float | None = None) -> PurificationRatio:
    """Share of income that is not permissible, and therefore purified."""
    revenue = fund.get("revenue")
    interest = fund.get("interest_income")
    sources = {
        "interest_income": fund.provenance("interest_income"),
        "revenue": fund.provenance("revenue"),
        "method": "MSCI Islamic Index Series Methodology (Dec 2025) section 2.3",
        "method_url": MSCI_URL,
        "aaoifi": "AAOIFI SS 21, para 3/4/6 (eliminating prohibited income)",
        "aaoifi_url": AAOIFI_URL,
    }
    if revenue is None or interest is None:
        missing = [name for name, value in (("revenue", revenue), ("interest_income", interest)) if value is None]
        return PurificationRatio(
            interest_income=interest,
            prohibited_revenue=prohibited_revenue,
            total_income=None,
            ratio=None,
            status="unknown",
            detail="Cannot compute without: " + ", ".join(missing),
            sources=sources,
        )
    prohibited = (interest or 0.0) + (prohibited_revenue or 0.0)
    total_income = revenue + (interest or 0.0)
    if total_income <= 0:
        return PurificationRatio(interest, prohibited_revenue, total_income, None, "unknown",
                                 "Total income is zero or negative; a ratio is meaningless here.", sources)
    ratio = prohibited / total_income
    note = "interest income only; add prohibited-activity revenue with --override for the full figure" if prohibited_revenue is None else "interest income plus the prohibited revenue you supplied"
    return PurificationRatio(
        interest_income=interest,
        prohibited_revenue=prohibited_revenue,
        total_income=total_income,
        ratio=ratio,
        status="known",
        detail=f"{prohibited:,.0f} / {total_income:,.0f} = {ratio:.4%} ({note})",
        sources=sources,
    )


def dividends_in_window(series: PriceSeries, months: int = 12) -> list:
    if not series.dividends:
        return []
    last = series.bars[-1].date
    year, month, day = (int(part) for part in last.split("-"))
    cutoff_month = month - months
    cutoff_year = year
    while cutoff_month <= 0:
        cutoff_month += 12
        cutoff_year -= 1
    cutoff = f"{cutoff_year:04d}-{cutoff_month:02d}-{min(day, 28):02d}"
    return [d for d in series.dividends if d.date >= cutoff]


@dataclass
class Holding:
    symbol: str
    shares: float
    currency: str = ""
    price: float | None = None
    market_value: float | None = None


@dataclass
class PurificationLine:
    symbol: str
    shares: float
    dividends_per_share: float
    dividend_amount: float
    ratio: float | None
    amount_to_purify: float | None
    currency: str
    detail: str
    status: str


def purify_holding(holding: Holding, fund: Fundamentals, series: PriceSeries, prohibited_revenue: float | None = None) -> PurificationLine:
    ratio = non_permissible_ratio(fund, prohibited_revenue=prohibited_revenue)
    divs = dividends_in_window(series, months=12)
    dps = sum(d.amount for d in divs)
    amount = dps * holding.shares
    if ratio.ratio is None:
        return PurificationLine(holding.symbol, holding.shares, dps, amount, None, None,
                                series.currency, ratio.detail, "unknown")
    return PurificationLine(
        symbol=holding.symbol,
        shares=holding.shares,
        dividends_per_share=dps,
        dividend_amount=amount,
        ratio=ratio.ratio,
        amount_to_purify=amount * ratio.ratio,
        currency=series.currency,
        detail=(
            f"{len(divs)} dividend(s) in the last 12 months, {dps:,.4f} per share; "
            f"non-permissible share {ratio.ratio:.4%}; amount to give = dividend x share"
        ),
        status="known",
    )


@dataclass
class DividendEvent:
    """One dividend actually paid, with the part of it that gets purified."""
    date: str
    per_share: float
    shares: float
    dividend_amount: float
    ratio: float | None
    purification_per_share: float | None
    amount_to_purify: float | None
    currency: str


def dividend_events(series: PriceSeries, fund: Fundamentals, shares: float,
                    prohibited_revenue: float | None = None, year: str | None = None,
                    months: int = 12) -> dict:
    """Every dividend in the window, purified one by one, plus yearly totals.

    The screen has always reported a single per-share figure for the last twelve
    months. This breaks it into the actual payments, which is what a holder needs
    at tax time and what makes a year-over-year comparison possible: a company
    that pays four times a year and one that pays once should not look the same.

    `year` ("2025") filters to one calendar year; without it the window is the
    last `months` months. A dividend is never purified with an unknown ratio: if
    the interest share cannot be computed the amount stays None and the event is
    marked unknown, not zero.
    """
    ratio = non_permissible_ratio(fund, prohibited_revenue=prohibited_revenue)
    if year:
        picked = [d for d in series.dividends if d.date.startswith(str(year))]
        window_note = f"calendar year {year}"
    else:
        picked = dividends_in_window(series, months=months)
        window_note = f"last {months} months"

    events: list[DividendEvent] = []
    for dividend in picked:
        amount = dividend.amount * shares
        if ratio.ratio is None:
            events.append(DividendEvent(dividend.date, dividend.amount, shares, amount, None, None, None, series.currency))
        else:
            events.append(DividendEvent(
                date=dividend.date,
                per_share=dividend.amount,
                shares=shares,
                dividend_amount=amount,
                ratio=ratio.ratio,
                purification_per_share=dividend.amount * ratio.ratio,
                amount_to_purify=amount * ratio.ratio,
                currency=series.currency,
            ))

    by_year: dict[str, dict] = {}
    for event in events:
        bucket = by_year.setdefault(event.date[:4], {"dividends": 0.0, "purified": 0.0, "count": 0,
                                                     "currency": event.currency, "complete": True})
        bucket["dividends"] += event.dividend_amount
        bucket["count"] += 1
        if event.amount_to_purify is None:
            bucket["complete"] = False
        else:
            bucket["purified"] += event.amount_to_purify

    status = "unknown" if ratio.ratio is None else ("empty" if not events else "known")
    return {
        "events": events,
        "by_year": dict(sorted(by_year.items())),
        "ratio": ratio.ratio,
        "status": status,
        "window": window_note,
        "currency": series.currency,
        "detail": ratio.detail if ratio.ratio is None else (
            f"{len(events)} dividend(s) in the {window_note}; non-permissible share {ratio.ratio:.4%}"),
        "note": ("Each payment is purified on its own date, so the totals line up with the dividends you "
                 "actually received. This is purification, not zakat."),
    }


def portfolio(lines: list[PurificationLine]) -> dict:
    known = [line for line in lines if line.amount_to_purify is not None]
    totals: dict[str, float] = {}
    for line in known:
        totals[line.currency] = totals.get(line.currency, 0.0) + line.amount_to_purify
    return {
        "lines": lines,
        "totals": totals,
        "unknown": [line.symbol for line in lines if line.amount_to_purify is None],
        "note": (
            "Purification is given to charity and is not zakat. It is calculated on dividends actually "
            "received in the last 12 months; capital gains purification is a separate question and is "
            "not calculated here."
        ),
    }
