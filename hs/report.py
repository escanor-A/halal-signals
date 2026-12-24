# -*- coding: utf-8 -*-
"""Markdown report assembly. One file per symbol per run."""
from __future__ import annotations

from datetime import datetime

from . import sharia, valuation


def _fmt(value, digits=2, suffix=""):
    if value is None:
        return "n/a"
    if isinstance(value, str):
        return value
    return f"{value:,.{digits}f}{suffix}"


def _pct(value, digits=2):
    if value is None:
        return "n/a"
    return f"{value * 100:,.{digits}f}%"


def build(symbol, tradability, screen, multiples, trend_block, backtest_block, generated_at=None) -> str:
    fund = screen.fund
    lines: list[str] = []
    add = lines.append

    add(f"# {symbol} - {fund.company_name or 'unknown company'}")
    add("")
    add(f"Generated {generated_at or datetime.now().isoformat(timespec='seconds')} by halal-signals {__import__('hs').__version__}")
    add("")
    add("Educational tool. It is not a recommendation, not a fatwa, and it does not place orders.")
    add("")

    # ---- 1. tradability
    add("## 1. Can it be traded at all")
    add("")
    add(f"**{tradability.verdict}**")
    add("")
    add("| Check | Value | Rule | Result |")
    add("| --- | --- | --- | --- |")
    for check in tradability.checks:
        state = "pass" if check.passed else ("unknown" if check.passed is None else "fail")
        value = check.value
        if isinstance(value, float) and abs(value) > 1000:
            value = f"{value:,.0f}"
        elif isinstance(value, float):
            value = f"{value:,.2f}"
        add(f"| {check.name} | {value} | {check.rule} | {state} |")
    add("")
    m = tradability.metrics
    add(
        f"Last close {_fmt(m['last_close'])} {tradability.currency} on {m['last_date']}. "
        f"20-session average turnover {_fmt(m['avg_traded_value_20d'], 0)} {tradability.currency}, "
        f"average volume {_fmt(m['avg_volume_20d'], 0)} shares. "
        f"1y volatility {_pct(m['volatility_1y'])}, 1y max drawdown {_pct(m['max_drawdown_1y'])}."
    )
    add("")
    add("Thresholds are project defaults, not a published standard. They live in `config.json`.")
    add("")

    # ---- 2. sharia
    add("## 2. Halal screen")
    add("")
    add(f"**Verdict: {screen.verdict}**")
    add("")
    for reason in screen.reasons:
        add(f"- {reason}")
    add("")
    add("### Business activity")
    add("")
    add(f"Status: **{screen.activity.status}** - {screen.activity.sic_description or 'no industry label'}")
    if screen.activity.matches:
        add("")
        add("| Category | Strength | Evidence |")
        add("| --- | --- | --- |")
        for match in screen.activity.matches:
            add(f"| {match['category']} | {match['strength']} | {match['evidence']} |")
    add("")
    add(f"_{screen.activity.note}_")
    add("")
    add("### Financial ratios")
    add("")
    add("| Standard | Ratio | Value | Limit | Result |")
    add("| --- | --- | --- | --- | --- |")
    for ratio in screen.ratios:
        value = _pct(ratio.value) if ratio.value is not None else "n/a"
        add(f"| {ratio.rule.standard} | {ratio.rule.name} | {value} | {ratio.rule.threshold:.2%} | {ratio.status} |")
    add("")
    for ratio in screen.ratios:
        if ratio.status == sharia.UNKNOWN:
            add(f"- {ratio.rule.id}: {ratio.detail}")
    add("")
    add("Thresholds and their sources:")
    add("")
    seen = set()
    for ratio in screen.ratios:
        if ratio.rule.source_name in seen:
            continue
        seen.add(ratio.rule.source_name)
        add(f"- **{ratio.rule.source_name}** - <{ratio.rule.source_url}>")
        add(f"  > {ratio.rule.quote}")
    add("")
    pur = screen.purification
    add("### Purification")
    add("")
    add(f"- Interest income as a share of total income: {_pct(pur.get('interest_share_of_income'), 3)}")
    add(f"- MSCI dividend adjustment factor: {_fmt(pur.get('msci_dividend_adjustment_factor'), 4)}")
    if pur.get("aaoifi_prohibited_income_per_share") is not None:
        add(f"- Prohibited income per share (AAOIFI 3/4/6): {_fmt(pur['aaoifi_prohibited_income_per_share'], 4)} {fund.currency}")
    add("")
    add(f"_{pur.get('note','')}_")
    add("")

    # ---- 3. valuation
    add("## 3. Fair value")
    add("")
    add("No fair value is printed here on purpose. A number would need assumptions this tool refuses to invent.")
    add("")
    add("What the reported figures do say:")
    add("")
    if multiples.get("items"):
        add("| Measure | Value | How it was computed |")
        add("| --- | --- | --- |")
        for name, value, how in multiples["items"]:
            if name in ("EPS (reported)", "FCF (reported)"):
                add(f"| {name} | {_fmt(value)} {fund.currency} | {how} |")
            elif "yield" in name.lower():
                add(f"| {name} | {_pct(value)} | {how} |")
            else:
                add(f"| {name} | {_fmt(value)}x | {how} |")
        add("")
    else:
        add("Not enough reported figures to compute even the multiples.")
        add("")
    add("What a fair value would still need, and where to get it:")
    add("")
    add("| Input | Free source | Paid source |")
    add("| --- | --- | --- |")
    for row in valuation.INPUT_SOURCES:
        free = row["free"] + (f" <{row['free_url']}>" if row["free_url"] else "")
        paid = (row["paid"] + (f" <{row['paid_url']}>" if row["paid_url"] else "")) if row["paid"] else "-"
        add(f"| {row['input']} | {free} | {paid} |")
    add("")
    add("Run `python -m hs dcf --help` to compute a DCF once you have chosen the assumptions yourself.")
    add("")

    # ---- 4. technical picture
    tech = trend_block.get("technical") or {}
    tech_reading = trend_block.get("technical_reading") or {}
    if tech:
        add("## 4. Technical picture")
        add("")
        daily = tech["daily"]
        weekly = tech["weekly"]
        add(f"Last close {_fmt(tech['price'], 4)} {tech['currency']} on {tech['last_date']}.")
        add("")
        add("| Indicator | Value | Period / rule |")
        add("| --- | --- | --- |")
        add(f"| SMA(20) daily | {_fmt(daily['sma_20'])} | 20 sessions, simple |")
        add(f"| SMA(50) daily | {_fmt(daily['sma_50'])} | 50 sessions, simple |")
        add(f"| SMA(200) daily | {_fmt(daily['sma_200'])} | 200 sessions, simple |")
        add(f"| RSI | {_fmt(tech['rsi']['value'], 1)} | 14 sessions, Wilder |")
        macd_block = tech["macd"]
        if macd_block.get("status") == "ok":
            add(f"| MACD | {_fmt(macd_block['macd'], 4)} | EMA(12) - EMA(26) |")
            add(f"| MACD signal | {_fmt(macd_block['signal'], 4)} | EMA(9) of MACD |")
            add(f"| MACD histogram | {_fmt(macd_block['histogram'], 4)} | MACD - signal |")
        add(f"| ATR | {_fmt(tech['atr']['value'], 4)} ({_pct(tech['atr']['pct_of_price'])}) | 14 sessions, Wilder |")
        vol = tech["volume"]
        add(f"| Volume vs 20-session average | {_fmt(vol['vs_20'], 2)}x | last session |")
        add(f"| Volume vs 50-session average | {_fmt(vol['vs_50'], 2)}x | last session |")
        add("")
        add("### Multi-timeframe")
        add("")
        add("| Check | Daily | Weekly |")
        add("| --- | --- | --- |")
        keys = list(daily["checks"].keys())
        weekly_checks = list(weekly["checks"].items())
        for i, (label, passed) in enumerate(daily["checks"].items()):
            weekly_label, weekly_passed = weekly_checks[i] if i < len(weekly_checks) else ("-", None)
            state = lambda value: "pass" if value else ("unknown" if value is None else "fail")
            add(f"| {label.replace(' on daily', '')} | {state(passed)} | {state(weekly_passed)} |")
        add("")
        add(f"Daily checks: **{daily['score']}** - weekly checks: **{weekly['score']}**. "
            f"Agreement: **{(tech.get('agreement') or {}).get('verdict', 'n/a')}**.")
        add("")
        add("The vote rule is fixed: each timeframe is bullish when at least 3 of its 4 checks pass, "
            "bearish when at most 1 passes, mixed otherwise.")
        add("")
        levels_block = tech.get("levels") or {}
        if levels_block.get("status") == "ok":
            add("### Support and resistance")
            add("")
            add(f"Rule: {levels_block['rule']}; last {levels_block['lookback_bars']} sessions, "
                f"{levels_block['pivot_count']} swing points found.")
            add("")
            add("| Zone | Price | Distance | ATR units | Touches | Last touch |")
            add("| --- | --- | --- | --- | --- | --- |")
            for label, group in (("Resistance", levels_block["resistances"]), ("Support", levels_block["supports"])):
                for zone in group:
                    add(
                        f"| {label} | {_fmt(zone['price'], 4)} | {_pct(zone['distance_pct'])} | "
                        f"{_fmt(zone['distance_atr'], 2)} | {zone['touches']} | {zone['last_date']} |"
                    )
            add("")
        add("### Reading")
        add("")
        if tech_reading.get("bullish"):
            add("**What looks constructive**")
            add("")
            for line in tech_reading["bullish"]:
                add(f"- {line}")
            add("")
        if tech_reading.get("tired"):
            add("**What looks tired**")
            add("")
            for line in tech_reading["tired"]:
                add(f"- {line}")
            add("")
        if tech_reading.get("neutral"):
            add("**Neutral**")
            add("")
            for line in tech_reading["neutral"]:
                add(f"- {line}")
            add("")
        if tech_reading.get("support") or tech_reading.get("resistance"):
            add(f"- {tech_reading.get('support') or 'no support zone found below the price'}")
            add(f"- {tech_reading.get('resistance') or 'no resistance zone found above the price'}")
            add("")
        add(f"_{tech_reading.get('disclaimer','')}_")
        add("")

    # ---- 5. trend factors
    add("## 5. What is moving the stock")
    add("")
    mom = trend_block.get("momentum") or {}
    add("### Price")
    add("")
    add(
        f"1m {_pct(mom.get('ret_1m'))}, 3m {_pct(mom.get('ret_3m'))}, "
        f"6m {_pct(mom.get('ret_6m'))}, 12m {_pct(mom.get('ret_12m'))}. "
        f"Above the 200-day average: {mom.get('above_sma_200')}. "
        f"Distance from the 52-week high: {_pct(mom.get('distance_from_52w_high'))}."
    )
    add("")
    add(f"_{mom.get('note','')}_")
    add("")
    filings = trend_block.get("filings") or {}
    add("### Company filings")
    add("")
    if filings.get("available"):
        add(f"Source: <{filings['source_url']}>")
        add("")
        add("| Form | Filed | Report date | Link |")
        add("| --- | --- | --- | --- |")
        for row in filings.get("material_events", [])[:8]:
            add(f"| {row['form']} | {row['filing_date']} | {row['report_date']} | [open]({row['url']}) |")
        add("")
        add(f"Insider Form 4 filings in the same window: {filings['counts']['insider']}.")
    else:
        add(filings.get("reason", "not available"))
    add("")
    news = trend_block.get("news") or {}
    add("### News headlines")
    add("")
    if news.get("available"):
        for item in news.get("items", [])[:8]:
            add(f"- {item['published'][:16]} - [{item['title']}]({item['link']})")
    else:
        add(news.get("reason", "no headlines returned"))
    add("")
    add(f"_{news.get('note','')}_")
    add("")
    analysis = trend_block.get("news_analysis") or {}
    if analysis.get("available"):
        add("### What the headlines are about")
        add("")
        add("| Event type | Headlines | Words that triggered it |")
        add("| --- | --- | --- |")
        for tag, count in analysis.get("tag_counts", {}).items():
            words = sorted({word for item in analysis["items"] for word in item.matched.get(tag, [])})
            add(f"| {tag} | {count} | {', '.join(words[:6])} |")
        add("")
        add(f"Outlets: {', '.join(list(analysis.get('outlets', {}).keys())[:8])}.")
        add("")
        add(f"_{analysis.get('note','')}_")
        add("")
    events = trend_block.get("events") or {}
    add("### Dated events")
    add("")
    company_cal = events.get("company") or {}
    if company_cal.get("available"):
        add(f"- Earnings date: {', '.join(company_cal.get('earnings_dates') or ['n/a'])}"
            f"{' (estimate)' if company_cal.get('earnings_is_estimate') else ''}")
        add(f"- Ex-dividend date: {company_cal.get('ex_dividend_date') or 'n/a'}")
        eps = company_cal.get("eps_estimate_range") or [None, None, None]
        if eps[1] is not None:
            add(f"- EPS estimate range: {eps[0]} - {eps[2]} (average {eps[1]})")
        add("")
        add(f"_{company_cal.get('note','')}_")
    else:
        add(f"- Company calendar: {company_cal.get('reason','not available')}")
    macro = events.get("macro") or {}
    if macro.get("available"):
        add("")
        add("| Macro series | Date | Level |")
        add("| --- | --- | --- |")
        for series_id, row in macro["series"].items():
            add(f"| {row['label']} | {row['date']} | {row['value']} |")
        add("")
        add(f"_{macro.get('note','')}_")
    manual = events.get("manual") or {}
    add("")
    if manual.get("available"):
        nxt = manual.get("next")
        if nxt:
            add(f"Next event from your own list: **{nxt['date']} - {nxt['event']}** in {nxt['days_away']} day(s).")
        else:
            add("Your events file has no upcoming dates.")
    else:
        add(manual.get("reason", "no events file"))
    add("")
    startups = trend_block.get("startups") or {}
    if startups.get("available"):
        add("### Startups and new listings")
        add("")
        add("Private fundraising rounds (SEC Form D) and IPO registrations (S-1) filed recently:")
        add("")
        for row in startups.get("rounds", [])[:6]:
            add(f"- {row['updated'][:10]} - [{row['title']}]({row['url']})")
        for row in startups.get("ipo_filings", [])[:4]:
            add(f"- IPO: {row['updated'][:10]} - [{row['title']}]({row['url']})")
        add("")
        add(f"_{startups.get('coverage','')}_")
        add("")
    add("### Not available from this tool")
    add("")
    for row in trend_block.get("unavailable", []):
        add(f"- {row['factor']}: {row['source']}")
    add("")

    # ---- 5. prediction
    add("## 6. Prediction, measured")
    add("")
    fc = trend_block.get("forecast") or {}
    if fc.get("horizons"):
        add(f"**{fc.get('headline','')}**")
        add("")
        add(f"Condition today: {fc.get('condition_text')}.")
        add("")
        add("| Horizon | Up-move probability | Cases | 95% interval | Unconditional | Verdict |")
        add("| --- | --- | --- | --- | --- | --- |")
        for row in fc["horizons"]:
            if row.get("status") != "measured":
                add(f"| {row['horizon']} sessions | n/a | {row.get('cases', 0)} | - | - | {row.get('detail', row.get('status'))} |")
                continue
            low, high = row["interval_95"]
            add(
                f"| {row['horizon']} sessions | {_pct(row['probability'], 1)} | {row['cases']} | "
                f"{_pct(low, 1)} - {_pct(high, 1)} | {_pct(row['unconditional_probability'], 1)} | {row['verdict']} |"
            )
        add("")
        add("A base rate is not a model: it is the frequency of an up move on past days that looked like today. "
            "The interval is the honest part - when it overlaps the unconditional rate, there is no edge to trade.")
        add("")
        add(f"_{fc.get('disclaimer','')}_")
    else:
        add("No measured probability for this symbol: not enough history.")
    add("")

    # ---- 7. entry/exit
    add("## 7. Entry and exit")
    add("")
    if backtest_block and backtest_block.get("metrics"):
        bt = backtest_block
        met = bt["metrics"]
        add(
            f"Rule: buy when the close is above the {bt['params']['slow_sma']}-day average and above the "
            f"{bt['params']['breakout']}-session high, stop {bt['params']['atr_mult']}x ATR({bt['params']['atr_period']}), "
            f"exit on a close below the average. Filled at the next session's open."
        )
        add("")
        add("| Metric | Value |")
        add("| --- | --- |")
        add(f"| Trades | {met['trades']} |")
        add(f"| Win rate | {_pct(met['win_rate'])} |")
        add(f"| Average win / loss | {_pct(met['avg_win'])} / {_pct(met['avg_loss'])} |")
        add(f"| Total return | {_pct(met['total_return'])} |")
        add(f"| CAGR | {_pct(met['cagr'])} |")
        add(f"| Max drawdown | {_pct(met['max_drawdown'])} |")
        add(f"| Buy and hold, same window | {_pct(met['buy_and_hold_return'])} |")
        add(f"| Time in the market | {_pct(met['exposure'])} |")
        add("")
        for caveat in bt.get("caveats", []):
            add(f"- {caveat}")
    else:
        add("Not enough history for this rule.")
    add("")

    # ---- 6b. capital plan
    plan = trend_block.get("capital_plan")
    if plan:
        add("## 7b. Capital plan for this setup (arithmetic, not advice)")
        add("")
        add(f"Assumed account: {_fmt(plan['account'], 0)}. Entry {_fmt(plan['entry'], 4)}, "
            f"stop {_fmt(plan['stop'], 4)} ({_pct(plan['stop_distance_pct'])} away), "
            f"from a {plan['atr_mult']}x ATR({plan['atr_period']}) stop.")
        add("")
        add("| Item | Value |")
        add("| --- | --- |")
        add(f"| Risk per trade | {_pct(plan['risk_pct'])} = {_fmt(plan['risk_amount'], 2)} |")
        add(f"| Shares by risk budget | {plan['shares_by_risk']} |")
        add(f"| Shares by position cap | {plan['shares_by_position_cap']} |")
        add(f"| **Position** | **{plan['shares']} shares = {_fmt(plan['notional'], 2)}** |")
        add(f"| Actual risk if the stop is hit | {_fmt(plan['actual_risk'], 2)} ({_pct(plan['actual_risk_pct'])}) |")
        add(f"| Target at 2R | {_fmt(plan['targets']['2R'], 4)} |")
        add(f"| Target at 3R | {_fmt(plan['targets']['3R'], 4)} |")
        add("")
        for note in plan.get("notes", []):
            add(f"- {note}")
        add("")
        add("Sizing comes from the stop distance, never from conviction. The percentages are project "
            "defaults in `config.json`; change them to your own and the numbers follow.")
        add("")

    # ---- 7c. strategies
    strat = trend_block.get("strategies")
    if strat:
        add("## 7c. Strategies: rules, out-of-sample record, and what fired")
        add("")
        add(f"_{strat.get('summary','')}_")
        add("")
        add("| Strategy | Rule (entry) | In-sample | Out-of-sample | Verdict |")
        add("| --- | --- | --- | --- | --- |")
        for row in strat.get("rows", []):
            evaluation = row["evaluation"]
            strategy = evaluation["strategy"]
            ins = evaluation["in_sample"]["metrics"]
            oos = evaluation["out_of_sample"]["metrics"]
            add(
                f"| {strategy.id} | {strategy.entry_rule} | {ins['trades']} trades, {_pct(ins['total_return'])} | "
                f"{oos['trades']} trades, {_pct(oos['total_return'])}, win {_pct(oos['win_rate'])} | {evaluation['verdict']} |"
            )
        add("")
        add("Stops and exits for each rule:")
        add("")
        for row in strat.get("rows", []):
            strategy = row["evaluation"]["strategy"]
            add(f"- **{strategy.id}**: stop {strategy.stop_rule}; exit {strategy.exit_rule}")
        add("")
        if strat.get("firing"):
            add("### What fired on the last bar")
            add("")
            for row in strat["firing"]:
                signal = row["signal"]
                evaluation = row["evaluation"]
                oos = evaluation["out_of_sample"]["metrics"]
                add(f"**{signal['strategy_name']}**")
                add("")
                add(f"- rule that fired: {signal['entry_rule']}")
                add(f"- entry {_fmt(signal['entry'], 4)} {fund.currency}, stop {_fmt(signal['stop'], 4)}, "
                    f"2R {_fmt(signal['target_2r'], 4)}, 3R {_fmt(signal['target_3r'], 4)}")
                add(f"- out-of-sample record: {oos['trades']} trades, {_pct(oos['total_return'])}, "
                    f"win rate {_pct(oos['win_rate'])} - {evaluation['verdict']}")
                add("")
        else:
            add("No strategy's entry rule is true on the last bar.")
            add("")
        add("A recommendation here is a rule that fired plus its measured record. It is analysis, not an order, "
            "and no return is promised. A strategy that lost out of sample is shown as losing.")
        add("")
        for caveat in (strat.get("rows", [{}])[0]["evaluation"]["caveats"] if strat.get("rows") else []):
            add(f"- {caveat}")
        add("")

    # ---- 8. data provenance
    add("## 8. Where every number came from")
    add("")
    add(f"- Provider: **{fund.provider}**, company {fund.company_name or 'n/a'}, fiscal period {(fund.period_end or 'n/a')[:10]}")
    add(f"- Currency: {fund.currency or 'n/a'}")
    if fund.market_cap:
        add(f"- Market capitalisation: {_fmt(fund.market_cap, 0)} {fund.currency} - {fund.market_cap_source}")
    add("")
    add("| Field | Value | Source |")
    add("| --- | --- | --- |")
    for key, value in fund.fields.items():
        add(f"| {key} | {_fmt(value.number, 0)} | {value.source}{(' - ' + value.note) if value.note else ''} |")
    for key, why in fund.missing.items():
        add(f"| {key} | unknown | {why} |")
    add("")
    mixed = fund.mixed_periods()
    if mixed:
        add(f"**Period warning:** figures come from more than one reporting period ({', '.join(mixed)}). Compare them with care.")
        add("")
    add("Price source: " + (trend_block.get("momentum", {}).get("source_url") or "n/a"))
    add("")
    add("---")
    add("")
    add("Written by halal-signals. The screens follow published standards; the trading rules do not promise profit.")
    return "\n".join(lines) + "\n"
