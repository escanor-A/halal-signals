# What data exists, what it costs, what this tool does with it

## The one-page answer

| Question the tool answers | Data it needs | Free source used | Missing piece |
| --- | --- | --- | --- |
| Can I trade this stock at all? | daily price and volume | Yahoo chart API | nothing, for daily bars |
| Is it halal? - business activity | revenue split by activity | SEC SIC code (proxy) | real revenue split (paid) |
| Is it halal? - financial ratios | debt, cash, receivables, assets, market cap, interest income | EDGAR XBRL (US), Yahoo/yfinance (non-US) | interest income for some filers |
| What is it worth? | FCF, growth, discount rate, terminal growth | EDGAR for FCF; FRED for the risk-free rate | growth assumptions and forward estimates (paid) |
| What moves it? | prices, filings, news, funding rounds | Yahoo, EDGAR, Google News, EDGAR Form D | analyst data, MENA funding rounds |
| When to enter and exit? | prices | Yahoo chart API | nothing, but the answer is a backtest, not a promise |

## Provider comparison

| | SEC EDGAR | Yahoo (yfinance) |
| --- | --- | --- |
| Coverage | US registrants (10-K / 20-F filers) | global, including Tadawul (`.SR`) and Egypt (`.CA`) |
| Traceability | tag + form + period + accession number | a row label, nothing else |
| Restatements | you see each filing's own number | Yahoo may have reformatted or restated |
| Interest income | often missing | usually present as "Interest Income" |
| Cost / key | free, no key | free, no key, unofficial |
| Failure mode | none known | HTTP 429 when hammered, occasional empty `info` |

Rule of thumb used in the code: **if the ticker has a CIK, use EDGAR; else use
Yahoo**. Override with `--provider`.

## Free sources worth knowing about

- SEC EDGAR full-text search: <https://efts.sec.gov/LATEST/search-index?q=%22...%22>
- SEC company tickers map: <https://www.sec.gov/files/company_tickers.json>
- FRED (any macro series as CSV): <https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10>
- Damodaran country risk premiums: <https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/ctryprem.html>
- Google News RSS (any query, any language): <https://news.google.com/rss/search?q=...>

## Paid sources, and what they actually add

| Vendor | What you get | Why you would pay |
| --- | --- | --- |
| Financial Modeling Prep <https://site.financialmodelingprep.com/developer/docs> | statements, ratios, analyst estimates | estimates and consensus growth |
| EODHD <https://eodhd.com/financial-apis/> | global fundamentals, 70+ exchanges | non-US fundamentals with history |
| MAGNiTT <https://magnitt.com/> | MENA startup funding rounds | the Form D gap for Egypt and the Gulf |
| Crunchbase <https://www.crunchbase.com/> | global startup funding | same, wider |
| Zacks / Refinitiv | consensus estimates | institutional-grade estimates |

None of these is required for the first version. Nothing in the repo needs a
paid key.
