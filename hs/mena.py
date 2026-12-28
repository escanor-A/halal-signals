# -*- coding: utf-8 -*-
"""What the Saudi and Egyptian exchanges actually give, and the honest workaround.

The roadmap item was "Egyptian and Saudi fundamentals from the exchange filings
instead of Yahoo". Checked on 28 Dec 2026:

  * Saudi Exchange (Tadawul): the site loads and serves prices and market
    summaries, but the financial statements sit behind a JavaScript portal as
    PDFs, and there is no public JSON API without a vendor agreement.
  * Egyptian Exchange (EGX): the listed-companies pages do not answer an
    automated fetch, and the disclosures are PDF attachments.

So there is no free structured fundamentals feed for either market. Rather than
scrape a PDF into a number nobody can check, this module does three useful
things:

  * `coverage()` says which screening fields Yahoo actually delivered for a
    symbol and which are unknown, so the gap is visible instead of silent.
  * `template()` prints the override file to fill by hand from the annual report,
    with every field the screen needs and a place for the source and the page.
  * the override flows through `--override` into the screen and the M-Series
    ratios, so a number taken from page 42 of a report carries that page with it.

This keeps the rule the project started with: no invented numbers. A figure is
either from a provider, or from a named page of a named document, or it is
unknown.
"""
from __future__ import annotations

from .fundamentals import Fundamentals

SCREEN_FIELDS = (
    "total_debt",
    "cash_and_interest_securities",
    "receivables",
    "revenue",
    "interest_income",
    "shares_outstanding",
)

EXCHANGES = {
    "SA": {
        "name": "Saudi Exchange (Tadawul)",
        "url": "https://www.saudiexchange.sa/",
        "status": "no free structured feed",
        "detail": ("Market prices and summaries load, but company financial statements are PDFs behind a "
                   "JavaScript portal, and the data API needs a vendor agreement (checked 28 Dec 2026)."),
        "where_to_look": "the issuer's page on saudiexchange.sa -> Financial Statements, or the issuer's own IR site",
    },
    "EG": {
        "name": "Egyptian Exchange (EGX)",
        "url": "https://www.egx.com.eg/",
        "status": "no free structured feed",
        "detail": ("Listed-company pages do not answer an automated fetch, and disclosures are PDF attachments "
                   "(checked 28 Dec 2026)."),
        "where_to_look": "the issuer's disclosure page on egx.com.eg, or the issuer's own IR site",
    },
}


def market_of(symbol: str) -> str | None:
    upper = symbol.upper()
    if upper.endswith(".SR"):
        return "SA"
    if upper.endswith(".CA"):
        return "EG"
    return None


def exchange(symbol: str) -> dict | None:
    market = market_of(symbol)
    return dict(EXCHANGES[market], market=market) if market else None


def coverage(fund: Fundamentals) -> dict:
    """Which screening fields the provider delivered, and which are unknown."""
    known, unknown = {}, {}
    for field in SCREEN_FIELDS:
        value = fund.get(field)
        if value is None:
            unknown[field] = fund.missing.get(field, "not reported by the provider")
        else:
            known[field] = {"value": value, "source": fund.provenance(field)}
    if fund.market_cap is None:
        unknown["market_cap"] = "no market capitalisation from the provider or from shares x price"
    else:
        known["market_cap"] = {"value": fund.market_cap, "source": fund.market_cap_source}
    return {"known": known, "unknown": unknown,
            "complete": not unknown,
            "note": ("A field the provider does not publish stays unknown; fill it from the annual report with "
                     "`--override` so the number carries its source and page.")}


def template(symbol: str, fund: Fundamentals | None = None) -> dict:
    """The override file to fill in by hand, pre-loaded with what is missing."""
    info = exchange(symbol) or {}
    missing = list(coverage(fund)["unknown"]) if fund is not None else list(SCREEN_FIELDS)
    return {
        "symbol": symbol.upper(),
        "source_name": "Annual report <year>, consolidated statements",
        "source_url": "",
        "page": "page number of the statement you took the number from",
        "period": "FY2025",
        "currency": (fund.currency if fund is not None else ""),
        "where_to_look": info.get("where_to_look", "the issuer's annual report"),
        "fields": {field: None for field in missing},
        "business": {
            "_note": "only needed when the segment note shows a prohibited activity; see examples/revenue-split.example.json",
        },
        "_readme": ("Fill a field only from a document you can cite. Leave a field null when you cannot find it: "
                    "null is reported as unknown, which is the truth, while a guess would pass a screen it "
                    "should not pass."),
    }
