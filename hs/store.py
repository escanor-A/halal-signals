# -*- coding: utf-8 -*-
"""Daily snapshot store (M1 in docs/ML-PLAN.md).

Why this exists: Yahoo and EDGAR answer "what is true now". A model trained on
them tomorrow cannot tell what was knowable on 2024-03-05, so every backtest
quietly uses data that did not exist yet. This store keeps one row per symbol
per day, stamped with the date it describes (`as_of`), so features can be read
strictly as-of and a run can be repeated months later without asking the vendor
again.

What it stores today:
  * price_snapshot         one close and volume per symbol per trading day
  * fundamentals_snapshot  one row per fiscal report, keyed by the date the
                           numbers became public (`as_of`), not the fiscal end
  * filing_event           Form 4 / 8-K / Form D filings with their filing date
  * news_count             a per-day count of headlines kept by hs/news.py

Rules kept here:
  * `as_of` is the date the fact was public. A fiscal period that ended
    2024-12-31 and was filed 2025-02-14 is stored with as_of=2025-02-14, so a
    query on 2025-01-10 cannot see it. Reading fundamentals without that date
    is look-ahead, and tests/test_store.py checks the store refuses it.
  * Writes are idempotent (INSERT OR REPLACE on the natural key), so a re-run
    of a fetch never duplicates a day or a filing.

Offline by default. `import_symbol()` is the only function that touches the
network, and it is called by the CLI `store` command, never by the tests.
"""
from __future__ import annotations

import os
import sqlite3
from typing import Any, Iterable, Sequence

DEFAULT_DB = os.path.join("data", "snapshots.sqlite3")

# A fiscal report is public well after its period end. The providers we read do not
# hand back the filing date in the same payload, so the store waits this long before
# the numbers are visible. The lag can only delay a fact, never leak a future one.
FISCAL_LAG_DAYS = 90

SCHEMA = """
CREATE TABLE IF NOT EXISTS price_snapshot (
    symbol      TEXT NOT NULL,
    date        TEXT NOT NULL,          -- ISO day the bar describes
    close       REAL NOT NULL,
    volume      REAL NOT NULL DEFAULT 0,
    source      TEXT NOT NULL DEFAULT '',
    fetched_at  TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (symbol, date)
);
CREATE TABLE IF NOT EXISTS fundamentals_snapshot (
    symbol          TEXT NOT NULL,
    as_of           TEXT NOT NULL,      -- ISO day the numbers became public
    fiscal_end      TEXT NOT NULL DEFAULT '',
    total_debt      REAL,
    cash            REAL,
    receivables     REAL,
    revenue         REAL,
    interest_income REAL,
    source          TEXT NOT NULL DEFAULT '',
    fetched_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (symbol, as_of)
);
CREATE TABLE IF NOT EXISTS filing_event (
    symbol      TEXT NOT NULL,
    filed_at    TEXT NOT NULL,
    form        TEXT NOT NULL,
    url         TEXT NOT NULL DEFAULT '',
    fetched_at  TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (symbol, filed_at, form)
);
CREATE TABLE IF NOT EXISTS insider_day (
    symbol      TEXT NOT NULL,
    date        TEXT NOT NULL,          -- the day the collector saw these filings
    buy_value   REAL NOT NULL DEFAULT 0,
    sell_value  REAL NOT NULL DEFAULT 0,
    filings     INTEGER NOT NULL DEFAULT 0,
    fetched_at  TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (symbol, date)
);
CREATE TABLE IF NOT EXISTS news_count (
    symbol      TEXT NOT NULL,
    date        TEXT NOT NULL,
    headlines   INTEGER NOT NULL DEFAULT 0,
    fetched_at  TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (symbol, date)
);
CREATE TABLE IF NOT EXISTS market_filing (
    filed_at        TEXT NOT NULL,      -- ISO day the filing appeared
    form            TEXT NOT NULL,
    company         TEXT NOT NULL DEFAULT '',
    industry        TEXT NOT NULL DEFAULT '',
    offering_amount REAL,               -- NULL when the filing says "Indefinite"
    amount_sold     REAL,
    url             TEXT NOT NULL DEFAULT '',
    fetched_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (filed_at, form, company, url)
);
CREATE INDEX IF NOT EXISTS idx_price_symbol_date ON price_snapshot(symbol, date);
CREATE INDEX IF NOT EXISTS idx_filing_symbol_date ON filing_event(symbol, filed_at);
"""


def connect(path: str = DEFAULT_DB) -> sqlite3.Connection:
    """Open (and create) the store. Use ':memory:' in tests."""
    if path != ":memory:":
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _iso(value: Any) -> str:
    """Normalise a date, datetime or 'YYYY-MM-DD...' string to YYYY-MM-DD."""
    if value is None:
        raise ValueError("date is required")
    if hasattr(value, "isoformat"):
        return str(value.isoformat())[:10]
    text = str(value).strip()
    if len(text) < 10:
        raise ValueError(f"not a date: {value!r}")
    return text[:10]


