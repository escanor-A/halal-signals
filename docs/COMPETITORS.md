# What the halal-screening products do, and what we do about it

Surveyed 24 December 2026 from each product's own pages and, where the site
does not publish a price, its App Store listing. Every row carries the URL it
came from. Nothing here is copied: no text, no screenshots, no design. It is a
feature comparison so we know what "complete" looks like in this market.

## Feature by feature

| Product | What it does | Purification | Zakat | Halal lists | Portfolio | Alerts | Export | API | Mobile | Price |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Zoya** <https://zoya.finance/> | Sharia ratings for thousands of stocks, detailed reports, ETF look-through, halal alternatives, "build your own ETF" | yes, as part of compliance reports | yes, asset-level zakat calculator, and in-app donation to zakat-eligible charities | yes, compliant alternatives | brokerage connect and portfolio monitoring | email alerts on compliance changes | no | no public API | iOS, Android | free screening; Pro via App Store: $4.99/week, $9.99-$14.99/month, $59.99-$119.99/year <https://apps.apple.com/us/app/zoya-halal-investing-app/id1447547610> |
| **Islamicly** <https://islamicly.com/> | 100+ markets, 30,000+ stocks, daily compliance updates, scholar board (Dr. Elgari, chairman), "Moons" ETF-tracking portfolios, IPO screening | yes, dividends and capital gains | not stated on the pages read | yes, per market | 36+ broker connections, multi-portfolio | yes, instant alert when a stock turns non-compliant | no | no public API | iOS, Android | not published on the site; a user review in the App Store listing cites about $20/month <https://apps.apple.com/us/app/islamicly-halal-stocks-gold/id1484332448> |
| **Musaffa** <https://musaffa.com/> | 120,000+ stocks and ETFs across 70+ exchanges, 100+ filters, compliance reports, side-by-side compare | yes, purification tool | yes, zakat calculator | yes, screener by status | watchlists, portfolio, compliance alerts | yes | no | yes, business API <https://musaffa.com/for-business/> | iOS, Android | free tier; App Store in-app purchases: Starter $9/month, Premium $14.99-$18/month, Premium Plus $36/month, annual $72-$144.99 <https://apps.apple.com/us/app/musaffa-halal-investing-app/id1614624968> |
| **Tankiya** <https://www.tankiya.com/features> | AAOIFI Standard 21 screener, halal ETFs, curated collections, halal-filtered 13F "super investors", compliance drift tracking | yes, purification tracker | yes, zakat calculator | yes, collections | portfolio tracker (10 holdings free), CSV/PDF import | compliance drift alerts | audit-ready AAOIFI exports on the platform tier | yes, compliance API and white-label widgets | web-first | Free / Starter / Growth $21.75 per month / Premium; custom for platforms <https://www.tankiya.com/pricing> |
| **Sanad** <https://sanad.finance/> | AAOIFI Standard 21 verdicts with the numbers behind them, 150+ Saudi/Qatar/UAE/US stocks, crypto, ETFs, sukuk, research terminal | not stated | yes, full zakat calculator | verdicts per asset | portfolio tools | no | no | no | web | free, no sign-up <https://sanad.finance/pricing> |
| **Asl (Mali Fund)** <https://malifund.com/asl> | US and Saudi stocks, choice of standard (AAOIFI, S&P, Dow Jones, FTSE, MSCI, or the Al Rajhi/Albilad/Alinma boards), verdict with reasons | yes | yes, including gold by karat, silver, cash, per-asset Hijri year, "ZATCA way" for Saudi shares | yes | whole-picture dashboard | no | no | no | web | "coming soon", no price published |

Two things the table makes obvious. First, the paid market is at roughly
$9-$36 a month, and the differentiator is coverage (how many stocks), the
scholar board, and the polish of the portfolio and zakat tools. Second, every
serious product treats **purification** and **zakat** as separate first-class
features, not as a footnote to the screener.

## What this repository does about it

Implemented in this version (all from free data, no paid feed):

| Feature | Where | What it does |
| --- | --- | --- |
| Purification on dividends | `hs/purification.py`, `python -m hs purify` | non-permissible share of income x dividends actually received in the last 12 months, per holding, with the ratio's source |
| Zakat on a portfolio | `hs/zakat.py`, `python -m hs zakat` | two methods (market value, zakatable assets), live nisab from the gold/silver price and FX, per-currency totals, AAOIFI SS 35 citations |
| Batch screening + CSV | `hs/batch.py`, `python -m hs batch` | many symbols in one run, one row each, a `notes` column listing every field that could not be computed |
| Capital rules | `hs/risk.py`, `python -m hs risk` | position size from the stop distance, open-risk cap, daily loss limit, drawdown limit, capped allocation |
| Measured prediction | `hs/forecast.py`, `python -m hs forecast` | up-move probability per horizon with sample size and a 95% interval, and an explicit "no edge measured" verdict |
| News analysis | `hs/news.py` | keyword event tagging with the triggering words shown, no invented sentiment score |
| Dated events | `hs/calendar.py` | earnings and ex-dividend dates from Yahoo, FRED macro levels, and a manual events CSV |

Not built, and named so nobody assumes otherwise:

- **Coverage universe.** Zoya, Musaffa and Islamicly screen tens of thousands of
  stocks from paid Sharia data. Here you screen the tickers you name, from free
  filings data. There is no 120,000-stock list.
- **A scholar board.** No fatwa, no certification. Two published standards,
  applied mechanically, with the paragraph cited.
- **Mobile app, broker linking, alerts, public API.** None of it exists here.
- **Zakat payment.** The tool computes; it does not move money.
- **Paid Sharia screening data** (revenue split by activity). Ours is a SIC-code
  proxy and says so on every report.

## What we deliberately do differently

- **Two standards side by side** instead of one blended score. AAOIFI and MSCI
  disagree on denominators; hiding that in a single "halal score" would be a
  product decision that misleads.
- **`unknown` is a first-class answer.** A competitor that shows "compliant"
  when a field is missing is worse than one that shows "I cannot tell".
- **No sentiment score.** Keyword tags with the matched words are checkable; a
  sentiment number is not.
- **No fair value without assumptions.** Multiples from reported figures, and a
  DCF that refuses to run until the user supplies the inputs.
