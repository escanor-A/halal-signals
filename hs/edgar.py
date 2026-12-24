# -*- coding: utf-8 -*-
"""SEC EDGAR access: ticker -> CIK, XBRL company facts, recent filings.

Why EDGAR: it is free, needs no API key, and every number comes with the
filing it was taken from (form, period, accession number). That means a
screen can point at the exact 10-K line instead of "some website said so".

Docs: https://www.sec.gov/edgar/sec-api-documentation
Rate policy: https://www.sec.gov/os/webmaster-faq#developers (max 10 req/s,
and identify yourself with a User-Agent that contains a contact address).

EDGAR covers US registrants only (10-K/20-F filers). Saudi, Egyptian and
other non-US listings have no EDGAR record; see docs/DATA-SOURCES.md.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import net

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
FILING_INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn_nodash}/{accn}-index.htm"

ANNUAL_FORMS = ("10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A")


@dataclass
class Fact:
    value: float
    unit: str
    tag: str
    namespace: str
    form: str
    period_end: str
    filed: str
    accn: str
    cik: int

    @property
    def url(self) -> str:
        return FILING_INDEX_URL.format(
            cik=self.cik, accn_nodash=self.accn.replace("-", ""), accn=self.accn
        )

    @property
    def provenance(self) -> str:
        return f"SEC XBRL {self.namespace}:{self.tag} = {self.value:,.0f} {self.unit}, {self.form} period ending {self.period_end}, filed {self.filed}"


def tickers(offline: bool = False) -> dict[str, dict]:
    payload = net.get_json(TICKERS_URL, ua=net.SEC_UA, ttl=7 * 24 * 3600, offline=offline)
    return {row["ticker"].upper(): row for row in payload.values()}


def ticker_to_cik(ticker: str, offline: bool = False) -> int | None:
    row = tickers(offline=offline).get(ticker.upper())
    return int(row["cik_str"]) if row else None


def submissions(cik: int, offline: bool = False) -> dict:
    return net.get_json(
        SUBMISSIONS_URL.format(cik=cik), ua=net.SEC_UA, ttl=6 * 3600, offline=offline
    )


def company_facts(cik: int, offline: bool = False) -> dict:
    return net.get_json(
        FACTS_URL.format(cik=cik), ua=net.SEC_UA, ttl=24 * 3600, offline=offline
    )


def _tag_payload(facts: dict, tag: str):
    for namespace in ("us-gaap", "ifrs-full", "dei", "srt"):
        node = facts.get("facts", {}).get(namespace, {}).get(tag)
        if node:
            return namespace, node
    return None, None


def pick(
    facts: dict,
    tags: list[str],
    unit: str | None = "USD",
    annual_only: bool = True,
    cik: int | None = None,
) -> Fact | None:
    """Return the newest reported value for the first tag that exists.

    Tags are tried in the order given; the caller decides that order and the
    order is documented next to the field it feeds (see fundamentals.py).
    """
    for tag in tags:
        namespace, node = _tag_payload(facts, tag)
        if not node:
            continue
        units = node.get("units", {})
        if unit and unit in units:
            entries = units[unit]
        elif units:
            entries = next(iter(units.values()))
            unit = next(iter(units.keys()))
        else:
            continue
        rows = [r for r in entries if r.get("val") is not None]
        if annual_only:
            annual = [r for r in rows if r.get("form") in ANNUAL_FORMS]
            if annual:
                rows = annual
        if not rows:
            continue
        rows.sort(key=lambda r: (r.get("end", ""), r.get("filed", "")), reverse=True)
        best = rows[0]
        return Fact(
            value=float(best["val"]),
            unit=unit or "",
            tag=tag,
            namespace=namespace,
            form=best.get("form", ""),
            period_end=best.get("end", ""),
            filed=best.get("filed", ""),
            accn=best.get("accn", ""),
            cik=int(cik or facts.get("cik") or 0),
        )
    return None


def recent_filings(cik: int, forms: tuple[str, ...] = (), limit: int = 20, offline: bool = False) -> list[dict]:
    data = submissions(cik, offline=offline)
    recent = data.get("filings", {}).get("recent", {})
    rows = []
    for i, form in enumerate(recent.get("form", [])):
        if forms and form not in forms:
            continue
        rows.append(
            {
                "form": form,
                "filing_date": recent["filingDate"][i],
                "report_date": recent["reportDate"][i],
                "accession": recent["accessionNumber"][i],
                "document": recent["primaryDocument"][i],
                "description": (recent.get("primaryDocDescription") or [""] * (i + 1))[i],
                "url": "https://www.sec.gov/Archives/edgar/data/{cik}/{accn}/{doc}".format(
                    cik=cik,
                    accn=recent["accessionNumber"][i].replace("-", ""),
                    doc=recent["primaryDocument"][i],
                ),
            }
        )
        if len(rows) >= limit:
            break
    return rows
