# -*- coding: utf-8 -*-
"""Provider-neutral fundamentals.

Two providers, deliberately different in quality:

* ``edgar``  - US registrants. Every figure carries the XBRL tag, the form,
  the period and the accession number it came from. This is the provider to
  trust; it is used first whenever the ticker has a CIK.
* ``yahoo``  - anything else (Saudi 2222.SR, Egyptian COMI.CA, ...) via the
  optional ``yfinance`` package. Yahoo restates and reformats, gives no
  accession numbers, and sometimes reports a field as NaN. Numbers from here
  are labelled as such and any NaN becomes "unknown", never zero.

A field that no provider can supply stays ``None`` and is listed in
``missing``. It is never filled with an assumption: the Sharia screen refuses
to call a ratio compliant when its numerator or denominator is unknown.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import edgar


@dataclass
class Value:
    number: float | None
    unit: str
    source: str
    note: str = ""
    period: str = ""


@dataclass
class Fundamentals:
    symbol: str
    provider: str
    currency: str = ""
    period_end: str = ""
    company_name: str = ""
    sic: str = ""
    sic_description: str = ""
    sector: str = ""
    industry: str = ""
    market_cap: float | None = None
    market_cap_source: str = ""
    fields: dict[str, Value] = field(default_factory=dict)
    missing: dict[str, str] = field(default_factory=dict)

    def get(self, key: str) -> float | None:
        value = self.fields.get(key)
        return None if value is None else value.number

    def set(self, key: str, number: float | None, unit: str, source: str, note: str = "", period: str = ""):
        if number is None:
            self.missing[key] = note or "not reported"
        else:
            self.fields[key] = Value(number=float(number), unit=unit, source=source, note=note, period=period)

    def override(self, key: str, number: float, source: str, note: str = "", period: str = ""):
        """Insert a number the user looked up by hand, with its citation."""
        self.fields[key] = Value(number=float(number), unit=self.currency, source=source, note=note, period=period)
        self.missing.pop(key, None)

    def mixed_periods(self) -> list[str]:
        # shares_outstanding is a cover-page figure dated after the balance
        # sheet date; it is not a period mismatch.
        skip = {"shares_outstanding"}
        periods = {v.period for k, v in self.fields.items() if v.period and k not in skip}
        return sorted(periods) if len(periods) > 1 else []

    def provenance(self, key: str) -> str:
        value = self.fields.get(key)
        if value is None:
            return self.missing.get(key, "not available")
        return value.source + (f" ({value.note})" if value.note else "")


# --------------------------------------------------------------------------
# EDGAR provider
# --------------------------------------------------------------------------

TAG_CHAINS = {
    # field: (tags tried in order, unit)
    "total_assets": (["Assets"], "USD"),
    "cash": (
        ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
        "USD",
    ),
    "short_term_investments": (
        ["ShortTermInvestments", "MarketableSecuritiesCurrent", "OtherShortTermInvestments"],
        "USD",
    ),
    "receivables": (
        ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent", "AccountsNotesAndLoansReceivableNetCurrent"],
        "USD",
    ),
    "revenue": (
        [
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
        ],
        "USD",
    ),
    "interest_income": (
        ["InvestmentIncomeInterest", "InterestIncomeOperating", "InterestIncomeExpenseNonoperating"],
        "USD",
    ),
    "net_income": (["NetIncomeLoss"], "USD"),
    "operating_income": (["OperatingIncomeLoss"], "USD"),
    "depreciation_amortization": (
        ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet", "Depreciation"],
        "USD",
    ),
    "operating_cash_flow": (["NetCashProvidedByUsedInOperatingActivities"], "USD"),
    "capex": (["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"], "USD"),
    "shares_outstanding": (["EntityCommonStockSharesOutstanding"], "shares"),
    "current_liabilities": (["LiabilitiesCurrent"], "USD"),
    "inventory": (["InventoryNet", "InventoryGross"], "USD"),
}

DEBT_COMBINED = ["DebtLongtermAndShorttermCombinedAmount", "LongTermDebtAndCapitalLeaseObligations", "LongTermDebt"]
DEBT_PARTS = ["LongTermDebtNoncurrent", "DebtCurrent"]


def from_edgar(symbol: str, offline: bool = False) -> Fundamentals:
    cik = edgar.ticker_to_cik(symbol, offline=offline)
    if cik is None:
        raise LookupError(f"{symbol} has no SEC CIK (not a US registrant)")
    facts = edgar.company_facts(cik, offline=offline)
    subs = edgar.submissions(cik, offline=offline)

    fund = Fundamentals(
        symbol=symbol.upper(),
        provider="edgar",
        currency="USD",
        company_name=facts.get("entityName", ""),
        sic=str(subs.get("sic", "")),
        sic_description=subs.get("sicDescription", ""),
    )

    for key, (tags, unit) in TAG_CHAINS.items():
        fact = edgar.pick(facts, tags, unit=unit, cik=cik)
        if fact is None:
            fund.missing[key] = f"no XBRL tag found among {', '.join(tags)}"
            continue
        note = ""
        if key == "interest_income" and fact.value < 0:
            note = "reported as a negative (expense) figure; absolute value used"
            fact = edgar.Fact(
                value=abs(fact.value),
                unit=fact.unit,
                tag=fact.tag,
                namespace=fact.namespace,
                form=fact.form,
                period_end=fact.period_end,
                filed=fact.filed,
                accn=fact.accn,
                cik=fact.cik,
            )
        fund.set(key, fact.value, fact.unit, fact.provenance, note, period=fact.period_end)
        if key == "total_assets":
            fund.period_end = fact.period_end

    # Debt: use a combined tag when the filer reports one, otherwise sum the
    # two-part fallback. If any needed part is missing, debt stays unknown.
    debt = edgar.pick(facts, DEBT_COMBINED, unit="USD", cik=cik)
    if debt is not None:
        fund.set("total_debt", debt.value, debt.unit, debt.provenance, period=debt.period_end)
    else:
        parts = {}
        for tag in DEBT_PARTS:
            fact = edgar.pick(facts, [tag], unit="USD", cik=cik)
            if fact is not None:
                parts[tag] = fact
        if len(parts) == len(DEBT_PARTS):
            total = sum(f.value for f in parts.values())
            source = " + ".join(f.provenance for f in parts.values())
            fund.set("total_debt", total, "USD", source, "summed from the two-part fallback",
                     period=max(f.period_end for f in parts.values()))
        else:
            fund.missing["total_debt"] = (
                "no combined debt tag and not all of "
                + ", ".join(DEBT_PARTS)
                + " reported; debt not summed by guesswork"
            )

    _combine_cash(fund)
    fund.sector = fund.sic_description
    return fund


def _combine_cash(fund: Fundamentals):
    """cash + short-term investments = the 'interest-taking deposits' numerator."""
    cash = fund.get("cash")
    sti = fund.get("short_term_investments")
    if cash is None:
        fund.missing["cash_and_interest_securities"] = "cash is unknown"
        return
    total = cash + (sti or 0.0)
    note = "cash + short-term investments" if sti is not None else "short-term investments not reported; cash only (may understate the ratio)"
    fund.set("cash_and_interest_securities", total, fund.currency,
             fund.provenance("cash") + ((" + " + fund.provenance("short_term_investments")) if sti is not None else ""),
             note)


# --------------------------------------------------------------------------
# Yahoo provider (optional dependency: yfinance)
# --------------------------------------------------------------------------

YAHOO_BALANCE_ROWS = {
    "total_assets": ["Total Assets"],
    "total_debt": ["Total Debt"],
    "cash": ["Cash And Cash Equivalents", "Cash Financial", "Cash Equivalents"],
    "receivables": ["Accounts Receivable", "Gross Accounts Receivable"],
    "shares_outstanding": ["Ordinary Shares Number", "Share Issued"],
    "inventory": ["Inventory"],
    "current_liabilities": ["Current Liabilities"],
}
YAHOO_INCOME_ROWS = {
    "revenue": ["Total Revenue", "Operating Revenue"],
    "interest_income": ["Interest Income", "Interest Income Non Operating"],
    "net_income": ["Net Income", "Net Income Common Stockholders"],
    "operating_income": ["Operating Income", "EBIT"],
    "depreciation_amortization": ["Reconciled Depreciation"],
    "ebitda": ["Normalized EBITDA"],
}
# Yahoo sometimes reports cash and short-term investments as one combined row.
YAHOO_COMBINED_CASH = ["Cash Cash Equivalents And Short Term Investments"]
YAHOO_STI = ["Other Short Term Investments"]


def from_yahoo(symbol: str, offline: bool = False) -> Fundamentals:
    try:
        import yfinance as yf  # optional dependency
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise RuntimeError(
            "yfinance is not installed. Run: pip install -r requirements.txt"
        ) from exc
    if offline:
        raise RuntimeError("the yahoo provider cannot run offline")

    ticker = yf.Ticker(symbol)
    balance = ticker.balance_sheet
    income = ticker.income_stmt
    info = ticker.info or {}
    if not info.get("sector") and not info.get("industry"):
        # Yahoo occasionally returns an empty info block under rate limiting;
        # one retry is enough to tell "missing" from "blocked".
        try:
            import time as _time

            _time.sleep(1.5)
            info = ticker.get_info() or info
        except Exception:
            pass

    fund = Fundamentals(
        symbol=symbol.upper(),
        provider="yahoo",
        currency=info.get("currency", "") or "",
        company_name=info.get("longName", "") or info.get("shortName", "") or "",
        sector=info.get("sector", "") or "",
        industry=info.get("industry", "") or "",
    )

    def column_for(frame, rows):
        """Newest column that reports at least one of the candidate rows."""
        if frame is None or frame.empty:
            return None
        present = [r for r in rows if r in frame.index]
        for column in list(frame.columns):  # newest first
            for row in present:
                value = frame.loc[row].get(column)
                if value is not None and value == value:
                    return column
        return None

    def value_at(frame, rows, column):
        if frame is None or frame.empty or column is None:
            return None
        for row in rows:
            if row not in frame.index:
                continue
            value = frame.loc[row].get(column)
            if value is not None and value == value:
                return float(value), row
        return None

    # Pick ONE fiscal period and read every field from that same column.
    # Falling back to an older column for a single field silently mixes years,
    # so a missing cell stays missing instead.
    balance_period = column_for(balance, YAHOO_BALANCE_ROWS["total_assets"])
    income_period = column_for(income, YAHOO_INCOME_ROWS["revenue"])
    period = balance_period
    if balance_period is not None and income_period is not None and str(income_period) < str(balance_period):
        # Balance sheet is newer than the income statement (common right after
        # a fiscal year closes). Use the income statement period so every
        # figure describes the same year.
        period = income_period
    period = str(period)[:10] if period is not None else None

    for key, rows in YAHOO_BALANCE_ROWS.items():
        got = value_at(balance, rows, period)
        if got is None:
            fund.missing[key] = f"Yahoo/yfinance has no '{rows[0]}' for period {period}"
        else:
            fund.set(key, got[0], fund.currency,
                     f"Yahoo Finance balance sheet row '{got[1]}' (period {period})", period=str(period)[:10])
    for key, rows in YAHOO_INCOME_ROWS.items():
        got = value_at(income, rows, period)
        if got is None:
            fund.missing[key] = f"Yahoo/yfinance has no '{rows[0]}' for period {period}"
        else:
            fund.set(key, got[0], fund.currency,
                     f"Yahoo Finance income statement row '{got[1]}' (period {period})", period=str(period)[:10])

    combined = value_at(balance, YAHOO_COMBINED_CASH, period)
    if combined is not None:
        fund.set("cash_and_interest_securities", combined[0], fund.currency,
                 f"Yahoo Finance balance sheet row '{combined[1]}' (period {period})",
                 "cash + short-term investments as reported on one combined row", period=str(period)[:10])
    else:
        sti = value_at(balance, YAHOO_STI, period)
        cash = fund.get("cash")
        if cash is not None:
            total = cash + (sti[0] if sti else 0.0)
            fund.set("cash_and_interest_securities", total, fund.currency,
                     "Yahoo Finance cash row + short-term investments row",
                     "" if sti else "no short-term investment row; cash only", period=str(period)[:10])

    if fund.get("total_assets") is None:
        fund.missing["total_assets"] = "Yahoo/yfinance balance sheet has no 'Total Assets'"
    fund.period_end = str(period)[:10] if period is not None else ""

    cap = info.get("marketCap")
    if cap:
        fund.market_cap = float(cap)
        fund.market_cap_source = f"Yahoo Finance quote field marketCap = {float(cap):,.0f} {fund.currency}"
    return fund


def load(symbol: str, offline: bool = False, prefer: str | None = None) -> Fundamentals:
    """Load fundamentals from the best available provider."""
    if prefer == "yahoo":
        return from_yahoo(symbol, offline=offline)
    if prefer == "edgar":
        return from_edgar(symbol, offline=offline)
    try:
        return from_edgar(symbol, offline=offline)
    except LookupError:
        return from_yahoo(symbol, offline=offline)
