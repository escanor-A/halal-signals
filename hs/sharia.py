# -*- coding: utf-8 -*-
"""Sharia screening: business activity + financial ratios.

Every threshold in this file comes from a published standard and carries its
source name and URL. Nothing here is a made-up percentage. The two standards
implemented are:

1. AAOIFI Shari'ah Standard No. 21 "Financial Paper (Shares and Bonds)",
   sections 3/4/2, 3/4/3, 3/4/4 and 3/4/6.
   https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds
   (working copy used: https://documents.pse.com.ph/wp-content/uploads/sites/15/2021/04/AAOIFI-Standard-No.-21-Rules-for-dealing-in-shares.pdf)

2. MSCI Islamic Index Series Methodology, December 2025, sections 2.1, 2.2.1
   and 2.3.
   https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf

Both are index/practice implementations of the same idea. They disagree on
the denominator (market cap vs total assets) and on some buffers, so the tool
reports both and never merges them into one invented "score".

What this module cannot see: a company's revenue split by activity. EDGAR
XBRL reports totals, not the share of revenue from alcohol or interest.
MSCI solves that with paid screening data (MSCI Solutions / Ideal Ratings).
Here, business activity is a *proxy* built from the SEC SIC code, and it says
so in its output.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .fundamentals import Fundamentals

AAOIFI_URL = "https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds"
AAOIFI_COPY_URL = "https://documents.pse.com.ph/wp-content/uploads/sites/15/2021/04/AAOIFI-Standard-No.-21-Rules-for-dealing-in-shares.pdf"
MSCI_URL = "https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf"

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"


@dataclass
class RatioRule:
    id: str
    standard: str
    name: str
    numerator: tuple[str, ...]
    denominator: str
    threshold: float
    source_name: str
    source_url: str
    quote: str
    note: str = ""


RULES: list[RatioRule] = [
    RatioRule(
        id="aaoifi_debt_30",
        standard="AAOIFI SS 21",
        name="Interest-bearing debt / market capitalisation",
        numerator=("total_debt",),
        denominator="market_cap",
        threshold=0.30,
        source_name="AAOIFI Shari'ah Standard No. 21, para 3/4/2",
        source_url=AAOIFI_URL,
        quote=(
            "the collective amount raised as loan on interest - whether long-term or short-term "
            "debt - does not exceed 30% of the market capitalization of the corporation"
        ),
    ),
    RatioRule(
        id="aaoifi_deposits_30",
        standard="AAOIFI SS 21",
        name="Interest-taking deposits / market capitalisation",
        numerator=("cash_and_interest_securities",),
        denominator="market_cap",
        threshold=0.30,
        source_name="AAOIFI Shari'ah Standard No. 21, para 3/4/3",
        source_url=AAOIFI_URL,
        quote=(
            "the total amount of interest-taking deposits, whether short-, medium- or long-term, "
            "shall not exceed 30% of the market capitalization of total equity"
        ),
        note="Deposits and short-term interest-bearing investments are used as the proxy for 'interest-taking deposits'.",
    ),
    RatioRule(
        id="aaoifi_income_5",
        standard="AAOIFI SS 21",
        name="Income from prohibited components / total income",
        numerator=("interest_income",),
        denominator="total_income",
        threshold=0.05,
        source_name="AAOIFI Shari'ah Standard No. 21, para 3/4/4",
        source_url=AAOIFI_URL,
        quote=(
            "the amount of income generated from prohibited component does not exceed 5% of the "
            "total income of the corporation"
        ),
        note="Interest income stands in for prohibited income; revenue from a prohibited activity is not separately disclosed in XBRL.",
    ),
    RatioRule(
        id="msci_debt_assets_33",
        standard="MSCI Islamic",
        name="Total debt / total assets",
        numerator=("total_debt",),
        denominator="total_assets",
        threshold=0.3333,
        source_name="MSCI Islamic Index Series Methodology (Dec 2025), section 2.2.1",
        source_url=MSCI_URL,
        quote="Total Debt / Total Assets, Financial Ratio Threshold 33.33% (entry buffer 30.00%, exit buffer 35.00%)",
    ),
    RatioRule(
        id="msci_cash_assets_33",
        standard="MSCI Islamic",
        name="Cash and interest-bearing securities / total assets",
        numerator=("cash_and_interest_securities",),
        denominator="total_assets",
        threshold=0.3333,
        source_name="MSCI Islamic Index Series Methodology (Dec 2025), section 2.2.1",
        source_url=MSCI_URL,
        quote="Sum of cash and interest-bearing securities / Total Assets, Financial Ratio Threshold 33.33% (entry buffer 30.00%)",
    ),
    RatioRule(
        id="msci_receivables_70",
        standard="MSCI Islamic",
        name="Accounts receivable plus cash / total assets",
        numerator=("receivables", "cash_and_interest_securities"),
        denominator="total_assets",
        threshold=0.70,
        source_name="MSCI Islamic Index Series Methodology (Dec 2025), section 2.2.1",
        source_url=MSCI_URL,
        quote="Sum of accounts receivables and cash / Total Assets, Financial Ratio Threshold 70.00% (entry buffer 46.00%)",
    ),
    RatioRule(
        id="msci_income_5",
        standard="MSCI Islamic",
        name="Non-permissible revenue including interest income / total income",
        numerator=("interest_income",),
        denominator="total_income",
        threshold=0.05,
        source_name="MSCI Islamic Index Series Methodology (Dec 2025), section 2.1 footnote 4",
        source_url=MSCI_URL,
        quote=(
            "derive more than 5% of their revenue (cumulatively) from the following activities ... "
            "(Sum of Revenue from prohibited activities including Interest Income) / (Total Income)"
        ),
        note="Only the interest-income part is measurable from XBRL; prohibited-activity revenue is not.",
    ),
]


# --------------------------------------------------------------------------
# Business activity proxy
# --------------------------------------------------------------------------

@dataclass
class ActivityFlag:
    category: str
    strength: str  # "exclude" or "review"
    sic_ranges: tuple[tuple[int, int], ...] = ()
    keywords: tuple[str, ...] = ()
    why: str = ""


# SIC codes are a coarse industry label, not a revenue breakdown. The mapping
# below follows the prohibited-activity list in MSCI Islamic Index Series
# Methodology (Dec 2025) section 2.1; the SIC ranges are our own proxy choice
# and are documented in docs/SOURCES.md as such.
ACTIVITY_FLAGS: list[ActivityFlag] = [
    ActivityFlag("Alcohol", "exclude", ((2082, 2085),), ("distiller", "brewery", "wine", "malt beverage", "beverage"),
                 "MSCI 2.1: distillers, vintners and producers of alcoholic beverages"),
    ActivityFlag("Tobacco", "exclude", ((2111, 2141),), ("tobacco", "cigarette", "cigar"),
                 "MSCI 2.1: cigarettes and other tobacco products manufacturers and retailers"),
    ActivityFlag("Pork related products", "review", ((2011, 2013),), ("pork", "meat packing", "sausage"),
                 "MSCI 2.1: manufacture and retail of pork products; SIC cannot separate pork from other meat"),
    ActivityFlag("Conventional banking", "exclude", ((6020, 6099),), ("bank", "banks", "commercial bank"),
                 "MSCI 2.1: commercial banks involved in retail banking, corporate lending, investment banking"),
    ActivityFlag("Conventional finance / credit", "exclude", ((6100, 6199),), ("credit services", "consumer finance", "mortgage", "capital markets", "asset management", "financial conglomerates"),
                 "MSCI 2.1: credit agencies, consumer finance, mortgage services, pawn shops"),
    ActivityFlag("Insurance", "exclude", ((6311, 6411),), ("insurance", "reinsurance"),
                 "MSCI 2.1: providers of financial services including insurance"),
    ActivityFlag("Investment management / brokerage", "exclude", ((6200, 6299), (6710, 6799)),
                 ("investment", "broker", "securities", "asset management", "holding company"),
                 "MSCI 2.1: investment banking, brokerage, mutual funds, securities lending"),
    ActivityFlag("Defense / weapons", "exclude", ((3760, 3769), (3480, 3489)), ("ordnance", "missile", "defense"),
                 "MSCI 2.1: manufacturers of military aerospace and defense equipment, parts or products"),
    ActivityFlag("Aircraft (dual use)", "review", ((3720, 3729),), ("aircraft", "aerospace"),
                 "Aircraft manufacturers can be military suppliers; MSCI screens the actual revenue split"),
    ActivityFlag("Gambling / casino", "exclude", ((7993, 7999),), ("casino", "gambling", "lottery", "betting"),
                 "MSCI 2.1: casinos and gaming facilities, lottery and betting services"),
    ActivityFlag("Hotels", "exclude", ((7011, 7011),), ("hotel", "casino hotel"),
                 "MSCI 2.1: owners and operators of hotels (GCC operators of sharia-compliant hotels are excluded from the prohibition)"),
    ActivityFlag("Cinema / broadcasting", "exclude", ((7812, 7841),), ("motion picture", "television", "broadcast"),
                 "MSCI 2.1: production, distribution and screening of movies and television shows"),
    ActivityFlag("Music", "exclude", ((3652, 3652),), ("phonograph", "record", "music"),
                 "MSCI 2.1: producers and distributors of music and musical instruments"),
    ActivityFlag("Adult entertainment", "review", (), ("adult entertainment", "dating"),
                 "MSCI 2.1: adult entertainment and online dating services"),
    ActivityFlag("Cannabis", "review", ((2833, 2833),), ("cannabis", "marijuana"),
                 "MSCI 2.1 footnote 6: cannabis manufacture and retail, except medical/pharmaceutical use"),
]


@dataclass
class ActivityResult:
    status: str  # pass / review / exclude / unknown
    matches: list[dict] = field(default_factory=list)
    sic: str = ""
    sic_description: str = ""
    note: str = ""


def business_activity(fund: Fundamentals, override: dict | None = None) -> ActivityResult:
    """Business screen: a supplied revenue split wins over the SIC proxy."""
    override = override or {}
    if override.get("segments"):
        from . import revenue_split

        split = revenue_split.evaluate(override, reported_revenue=fund.get("revenue"))
        shaped = revenue_split.to_activity_result(split)
        return ActivityResult(
            status=shaped["status"],
            matches=shaped["matches"],
            sic=fund.sic,
            sic_description=shaped["sic_description"],
            note=shaped["note"],
        )
    if override.get("prohibited_revenue_pct") is not None:
        pct = float(override["prohibited_revenue_pct"])
        source = override.get("source", "manual input")
        status = "exclude" if pct > 5.0 else "pass"
        return ActivityResult(
            status=status,
            matches=[{"category": "manual revenue split", "strength": status, "evidence": f"{pct}% of revenue ({source})"}],
            sic=fund.sic,
            sic_description=fund.sic_description,
            note="Screened from a manually supplied revenue split.",
        )

    if not fund.sic:
        # Non-US filers have no SIC. Yahoo does give a sector/industry label,
        # which is coarse but is still a real classification, so use it and
        # label it as such.
        text = f"{fund.sector} {fund.industry}".lower()
        if not text.strip():
            return ActivityResult(
                status="unknown",
                sic="",
                sic_description=fund.sic_description,
                note=(
                    "No industry classification from this provider. Business activity cannot be "
                    "screened from nothing; supply the revenue split manually with a JSON override file passed to --override (see README, section 'When a field is missing')."
                ),
            )
        matches = []
        for flag in ACTIVITY_FLAGS:
            if any(word in text for word in flag.keywords):
                matches.append(
                    {
                        "category": flag.category,
                        "strength": flag.strength,
                        "evidence": f"provider industry text: {fund.sector} / {fund.industry}",
                        "why": flag.why,
                    }
                )
        if any(m["strength"] == "exclude" for m in matches):
            status = "exclude"
        elif matches:
            status = "review"
        else:
            status = "pass"
        return ActivityResult(
            status=status,
            matches=matches,
            sic="",
            sic_description=f"{fund.sector} / {fund.industry}".strip(" /"),
            note=(
                "No SEC SIC code for this listing. Screening used the provider's sector/industry "
                "label, which is a broad category, not a revenue split."
            ),
        )

    sic = int(fund.sic) if str(fund.sic).isdigit() else -1
    haystack = f"{fund.sic_description} {fund.industry} {fund.sector}".lower()
    matches = []
    for flag in ACTIVITY_FLAGS:
        hit_range = any(lo <= sic <= hi for lo, hi in flag.sic_ranges)
        hit_word = any(word in haystack for word in flag.keywords)
        if hit_range or hit_word:
            evidence = []
            if hit_range:
                evidence.append(f"SIC {sic}")
            if hit_word:
                evidence.append("industry text match")
            matches.append(
                {
                    "category": flag.category,
                    "strength": flag.strength,
                    "evidence": ", ".join(evidence) + f" ({fund.sic_description or fund.industry})",
                    "why": flag.why,
                }
            )
    if any(m["strength"] == "exclude" for m in matches):
        status = "exclude"
    elif matches:
        status = "review"
    else:
        status = "pass"
    return ActivityResult(
        status=status,
        matches=matches,
        sic=fund.sic,
        sic_description=fund.sic_description,
        note=(
            "Proxy screen: MSCI excludes a company when more than 5% of revenue comes from a "
            "prohibited activity, and revenue splits are not in XBRL. A match here means 'look at "
            "the segment note', not 'this is haram'."
        ),
    )


# --------------------------------------------------------------------------
# Ratio evaluation
# --------------------------------------------------------------------------

@dataclass
class RatioResult:
    rule: RatioRule
    value: float | None
    status: str
    numerator_value: float | None = None
    denominator_value: float | None = None
    missing: list[str] = field(default_factory=list)
    detail: str = ""


def _total_income(fund: Fundamentals) -> tuple[float | None, str]:
    revenue = fund.get("revenue")
    interest = fund.get("interest_income")
    if revenue is None:
        return None, "revenue is unknown, so total income is unknown"
    if interest is None:
        return None, "interest income is unknown, so total income is unknown"
    return revenue + interest, "total income = revenue + interest income (MSCI definition)"


def _resolve(fund: Fundamentals, key: str) -> tuple[float | None, str]:
    if key == "total_income":
        return _total_income(fund)
    if key == "market_cap":
        if fund.market_cap is None:
            return None, "market capitalisation is unknown"
        return fund.market_cap, fund.market_cap_source
    value = fund.get(key)
    if value is None:
        return None, fund.missing.get(key, f"{key} is unknown")
    return value, fund.provenance(key)


def evaluate_ratio(fund: Fundamentals, rule: RatioRule) -> RatioResult:
    numerator = 0.0
    missing: list[str] = []
    for key in rule.numerator:
        value, why = _resolve(fund, key)
        if value is None:
            missing.append(f"{key}: {why}")
        else:
            numerator += value
    denominator, denom_why = _resolve(fund, rule.denominator)
    if denominator is None:
        missing.append(f"{rule.denominator}: {denom_why}")
    if missing or not denominator:
        return RatioResult(
            rule=rule,
            value=None,
            status=UNKNOWN,
            missing=missing,
            detail="Cannot be computed without: " + "; ".join(missing),
        )
    value = numerator / denominator
    status = PASS if value <= rule.threshold else FAIL
    return RatioResult(
        rule=rule,
        value=value,
        status=status,
        numerator_value=numerator,
        denominator_value=denominator,
        detail=f"{numerator:,.0f} / {denominator:,.0f} = {value:.2%} against a {rule.threshold:.2%} limit",
    )


@dataclass
class ScreenResult:
    fund: Fundamentals
    activity: ActivityResult
    ratios: list[RatioResult]
    purification: dict
    verdict: str
    reasons: list[str] = field(default_factory=list)

    def by_standard(self) -> dict[str, list[RatioResult]]:
        out: dict[str, list[RatioResult]] = {}
        for ratio in self.ratios:
            out.setdefault(ratio.rule.standard, []).append(ratio)
        return out


def purification(fund: Fundamentals) -> dict:
    """How much of a dividend is purified, per the two standards."""
    revenue = fund.get("revenue")
    interest = fund.get("interest_income")
    out: dict = {
        "msci_dividend_adjustment_factor": None,
        "interest_share_of_income": None,
        "aaoifi_prohibited_income_per_share": None,
        "note": (
            "MSCI defines the factor as (Total Income - (Revenue from prohibited activities + "
            "Interest Income)) / Total Income (section 2.3). Only interest income is measurable "
            "from XBRL, so the figure here is an upper bound on what must be purified."
        ),
        "source_url": MSCI_URL,
    }
    if revenue is None or interest is None:
        return out
    total_income = revenue + interest
    if total_income <= 0:
        return out
    share = interest / total_income
    out["interest_share_of_income"] = share
    out["msci_dividend_adjustment_factor"] = 1.0 - share
    shares = fund.get("shares_outstanding")
    if shares:
        out["aaoifi_prohibited_income_per_share"] = interest / shares
        out["aaoifi_note"] = (
            "AAOIFI 3/4/6 requires the owner to eliminate the prohibited income attached to the "
            "shares held: interest income / shares outstanding, times the number of shares held."
        )
    return out


def screen(fund: Fundamentals, business_override: dict | None = None) -> ScreenResult:
    activity = business_activity(fund, override=business_override)
    ratios = [evaluate_ratio(fund, rule) for rule in RULES]

    fails = [r for r in ratios if r.status == FAIL]
    unknowns = [r for r in ratios if r.status == UNKNOWN]
    reasons: list[str] = []

    if activity.status == "exclude":
        verdict = "EXCLUDED - business activity"
        reasons.append("Industry proxy matches a prohibited activity in the MSCI list: " + ", ".join(m["category"] for m in activity.matches))
    elif fails:
        verdict = "NON-COMPLIANT - financial ratios"
        for ratio in fails:
            reasons.append(f"{ratio.rule.standard} {ratio.rule.name}: {ratio.value:.2%} > {ratio.rule.threshold:.2%}")
    elif unknowns:
        verdict = "INCOMPLETE - data missing"
        for ratio in unknowns:
            reasons.append(f"{ratio.rule.standard} {ratio.rule.name}: {ratio.detail}")
    elif activity.status == "review":
        verdict = "NEEDS REVIEW - business activity"
        reasons.append("Industry proxy needs a human read of the segment note before this can be called compliant.")
    else:
        verdict = "COMPLIANT - on the rules that could be computed"
        reasons.append("Every implemented ratio passed and no prohibited activity was detected by the proxy.")

    return ScreenResult(
        fund=fund,
        activity=activity,
        ratios=ratios,
        purification=purification(fund),
        verdict=verdict,
        reasons=reasons,
    )
