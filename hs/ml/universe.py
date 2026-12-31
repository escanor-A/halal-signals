# -*- coding: utf-8 -*-
"""Measurement baskets: the symbols the pooled model is scored on.

This is not a halal portfolio. It is a basket of liquid, long-listed names whose
price history is free, used to answer one question: does the model rank future
returns better than the baselines across many symbols, or was the single-symbol
result luck?

Two limits are stated here because they travel with every number:
  * survivorship. These are the tickers that exist today. Companies that were
    delisted or went to zero are missing, which flatters any long-only result.
  * business activity. Banks and insurers sit in these lists because they are
    liquid and their prices are free. The Sharia screen in hs/sharia.py excludes
    them from a portfolio; it is not applied here, because this basket measures
    the model, not the screen.
"""
from __future__ import annotations

US = [
    "AAPL", "MSFT", "JNJ", "XOM", "PG", "KO", "NVDA", "CAT", "PEP", "HD",
    "JPM", "V", "WMT", "MCD", "DIS", "CSCO", "INTC", "IBM", "MRK", "PFE",
    "T", "VZ", "CVX", "BA", "GE", "ORCL", "QCOM", "TXN", "MMM", "UNH",
]
SA = ["2222.SR", "2010.SR", "7010.SR", "2350.SR", "4013.SR"]
EG = ["ETEL.CA", "SWDY.CA", "HRHO.CA", "ABUK.CA", "ORAS.CA"]

MARKETS = {"US": US, "SA": SA, "EG": EG}


def basket(market: str) -> list[str]:
    if market.upper() == "ALL":
        return US + SA + EG
    try:
        return list(MARKETS[market.upper()])
    except KeyError:
        raise SystemExit(f"unknown market {market!r}; use US, SA, EG or ALL")
