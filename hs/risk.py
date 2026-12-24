# -*- coding: utf-8 -*-
"""Capital management: the arithmetic, not the advice.

This module answers four questions with formulas, and refuses to answer them
with an opinion:

1. **How big is the position?** risk budget / distance to the stop.
2. **How much am I risking right now?** open risk across positions against a cap.
3. **Have I hit the daily loss limit?** realised plus open loss for the day.
4. **Have I hit the drawdown limit?** peak-to-now on the equity curve.

The percentages below are project defaults, not a published standard. They are
printed with every calculation and can be changed in `config.json`. What *is*
stated as a rule: the position size is derived from the stop distance, never
from how confident anyone feels.

Nothing here places an order. It returns numbers for a human to act on.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

DEFAULTS = {
    "risk_per_trade_pct": 0.01,
    "max_position_pct": 0.20,
    "max_open_risk_pct": 0.06,
    "daily_loss_limit_pct": 0.03,
    "max_drawdown_pct": 0.15,
    "min_shares": 1,
}

NOTE = (
    "Risk percentages are project defaults, not a standard. What matters is that the size is "
    "derived from the stop distance and that the caps are checked before the trade, not after."
)


@dataclass
class Sizing:
    account_value: float
    entry: float
    stop: float
    risk_pct: float
    risk_amount: float
    per_share_risk: float
    shares_by_risk: int
    shares_by_position_cap: int
    shares: int
    notional: float
    actual_risk: float
    actual_risk_pct: float
    stop_distance_pct: float
    status: str
    notes: list[str] = field(default_factory=list)


def position_size(
    account_value: float,
    entry: float,
    stop: float,
    risk_per_trade_pct: float | None = None,
    max_position_pct: float | None = None,
    min_shares: int | None = None,
) -> Sizing:
    cfg = dict(DEFAULTS)
    if risk_per_trade_pct is not None:
        cfg["risk_per_trade_pct"] = risk_per_trade_pct
    if max_position_pct is not None:
        cfg["max_position_pct"] = max_position_pct
    if min_shares is not None:
        cfg["min_shares"] = min_shares

    notes: list[str] = []
    if account_value <= 0:
        raise ValueError("account_value must be positive")
    if entry <= 0:
        raise ValueError("entry must be positive")
    per_share_risk = abs(entry - stop)
    if per_share_risk <= 0:
        raise ValueError("entry and stop are the same price: there is no risk to size against")

    risk_amount = account_value * cfg["risk_per_trade_pct"]
    shares_by_risk = int(math.floor(risk_amount / per_share_risk))
    max_notional = account_value * cfg["max_position_pct"]
    shares_by_cap = int(math.floor(max_notional / entry))
    shares = min(shares_by_risk, shares_by_cap)

    if shares < cfg["min_shares"]:
        notes.append(
            "The risk budget cannot buy one share: the stop is too wide or the account too small. "
            "This is the honest answer, not a reason to widen the risk."
        )
        shares = 0
    elif shares_by_cap < shares_by_risk:
        notes.append("Capped by the maximum position size, not by the risk budget.")
    if stop > entry:
        notes.append("Long trade: stop below entry is the normal case; here the stop is above the entry.")

    notional = shares * entry
    actual_risk = shares * per_share_risk
    return Sizing(
        account_value=account_value,
        entry=entry,
        stop=stop,
        risk_pct=cfg["risk_per_trade_pct"],
        risk_amount=risk_amount,
        per_share_risk=per_share_risk,
        shares_by_risk=shares_by_risk,
        shares_by_position_cap=shares_by_cap,
        shares=shares,
        notional=notional,
        actual_risk=actual_risk,
        actual_risk_pct=(actual_risk / account_value) if account_value else 0.0,
        stop_distance_pct=per_share_risk / entry,
        status="sized" if shares > 0 else "too small to size",
        notes=notes,
    )


def targets_for_risk(entry: float, stop: float, reward_multiple: float) -> dict:
    """Where a target sits for a given reward:risk, with the arithmetic shown."""
    if reward_multiple <= 0:
        raise ValueError("reward_multiple must be positive")
    risk = abs(entry - stop)
    direction = 1 if entry > stop else -1
    target = entry + direction * risk * reward_multiple
    return {
        "entry": entry,
        "stop": stop,
        "risk_per_share": risk,
        "reward_multiple": reward_multiple,
        "target": target,
        "reward_per_share": abs(target - entry),
    }


def open_risk(positions: list[dict], account_value: float, max_open_risk_pct: float | None = None) -> dict:
    """Total risk still open, i.e. if every stop were hit at once."""
    cap = (max_open_risk_pct if max_open_risk_pct is not None else DEFAULTS["max_open_risk_pct"]) * account_value
    rows = []
    total = 0.0
    for position in positions:
        shares = float(position.get("shares") or 0)
        entry = float(position.get("entry") or 0)
        stop = float(position.get("stop") or entry)
        risk = shares * abs(entry - stop)
        total += risk
        rows.append({**position, "risk": risk})
    return {
        "positions": rows,
        "open_risk": total,
        "open_risk_pct": (total / account_value) if account_value else None,
        "cap": cap,
        "within_cap": total <= cap,
        "note": "Open risk assumes every stop is hit at its price and no gap.",
    }


def daily_limit(account_value: float, realised_pnl: float = 0.0, open_pnl: float = 0.0,
                daily_loss_limit_pct: float | None = None) -> dict:
    pct = daily_loss_limit_pct if daily_loss_limit_pct is not None else DEFAULTS["daily_loss_limit_pct"]
    limit = account_value * pct
    used = max(0.0, -(realised_pnl + open_pnl))
    remaining = max(0.0, limit - used)
    return {
        "limit": limit,
        "limit_pct": pct,
        "used": used,
        "remaining": remaining,
        "breached": used >= limit,
        "note": "Counting both realised and open loss is the conservative reading; a green open position is not a buffer.",
    }


def drawdown(equity_curve: list[float], max_drawdown_pct: float | None = None) -> dict:
    if not equity_curve:
        raise ValueError("equity_curve is empty")
    cap = max_drawdown_pct if max_drawdown_pct is not None else DEFAULTS["max_drawdown_pct"]
    peak = equity_curve[0]
    worst = 0.0
    for value in equity_curve:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1.0)
    current = equity_curve[-1] / peak - 1.0
    return {
        "peak": peak,
        "current_drawdown": current,
        "worst_drawdown": worst,
        "limit": -abs(cap),
        "breached": current <= -abs(cap) or worst <= -abs(cap),
        "note": "The limit is checked on the worst point too: a breach that recovered still counts.",
    }


def allocate(symbols: list[str], weights: dict[str, float] | None = None, method: str = "equal",
             max_weight: float | None = None) -> dict:
    """Portfolio weights, capped, with the arithmetic shown.

    Methods: equal weight, or explicit weights. There is no optimiser here on
    purpose: a mean-variance optimiser fed with estimates this project does not
    have would produce precise nonsense.
    """
    if not symbols:
        raise ValueError("no symbols")
    cap = max_weight if max_weight is not None else DEFAULTS["max_position_pct"]
    if method == "equal":
        base = {symbol: 1.0 / len(symbols) for symbol in symbols}
    elif method == "explicit":
        if not weights:
            raise ValueError("method='explicit' needs weights")
        total = sum(weights.get(symbol, 0.0) for symbol in symbols)
        if total <= 0:
            raise ValueError("weights sum to zero")
        base = {symbol: weights.get(symbol, 0.0) / total for symbol in symbols}
    else:
        raise ValueError(f"unknown method {method!r}; use 'equal' or 'explicit'")

    # Cap iteratively: redistributing an over-weight can push another weight
    # over the cap, so keep going until nothing is over it. Whatever cannot be
    # placed without breaching a cap stays in cash.
    capped = dict(base)
    at_cap = set()
    for _ in range(50):
        over = {symbol: weight for symbol, weight in capped.items() if symbol not in at_cap and weight > cap + 1e-12}
        if not over:
            break
        excess = sum(weight - cap for weight in over.values())
        for symbol in over:
            capped[symbol] = cap
            at_cap.add(symbol)
        free = [symbol for symbol in capped if symbol not in at_cap]
        if not free:
            break
        total_free = sum(capped[symbol] for symbol in free)
        for symbol in free:
            share = (capped[symbol] / total_free) if total_free > 0 else 1.0 / len(free)
            capped[symbol] += excess * share
    cash = max(0.0, 1.0 - sum(capped.values()))
    return {
        "method": method,
        "weights": capped,
        "cash": cash,
        "max_weight": cap,
        "note": "Weights are fractions of the account. Any weight left over after the cap stays in cash.",
    }


def pre_trade_check(
    account_value: float,
    entry: float,
    stop: float,
    positions: list[dict] | None = None,
    realised_pnl: float = 0.0,
    open_pnl: float = 0.0,
    equity_curve: list[float] | None = None,
    config: dict | None = None,
) -> dict:
    """Run every rule in order and return a verdict with the reasons."""
    cfg = dict(DEFAULTS)
    if config:
        cfg.update({k: v for k, v in config.items() if k in DEFAULTS})

    reasons: list[str] = []
    blocked = False

    sizing = position_size(account_value, entry, stop, cfg["risk_per_trade_pct"], cfg["max_position_pct"], cfg["min_shares"])
    if sizing.shares == 0:
        blocked = True
        reasons.append("position size rounds to zero shares")

    risk = open_risk(positions or [], account_value, cfg["max_open_risk_pct"])
    projected = risk["open_risk"] + sizing.actual_risk
    if projected > risk["cap"]:
        blocked = True
        reasons.append(
            f"open risk would reach {projected:,.0f} ({projected / account_value:.2%}) against a cap of {risk['cap']:,.0f}"
        )

    day = daily_limit(account_value, realised_pnl, open_pnl, cfg["daily_loss_limit_pct"])
    if day["breached"]:
        blocked = True
        reasons.append(f"daily loss limit used: {day['used']:,.0f} of {day['limit']:,.0f}")

    dd = None
    if equity_curve:
        dd = drawdown(equity_curve, cfg["max_drawdown_pct"])
        if dd["breached"]:
            blocked = True
            reasons.append(f"drawdown limit reached: {dd['current_drawdown']:.2%} against {-abs(cfg['max_drawdown_pct']):.2%}")

    return {
        "verdict": "BLOCKED" if blocked else "ALLOWED",
        "reasons": reasons or ["every rule passed"],
        "sizing": sizing,
        "open_risk": risk,
        "daily": day,
        "drawdown": dd,
        "config": cfg,
        "note": NOTE,
    }
