# -*- coding: utf-8 -*-
"""Technical analysis from the price series, with the rule for every number.

Everything here is arithmetic on daily bars plus one explicit definition per
concept:

* **Moving averages** - simple, 20 / 50 / 200 sessions (the period is printed).
* **RSI** - Wilder's smoothing, 14 sessions.
* **MACD** - EMA(12) - EMA(26), signal EMA(9), histogram = MACD - signal.
* **ATR** - Wilder's average true range, 14 sessions.
* **Volume** - last session against the 20-session and 50-session averages.
* **Swing points** - a swing high is a bar whose high is the highest of the
  `k` bars on each side (k = 5 by default); a swing low is the mirror. This is
  the only definition of "support" and "resistance" used here: pivots clustered
  within `tolerance` x ATR. No diagonal patterns, no Elliott waves, nothing
  that cannot be re-derived from the rule.
* **Multi-timeframe** - the same tests on daily bars and on weekly bars built
  by aggregating ISO weeks (open first, high max, low min, close last).

The output is a description with the numbers attached. It is not a buy or sell
call, and it does not claim a pattern that the rule did not find.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .prices import Bar, PriceSeries


def sma(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def ema_series(values: list[float], period: int) -> list[float]:
    if len(values) < period:
        return []
    multiplier = 2.0 / (period + 1)
    seed = sum(values[:period]) / period
    out = [seed]
    for value in values[period:]:
        out.append((value - out[-1]) * multiplier + out[-1])
    return out


def rsi(closes: list[float], period: int = 14) -> float | None:
    if len(closes) <= period:
        return None
    gains = []
    losses = []
    for i in range(1, len(closes)):
        change = closes[i] - closes[i - 1]
        gains.append(max(0.0, change))
        losses.append(max(0.0, -change))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def macd(closes: list[float], fast: int = 12, slow: int = 26, signal: int = 9) -> dict:
    if len(closes) < slow + signal:
        return {"status": "not enough history"}
    fast_ema = ema_series(closes, fast)
    slow_ema = ema_series(closes, slow)
    # align the two EMA series on their last values
    length = min(len(fast_ema), len(slow_ema))
    macd_line = [fast_ema[-length:][i] - slow_ema[-length:][i] for i in range(length)]
    signal_line = ema_series(macd_line, signal)
    if not signal_line:
        return {"status": "not enough history"}
    hist = macd_line[-len(signal_line):][-1] - signal_line[-1]
    prev_hist = None
    if len(signal_line) > 1:
        prev_hist = macd_line[-len(signal_line):][-2] - signal_line[-2]
    return {
        "status": "ok",
        "macd": macd_line[-1],
        "signal": signal_line[-1],
        "histogram": hist,
        "histogram_prev": prev_hist,
        "above_signal": macd_line[-1] > signal_line[-1],
        "fast": fast,
        "slow": slow,
        "signal_period": signal,
    }


def atr(bars: list[Bar], period: int = 14) -> float | None:
    if len(bars) < period + 1:
        return None
    trs = []
    for i in range(1, len(bars)):
        prev_close = bars[i - 1].close
        trs.append(max(bars[i].high - bars[i].low, abs(bars[i].high - prev_close), abs(bars[i].low - prev_close)))
    value = sum(trs[:period]) / period
    for tr in trs[period:]:
        value = (value * (period - 1) + tr) / period
    return value


def volume_stats(bars: list[Bar]) -> dict:
    volumes = [bar.volume for bar in bars]
    last = volumes[-1] if volumes else None
    avg20 = sum(volumes[-20:]) / len(volumes[-20:]) if len(volumes) >= 20 else None
    avg50 = sum(volumes[-50:]) / len(volumes[-50:]) if len(volumes) >= 50 else None
    return {
        "last": last,
        "avg_20": avg20,
        "avg_50": avg50,
        "vs_20": (last / avg20) if (last and avg20) else None,
        "vs_50": (last / avg50) if (last and avg50) else None,
        "periods": "last session vs 20-session and 50-session averages",
    }


def pivots(bars: list[Bar], k: int = 5) -> list[dict]:
    """Swing highs and lows: highest (or lowest) of the k bars on each side."""
    out = []
    for i in range(k, len(bars) - k):
        window = bars[i - k : i + k + 1]
        if bars[i].high == max(bar.high for bar in window):
            out.append({"index": i, "date": bars[i].date, "price": bars[i].high, "kind": "high"})
        if bars[i].low == min(bar.low for bar in window):
            out.append({"index": i, "date": bars[i].date, "price": bars[i].low, "kind": "low"})
    return out


def levels(bars: list[Bar], k: int = 5, tolerance_atr: float = 0.5, lookback: int = 250) -> dict:
    """Cluster swing points into zones and find the ones around the price."""
    window = bars[-lookback:] if len(bars) > lookback else bars
    a = atr(window)
    if a is None:
        return {"status": "not enough history"}
    tolerance = tolerance_atr * a
    points = pivots(window, k=k)
    clusters: list[dict] = []
    for point in sorted(points, key=lambda p: p["price"]):
        if clusters and abs(point["price"] - clusters[-1]["price"]) <= tolerance:
            cluster = clusters[-1]
            cluster["price"] = (cluster["price"] * cluster["touches"] + point["price"]) / (cluster["touches"] + 1)
            cluster["touches"] += 1
            cluster["last_date"] = point["date"]
        else:
            clusters.append({"price": point["price"], "touches": 1, "last_date": point["date"]})
    price = bars[-1].close
    supports = sorted([c for c in clusters if c["price"] < price], key=lambda c: -c["price"])[:3]
    resistances = sorted([c for c in clusters if c["price"] > price], key=lambda c: c["price"])[:3]
    for group in (supports, resistances):
        for cluster in group:
            cluster["distance_pct"] = cluster["price"] / price - 1.0
            cluster["distance_atr"] = (cluster["price"] - price) / a
    return {
        "status": "ok",
        "rule": (
            f"swing high/low = the highest/lowest of {k} bars on each side; "
            f"points within {tolerance_atr:g} x ATR({14}) are one zone"
        ),
        "tolerance": tolerance,
        "atr": a,
        "supports": supports,
        "resistances": resistances,
        "pivot_count": len(points),
        "lookback_bars": len(window),
    }


def weekly_bars(bars: list[Bar]) -> list[Bar]:
    """Aggregate daily bars into ISO weeks: open first, high max, low min, close last."""
    weeks: dict[str, list[Bar]] = {}
    for bar in bars:
        try:
            year, week, _ = date.fromisoformat(bar.date).isocalendar()
        except ValueError:
            continue
        weeks.setdefault(f"{year}-W{week:02d}", []).append(bar)
    out = []
    for key in sorted(weeks):
        group = weeks[key]
        out.append(
            Bar(
                date=group[-1].date,
                open=group[0].open,
                high=max(b.high for b in group),
                low=min(b.low for b in group),
                close=group[-1].close,
                adjclose=group[-1].adjclose,
                volume=sum(b.volume for b in group),
            )
        )
    return out


def trend_state(bars: list[Bar], label: str, periods: tuple[int, int, int] = (20, 50, 200)) -> dict:
    fast, mid, slow = periods
    closes = [bar.close for bar in bars]
    price = closes[-1]
    s20, s50, s200 = sma(closes, fast), sma(closes, mid), sma(closes, slow)
    checks = {
        f"price above SMA({fast}) on {label}": (price > s20) if s20 else None,
        f"price above SMA({mid}) on {label}": (price > s50) if s50 else None,
        f"price above SMA({slow}) on {label}": (price > s200) if s200 else None,
        f"SMA({mid}) above SMA({slow}) on {label}": (s50 > s200) if (s50 and s200) else None,
    }
    known = [v for v in checks.values() if v is not None]
    score = sum(1 for v in known if v)
    return {
        "label": label,
        "bars": len(bars),
        "price": price,
        "sma_20": s20,
        "sma_50": s50,
        "sma_200": s200,
        "checks": checks,
        "score": f"{score}/{len(known)}" if known else "n/a",
        "score_value": score,
        "score_max": len(known),
    }


def analyse(series: PriceSeries, k: int = 5) -> dict:
    bars = series.bars
    closes = [bar.close for bar in bars]
    price = closes[-1]
    daily = trend_state(bars, "daily", periods=(20, 50, 200))
    # Weekly charts are read with shorter averages: 10/30/40 weeks, because
    # 200 weeks needs four years of data.
    weekly = trend_state(weekly_bars(bars), "weekly", periods=(10, 30, 40))
    rsi_value = rsi(closes, 14)
    macd_value = macd(closes)
    atr_value = atr(bars, 14)
    volume = volume_stats(bars)
    level_data = levels(bars, k=k)

    agreement = None
    if daily["score_max"] and weekly["score_max"]:
        # A simple, stated rule: each timeframe votes bullish when at least 3 of
        # its 4 checks pass, bearish when at most 1 passes, mixed otherwise.
        def vote(state):
            if state["score_max"] == 0:
                return "unknown"
            ratio = state["score_value"] / state["score_max"]
            return "bullish" if ratio >= 0.75 else ("bearish" if ratio <= 0.25 else "mixed")

        daily_vote, weekly_vote = vote(daily), vote(weekly)
        if daily_vote == weekly_vote and daily_vote != "mixed":
            agreement = {"verdict": f"aligned {daily_vote}", "daily": daily_vote, "weekly": weekly_vote}
        elif "unknown" in (daily_vote, weekly_vote):
            agreement = {"verdict": "unknown", "daily": daily_vote, "weekly": weekly_vote}
        else:
            agreement = {"verdict": f"conflict ({daily_vote} daily vs {weekly_vote} weekly)", "daily": daily_vote, "weekly": weekly_vote}

    return {
        "symbol": series.symbol,
        "currency": series.currency,
        "last_date": bars[-1].date,
        "price": price,
        "daily": daily,
        "weekly": weekly,
        "rsi": {"value": rsi_value, "period": 14, "timeframe": "daily"},
        "macd": macd_value,
        "atr": {"value": atr_value, "period": 14, "pct_of_price": (atr_value / price) if atr_value else None},
        "volume": volume,
        "levels": level_data,
        "agreement": agreement,
        "rules": {
            "moving_averages": "simple, on closes, periods printed per line",
            "rsi": "Wilder smoothing, 14 sessions",
            "macd": "EMA(12) - EMA(26), signal EMA(9)",
            "atr": "Wilder average true range, 14 sessions",
            "swings": level_data.get("rule", ""),
            "timeframe_vote": "bullish when at least 3 of 4 checks pass, bearish when at most 1, mixed otherwise",
        },
    }


def reading(analysis: dict) -> dict:
    """Short sentences built only from the numbers above. No recommendation."""
    price = analysis["price"]
    cur = analysis["currency"]
    daily = analysis["daily"]
    weekly = analysis["weekly"]
    rsi_block = analysis["rsi"]
    macd_block = analysis["macd"]
    volume = analysis["volume"]
    levels_block = analysis["levels"]
    bullish: list[str] = []
    tired: list[str] = []
    neutral: list[str] = []

    if daily["sma_200"]:
        gap = price / daily["sma_200"] - 1.0
        (bullish if gap > 0 else tired).append(
            f"price is {gap:+.2%} from the daily SMA(200) at {daily['sma_200']:,.2f} {cur}"
        )
    if daily["sma_50"] and daily["sma_200"]:
        if daily["sma_50"] > daily["sma_200"]:
            bullish.append("daily SMA(50) sits above SMA(200)")
        else:
            tired.append("daily SMA(50) sits below SMA(200)")
    if weekly["sma_50"] and weekly["sma_200"]:
        if weekly["sma_50"] > weekly["sma_200"]:
            bullish.append("weekly SMA(30) sits above SMA(40)")
        else:
            tired.append("weekly SMA(30) sits below SMA(40)")
    if weekly["score_max"]:
        if weekly["score_value"] >= 3:
            bullish.append(f"weekly checks pass {weekly['score']} ({', '.join(k for k, v in weekly['checks'].items() if v)})")
        elif weekly["score_value"] <= 1:
            tired.append(f"weekly checks pass only {weekly['score']}")

    rsi_value = rsi_block["value"]
    if rsi_value is not None:
        if rsi_value >= 70:
            tired.append(f"RSI(14) at {rsi_value:.1f}: stretched to the upside")
        elif rsi_value <= 30:
            neutral.append(f"RSI(14) at {rsi_value:.1f}: stretched to the downside")
        else:
            neutral.append(f"RSI(14) at {rsi_value:.1f}: no extreme")

    if macd_block.get("status") == "ok":
        side = "above" if macd_block["above_signal"] else "below"
        state = "widening" if (macd_block.get("histogram_prev") is not None and abs(macd_block["histogram"]) > abs(macd_block["histogram_prev"])) else "narrowing"
        line = f"MACD is {side} its signal line and the histogram is {state}"
        (bullish if macd_block["above_signal"] else tired).append(line)

    if volume.get("vs_20"):
        ratio = volume["vs_20"]
        if ratio >= 1.5:
            neutral.append(f"last session volume is {ratio:.2f}x its 20-session average")
        elif ratio <= 0.6:
            neutral.append(f"last session volume is thin at {ratio:.2f}x its 20-session average")

    support_text = resistance_text = None
    if levels_block.get("status") == "ok":
        if levels_block["supports"]:
            s = levels_block["supports"][0]
            support_text = f"nearest support {s['price']:,.2f} {cur} ({s['distance_pct']:+.2%}, {s['touches']} touches, last {s['last_date']})"
        if levels_block["resistances"]:
            r = levels_block["resistances"][0]
            resistance_text = f"nearest resistance {r['price']:,.2f} {cur} ({r['distance_pct']:+.2%}, {r['touches']} touches, last {r['last_date']})"

    return {
        "bullish": bullish,
        "tired": tired,
        "neutral": neutral,
        "support": support_text,
        "resistance": resistance_text,
        "agreement": (analysis.get("agreement") or {}).get("verdict"),
        "disclaimer": (
            "A description of what the indicators show, not a buy or sell recommendation. Every number above is "
            "arithmetic on the price series with the period stated; no chart pattern is claimed unless the rule "
            "in this module found it."
        ),
    }
