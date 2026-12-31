# -*- coding: utf-8 -*-
"""Trend factors, built from sources that actually exist.

Each factor returns a value plus the URL it came from, or an explicit
"unavailable" with the reason. Nothing is filled in by intuition.

Available today, free, no key:
  momentum        price history (Yahoo chart API)
  filings         SEC EDGAR submissions (8-K, 10-Q, 10-K, Form 4)
  news            Google News RSS (headlines only, no sentiment model)
  startups        SEC EDGAR Form D feed (US private fundraising rounds)
  ipo_pipeline    SEC EDGAR S-1 / S-1/A filings

Not available free (stated, not guessed):
  analyst estimates, consensus growth, price targets  -> paid vendors
  options flow, short interest history                -> exchange data / paid
  MENA startup funding rounds                         -> MAGNiTT / Crunchbase, paid
  order book, real-time quotes                        -> broker feed
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from . import edgar, net
from .prices import PriceSeries

NEWS_URL = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
FORM_D_URL = (
    "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type={form}"
    "&dateb=&owner=include&count={count}&output=atom"
)


def momentum(series: PriceSeries) -> dict:
    closes = [b.close for b in series.bars]

    def ret(days):
        if len(closes) <= days:
            return None
        return closes[-1] / closes[-days - 1] - 1.0

    def sma(n):
        return sum(closes[-n:]) / n if len(closes) >= n else None

    sma50, sma200 = sma(50), sma(200)
    out = {
        "source": "Yahoo Finance chart API",
        "source_url": series.source_url,
        "last_close": closes[-1],
        "last_date": series.bars[-1].date,
        "ret_1m": ret(21),
        "ret_3m": ret(63),
        "ret_6m": ret(126),
        "ret_12m": ret(252),
        "sma_50": sma50,
        "sma_200": sma200,
        "above_sma_200": (closes[-1] > sma200) if sma200 else None,
        "high_52w": max(closes[-252:]),
        "distance_from_52w_high": closes[-1] / max(closes[-252:]) - 1.0,
    }
    score = 0
    if out["above_sma_200"]:
        score += 1
    for key in ("ret_3m", "ret_6m"):
        if out[key] is not None and out[key] > 0:
            score += 1
    out["trend_score"] = f"{score}/3"
    out["reading"] = (
        "Price trend is up on the measures above."
        if score == 3
        else "Mixed trend: some measures are positive and some are not."
        if score
        else "Price trend is down on every measure above."
    )
    out["note"] = "Momentum describes the past. It is not a forecast."
    return out


def filings(symbol: str, limit: int = 15, offline: bool = False) -> dict:
    cik = edgar.ticker_to_cik(symbol, offline=offline)
    if cik is None:
        return {
            "available": False,
            "reason": "No SEC CIK: this listing does not file with the SEC, so there is no filing feed here.",
            "source_url": "https://www.sec.gov/edgar/searchedgar/companysearch",
        }
    rows = edgar.recent_filings(
        cik,
        forms=("8-K", "10-Q", "10-K", "20-F", "6-K", "4", "DEF 14A"),
        limit=limit,
        offline=offline,
    )
    material = [r for r in rows if r["form"] in ("8-K", "10-Q", "10-K", "20-F", "6-K")]
    insider = [r for r in rows if r["form"] == "4"]
    return {
        "available": True,
        "cik": cik,
        "source": "SEC EDGAR submissions API",
        "source_url": f"https://data.sec.gov/submissions/CIK{cik:010d}.json",
        "material_events": material,
        "insider_filings": insider,
        "counts": {"material": len(material), "insider": len(insider)},
        "note": "A filing date is a fact. What the filing means for the price is not something this tool decides.",
    }


def news(query: str, limit: int = 10, offline: bool = False) -> dict:
    from urllib.parse import quote_plus

    url = NEWS_URL.format(query=quote_plus(query))
    try:
        body = net.get_text(url, ttl=1800, offline=offline)
        root = ET.fromstring(body)
    except (net.HttpError, ET.ParseError) as exc:
        return {"available": False, "reason": str(exc), "source_url": url, "items": []}
    items = []
    for node in root.iter("item"):
        title = (node.findtext("title") or "").strip()
        link = (node.findtext("link") or "").strip()
        published = (node.findtext("pubDate") or "").strip()
        source = node.find("{*}source")
        items.append(
            {
                "title": title,
                "link": link,
                "published": published,
                "outlet": (source.text if source is not None else "") or "",
            }
        )
        if len(items) >= limit:
            break
    return {
        "available": bool(items),
        "source": "Google News RSS",
        "source_url": url,
        "items": items,
        "note": "Headlines and dates only. No sentiment score is invented here.",
    }


EDGAR_COUNTS = (10, 20, 40, 100)


def _edgar_count(wanted: int) -> int:
    """EDGAR's current-filings feed answers 400 for some counts (15 does) but
    accepts 10, 20, 40 and 100, so the request is rounded up to one of those."""
    for allowed in EDGAR_COUNTS:
        if wanted <= allowed:
            return allowed
    return EDGAR_COUNTS[-1]


def _atom_entries(url: str, limit: int, offline: bool) -> list[dict]:
    body = net.get_text(url, ua=net.SEC_UA, ttl=1800, offline=offline)
    root = ET.fromstring(body)
    out = []
    for entry in root.iter("{http://www.w3.org/2005/Atom}entry"):
        title = (entry.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
        link_el = entry.find("{http://www.w3.org/2005/Atom}link")
        updated = (entry.findtext("{http://www.w3.org/2005/Atom}updated") or "").strip()
        out.append(
            {
                "title": title,
                "url": link_el.get("href") if link_el is not None else "",
                "updated": updated,
            }
        )
        if len(out) >= limit:
            break
    return out


def startup_radar(limit: int = 15, offline: bool = False, parse_amounts: bool = True) -> dict:
    """New private fundraising rounds, from SEC Form D filings.

    Form D is filed when a company raises private capital under Regulation D.
    The feed gives the issuer and a link; the offering size, the industry and
    the amount already sold are inside the filing's XML, parsed by
    hs/sec_forms.py. Many issuers declare "Indefinite" instead of an amount, and
    that is reported as "not stated" rather than as zero.
    """
    try:
        form_d = _atom_entries(FORM_D_URL.format(form="D", count=_edgar_count(limit)), limit, offline)
    except (net.HttpError, ET.ParseError) as exc:
        return {"available": False, "reason": str(exc), "rounds": []}
    try:
        s1 = _atom_entries(FORM_D_URL.format(form="S-1", count=_edgar_count(min(limit, 10))), min(limit, 10), offline)
    except (net.HttpError, ET.ParseError):
        s1 = []
    if parse_amounts:
        from . import sec_forms

        for round_ in form_d:
            try:
                parsed = sec_forms.fetch_form_d(round_["url"], offline=offline)
                round_.update({
                    "company": parsed["company"] or round_["title"],
                    "industry": parsed["industry"],
                    "offering_amount": parsed["offering_amount"],
                    "amount_sold": parsed["amount_sold"],
                    "amount_remaining": parsed["amount_remaining"],
                    "offering_amount_text": parsed["offering_amount_text"],
                    "investors": parsed["investors"],
                    "is_amendment": parsed["is_amendment"],
                    "filed": parsed["signed"],
                    "notes": parsed["notes"],
                })
            except Exception as exc:  # a broken filing must not kill the list
                round_["parse_error"] = str(exc)
    return {
        "available": bool(form_d),
        "source": "SEC EDGAR latest filings feed (Form D = private placement, S-1 = IPO registration)",
        "source_url": FORM_D_URL.format(form="D", count=10),
        "rounds": form_d,
        "ipo_filings": s1,
        "coverage": (
            "US filings only. Form D covers private placements by US issuers; it does not cover "
            "seed rounds in Egypt or the Gulf. For MENA startup funding there is no free "
            "structured source: MAGNiTT and Crunchbase are paid subscriptions."
        ),
    }


def insider_activity(symbol: str, limit: int = 10, offline: bool = False) -> dict:
    """Recent insider transactions, with the share counts and prices parsed.

    Form 4 is filed within two business days of an insider trade. The amounts
    live in the filing XML, so they are parsed rather than guessed from the form
    title. US issuers only: there is no free equivalent feed for Saudi or
    Egyptian listings, and this says so instead of returning an empty list that
    looks like "no insider buying".
    """
    from . import sec_forms

    if symbol.upper().endswith((".SR", ".CA")):
        return {"available": False, "symbol": symbol.upper(), "items": [],
                "reason": "Form 4 covers US issuers only; no free insider feed for this listing"}
    cik = edgar.ticker_to_cik(symbol, offline=offline)
    if not cik:
        return {"available": False, "symbol": symbol.upper(), "items": [],
                "reason": "no CIK for this symbol, so EDGAR has no filings to read"}
    try:
        rows = edgar.recent_filings(cik, forms=("4",), limit=limit, offline=offline)
    except (net.HttpError, ET.ParseError) as exc:
        return {"available": False, "symbol": symbol.upper(), "items": [], "reason": str(exc)}

    items, failures = [], []
    for row in rows:
        try:
            parsed = sec_forms.fetch_form_4(row["url"], offline=offline)
        except Exception as exc:
            failures.append({"filed": row.get("filing_date", ""), "error": str(exc)})
            continue
        items.append({
            "filed": row.get("filing_date", ""),
            "owner": parsed["owner"],
            "title": parsed["officer_title"],
            "is_director": parsed["is_director"],
            "is_officer": parsed["is_officer"],
            "transactions": parsed["transactions"],
            "totals": parsed["totals"],
            "url": parsed["url"],
        })

    buys = [t for item in items for t in item["transactions"] if t["code"] == "P"]
    sells = [t for item in items for t in item["transactions"] if t["code"] == "S"]
    return {
        "available": bool(items),
        "symbol": symbol.upper(),
        "source": "SEC EDGAR Form 4 filings (amounts parsed from the filing XML)",
        "items": items,
        "failures": failures,
        "summary": {
            "filings": len(items),
            "purchases": len(buys),
            "purchase_value": sum(t["value"] or 0.0 for t in buys),
            "sales": len(sells),
            "sale_value": sum(t["value"] or 0.0 for t in sells),
        },
        "note": ("A purchase or a sale is a fact from the filing, not a signal: insiders sell for many reasons. "
                 "Codes follow SEC conventions (P purchase, S sale, A award, M option exercise, F withholding)."),
    }


def availability() -> list[dict]:
    return [
        {"factor": "Price momentum", "status": "available", "source": "Yahoo Finance chart API", "free": True},
        {"factor": "Company filings (8-K, 10-Q, 10-K, 20-F, Form 4)", "status": "available", "source": "SEC EDGAR submissions API", "free": True},
        {"factor": "Company news headlines", "status": "available", "source": "Google News RSS", "free": True},
        {"factor": "Startup funding rounds / IPO pipeline (US)", "status": "available", "source": "SEC EDGAR Form D and S-1 feeds", "free": True},
        {"factor": "Startup funding rounds (Egypt / Gulf)", "status": "not available", "source": "MAGNiTT, Crunchbase (paid)", "free": False},
        {"factor": "Analyst estimates, price targets, consensus growth", "status": "not available", "source": "FMP, EODHD, Zacks (paid)", "free": False},
        {"factor": "Options flow / short interest history", "status": "not available", "source": "exchange data feeds (paid)", "free": False},
        {"factor": "Insider buying/selling amounts", "status": "available", "source": "SEC EDGAR Form 4 filings, amounts parsed from the XML (US issuers only)", "free": True},
        {"factor": "Real-time quotes / order book", "status": "not available", "source": "broker feed; this tool is end-of-day only", "free": False},
        {"factor": "Economic calendar / rates decisions", "status": "not available", "source": "Forex Factory calendar (scrape or paid API)", "free": False},
    ]
