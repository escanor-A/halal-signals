# -*- coding: utf-8 -*-
"""Zakat on a share portfolio.

Every number that is a rule comes from a published standard:

* Rate: 2.5% over a lunar year, or 2.577% over a solar (Gregorian) year -
  AAOIFI Shari'ah Standard No. 35 (Zakah). Summary used:
  https://islamicfintech.org/aaoifi/ss-35-zakah.html ; standard page:
  https://aaoifi.com/ss-35-zakah/?lang=en
* Nisab: the value of 85 grams of pure gold or 595 grams of pure silver -
  AAOIFI SS 35, para 2/2/3 (as quoted by Cham Bank's zakat notice:
  https://chambank.com/shares-zakat?lang=en).
* Zakatable assets: cash, trade goods and receivables, minus short-term
  liabilities; fixed assets are not zakatable - AAOIFI SS 35.

Two methods, both in use, and the choice is the user's:

* **market value** (shares treated as trade goods): value x rate.
* **zakatable assets** (shares treated as long-term ownership): value x
  (zakatable assets / total assets) x rate.
  Method description: https://amalinvest.com/halal-investing/how-much-zakat-should-i-pay-on-stocks
  (updated October 2026), which matches AAOIFI's asset definition above.

The nisab needs a metal price in the user's currency. Gold and silver come
from Yahoo (GC=F, SI=F, USD per troy ounce) and the FX rate from Yahoo
(USDXXX=X). If either is unavailable the function says so and refuses to
print a nisab rather than guessing one.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import net
from .fundamentals import Fundamentals

RATE_LUNAR = 0.025
RATE_SOLAR = 0.02577
NISAB_GOLD_GRAMS = 85.0
NISAB_SILVER_GRAMS = 595.0
TROY_OUNCE_GRAMS = 31.1034768

METAL_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=5d&interval=1d"
FX_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=5d&interval=1d"

SOURCES = {
    "rate": "AAOIFI Shari'ah Standard No. 35 (Zakah): 2.5% lunar year, 2.577% solar year",
    "rate_url": "https://aaoifi.com/ss-35-zakah/?lang=en",
    "nisab": "AAOIFI SS 35, para 2/2/3: nisab is 85g of pure gold or 595g of pure silver",
    "nisab_url": "https://chambank.com/shares-zakat?lang=en",
    "zakatable": "AAOIFI SS 35: zakatable assets are cash, trade goods and receivables, less short-term liabilities",
    "methods": "Market-value method vs zakatable-assets method: https://amalinvest.com/halal-investing/how-much-zakat-should-i-pay-on-stocks (updated Oct 2026)",
}


def _last_close(symbol: str, offline: bool = False) -> float | None:
    payload = net.get_json(METAL_URL.format(symbol=symbol), ttl=6 * 3600, offline=offline)
    try:
        result = payload["chart"]["result"][0]
        closes = [c for c in result["indicators"]["quote"][0]["close"] if c is not None]
        return float(closes[-1]) if closes else None
    except (KeyError, IndexError, TypeError):
        return None


def metal_price_per_gram(symbol: str = "GC=F", offline: bool = False) -> float | None:
    """USD per gram, from the USD-per-ounce quote."""
    per_ounce = _last_close(symbol, offline=offline)
    if per_ounce is None:
        return None
    return per_ounce / TROY_OUNCE_GRAMS


def fx_to_usd_rate(currency: str, offline: bool = False) -> float | None:
    """How many units of `currency` one USD buys (1.0 for USD)."""
    currency = (currency or "USD").upper()
    if currency == "USD":
        return 1.0
    rate = _last_close(f"USD{currency}=X", offline=offline)
    return rate


def nisab(currency: str = "USD", metal: str = "gold", offline: bool = False) -> dict:
    symbol = "GC=F" if metal == "gold" else "SI=F"
    grams = NISAB_GOLD_GRAMS if metal == "gold" else NISAB_SILVER_GRAMS
    per_gram_usd = metal_price_per_gram(symbol, offline=offline)
    fx = fx_to_usd_rate(currency, offline=offline)
    out = {
        "currency": currency.upper(),
        "metal": metal,
        "grams": grams,
        "price_per_gram_usd": per_gram_usd,
        "fx_per_usd": fx,
        "nisab": None,
        "status": "unknown",
        "source_url": METAL_URL.format(symbol=symbol),
        "note": SOURCES["nisab"],
    }
    if per_gram_usd is None or fx is None:
        out["detail"] = "Could not read the metal price or the FX rate; nisab not computed."
        return out
    out["nisab"] = per_gram_usd * grams * fx
    out["status"] = "known"
    out["detail"] = (
        f"{grams:g}g x {per_gram_usd * fx:,.2f} {out['currency']}/g = {out['nisab']:,.2f} {out['currency']}"
    )
    return out


def zakatable_assets(fund: Fundamentals) -> dict:
    """Zakatable assets per the AAOIFI definition, from reported figures."""
    cash = fund.get("cash_and_interest_securities")
    receivables = fund.get("receivables")
    inventory = fund.get("inventory")
    liabilities = fund.get("current_liabilities")
    assets = fund.get("total_assets")
    shares = fund.get("shares_outstanding")
    missing = [
        name
        for name, value in (
            ("cash_and_interest_securities", cash),
            ("receivables", receivables),
            ("current_liabilities", liabilities),
            ("total_assets", assets),
            ("shares_outstanding", shares),
        )
        if value is None
    ]
    out = {
        "cash": cash,
        "receivables": receivables,
        "inventory": inventory,
        "current_liabilities": liabilities,
        "total_assets": assets,
        "shares_outstanding": shares,
        "zakatable_assets": None,
        "zakatable_per_share": None,
        "share_of_assets": None,
        "status": "unknown",
        "missing": missing,
        "note": SOURCES["zakatable"],
    }
    if missing:
        out["detail"] = "Cannot compute without: " + ", ".join(missing)
        return out
    gross = cash + receivables + (inventory or 0.0)
    net = max(0.0, gross - liabilities)
    out["zakatable_assets"] = net
    out["zakatable_per_share"] = net / shares if shares else None
    out["share_of_assets"] = net / assets if assets else None
    out["status"] = "known"
    out["detail"] = (
        f"(cash {cash:,.0f} + receivables {receivables:,.0f}"
        + (f" + inventory {inventory:,.0f}" if inventory else "")
        + f" - short-term liabilities {liabilities:,.0f}) = {net:,.0f}; "
        f"{out['share_of_assets']:.2%} of total assets; {out['zakatable_per_share']:,.4f} per share"
    )
    return out


@dataclass
class ZakatLine:
    symbol: str
    shares: float
    price: float
    market_value: float
    zakatable_base: float | None
    zakat_due: float | None
    currency: str
    method: str
    detail: str
    status: str


def portfolio(
    holdings: list[dict],
    funds: dict[str, Fundamentals],
    prices: dict[str, float],
    currencies: dict[str, str],
    method: str = "market",
    calendar: str = "lunar",
    currency: str = "USD",
    nisab_info: dict | None = None,
) -> dict:
    """Zakat over a list of {symbol, shares} using one method for the whole book."""
    rate = RATE_SOLAR if calendar == "solar" else RATE_LUNAR
    lines: list[ZakatLine] = []
    total_base = 0.0
    total_zakat = 0.0
    unknown: list[str] = []

    for holding in holdings:
        symbol = holding["symbol"]
        shares = float(holding.get("shares") or 0)
        fund = funds.get(symbol)
        price = prices.get(symbol)
        cur = currencies.get(symbol, currency)
        if fund is None or price is None:
            unknown.append(symbol)
            continue
        value = shares * price
        if method == "assets":
            assets = zakatable_assets(fund)
            if assets["status"] != "known":
                lines.append(ZakatLine(symbol, shares, price, value, None, None, cur, method, assets["detail"], "unknown"))
                unknown.append(symbol)
                continue
            base = value * assets["share_of_assets"]
            detail = f"{assets['share_of_assets']:.2%} of market value is zakatable ({assets['detail']})"
        else:
            base = value
            detail = "market value of the holding (shares treated as trade goods)"
        zakat = base * rate
        total_base += base
        total_zakat += zakat
        lines.append(ZakatLine(symbol, shares, price, value, base, zakat, cur, method, detail, "known"))

    # A portfolio can hold several currencies. Adding riyals to dollars would be
    # a fake number, so totals are kept per currency and each one is tested
    # against its own nisab.
    groups: dict[str, dict] = {}
    for line in lines:
        if line.status != "known":
            continue
        group = groups.setdefault(line.currency, {"base": 0.0, "zakat": 0.0, "symbols": []})
        group["base"] += line.zakatable_base or 0.0
        group["zakat"] += line.zakat_due or 0.0
        group["symbols"].append(line.symbol)

    for cur, group in groups.items():
        info = nisab_info if (nisab_info and nisab_info.get("currency") == cur) else nisab(cur, metal=(nisab_info or {}).get("metal", "gold"))
        group["nisab"] = info.get("nisab")
        group["nisab_detail"] = info.get("detail")
        if group["nisab"] is None:
            group["above_nisab"] = None
            group["zakat_due"] = group["zakat"]
        else:
            group["above_nisab"] = group["base"] >= group["nisab"]
            group["zakat_due"] = group["zakat"] if group["above_nisab"] else 0.0

    out = {
        "method": method,
        "calendar": calendar,
        "rate": rate,
        "currency": currency.upper(),
        "lines": lines,
        "groups": groups,
        "currencies": sorted(groups),
        "unknown": unknown,
        "nisab": nisab_info or {},
        "sources": SOURCES,
        "note": (
            "Zakat is due when the total zakatable wealth reaches the nisab and a lunar year has passed "
            "over it. This tool computes the amount for a date you give it; it does not track your hawl. "
            "Totals are kept per currency because adding different currencies needs an FX rate you did not "
            "supply. It is a calculator, not a fatwa."
        ),
    }
    return out
