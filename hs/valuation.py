# -*- coding: utf-8 -*-
"""Fair value: what it needs, where to get it, and the maths.

Read this before trusting any number this module prints.

A fair value is an *output of assumptions*. The data (revenue, cash flow,
debt, shares) can be pulled from filings; the assumptions (growth, discount
rate, terminal growth) cannot. This module therefore refuses to invent them:

* ``multiples()`` only uses reported figures and the live price. Every number
  it prints is arithmetic on data that exists.
* ``dcf()`` raises an error listing the missing assumption instead of filling
  in a "reasonable" default.

The free sources for each input are listed in ``INPUT_SOURCES`` below, with
the exact XBRL tag or URL. Paid sources are listed too, because for some
inputs (forward estimates, consensus growth) there is no free option.
"""
from __future__ import annotations

from .fundamentals import Fundamentals

INPUT_SOURCES = [
    {
        "input": "Revenue, net income, operating income",
        "free": "SEC EDGAR XBRL company facts (this tool)",
        "free_url": "https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json",
        "paid": "Financial Modeling Prep, EODHD, Alpha Vantage",
        "paid_url": "https://site.financialmodelingprep.com/developer/docs",
        "note": "Non-US listings: annual report PDF from the exchange, or a paid API.",
    },
    {
        "input": "Free cash flow (operating cash flow - capex)",
        "free": "SEC EDGAR XBRL: NetCashProvidedByUsedInOperatingActivities - PaymentsToAcquirePropertyPlantAndEquipment",
        "free_url": "https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json",
        "paid": "same as above",
        "paid_url": "",
        "note": "Computed in fundamentals.py, not assumed.",
    },
    {
        "input": "Shares outstanding and market capitalisation",
        "free": "EDGAR dei:EntityCommonStockSharesOutstanding x last close (Yahoo chart)",
        "free_url": "https://www.sec.gov/edgar/sec-api-documentation",
        "paid": "",
        "paid_url": "",
        "note": "Dilution from options/RSUs is not captured; the 10-K cover figure is.",
    },
    {
        "input": "Risk-free rate",
        "free": "FRED DGS10 (10-year US Treasury yield), CSV, no key",
        "free_url": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10",
        "paid": "",
        "paid_url": "",
        "note": "For a Saudi or Egyptian valuation a local sovereign yield is the right input; FRED also carries some series but not all.",
    },
    {
        "input": "Equity risk premium",
        "free": "Damodaran's published ERP table (NYU Stern), updated yearly",
        "free_url": "https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html",
        "paid": "",
        "paid_url": "",
        "note": "Free but you must copy the current number in; the tool will not guess it.",
    },
    {
        "input": "Forward EPS / consensus growth",
        "free": "not available",
        "free_url": "",
        "paid": "Financial Modeling Prep, EODHD, Zacks, Refinitiv",
        "paid_url": "https://eodhd.com/financial-apis/",
        "note": "There is no free, licensed source. This is the main reason the tool stops at multiples instead of publishing a target price.",
    },
    {
        "input": "Dividends per share",
        "free": "Yahoo chart API dividend events; EDGAR CommonStockDividendsPerShareDeclared",
        "free_url": "https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=5y&interval=1d&events=div",
        "paid": "",
        "paid_url": "",
        "note": "",
    },
]


