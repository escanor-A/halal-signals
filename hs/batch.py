# -*- coding: utf-8 -*-
"""Screen many symbols in one run and write a CSV.

The CSV is the thing you take to a spreadsheet. One row per symbol, one column
per ratio, and a `notes` column that lists every field that could not be
computed - so a blank cell is never mistaken for a pass.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field

COLUMNS = [
    "symbol",
    "company",
    "provider",
    "period",
    "currency",
    "price",
    "last_date",
    "tradability",
    "sharia_verdict",
    "activity_status",
    "aaoifi_debt_mcap",
    "aaoifi_deposits_mcap",
    "aaoifi_income",
    "msci_debt_assets",
    "msci_cash_assets",
    "msci_receivables",
    "msci_income",
    "purification_ratio",
    "zakatable_per_share",
    "zakat_per_share_market",
    "notes",
    "error",
]


@dataclass
class Row:
    values: dict = field(default_factory=dict)

    def as_csv(self) -> dict:
        return {column: self.values.get(column, "") for column in COLUMNS}


def row_from(symbol: str, result: dict) -> Row:
    """Turn one screen result into a CSV row. Missing values stay empty."""
    fund = result["fund"]
    screen = result["screen"]
    trad = result["tradability"]
    ratios = {r.rule.id: r for r in screen.ratios}
    zakatable = result.get("zakatable") or {}

    notes = []
    for ratio in screen.ratios:
        if ratio.status == "unknown":
            notes.append(f"{ratio.rule.id}: " + "; ".join(ratio.missing))
    for key, why in fund.missing.items():
        notes.append(f"{key}: {why}")
    if screen.activity.status in ("review", "unknown"):
        notes.append("activity: " + screen.activity.note)

    price = trad.metrics.get("last_close")
    return Row(
        {
            "symbol": symbol,
            "company": fund.company_name,
            "provider": fund.provider,
            "period": fund.period_end,
            "currency": fund.currency,
            "price": price,
            "last_date": trad.metrics.get("last_date"),
            "tradability": trad.verdict,
            "sharia_verdict": screen.verdict,
            "activity_status": screen.activity.status,
            "aaoifi_debt_mcap": _pct(ratios.get("aaoifi_debt_30")),
            "aaoifi_deposits_mcap": _pct(ratios.get("aaoifi_deposits_30")),
            "aaoifi_income": _pct(ratios.get("aaoifi_income_5")),
            "msci_debt_assets": _pct(ratios.get("msci_debt_assets_33")),
            "msci_cash_assets": _pct(ratios.get("msci_cash_assets_33")),
            "msci_receivables": _pct(ratios.get("msci_receivables_70")),
            "msci_income": _pct(ratios.get("msci_income_5")),
            "purification_ratio": _pct(result.get("purification")),
            "zakatable_per_share": _num(zakatable.get("zakatable_per_share"), 4),
            "zakat_per_share_market": _num(price * 0.025 if price else None, 4),
            "notes": " | ".join(notes)[:2000],
            "error": "",
        }
    )


def error_row(symbol: str, message: str) -> Row:
    return Row({"symbol": symbol, "error": message, "notes": "screening failed; no numbers printed"})


def write_csv(path: str, rows: list[Row]) -> str:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row.as_csv())
    return path


def _pct(ratio) -> str:
    """Accepts a RatioResult or a plain float (a ratio already computed)."""
    if ratio is None:
        return ""
    value = getattr(ratio, "value", ratio)
    if value is None:
        return ""
    return f"{float(value) * 100:.4f}"


def _num(value, digits: int) -> str:
    if value is None:
        return ""
    return f"{value:.{digits}f}"


def summary(rows: list[Row]) -> dict:
    ok = [r for r in rows if not r.values.get("error")]
    verdicts: dict[str, int] = {}
    for row in ok:
        verdict = row.values.get("sharia_verdict") or "unknown"
        verdicts[verdict] = verdicts.get(verdict, 0) + 1
    return {
        "symbols": len(rows),
        "screened": len(ok),
        "failed": len(rows) - len(ok),
        "verdicts": verdicts,
    }
