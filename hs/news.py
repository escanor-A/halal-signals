# -*- coding: utf-8 -*-
"""News analysis without pretending to understand language.

The headlines come from Google News RSS (see trend.news). This module counts
them, dates them, groups them by outlet, and tags them with a **transparent
keyword list**. Every tag shows the words that triggered it, so you can check
the classification yourself.

What it does not do: score sentiment. A "sentiment score" from a keyword list
is a number dressed up as understanding, and this project does not print
numbers it cannot defend.
"""
from __future__ import annotations

from dataclasses import dataclass, field

EVENT_KEYWORDS = {
    "earnings": ("earnings", "quarterly", "q1", "q2", "q3", "q4", "profit", "results", "net income", "revenue"),
    "guidance": ("guidance", "outlook", "forecast", "warns", "cuts forecast", "raises forecast"),
    "dividend": ("dividend", "payout", "distribution"),
    "capital raise / debt": ("bond", "sukuk", "loan", "debt", "rights issue", "capital increase", "ipo"),
    "deal / contract": ("contract", "agreement", "deal", "acquisition", "merger", "partnership", "award", "signs"),
    "management": ("ceo", "cfo", "chairman", "appoints", "resigns", "board"),
    "legal / regulatory": ("lawsuit", "investigation", "fine", "regulator", "probe", "court", "antitrust"),
    "analyst action": ("upgrade", "downgrade", "price target", "initiates", "rating"),
    "operations": ("production", "output", "capacity", "plant", "shutdown", "strike", "expansion"),
    "macro / policy": ("rate", "inflation", "opec", "tariff", "sanctions", "central bank", "currency"),
}


@dataclass
class Tagged:
    title: str
    published: str
    outlet: str
    link: str
    tags: list[str] = field(default_factory=list)
    matched: dict = field(default_factory=dict)


def classify(title: str) -> tuple[list[str], dict]:
    text = title.lower()
    tags = []
    matched = {}
    for tag, words in EVENT_KEYWORDS.items():
        hits = [word for word in words if word in text]
        if hits:
            tags.append(tag)
            matched[tag] = hits
    return tags, matched


def analyse(news_block: dict, limit: int = 20) -> dict:
    """Turn a trend.news() result into counts, tags and a recency picture."""
    items = (news_block or {}).get("items") or []
    tagged: list[Tagged] = []
    outlets: dict[str, int] = {}
    tag_counts: dict[str, int] = {}
    for item in items[:limit]:
        tags, matched = classify(item.get("title", ""))
        tagged.append(
            Tagged(
                title=item.get("title", ""),
                published=item.get("published", ""),
                outlet=item.get("outlet", ""),
                link=item.get("link", ""),
                tags=tags,
                matched=matched,
            )
        )
        for tag in tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
        outlet = item.get("outlet") or "unknown"
        outlets[outlet] = outlets.get(outlet, 0) + 1

    return {
        "available": bool(tagged),
        "source": (news_block or {}).get("source", "Google News RSS"),
        "source_url": (news_block or {}).get("source_url", ""),
        "count": len(tagged),
        "items": tagged,
        "tag_counts": dict(sorted(tag_counts.items(), key=lambda pair: -pair[1])),
        "outlets": dict(sorted(outlets.items(), key=lambda pair: -pair[1])),
        "note": (
            "Tags come from a keyword list and show the words that triggered them. There is no sentiment "
            "score here: a number like that would look like understanding and would not be one. "
            "Headlines are also not causes - the older report in this repo makes the same point."
        ),
    }