def _bar_date(bar: Any) -> str:
    for name in ("date", "day", "ts", "timestamp", "time"):
        value = getattr(bar, name, None)
        if value is not None:
            return _iso(value)
    raise ValueError("bar has no date field")


def save_prices(conn: sqlite3.Connection, symbol: str, series: Any, source: str = "yahoo") -> int:
    """Write every bar of a PriceSeries (or any iterable of bars)."""
    bars = getattr(series, "bars", series)
    rows = []
    for bar in bars:
        close = getattr(bar, "close", None)
        if close is None:
            continue
        volume = getattr(bar, "volume", 0) or 0
        rows.append((symbol.upper(), _bar_date(bar), float(close), float(volume), source))
    if not rows:
        return 0
    conn.executemany(
        "INSERT OR REPLACE INTO price_snapshot(symbol, date, close, volume, source) VALUES (?,?,?,?,?)",
        rows,
    )
    conn.commit()
    return len(rows)


def load_prices(conn: sqlite3.Connection, symbol: str, start: str | None = None,
                end: str | None = None) -> list[dict]:
    sql = "SELECT date, close, volume FROM price_snapshot WHERE symbol = ?"
    params: list[Any] = [symbol.upper()]
    if start:
        sql += " AND date >= ?"
        params.append(_iso(start))
    if end:
        sql += " AND date <= ?"
        params.append(_iso(end))
    sql += " ORDER BY date"
    return [{"date": r["date"], "close": r["close"], "volume": r["volume"]} for r in conn.execute(sql, params)]


