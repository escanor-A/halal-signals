# -*- coding: utf-8 -*-
"""The daily collector: one run appends a day to every table in the store.

The store (hs/store.py) is only useful if something fills it every day. This is
that something: for each symbol it fetches prices, the latest fiscal report,
recent SEC filings and a headline count, and writes them with the dates they
belong to. It is safe to run twice: every write is keyed by symbol and date, so a
re-run replaces a day instead of duplicating it.

What it does not pretend to do:
  * Google News RSS has no free archive. The headline count is "what the feed
    shows now", dated today, so that series only starts the day the collector
    first runs. Nothing is back-filled.
  * Only US symbols have SEC filings. A Tadawul or EGX symbol records zero
    filings with that reason, rather than borrowing someone else's.
  * A symbol that fails is recorded and the run continues. A collector that dies
    on the first 429 is worse than one that reports it.

Run it from cron once a day, after the close of the last market you care about:

    15 22 * * * cd /path/to/halal-signals && python -m hs collect --market ALL >> data/collect.log 2>&1
"""
from __future__ import annotations

from datetime import date as _date

from . import store as store_mod

US_FORMS = ("8-K", "10-Q", "10-K", "6-K", "4", "S-1", "D")


def _default_prices(symbol: str, range_: str):
    from . import prices

    return prices.fetch(symbol, range_=range_)


def _default_fundamentals(symbol: str):
    from . import fundamentals

    return fundamentals.load(symbol)


def _default_filings(symbol: str) -> list[dict]:
    """SEC filings for a US symbol; an empty list (with a reason) elsewhere."""
    from . import edgar

    if not symbol.upper().endswith((".SR", ".CA")):
        cik = edgar.ticker_to_cik(symbol)
        if cik:
            return edgar.recent_filings(cik, forms=US_FORMS, limit=25)
    return []


def _company_from_title(title: str) -> str:
    """EDGAR titles read "D - Acme Inc (0001234567) (Filer)"; keep the name."""
    if " - " in title:
        title = title.split(" - ", 1)[1]
    return title.split(" (")[0].strip()


def _default_insiders(symbol: str) -> dict | None:
    """Today's Form 4 totals for one symbol, parsed from the filing XML."""
    from . import trend

    data = trend.insider_activity(symbol, limit=5)
    if not data.get("available"):
        return None
    summary = data["summary"]
    return {"buy_value": summary["purchase_value"], "sell_value": summary["sale_value"],
            "filings": summary["filings"]}


def _default_form_d() -> list[dict]:
    """The market-wide Form D stream: private placements, with amounts parsed.

    Raises when the feed itself is unavailable, so the collector records why
    instead of reporting a silent zero.
    """
    from . import trend

    data = trend.startup_radar(limit=15)
    if not data.get("available"):
        raise RuntimeError(f"Form D feed unavailable: {data.get('reason', 'no reason given')}")
    return data.get("rounds") or []


def _default_news(symbol: str) -> int:
    from . import trend

    block = trend.news(symbol, limit=25)
    return len(block.get("items") or []) if block.get("available") else 0


def collect(conn, symbols, range_: str = "5y", today: str | None = None,
            price_source=_default_prices, fundamentals_source=_default_fundamentals,
            filing_source=_default_filings, news_source=_default_news,
            form_d_source=_default_form_d, insider_source=None, log=None) -> dict:
    """Append one day of data for every symbol. Returns a per-symbol report."""
    day = today or _date.today().isoformat()
    report: dict = {"date": day, "symbols": {}, "totals": {"prices": 0, "fundamentals": 0, "filings": 0, "news": 0}}

    for symbol in symbols:
        entry = {"prices": 0, "fundamentals": 0, "filings": 0, "news": 0, "insider": 0, "notes": []}

        try:
            series = price_source(symbol, range_)
            entry["prices"] = store_mod.save_prices(conn, symbol, series)
        except Exception as exc:  # network, vendor change, delisted symbol
            entry["notes"].append(f"prices: {exc}")

        try:
            fund = fundamentals_source(symbol)
            if fund is not None and getattr(fund, "period_end", ""):
                store_mod.save_fundamentals(
                    conn, symbol, store_mod._shift(fund.period_end, store_mod.FISCAL_LAG_DAYS),
                    {
                        "fiscal_end": fund.period_end,
                        "total_debt": fund.get("total_debt"),
                        "cash": fund.get("cash"),
                        "receivables": fund.get("receivables"),
                        "revenue": fund.get("revenue"),
                        "interest_income": fund.get("interest_income"),
                    },
                    source=f"{fund.provider}; filing date not in the payload, "
                           f"{store_mod.FISCAL_LAG_DAYS}d conservative lag",
                )
                entry["fundamentals"] = 1
            else:
                entry["notes"].append("fundamentals: provider returned no fiscal period")
        except Exception as exc:
            entry["notes"].append(f"fundamentals: {exc}")

        try:
            filings = filing_source(symbol) or []
            for row in filings:
                store_mod.save_filing(conn, symbol, row["filing_date"], row["form"], row.get("url", ""))
            entry["filings"] = len(filings)
            if not filings and symbol.upper().endswith((".SR", ".CA")):
                entry["notes"].append("filings: no SEC coverage outside US listings")
        except Exception as exc:
            entry["notes"].append(f"filings: {exc}")

        try:
            count = int(news_source(symbol))
            store_mod.save_news_count(conn, symbol, day, count)
            entry["news"] = count
        except Exception as exc:
            entry["notes"].append(f"news: {exc}")

        if insider_source is not None:
            try:
                insider = insider_source(symbol)
                if insider:
                    store_mod.save_insider_day(conn, symbol, day, insider["buy_value"],
                                               insider["sell_value"], insider["filings"])
                    entry["insider"] = insider["filings"]
                else:
                    entry["notes"].append("insiders: no Form 4 coverage for this listing")
            except Exception as exc:
                entry["notes"].append(f"insiders: {exc}")

        report["symbols"][symbol.upper()] = entry
        for key in report["totals"]:
            report["totals"][key] += entry[key]
        if log:
            log(symbol, entry)

    report["market_filings"] = 0
    if form_d_source is not None:
        try:
            rounds = form_d_source() or []
            for row in rounds:
                store_mod.save_market_filing(
                    conn,
                    filed_at=row.get("filed") or row.get("updated") or day,
                    form="D",
                    company=row.get("company") or _company_from_title(row.get("title", "")),
                    industry=row.get("industry", ""),
                    offering_amount=row.get("offering_amount"),
                    amount_sold=row.get("amount_sold"),
                    url=row.get("url", ""),
                )
                report["market_filings"] += 1
        except Exception as exc:  # a broken feed must not lose the day's prices
            report["market_filings_error"] = str(exc)

    report["covered"] = len(report["symbols"])
    report["failed"] = sorted(s for s, e in report["symbols"].items() if e["notes"])
    return report


def summary(report: dict) -> dict:
    """What the store holds after the run, for the report and the log."""
    return {"date": report["date"], "covered": report["covered"], "failed": report["failed"],
            "totals": report["totals"], "market_filings": report.get("market_filings", 0)}
