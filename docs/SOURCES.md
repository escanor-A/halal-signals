# Sources for every number and every limit

This file exists because a screening tool without citations is a rumour.
Each threshold in the code points here. If a rule is not in this file, it is
not in the code.

Accessed: 24 December 2026.

---

## 1. Sharia screening standards

### 1.1 AAOIFI Shari'ah Standard No. 21 - "Financial Paper (Shares and Bonds)"

- Standard page: <https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds>
- Full text copy used for the wording below (Philippine Stock Exchange mirror):
  <https://documents.pse.com.ph/wp-content/uploads/sites/15/2021/04/AAOIFI-Standard-No.-21-Rules-for-dealing-in-shares.pdf>

| Para | Text | Used for |
| --- | --- | --- |
| 3/4 | "It is permitted ... to deal in the shares of corporations whose primary activity is lawful, but they make deposits or borrow on the basis of interest" subject to conditions | the whole financial screen |
| 3/4/2 | "the collective amount raised as loan on interest - whether long-term or short-term debt - does not exceed 30% of the market capitalization of the corporation" | `aaoifi_debt_30` |
| 3/4/3 | "the total amount of interest-taking deposits, whether short-, medium- or long-term, shall not exceed 30% of the market capitalization of total equity" | `aaoifi_deposits_30` |
| 3/4/4 | "the amount of income generated from prohibited component does not exceed 5% of the total income of the corporation" | `aaoifi_income_5` |
| 3/4/5 | "For the determination of these percentages, recourse is to be had to the last budget or verified financial position" | why the tool uses the last annual filing |
| 3/4/6 | obligation to "eliminate prohibited income specific to the share" | purification section |

Note on 3/4/3: the standard's wording is "market capitalization of total
equity", which different institutions implement differently (market cap, or
total equity book value). This tool uses market capitalisation for both 3/4/2
and 3/4/3 so the two ratios share one denominator, and it prints the
denominator it used so you can disagree with it.

### 1.2 MSCI Islamic Index Series Methodology (December 2025)

- PDF: <https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf>

| Section | Text | Used for |
| --- | --- | --- |
| 2.1 | companies that are "directly active in, or derive more than 5% of their revenue (cumulatively) from" prohibited activities | business activity screen |
| 2.1 | prohibited list: alcohol, tobacco, pork, conventional financial services, defense/weapons, gambling/casino, music, hotels, cinema, adult entertainment (cannabis since May 2019) | `ACTIVITY_FLAGS` |
| 2.1 footnote 4 | "(Sum of Revenue from prohibited activities including Interest Income) / (Total Income)" | how non-permissible income is measured |
| 2.2.1 | Total Debt / Total Assets: entry buffer 30.00%, threshold 33.33%, exit buffer 35.00% | `msci_debt_assets_33` |
| 2.2.1 | Cash and interest-bearing securities / Total Assets: 30.00% / 33.33% / 35.00% | `msci_cash_assets_33` |
| 2.2.1 | Accounts receivable and cash / Total Assets: 46.00% / 70.00% | `msci_receivables_70` |
| 2.3 | dividend adjustment factor = (Total Income - (Revenue from prohibited activities + Interest Income)) / Total Income | purification |

The M-Series of the same methodology uses average issuer market capitalisation
as the denominator instead of total assets, and a 49% limit for receivables
plus cash. This tool implements the standard series only; the M-Series numbers
are in the methodology if you want them added.

### 1.3 What is *not* covered by these two standards here

- A company's revenue split by activity. Both standards screen on it; neither
  publishes it for free. MSCI buys it from MSCI Solutions / Ideal Ratings.
  This tool approximates with the SEC SIC code and says so in every report.
- Sector-specific manuals (e.g. how a telecom lease is treated). Not modelled.

---

## 2. Market data

| Source | What it gives | Cost | Key | Notes |
| --- | --- | --- | --- | --- |
| SEC EDGAR XBRL company facts <https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json> | every reported financial line, with form, period and accession number | free | no | US registrants only |
| SEC EDGAR submissions <https://data.sec.gov/submissions/CIK##########.json> | SIC industry code, filing history | free | no | US registrants only |
| SEC EDGAR latest filings feed <https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=D&output=atom> | Form D private placements, S-1 IPO registrations | free | no | US issuers |
| Yahoo Finance chart API <https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=2y&interval=1d> | daily OHLCV | free | no | undocumented; rate-limits with HTTP 429 under repeated calls |
| Yahoo Finance fundamentals via `yfinance` | balance sheet and income statement rows for non-US listings (e.g. 2222.SR, COMI.CA) | free | no | reformatted by Yahoo, no accession numbers, some fields NaN |
| FRED DGS10 <https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10> | 10-year US Treasury yield | free | no | for a discount-rate input |
| Google News RSS <https://news.google.com/rss/search?q=...> | headlines and dates | free | no | no sentiment model applied |

SEC fair-access policy: identify your client in the User-Agent and stay under
10 requests per second (<https://www.sec.gov/os/webmaster-faq#developers>).
The tool sends `halal-signals/0.2 (research tool; contact: apdoo0x0@gmail.com)`.

---

## 3. Project defaults (not standards)

These numbers are choices made for this project. They are in `config.json`,
they are printed in every report, and none of them is a published rule:

| Setting | Default | Why this default |
| --- | --- | --- |
| `min_history_bars` | 250 | one trading year, so a 200-day average exists |
| `min_price` | 1.0 (listing currency) | penny-stock floor; a convention, not a regulation |
| `min_avg_volume_20d` | 50,000 shares | below this, odd lots and partial fills dominate |
| `min_avg_traded_value_20d` | 1,000,000 (listing currency) | a position has to be exitable without moving the price |
| `max_stale_days` | 5 | longer usually means a suspension or a dead symbol |
| `slow_sma` / `breakout` | 200 / 20 | classic trend-following defaults, tested in `hs/backtest.py` |
| `atr_mult` | 3.0 | wide enough that normal noise does not stop the trade |
| `commission_bps` | 10 per side | retail assumption; change it to your broker's real number |

---

## 4. Known gaps

- **Analyst estimates, price targets, consensus growth**: no free licensed
  source. Paid: Financial Modeling Prep, EODHD, Zacks.
- **MENA startup funding rounds**: Form D does not exist outside the US.
  Paid: MAGNiTT, Crunchbase.
- **Options flow, short interest history, order book, real-time quotes**:
  exchange or broker feeds.
- **Form D amounts**: the feed gives the issuer and the filing link; the
  offering size is inside the filing XML, which is not parsed yet.
- **Economic calendar**: Forex Factory is the reference Abdo uses for gold;
  it has no free API, so it is not wired in here.
