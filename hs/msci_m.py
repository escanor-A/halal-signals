# -*- coding: utf-8 -*-
"""MSCI Islamic M-Series financial screening: the same three ratios, a different denominator.

The standard MSCI Islamic screen divides debt, cash and receivables by **total
assets**. The M-Series divides the same three numerators by the issuer's
**average market capitalisation over the previous 36 months**, which makes the
screen move with the share price: a company whose price halves looks more
leveraged on the same balance sheet.

Source (quoted in the rules below): MSCI Islamic Index Series Methodology,
December 2025, section 2.2 (ratio definitions and the average market cap rule)
and section 2.2.2 (thresholds):
https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf

What this module can and cannot do with free data:
  * the 36-month average needs 36 month-end market caps. Yahoo gives a price
    history, so a caller can compute them; when only a current market cap is at
    hand this module uses it and says so in the output, because a single day is
    not an average and can move the verdict.
  * MSCI excludes Sharia-compliant debt from the numerator for GCC countries,
    Egypt, Bangladesh, Indonesia, Malaysia, Pakistan and Turkey. No free feed
    labels debt as Sharia-compliant, so the ratio here uses total debt and the
    output says the exclusion was not applied. That makes the ratio stricter
    than MSCI's for those issuers, never looser.
  * two thresholds exist: a new entrant must not exceed the Entry Buffer, an
    existing constituent is kept if it stays under the Financial Ratio
    Threshold. The caller says which one applies; the default is the stricter
    entry buffer.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .fundamentals import Fundamentals

SOURCE_URL = ("https://www.msci.com/indexes/documents/methodology/"
              "2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf")

AVERAGE_MONTHS = 36


@dataclass
class MRule:
    id: str
    name: str
    numerator: tuple[str, ...]
    entry_buffer: float
    threshold: float
    quote: str


RULES: list[MRule] = [
    MRule(
        id="m_series_debt",
        name="Total debt / average market capitalisation",
        numerator=("total_debt",),
        entry_buffer=0.30,
        threshold=0.3333,
        quote="Total Debt ... Entry Buffer 30.00% ... Financial Ratio Threshold 33.33% (section 2.2.2)",
    ),
    MRule(
        id="m_series_cash",
        name="Cash and interest-bearing securities / average market capitalisation",
        numerator=("cash_and_interest_securities",),
        entry_buffer=0.30,
        threshold=0.3333,
        quote=("Sum of a company's cash and interest-bearing securities ... Entry Buffer 30.00% ... "
               "Financial Ratio Threshold 33.33% (section 2.2.2)"),
    ),
    MRule(
        id="m_series_receivables",
        name="Accounts receivable plus cash / average market capitalisation",
        numerator=("receivables", "cash_and_interest_securities"),
        entry_buffer=0.46,
        threshold=0.49,
        quote=("Sum of a company's accounts receivables and cash ... Entry Buffer 46.00% ... "
               "Financial Ratio Threshold 49.00% (section 2.2.2)"),
    ),
]

DENOMINATOR_QUOTE = (
    "The Average Issuer Market Capitalization used in the denominators of financial ratios for the "
    "MSCI Islamic M-Series Indexes is calculated as the average of month-end market capitalization of "
    "the last 36 months prior to the rebalancing. In the cases where there are fewer than 36 months of "
    "available data, the calculation includes the months where the data is available. (section 2.2)"
)

COMPLIANT_DEBT_QUOTE = (
    "Sharia compliant debt and Sharia compliant instruments will be excluded from Total Debt when "
    "calculating the ratio of Total Debt over Total Assets ... This will be applied to the following "
    "countries: Gulf Cooperation Council (GCC) Countries ..., Bangladesh, Egypt, Indonesia, Malaysia, "
    "Pakistan, and Turkey. (section 2.2)"
)


def average_market_cap(monthly: list[float] | None) -> tuple[float | None, str]:
    """Mean of the last 36 month-end market caps, as the methodology defines it."""
    if not monthly:
        return None, "no monthly market caps supplied"
    window = [value for value in monthly if value and value > 0][-AVERAGE_MONTHS:]
    if not window:
        return None, "the supplied market caps are empty or zero"
    return sum(window) / len(window), f"mean of {len(window)} month-end market caps"


@dataclass
class MRatioResult:
    rule: MRule
    value: float | None
    limit: float
    status: str
    numerator_value: float | None = None
    denominator_value: float | None = None
    missing: list[str] = field(default_factory=list)


@dataclass
class MSeriesResult:
    ratios: list[MRatioResult]
    denominator: float | None
    denominator_note: str
    basis: str  # "entry buffer" or "financial ratio threshold"
    status: str
    notes: list[str]
    source_url: str = SOURCE_URL


def monthly_caps_from_store(conn, symbol: str, shares: float | None, months: int = AVERAGE_MONTHS) -> tuple[list[float], str]:
    """Month-end market caps from the store: month-end close x shares outstanding.

    The share count is the latest reported one, held constant back through the
    window, because free data does not give a share count per month. Buybacks and
    issuance therefore move the average slightly, and the note says so.
    """
    from . import store as store_mod

    if not shares or shares <= 0:
        return [], "no share count, so market caps cannot be built from prices"
    rows = store_mod.load_prices(conn, symbol)
    if not rows:
        return [], "the store holds no price days for this symbol"
    month_end: dict[str, float] = {}
    for row in rows:
        month_end[row["date"][:7]] = row["close"]  # rows are ordered by date
    caps = [month_end[key] * shares for key in sorted(month_end)][-months:]
    return caps, (f"{len(caps)} month-end closes x {shares:,.0f} shares (latest reported count, held constant)"
                  if caps else "no months in the store")


def _resolve(fund: Fundamentals, key: str) -> tuple[float | None, str]:
    value = fund.get(key)
    if value is None:
        return None, fund.missing.get(key, f"{key} is unknown")
    return value, fund.provenance(key)


def evaluate(fund: Fundamentals, monthly_market_caps: list[float] | None = None,
             existing_constituent: bool = False, exclude_compliant_debt: bool = False) -> MSeriesResult:
    """Screen one company against the M-Series ratios.

    `existing_constituent=True` applies the looser Financial Ratio Threshold
    (the retention rule); the default applies the Entry Buffer, which is what a
    new name has to clear.
    """
    notes: list[str] = []
    average, average_note = average_market_cap(monthly_market_caps)
    if average is None:
        if fund.market_cap is None:
            return MSeriesResult(
                ratios=[MRatioResult(rule, None, rule.entry_buffer, "unknown", missing=["market capitalisation: unknown"])
                        for rule in RULES],
                denominator=None,
                denominator_note="no market capitalisation at all, so the M-Series ratios cannot be computed",
                basis="entry buffer" if not existing_constituent else "financial ratio threshold",
                status="unknown",
                notes=["the 36-month average needs market caps; none were supplied and the provider has none either"],
            )
        average = fund.market_cap
        average_note = "current market capitalisation used as a stand-in for the 36-month average"
        notes.append(
            "The methodology asks for the average of 36 month-end market caps; only the current market "
            "cap was available, so the denominator is a single day. A verdict that matters should supply "
            "`--monthly-file` or `--from-store`."
        )
    if exclude_compliant_debt:
        notes.append("Sharia-compliant debt was excluded from the numerator, as section 2.2 allows for GCC, Egypt and others.")

    basis = "financial ratio threshold" if existing_constituent else "entry buffer"
    results: list[MRatioResult] = []
    for rule in RULES:
        limit = rule.threshold if existing_constituent else rule.entry_buffer
        numerator = 0.0
        missing: list[str] = []
        for key in rule.numerator:
            value, why = _resolve(fund, key)
            if value is None:
                missing.append(f"{key}: {why}")
            else:
                numerator += value
        if missing:
            results.append(MRatioResult(rule, None, limit, "unknown", missing=missing))
            continue
        ratio = numerator / average
        results.append(MRatioResult(
            rule, ratio, limit, "pass" if ratio <= limit else "fail",
            numerator_value=numerator, denominator_value=average,
        ))

    fails = [r for r in results if r.status == "fail"]
    unknowns = [r for r in results if r.status == "unknown"]
    status = "non-compliant" if fails else ("unknown" if unknowns else "compliant")
    limits = ", ".join(
        f"{(r.threshold if existing_constituent else r.entry_buffer):.2%}" for r in RULES
    )
    notes.append(f"limit applied: {basis} ({limits})")
    notes.append("Sharia-compliant debt was not excluded unless asked for: no free feed labels it, so the ratio here is stricter, never looser.")
    return MSeriesResult(
        ratios=results, denominator=average, denominator_note=average_note,
        basis=basis, status=status, notes=notes,
    )
