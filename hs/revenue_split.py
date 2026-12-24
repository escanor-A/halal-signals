# -*- coding: utf-8 -*-
"""Revenue split by activity: the real business-activity screen.

The SIC code is a proxy. MSCI's rule is about **revenue**: a company is
excluded when more than 5% of its revenue comes from a prohibited activity
(MSCI Islamic Index Series Methodology, Dec 2025, section 2.1). Nobody
publishes that split for free, so this module takes it from the person who can
read it - the segment note of the annual report - and does the arithmetic.

Input file (JSON):

    {
      "symbol": "2222.SR",
      "period": "2025-12-31",
      "source_name": "Aramco Annual Report 2025, segment note 4",
      "source_url": "https://...",
      "currency": "SAR",
      "segments": [
        {"activity": "crude oil and gas", "revenue": 1.6e12, "prohibited": false},
        {"activity": "conventional banking", "revenue": 2.0e10, "prohibited": true,
         "category": "Conventional banking"}
      ]
    }

Every number in the output is the user's, with their citation attached. The
module's job is to refuse to pretend: if the segments do not add up to the
reported revenue, it says so instead of reporting a clean percentage.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

THRESHOLD = 0.05  # MSCI section 2.1: more than 5% of revenue from prohibited activities
SOURCE_URL = "https://www.msci.com/indexes/documents/methodology/2_MSCI_Islamic_Index_Series_Methodology_20251211.pdf"
COVERAGE_TOLERANCE = 0.05  # segments within 5% of reported revenue count as complete


@dataclass
class SplitResult:
    status: str  # pass / exclude / review / unknown
    prohibited_share: float | None
    total_revenue: float | None
    prohibited_revenue: float | None
    coverage: float | None
    source_name: str = ""
    source_url: str = ""
    period: str = ""
    segments: list[dict] = field(default_factory=list)
    detail: str = ""
    threshold: float = THRESHOLD
    threshold_source: str = SOURCE_URL


def load(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not data.get("segments"):
        raise ValueError(f"{path}: expected an object with a non-empty 'segments' list")
    return data


def evaluate(data: dict, reported_revenue: float | None = None) -> SplitResult:
    segments = data.get("segments") or []
    total = 0.0
    prohibited = 0.0
    clean_segments = []
    for segment in segments:
        try:
            revenue = float(segment.get("revenue") or 0)
        except (TypeError, ValueError):
            raise ValueError(f"segment {segment.get('activity')!r} has a non-numeric revenue")
        if revenue < 0:
            raise ValueError(f"segment {segment.get('activity')!r} has a negative revenue")
        total += revenue
        if segment.get("prohibited"):
            prohibited += revenue
        clean_segments.append(
            {
                "activity": segment.get("activity", ""),
                "revenue": revenue,
                "prohibited": bool(segment.get("prohibited")),
                "category": segment.get("category", ""),
            }
        )

    base = {
        "total_revenue": total,
        "prohibited_revenue": prohibited,
        "segments": clean_segments,
        "source_name": data.get("source_name", ""),
        "source_url": data.get("source_url", ""),
        "period": data.get("period", ""),
    }

    if total <= 0:
        return SplitResult(status="unknown", prohibited_share=None, coverage=None,
                           detail="The segments add up to zero revenue; nothing can be screened.", **base)

    share = prohibited / total
    coverage = None
    if reported_revenue:
        coverage = total / reported_revenue
    detail = (
        f"{prohibited:,.0f} of {total:,.0f} {data.get('currency','')} "
        f"({share:.2%}) comes from prohibited activities, against a {THRESHOLD:.0%} limit"
    )

    if coverage is not None and abs(coverage - 1.0) > COVERAGE_TOLERANCE:
        return SplitResult(
            status="review",
            prohibited_share=share,
            coverage=coverage,
            detail=(
                detail
                + f". But the segments cover only {coverage:.1%} of the reported revenue "
                f"({reported_revenue:,.0f}); the missing part could change the answer."
            ),
            **base,
        )

    status = "exclude" if share > THRESHOLD else "pass"
    return SplitResult(status=status, prohibited_share=share, coverage=coverage, detail=detail, **base)


def to_activity_result(result: SplitResult) -> dict:
    """Shape a SplitResult like sharia.ActivityResult's fields."""
    matches = []
    for segment in result.segments:
        if segment["prohibited"]:
            matches.append(
                {
                    "category": segment["category"] or segment["activity"],
                    "strength": "exclude",
                    "evidence": f"{segment['revenue']:,.0f} of revenue from {segment['activity']}",
                    "why": "revenue from a prohibited activity, per the supplied segment split",
                }
            )
    return {
        "status": result.status,
        "matches": matches,
        "sic": "",
        "sic_description": f"revenue split for {result.period or 'the supplied period'}",
        "note": (
            f"Screened from a supplied revenue split ({result.source_name or 'no source named'}). "
            f"{result.detail}"
        ),
    }
