# -*- coding: utf-8 -*-
"""Capital-management presets, including two named after Japanese traders.

Why this file is careful: a preset named after a famous trader invites people
to believe it carries his results. It does not. What is written here is

* the rules that are actually documented about him, each with the source and a
  status: `documented` (stated in an interview, a book, or a dated article),
  `anecdotal` (widely repeated, not sourced), or `translation` (our reading of a
  qualitative statement into a number, which is ours and not his);
* and nothing else. No claim that the preset makes money: none of them has been
  backtested here, and the file says so.

Sources read on 24 December 2026:

* BNF (Takashi Kotegawa): EBC Financial Group profile, published 2025-08-15,
  updated 2026-10-23 - https://www.ebc.com/forex/takashi-kotegawa-strategy-how-to-win-big-in-the-stock-market
* CIS: Japan Times / Bloomberg, 2018-11-28 -
  https://www.japantimes.co.jp/news/2018/11/28/business/mystery-man-boasts-can-shift-nikkei-single-tweet-release-book-japan-trading-philosophy/
* CIS: President Online interview, 2018-12-30 (published around his book
  "The Investment Philosophy of the Man Who Can Move the Nikkei Alone") -
  https://president.jp/articles/-/27201
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .risk import DEFAULTS


@dataclass
class Rule:
    text: str
    source: str
    source_url: str
    status: str  # documented / anecdotal / translation


@dataclass
class Preset:
    id: str
    name: str
    who: str
    style: str
    risk: dict
    rules: list[Rule] = field(default_factory=list)
    caution: str = ""


PRESETS: dict[str, Preset] = {
    "bnf": Preset(
        id="bnf",
        name="BNF (Takashi Kotegawa) - short-term mean reversion in sell-offs",
        who="Takashi Kotegawa, Japanese retail trader known as BNF",
        style="Buys heavily sold stocks for a short-term rebound; exits fast; reads the whole market, not one chart.",
        risk={
            "risk_per_trade_pct": 0.005,
            "max_position_pct": 0.10,
            "max_open_risk_pct": 0.03,
            "daily_loss_limit_pct": 0.02,
            "max_drawdown_pct": 0.10,
            "min_shares": 1,
        },
        rules=[
            Rule(
                "Sought short-term rebounds in stocks that had fallen sharply, often measured against the 25-day moving average.",
                "EBC Financial Group, BNF profile (published 2025-08-15, updated 2026-10-23)",
                "https://www.ebc.com/forex/takashi-kotegawa-strategy-how-to-win-big-in-the-stock-market",
                "documented",
            ),
            Rule(
                "The '20%-35% below the moving average' entry threshold is widely repeated but reflected specific bearish conditions, not a universal rule.",
                "EBC Financial Group, BNF profile",
                "https://www.ebc.com/forex/takashi-kotegawa-strategy-how-to-win-big-in-the-stock-market",
                "anecdotal",
            ),
            Rule(
                "Liquidity and exit timing mattered more than a fixed formula: an oversold stock can keep falling while the market deteriorates.",
                "EBC Financial Group, BNF profile",
                "https://www.ebc.com/forex/takashi-kotegawa-strategy-how-to-win-big-in-the-stock-market",
                "documented",
            ),
            Rule(
                "The 2005 J-Com order-error trade (reported at over JPY 2 billion) was an exceptional market event, not a repeatable rule.",
                "EBC Financial Group, BNF profile",
                "https://www.ebc.com/forex/takashi-kotegawa-strategy-how-to-win-big-in-the-stock-market",
                "documented",
            ),
            Rule(
                "The risk percentages in this preset are our translation of 'small size, quick exit' into numbers. He did not publish them.",
                "this project",
                "https://github.com/escanor-A/halal-signals",
                "translation",
            ),
        ],
        caution=(
            "Not backtested here. His style is intraday, on Japanese small caps, with a size that moves the market; "
            "a daily-bar system on a different market is not the same strategy."
        ),
    ),
    "cis": Preset(
        id="cis",
        name="CIS - stop predicting, trade the small edge in front of you",
        who="CIS, Japanese day trader (book: 'The Investment Philosophy of the Man Who Can Move the Nikkei Alone')",
        style="Short-term price action, many small trades, no forecasts, quick exit when wrong.",
        risk={
            "risk_per_trade_pct": 0.01,
            "max_position_pct": 0.20,
            "max_open_risk_pct": 0.06,
            "daily_loss_limit_pct": 0.03,
            "max_drawdown_pct": 0.15,
            "min_shares": 1,
        },
        rules=[
            Rule(
                "He abandoned long-term value investing for short-term price action: judging cheap or expensive, or guessing future earnings, is your own assumption.",
                "President Online interview, 2018-12-30 (Japanese)",
                "https://president.jp/articles/-/27201",
                "documented",
            ),
            Rule(
                "'Betting money on a prediction is the same as gambling'; the edge to use is the small one just ahead.",
                "President Online interview, 2018-12-30",
                "https://president.jp/articles/-/27201",
                "documented",
            ),
            Rule(
                "At one point he watched only the morning session, and traded about 22 days a month, winning on about 18.",
                "President Online interview, 2018-12-30",
                "https://president.jp/articles/-/27201",
                "documented",
            ),
            Rule(
                "Reported path: JPY 3 million of a JPY 10 million balance at 21, down to JPY 1.04 million before it worked, then hundreds of millions in the first year and billions in the second.",
                "President Online interview, 2018-12-30; Japan Times / Bloomberg, 2018-11-28 (reported fortune of JPY 23 billion)",
                "https://www.japantimes.co.jp/news/2018/11/28/business/mystery-man-boasts-can-shift-nikkei-single-tweet-release-book-japan-trading-philosophy/",
                "documented",
            ),
            Rule(
                "The risk percentages in this preset are our translation of 'many small trades, cut fast' into numbers. He did not publish them.",
                "this project",
                "https://github.com/escanor-A/halal-signals",
                "translation",
            ),
        ],
        caution=(
            "Not backtested here. His documented edge is intraday, with a win rate over many trades per day; "
            "a daily-bar system cannot reproduce that frequency."
        ),
    ),
    "project": Preset(
        id="project",
        name="Project default - the numbers used everywhere else in this repo",
        who="this project",
        style="One position at a time, size from the stop, hard caps on open risk and drawdown.",
        risk=dict(DEFAULTS),
        rules=[
            Rule(
                "Every percentage here is a project choice, not a published standard. It exists so the size is reproducible.",
                "this project, config.json",
                "https://github.com/escanor-A/halal-signals",
                "translation",
            )
        ],
        caution="No profitability claim, and not backtested here: it is the baseline the other presets are compared against.",
    ),
}


def get(preset_id: str) -> Preset:
    if preset_id not in PRESETS:
        raise KeyError(f"unknown preset {preset_id!r}; available: {', '.join(PRESETS)}")
    return PRESETS[preset_id]


def summary_table() -> list[dict]:
    rows = []
    for preset in PRESETS.values():
        rows.append(
            {
                "id": preset.id,
                "name": preset.name,
                "risk_per_trade": preset.risk.get("risk_per_trade_pct"),
                "max_position": preset.risk.get("max_position_pct"),
                "max_open_risk": preset.risk.get("max_open_risk_pct"),
                "daily_limit": preset.risk.get("daily_loss_limit_pct"),
                "drawdown_limit": preset.risk.get("max_drawdown_pct"),
                "documented_rules": sum(1 for rule in preset.rules if rule.status == "documented"),
                "anecdotal_rules": sum(1 for rule in preset.rules if rule.status == "anecdotal"),
                "translation_rules": sum(1 for rule in preset.rules if rule.status == "translation"),
            }
        )
    return rows