def multiples(fund: Fundamentals, price: float) -> dict:
    """Market multiples built only from reported figures and the live price."""
    out: dict = {"price": price, "currency": fund.currency, "period_end": fund.period_end, "items": []}
    shares = fund.get("shares_outstanding")
    net_income = fund.get("net_income")
    ebitda = fund.get("ebitda")
    if ebitda is None:
        operating = fund.get("operating_income")
        dna = fund.get("depreciation_amortization")
        if operating is not None and dna is not None:
            ebitda = operating + dna
    revenue = fund.get("revenue")
    equity = fund.get("total_assets")
    debt = fund.get("total_debt")
    cash = fund.get("cash_and_interest_securities")

    market_cap = fund.market_cap or (shares * price if shares else None)
    if market_cap and net_income and net_income > 0:
        out["items"].append(("P/E", market_cap / net_income, "market cap / net income (both reported)"))
    if market_cap and revenue and revenue > 0:
        out["items"].append(("P/S", market_cap / revenue, "market cap / revenue (both reported)"))
    if market_cap and ebitda and ebitda > 0:
        ev = market_cap + (debt or 0) - (cash or 0)
        out["items"].append(("EV/EBITDA", ev / ebitda, "enterprise value / EBITDA; EBITDA = operating income + D&A when not reported directly"))
    if market_cap and shares and net_income:
        eps = net_income / shares
        out["eps"] = eps
        out["items"].append(("EPS (reported)", eps, "net income / shares outstanding"))
    if fund.get("capex") is not None and fund.get("operating_cash_flow") is not None:
        out["fcf"] = fund.get("operating_cash_flow") - fund.get("capex")
        out["items"].append(("FCF (reported)", out["fcf"], "operating cash flow - capex"))
    if market_cap and out.get("fcf") and out["fcf"] > 0:
        out["items"].append(("FCF yield", out["fcf"] / market_cap, "FCF / market cap"))
    out["market_cap"] = market_cap
    out["note"] = (
        "Multiples are arithmetic on reported figures and the last close. They are not a "
        "valuation opinion: a low multiple can mean cheap or can mean the market expects decline."
    )
    return out


REQUIRED_ASSUMPTIONS = {
    "fcf_base": "free cash flow of the base year (currency units)",
    "growth_rate": "annual FCF growth for the explicit period, as a decimal (0.08 = 8%)",
    "years": "number of explicit forecast years (integer)",
    "terminal_growth": "perpetual growth after the forecast, as a decimal",
    "discount_rate": "required return / WACC, as a decimal",
    "shares": "shares outstanding used for per-share value",
}


def dcf(
    fcf_base: float | None,
    growth_rate: float | None,
    years: int | None,
    terminal_growth: float | None,
    discount_rate: float | None,
    shares: float | None,
    net_debt: float = 0.0,
) -> dict:
    """Discounted cash flow. Every assumption is required; none is defaulted."""
    given = {
        "fcf_base": fcf_base,
        "growth_rate": growth_rate,
        "years": years,
        "terminal_growth": terminal_growth,
        "discount_rate": discount_rate,
        "shares": shares,
    }
    missing = [f"{k}: {REQUIRED_ASSUMPTIONS[k]}" for k, v in given.items() if v is None]
    if missing:
        raise ValueError("DCF cannot run without these assumptions:\n  - " + "\n  - ".join(missing))
    if discount_rate <= terminal_growth:
        raise ValueError("discount_rate must be greater than terminal_growth or the terminal value explodes")
    if shares <= 0:
        raise ValueError("shares must be positive")

    flows = []
    fcf = fcf_base
    pv_total = 0.0
    for year in range(1, int(years) + 1):
        fcf = fcf * (1 + growth_rate)
        pv = fcf / (1 + discount_rate) ** year
        pv_total += pv
        flows.append({"year": year, "fcf": fcf, "pv": pv})
    terminal_value = fcf * (1 + terminal_growth) / (discount_rate - terminal_growth)
    pv_terminal = terminal_value / (1 + discount_rate) ** int(years)
    enterprise_value = pv_total + pv_terminal
    equity_value = enterprise_value - net_debt
    per_share = equity_value / shares

    sensitivity = []
    for d in (discount_rate - 0.02, discount_rate - 0.01, discount_rate, discount_rate + 0.01, discount_rate + 0.02):
        row = {"discount_rate": d, "values": []}
        for g in (terminal_growth - 0.01, terminal_growth, terminal_growth + 0.01):
            if d <= g:
                row["values"].append(None)
                continue
            tv = fcf * (1 + g) / (d - g) / (1 + d) ** int(years)
            row["values"].append((pv_total + tv - net_debt) / shares)
        sensitivity.append(row)

    return {
        "assumptions": given,
        "net_debt": net_debt,
        "flows": flows,
        "terminal_value": terminal_value,
        "enterprise_value": enterprise_value,
        "equity_value": equity_value,
        "per_share": per_share,
        "sensitivity": sensitivity,
        "warning": (
            "This is assumption arithmetic, not a price target. Changing the discount rate by "
            "1 percentage point moves the answer more than most analysts' entire research note."
        ),
    }