def save_fundamentals(conn: sqlite3.Connection, symbol: str, as_of: str, facts: dict,
                      source: str = "") -> None:
    """Store one fiscal report, keyed by the day it became public."""
    conn.execute(
        """INSERT OR REPLACE INTO fundamentals_snapshot
           (symbol, as_of, fiscal_end, total_debt, cash, receivables, revenue, interest_income, source)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            symbol.upper(),
            _iso(as_of),
            _iso(facts.get("fiscal_end")) if facts.get("fiscal_end") else "",
            _num(facts.get("total_debt")),
            _num(facts.get("cash")),
            _num(facts.get("receivables")),
            _num(facts.get("revenue")),
            _num(facts.get("interest_income")),
            source,
        ),
    )
    conn.commit()


def fundamentals_as_of(conn: sqlite3.Connection, symbol: str, date: str) -> dict | None:
    """The newest report public on `date`. None means the store has nothing yet."""
    row = conn.execute(
        """SELECT as_of, fiscal_end, total_debt, cash, receivables, revenue, interest_income, source
           FROM fundamentals_snapshot WHERE symbol = ? AND as_of <= ?
           ORDER BY as_of DESC LIMIT 1""",
        (symbol.upper(), _iso(date)),
    ).fetchone()
    return dict(row) if row else None


def save_filing(conn: sqlite3.Connection, symbol: str, filed_at: str, form: str, url: str = "") -> None:
    conn.execute(
        "INSERT OR REPLACE INTO filing_event(symbol, filed_at, form, url) VALUES (?,?,?,?)",
        (symbol.upper(), _iso(filed_at), form, url),
    )
    conn.commit()


def filings_as_of(conn: sqlite3.Connection, symbol: str, date: str, window_days: int = 90) -> list[dict]:
    """Filings public on `date` and inside the trailing window."""
    start = _shift(date, -abs(window_days))
    rows = conn.execute(
        """SELECT filed_at, form, url FROM filing_event
           WHERE symbol = ? AND filed_at <= ? AND filed_at >= ? ORDER BY filed_at DESC""",
        (symbol.upper(), _iso(date), start),
    )
    return [dict(r) for r in rows]


def save_news_count(conn: sqlite3.Connection, symbol: str, date: str, headlines: int) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO news_count(symbol, date, headlines) VALUES (?,?,?)",
        (symbol.upper(), _iso(date), int(headlines)),
    )
    conn.commit()


def news_as_of(conn: sqlite3.Connection, symbol: str, date: str, window_days: int = 30) -> int:
    start = _shift(date, -abs(window_days))
    row = conn.execute(
        "SELECT COALESCE(SUM(headlines), 0) AS n FROM news_count WHERE symbol = ? AND date <= ? AND date >= ?",
        (symbol.upper(), _iso(date), start),
    ).fetchone()
    return int(row["n"]) if row else 0


def save_market_filing(conn: sqlite3.Connection, filed_at: str, form: str, company: str,
                       industry: str = "", offering_amount: float | None = None,
                       amount_sold: float | None = None, url: str = "") -> None:
    """One market-wide filing (a Form D round, for example), not tied to a ticker."""
    conn.execute(
        """INSERT OR REPLACE INTO market_filing
           (filed_at, form, company, industry, offering_amount, amount_sold, url)
           VALUES (?,?,?,?,?,?,?)""",
        (_iso(filed_at), form, company, industry, offering_amount, amount_sold, url),
    )
    conn.commit()


def market_filings(conn: sqlite3.Connection, form: str | None = None, start: str | None = None,
                   end: str | None = None) -> list[dict]:
    sql = "SELECT filed_at, form, company, industry, offering_amount, amount_sold, url FROM market_filing WHERE 1=1"
    params: list[Any] = []
    if form:
        sql += " AND form = ?"
        params.append(form)
    if start:
        sql += " AND filed_at >= ?"
        params.append(_iso(start))
    if end:
        sql += " AND filed_at <= ?"
        params.append(_iso(end))
    sql += " ORDER BY filed_at DESC, company"
    return [dict(row) for row in conn.execute(sql, params)]


def save_insider_day(conn: sqlite3.Connection, symbol: str, date: str, buy_value: float,
                     sell_value: float, filings: int) -> None:
    """One row per symbol per collection day: what the Form 4s said that day."""
    conn.execute(
        "INSERT OR REPLACE INTO insider_day(symbol, date, buy_value, sell_value, filings) VALUES (?,?,?,?,?)",
        (symbol.upper(), _iso(date), float(buy_value), float(sell_value), int(filings)),
    )
    conn.commit()


def insider_days(conn: sqlite3.Connection, symbol: str) -> list[dict]:
    rows = conn.execute(
        "SELECT date, buy_value, sell_value, filings FROM insider_day WHERE symbol = ? ORDER BY date",
        (symbol.upper(),),
    )
    return [dict(row) for row in rows]


def coverage(conn: sqlite3.Connection) -> dict:
    """What the store actually holds, per symbol, so a report can say it plainly."""
    out: dict[str, dict] = {}
    for row in conn.execute(
        "SELECT symbol, COUNT(*) AS days, MIN(date) AS first, MAX(date) AS last FROM price_snapshot GROUP BY symbol"
    ):
        out[row["symbol"]] = {
            "price_days": row["days"],
            "first": row["first"],
            "last": row["last"],
            "fundamentals": 0,
            "filings": 0,
            "news_days": 0,
        }
    for row in conn.execute("SELECT symbol, COUNT(*) AS n FROM fundamentals_snapshot GROUP BY symbol"):
        out.setdefault(row["symbol"], {"price_days": 0, "first": None, "last": None,
                                       "fundamentals": 0, "filings": 0, "news_days": 0})
        out[row["symbol"]]["fundamentals"] = row["n"]
    for row in conn.execute("SELECT symbol, COUNT(*) AS n FROM filing_event GROUP BY symbol"):
        out.setdefault(row["symbol"], {"price_days": 0, "first": None, "last": None,
                                       "fundamentals": 0, "filings": 0, "news_days": 0})
        out[row["symbol"]]["filings"] = row["n"]
    market = conn.execute("SELECT COUNT(*) AS n FROM market_filing").fetchone()
    for row in conn.execute("SELECT symbol, COUNT(*) AS n FROM news_count GROUP BY symbol"):
        out.setdefault(row["symbol"], {"price_days": 0, "first": None, "last": None,
                                       "fundamentals": 0, "filings": 0, "news_days": 0})
        out[row["symbol"]]["news_days"] = row["n"]
    return dict(sorted(out.items()))


def import_symbol(conn: sqlite3.Connection, symbol: str, range_: str = "2y") -> dict:
    """Fetch prices (and the fiscal report, when available) and write them.

    Network. Called by the CLI only. Every field that cannot be fetched is left
    empty rather than guessed: a missing interest-income figure stays NULL and
    the Sharia screen reports it as unknown.
    """
    from . import prices as prices_mod

    written = {"symbol": symbol.upper(), "price_days": 0, "fundamentals": 0, "error": ""}
    try:
        series = prices_mod.fetch(symbol, range_=range_)
        written["price_days"] = save_prices(conn, symbol, series)
    except Exception as exc:  # network or vendor change: report, do not invent
        written["error"] = f"prices: {exc}"
        return written
    try:
        from . import fundamentals as fund_mod

        fund = fund_mod.load(symbol)
        if fund is not None and fund.period_end:
            facts = {
                "fiscal_end": fund.period_end,
                "total_debt": fund.get("total_debt"),
                "cash": fund.get("cash"),
                "receivables": fund.get("receivables"),
                "revenue": fund.get("revenue"),
                "interest_income": fund.get("interest_income"),
            }
            save_fundamentals(
                conn, symbol, _shift(fund.period_end, FISCAL_LAG_DAYS), facts,
                source=f"{fund.provider}; fiscal end {fund.period_end}; filing date not in the "
                       f"provider payload, so {FISCAL_LAG_DAYS}d conservative lag",
            )
            written["fundamentals"] = 1
    except Exception as exc:
        written["error"] = (written["error"] + f"; fundamentals: {exc}").strip("; ")
    return written


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _shift(date: str, days: int) -> str:
    from datetime import date as _d, timedelta

    text = _iso(date)
    y, m, d = (int(p) for p in text.split("-"))
    return (_d(y, m, d) + timedelta(days=days)).isoformat()
