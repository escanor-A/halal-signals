# -*- coding: utf-8 -*-
"""halal-signals core package.

Modules
-------
net          small HTTP layer with an on-disk cache (stdlib only)
prices       daily price series from Yahoo Finance chart endpoint
edgar        SEC EDGAR: ticker->CIK, company facts (XBRL), submissions
fundamentals provider-neutral fundamentals (EDGAR or Yahoo/yfinance)
tradability  is the stock liquid enough to trade at all
sharia       AAOIFI + MSCI screening rules, each with its published source
valuation    fair-value inputs: what is needed, where to get it, DCF math
trend        trend factors from sources that actually exist (+ honest gaps)
backtest     entry/exit rules tested on history; no execution, ever
report       Markdown report assembly
cli          command line entry point
"""

__version__ = "0.2.0"
