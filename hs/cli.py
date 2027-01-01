# -*- coding: utf-8 -*-
"""Command line entry point.

    python -m hs screen 2222.SR AAPL        full report per symbol
    python -m hs trend AAPL                 trend factors only
    python -m hs startups                   new Form D rounds and S-1 filings
    python -m hs backtest AAPL --slow 200   one rule on one symbol
    python -m hs dcf --help                 fair-value maths, assumptions required
    python -m hs sources                    what each source covers, and the gaps
    python -m hs selftest                   offline checks of the maths
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date

from . import (
    __version__,
    backtest,
    batch,
    fundamentals,
    markets,
    prices,
    calendar as calendar_mod,
    forecast as forecast_mod,
    news as news_mod,
    presets,
    purification,
    report,
    revenue_split,
    strategies,
    technical,
    risk,
    sharia,
    tradability,
    trend,
    valuation,
    zakat,
)

CONFIG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json")


def load_config() -> dict:
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def load_override(path: str | None) -> dict:
    if not path:
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def apply_override(fund: fundamentals.Fundamentals, override: dict) -> None:
    if not override:
        return
    source_name = override.get("source_name", "manual input")
    source_url = override.get("source_url", "")
    page = override.get("page", "")
    source = source_name + (f" <{source_url}>" if source_url else "") + (f", {page}" if page else "")
    for key, value in (override.get("fields") or {}).items():
        if value is None:
            continue
        fund.override(key, float(value), source, note="supplied by hand", period=override.get("period", ""))
    if override.get("market_cap"):
        fund.market_cap = float(override["market_cap"])
        fund.market_cap_source = source


def screen_one(symbol: str, args, config: dict) -> dict:
    override = load_override(getattr(args, "override", None))
    fund = fundamentals.load(symbol, offline=args.offline, prefer=args.provider)
    apply_override(fund, override)

    series = prices.fetch(symbol, range_=args.range, offline=args.offline)
    if fund.currency and series.currency and fund.currency != series.currency:
        print(
            f"warning: {symbol} fundamentals are in {fund.currency} but prices are in {series.currency}",
            file=sys.stderr,
        )
    if fund.market_cap is None:
        shares = fund.get("shares_outstanding")
        if shares:
            fund.market_cap = shares * series.last.close
            fund.market_cap_source = (
                f"shares outstanding x last close ({series.last.close} {series.currency} on {series.last.date})"
            )

    market = markets.for_symbol(symbol)
    trad = tradability.evaluate(
        series, config.get("tradability"), today=date.today().isoformat(), market_liquidity=market.liquidity
    )
    screen = sharia.screen(fund, business_override=override.get("business"))
    mult = valuation.multiples(fund, series.last.close)

    trend_block = {
        "momentum": trend.momentum(series),
        "filings": trend.filings(symbol, offline=args.offline),
        "news": {"available": False, "reason": "skipped (--no-news)"} if args.no_news else trend.news(
            f"{fund.company_name or symbol} stock", offline=args.offline
        ),
        "startups": {"available": False, "reason": "skipped (--no-news)"} if args.no_news else trend.startup_radar(limit=8, offline=args.offline),
        "news_analysis": {"available": False, "reason": "skipped (--no-news)"}
        if args.no_news
        else news_mod.analyse(trend.news(f"{fund.company_name or symbol} stock", offline=args.offline), limit=15),
        "events": {
            "company": calendar_mod.company_calendar(symbol, offline=args.offline),
            "macro": calendar_mod.macro_snapshot(offline=args.offline),
            "manual": calendar_mod.manual_events(getattr(args, "events", None)),
        },
        "forecast": forecast_mod.forecast(series, cost=(load_config().get("forecast") or {}).get("cost", 0.002)),
        "strategies": strategies.scan(
            series if len(series.bars) >= 1200 else prices.fetch(symbol, range_="10y", offline=args.offline)
        ),
        "technical": (tech_analysis := technical.analyse(series)),
        "technical_reading": technical.reading(tech_analysis),
        "unavailable": [row for row in trend.availability() if row["status"] in ("not available", "partial")],
    }

    bt_block = None
    if not args.no_backtest:
        bt = backtest.run(series, config.get("backtest"))
        bt_block = {"metrics": bt.metrics, "params": bt.params, "caveats": bt.caveats, "trades": [t.__dict__ for t in bt.trades]}

    if getattr(args, "account", None):
        atr_period = (config.get("backtest") or {}).get("atr_period", 14)
        atr_mult = (config.get("backtest") or {}).get("atr_mult", 3.0)
        atr = backtest._atr(series.bars, atr_period, len(series.bars) - 1)
        if atr:
            entry = series.last.close
            stop = entry - atr_mult * atr
            risk_cfg = config.get("risk") or {}
            sizing = risk.position_size(
                args.account,
                entry,
                stop,
                risk_per_trade_pct=risk_cfg.get("risk_per_trade_pct"),
                max_position_pct=risk_cfg.get("max_position_pct"),
                min_shares=risk_cfg.get("min_shares"),
            )
            trend_block["capital_plan"] = {
                "account": args.account,
                "entry": entry,
                "stop": stop,
                "atr_period": atr_period,
                "atr_mult": atr_mult,
                "stop_distance_pct": sizing.stop_distance_pct,
                "risk_pct": sizing.risk_pct,
                "risk_amount": sizing.risk_amount,
                "shares_by_risk": sizing.shares_by_risk,
                "shares_by_position_cap": sizing.shares_by_position_cap,
                "shares": sizing.shares,
                "notional": sizing.notional,
                "actual_risk": sizing.actual_risk,
                "actual_risk_pct": sizing.actual_risk_pct,
                "targets": {
                    "2R": risk.targets_for_risk(entry, stop, 2)["target"],
                    "3R": risk.targets_for_risk(entry, stop, 3)["target"],
                },
                "notes": sizing.notes,
            }

    markdown = report.build(symbol, trad, screen, mult, trend_block, bt_block)
    return {
        "symbol": symbol,
        "verdict": screen.verdict,
        "tradability": trad.verdict,
        "markdown": markdown,
        "tradability_metrics": trad.metrics,
        "ratios": [
            {"id": r.rule.id, "standard": r.rule.standard, "value": r.value, "status": r.status, "missing": r.missing}
            for r in screen.ratios
        ],
        "provider": fund.provider,
        "period": fund.period_end,
    }


def cmd_screen(args) -> int:
    config = load_config()
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    results = []
    for symbol in args.symbols:
        try:
            results.append(screen_one(symbol, args, config))
        except Exception as exc:  # a broken symbol must not kill the batch
            print(f"{symbol}: failed - {type(exc).__name__}: {exc}", file=sys.stderr)
            results.append({"symbol": symbol, "error": f"{type(exc).__name__}: {exc}"})
    for result in results:
        if result.get("error"):
            continue
        path = os.path.join(out_dir, f"{result['symbol'].replace('/', '-')}.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(result["markdown"])
        print(f"{result['symbol']}: {result['tradability']} | {result['verdict']} -> {path}")
    if args.json:
        print(json.dumps([{k: v for k, v in r.items() if k != "markdown"} for r in results], indent=2, ensure_ascii=False))
    return 0 if any(not r.get("error") for r in results) else 1


def load_holdings(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    holdings = payload.get("holdings") if isinstance(payload, dict) else payload
    if not holdings:
        raise SystemExit(f"{path} has no holdings")
    return holdings


def _collect(symbols: list[str], args) -> dict:
    """Fundamentals + prices + screen for a list of symbols, skipping failures."""
    config = load_config()
    funds, series_map, screens, failures = {}, {}, {}, {}
    for symbol in symbols:
        try:
            fund = fundamentals.load(symbol, offline=args.offline, prefer=getattr(args, "provider", None))
            series = prices.fetch(symbol, range_=getattr(args, "range", "2y"), offline=args.offline)
            if fund.market_cap is None and fund.get("shares_outstanding"):
                fund.market_cap = fund.get("shares_outstanding") * series.last.close
                fund.market_cap_source = f"shares x last close {series.last.close} {series.currency}"
            funds[symbol] = fund
            series_map[symbol] = series
            screens[symbol] = sharia.screen(fund)
        except Exception as exc:  # one bad ticker must not kill the batch
            failures[symbol] = f"{type(exc).__name__}: {exc}"
    return {"config": config, "funds": funds, "series": series_map, "screens": screens, "failures": failures}


def cmd_purify(args) -> int:
    holdings = load_holdings(args.holdings_file)
    symbols = [h["symbol"] for h in holdings]
    data = _collect(symbols, args)
    lines = []
    for holding in holdings:
        symbol = holding["symbol"]
        if symbol in data["failures"]:
            print(f"{symbol}: failed - {data['failures'][symbol]}", file=sys.stderr)
            continue
        line = purification.purify_holding(
            purification.Holding(symbol=symbol, shares=float(holding.get("shares") or 0)),
            data["funds"][symbol],
            data["series"][symbol],
            prohibited_revenue=(holding.get("prohibited_revenue")),
        )
        lines.append(line)
        amount = "n/a" if line.amount_to_purify is None else f"{line.amount_to_purify:,.2f} {line.currency}"
        print(
            f"{symbol}: {line.shares:,.0f} shares, dividends {line.dividends_per_share:,.4f}/share "
            f"({line.dividend_amount:,.2f} {line.currency}), purify {amount}"
        )
        if line.status != "known":
            print(f"   {line.detail}")
        events = purification.dividend_events(
            data["series"][symbol], data["funds"][symbol], float(holding.get("shares") or 0),
            prohibited_revenue=holding.get("prohibited_revenue"), year=args.year,
        )
        if args.detail:
            for event in events["events"]:
                amount = "n/a" if event.amount_to_purify is None else f"{event.amount_to_purify:,.2f} {event.currency}"
                print(f"     {event.date}  {event.per_share:,.4f}/share  purify {amount}")
        for year, row in events["by_year"].items():
            purified = f"{row['purified']:,.2f}" if row["complete"] else "n/a"
            flag = "" if row["complete"] else "  (some payments unknown, so no total is claimed)"
            print(f"   {year}: {row['count']} dividend(s), {row['dividends']:,.2f} {row['currency']} received, "
                  f"{purified} to purify{flag}")
        if events["status"] == "empty":
            print(f"   no dividends in the {events['window']}")
    result = purification.portfolio(lines)
    if result["totals"]:
        for currency, total in result["totals"].items():
            print(f"total to purify: {total:,.2f} {currency}")
    if result["unknown"]:
        print("could not compute: " + ", ".join(result["unknown"]))
    if args.json:
        print(json.dumps({"lines": [line.__dict__ for line in lines], "totals": result["totals"]}, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_zakat(args) -> int:
    holdings = load_holdings(args.holdings_file)
    symbols = [h["symbol"] for h in holdings]
    data = _collect(symbols, args)
    prices_map = {s: data["series"][s].last.close for s in data["series"]}
    currencies = {s: data["series"][s].currency for s in data["series"]}
    nisab_info = zakat.nisab(args.currency, metal=args.metal, offline=args.offline)
    result = zakat.portfolio(
        holdings,
        data["funds"],
        prices_map,
        currencies,
        method=args.method,
        calendar=args.calendar,
        currency=args.currency,
        nisab_info=nisab_info,
    )
    print(f"method: {result['method']} | calendar: {result['calendar']} | rate: {result['rate']:.4%}")
    for line in result["lines"]:
        zakat_due = "n/a" if line.zakat_due is None else f"{line.zakat_due:,.2f} {line.currency}"
        print(f"{line.symbol}: value {line.market_value:,.2f} {line.currency}, base {line.zakatable_base or 0:,.2f}, zakat {zakat_due}")
        if line.status != "known":
            print(f"   {line.detail}")
    print(f"nisab: {nisab_info.get('detail') or nisab_info.get('status')}")
    for cur, group in result["groups"].items():
        if group.get("above_nisab") is None:
            print(f"{cur}: zakatable {group['base']:,.2f}, zakat {group['zakat']:,.2f} (nisab unknown)")
        else:
            state = "above" if group["above_nisab"] else "below"
            print(
                f"{cur}: zakatable {group['base']:,.2f} is {state} the nisab of "
                f"{group['nisab']:,.2f}; zakat due {group['zakat_due']:,.2f}"
            )
    if len(result["groups"]) > 1:
        print("note: several currencies, each tested against its own nisab; no cross-currency total is printed.")
    if result["unknown"]:
        print("could not compute: " + ", ".join(result["unknown"]))
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_batch(args) -> int:
    symbols = list(args.symbols or [])
    if args.symbols_file:
        with open(args.symbols_file, "r", encoding="utf-8") as handle:
            symbols += [line.strip().upper() for line in handle if line.strip() and not line.startswith("#")]
    symbols = list(dict.fromkeys(symbols))
    if not symbols:
        raise SystemExit("no symbols given")

    rows = []
    for symbol in symbols:
        try:
            fund = fundamentals.load(symbol, offline=args.offline, prefer=args.provider)
            series = prices.fetch(symbol, range_=args.range, offline=args.offline)
            if fund.market_cap is None and fund.get("shares_outstanding"):
                fund.market_cap = fund.get("shares_outstanding") * series.last.close
                fund.market_cap_source = f"shares x last close {series.last.close} {series.currency}"
            screen = sharia.screen(fund)
            trad = tradability.evaluate(
                series,
                load_config().get("tradability"),
                today=date.today().isoformat(),
                market_liquidity=markets.for_symbol(symbol).liquidity,
            )
            ratios = {r.rule.id: r for r in screen.ratios}
            row = batch.row_from(
                symbol,
                {
                    "fund": fund,
                    "screen": screen,
                    "tradability": trad,
                    "purification": purification.non_permissible_ratio(fund).ratio,
                    "zakatable": zakat.zakatable_assets(fund),
                },
            )
            rows.append(row)
            print(f"{symbol}: {trad.verdict} | {screen.verdict}")
        except Exception as exc:
            rows.append(batch.error_row(symbol, f"{type(exc).__name__}: {exc}"))
            print(f"{symbol}: failed - {type(exc).__name__}: {exc}", file=sys.stderr)

    path = batch.write_csv(args.out, rows)
    stats = batch.summary(rows)
    print(f"wrote {path}: {stats['screened']} screened, {stats['failed']} failed")
    for verdict, count in sorted(stats["verdicts"].items()):
        print(f"  {verdict}: {count}")
    return 0


def cmd_risk(args) -> int:
    if args.preset:
        config = dict(presets.get(args.preset).risk)
    else:
        config = load_config().get("risk")
    positions = []
    if args.positions_file:
        positions = load_holdings(args.positions_file)
    equity_curve = None
    if args.equity_file:
        with open(args.equity_file, "r", encoding="utf-8") as handle:
            equity_curve = [float(line.strip()) for line in handle if line.strip()]
    result = risk.pre_trade_check(
        account_value=args.account,
        entry=args.entry,
        stop=args.stop,
        positions=positions,
        realised_pnl=args.realised or 0.0,
        open_pnl=args.open or 0.0,
        equity_curve=equity_curve,
        config=config,
    )
    sizing = result["sizing"]
    print(f"verdict: {result['verdict']} - {', '.join(result['reasons'])}")
    print(
        f"size: {sizing.shares} shares at {sizing.entry:g} = {sizing.notional:,.2f} "
        f"(risk {sizing.actual_risk:,.2f} = {sizing.actual_risk_pct:.2%} of the account; "
        f"stop distance {sizing.stop_distance_pct:.2%})"
    )
    print(f"open risk: {result['open_risk']['open_risk']:,.2f} of a {result['open_risk']['cap']:,.2f} cap")
    print(f"daily limit: used {result['daily']['used']:,.2f} of {result['daily']['limit']:,.2f}")
    if result["drawdown"]:
        print(f"drawdown: {result['drawdown']['current_drawdown']:.2%} against {-abs(result['drawdown']['limit']):.2%}")
    for note in sizing.notes:
        print(f"note: {note}")
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_trend(args) -> int:
    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    block = {
        "momentum": trend.momentum(series),
        "filings": trend.filings(args.symbol, offline=args.offline),
        "news": trend.news(args.symbol, offline=args.offline),
    }
    print(json.dumps(block, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_ml(args) -> int:
    from .ml import evaluate as ml_eval
    from .ml import features as ml_features

    if getattr(args, "source", "live") == "store":
        from . import store as store_mod
        from .ml import asof

        conn = store_mod.connect(args.db or store_mod.DEFAULT_DB)
        try:
            series = asof.series_from_store(conn, args.symbol)
        except LookupError:
            print(f"the store has no price days for {args.symbol}.")
            print(f"fill it first: python -m hs store --import {args.symbol} --range 5y")
            return 1
        data = asof.build(conn, args.symbol, horizon=args.horizon, cost=args.cost)
    else:
        series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
        data = ml_features.build(series, horizon=args.horizon, cost=args.cost)
    if data["status"] != "ok":
        print(f"{args.symbol}: {data['detail']}")
        return 1
    forward = ml_features.labels_forward_returns(series, horizon=args.horizon)
    fwd = [forward[date] for date in data["dates"]]
    result = ml_eval.walk_forward(
        data["X"], data["y"], fwd, data["dates"], n_folds=args.folds, horizon=args.horizon, l2=args.l2,
        names=data["names"],
    )
    print(f"{args.symbol}: {len(data['X'])} rows, {len(data['names'])} features, "
          f"positive rate {data['positive_rate']:.1%}, horizon {args.horizon} sessions")
    if result["status"] != "ok":
        print(result.get("detail", result["status"]))
        return 1
    print(f"{'fold':>4} {'test window':>25} {'rows':>5} {'AUC':>6} {'Brier':>6} {'base':>6} {'top10 ret':>10} {'uncond':>7}")
    for fold in result["folds"]:
        print(
            f"{fold['fold']:>4} {fold['test_start'] + '..' + fold['test_end']:>25} {fold['test_rows']:>5} "
            f"{(fold['auc'] or 0):>6.3f} {(fold['brier'] or 0):>6.3f} {fold['base_rate_test']:>6.3f} "
            f"{fold['top_decile_return']:>10.2%} {fold['unconditional_return']:>7.2%}"
        )
    print(f"median AUC {result['median_auc']:.3f} | top-decile mean {result['mean_top_decile_return']:+.2%} "
          f"vs unconditional {result['mean_unconditional_return']:+.2%}")
    if result.get("mean_sma200_return") is not None:
        print(f"trend baseline (hold only above SMA200): {result['mean_sma200_return']:+.2%}")
    print(f"verdict: {result['verdict'].upper()}")
    print(result["rule"])
    for caveat in result["caveats"]:
        print(f"- {caveat}")
    if args.json:
        print(json.dumps({"features": data["names"], "result": result}, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_split(args) -> int:
    data = revenue_split.load(args.file)
    result = revenue_split.evaluate(data)
    print(f"{data.get('symbol','?')} - revenue split for {result.period or 'the supplied period'}")
    print(f"source: {result.source_name or 'not named'} <{result.source_url or 'no url'}>")
    for segment in result.segments:
        flag = "PROHIBITED" if segment["prohibited"] else "clean"
        print(f"  {segment['activity']:<40s} {segment['revenue']:>18,.0f}  {flag}")
    print()
    print(f"prohibited share: {result.prohibited_share:.2%}" if result.prohibited_share is not None else "prohibited share: n/a")
    print(f"limit: {result.threshold:.0%} (MSCI section 2.1) <{result.threshold_source}>")
    print(f"status: {result.status.upper()}")
    print(result.detail)
    if args.json:
        print(json.dumps(result.__dict__, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_wfparams(args) -> int:
    from . import walkforward_params as wfp

    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    result = wfp.walk_forward(series, strategy_id=args.strategy, folds=args.folds)
    if result["status"] != "ok":
        print(f"{args.symbol}: {result.get('detail', result['status'])}")
        return 1
    print(f"{result['symbol']} - walk-forward parameter selection on {result['strategy']}")
    print(f"{'fold':>4} {'test window':>25} {'chosen':>28} {'train':>8} {'test':>8} {'default':>8} {'hold':>8}")
    for fold in result["folds"]:
        params = ", ".join(f"{k}={v}" for k, v in fold["chosen_params"].items())
        window = f"{fold['test_start']}..{fold['test_end']}"
        print(f"{fold['fold']:>4} {window:>25} {params[:28]:>28} {fold['train_return']:>7.1%} "
              f"{fold['test_return_chosen']:>7.1%} {fold['test_return_default']:>7.1%} {fold['test_return_buy_hold']:>7.1%}")
    summary = result["summary"]
    print()
    print(f"median test return: chosen {summary['median_chosen']:+.2%} | default {summary['median_default']:+.2%} | "
          f"buy and hold {summary['median_buy_hold']:+.2%}")
    print(f"folds where choosing helped: {summary['folds_selection_helped']}/{summary['folds']} | "
          f"folds that beat holding: {summary['folds_beat_buy_hold']}/{summary['folds']}")
    print(f"verdict: {result['verdict'].upper()}")
    for caveat in result["caveats"]:
        print(f"- {caveat}")
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_mena(args) -> int:
    from . import fundamentals as fund_mod
    from . import mena

    fund = fund_mod.load(args.symbol, offline=args.offline)
    info = mena.exchange(args.symbol)
    print(f"{args.symbol.upper()} - fundamentals coverage and the manual path")
    if info:
        print(f"exchange: {info['name']} ({info['url']})")
        print(f"status: {info['status']} - {info['detail']}")
        print(f"where to look: {info['where_to_look']}")
    else:
        print("exchange: not a Tadawul or EGX listing; SEC EDGAR covers US names directly")
    cov = mena.coverage(fund)
    print()
    print(f"fields the provider delivered: {len(cov['known'])}")
    for field, row in cov["known"].items():
        print(f"  {field:<32s} {row['value']:>18,.2f}  <- {row['source'][:70]}")
    print(f"fields still unknown: {len(cov['unknown'])}")
    for field, why in cov["unknown"].items():
        print(f"  {field:<32s} {why[:90]}")
    print()
    print("to fill a field from the annual report, save this and pass it with --override:")
    print(json.dumps(mena.template(args.symbol, fund), indent=2, ensure_ascii=False))
    if args.json:
        print(json.dumps({"exchange": info, "coverage": cov}, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_mseries(args) -> int:
    from . import fundamentals as fund_mod
    from . import msci_m

    fund = fund_mod.load(args.symbol, offline=args.offline)
    apply_override(fund, load_override(getattr(args, "override", None)))
    monthly = None
    if args.monthly_file:
        with open(args.monthly_file, "r", encoding="utf-8") as handle:
            monthly = json.load(handle)
    if args.from_store:
        from . import store as store_mod

        conn = store_mod.connect(args.db or store_mod.DEFAULT_DB)
        monthly, why = msci_m.monthly_caps_from_store(conn, args.symbol, fund.get("shares_outstanding"))
        if monthly:
            print(f"month-end market caps: {why}")
        else:
            print(f"could not build month-end market caps: {why}")
    result = msci_m.evaluate(fund, monthly_market_caps=monthly,
                             existing_constituent=args.existing,
                             exclude_compliant_debt=args.exclude_debt)
    print(f"{args.symbol.upper()} - MSCI Islamic M-Series screen ({result.basis})")
    print(f"denominator: {result.denominator:,.0f}  ({result.denominator_note})" if result.denominator else
          f"denominator: unknown ({result.denominator_note})")
    print()
    print(f"{'ratio':62s} {'value':>9} {'limit':>8}  status")
    for row in result.ratios:
        value = f"{row.value:.2%}" if row.value is not None else "n/a"
        print(f"{row.rule.name[:62]:62s} {value:>9} {row.limit:>7.2%}  {row.status}")
        for missing in row.missing:
            print(f"    missing: {missing}")
    print()
    print(f"verdict: {result.status.upper()}")
    for note in result.notes:
        print(f"- {note}")
    print("source: MSCI Islamic Index Series Methodology (Dec 2025), sections 2.2 and 2.2.2")
    print(result.source_url)
    if args.json:
        print(json.dumps({"denominator": result.denominator, "basis": result.basis, "status": result.status,
                          "notes": result.notes,
                          "ratios": [{"id": r.rule.id, "value": r.value, "limit": r.limit, "status": r.status,
                                      "missing": r.missing} for r in result.ratios]},
                         indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_insiders(args) -> int:
    from . import trend

    data = trend.insider_activity(args.symbol, limit=args.limit, offline=args.offline)
    if not data["available"]:
        print(f"{data['symbol']}: {data.get('reason', 'no insider filings parsed')}")
        return 1
    print(f"{data['symbol']} - insider transactions from Form 4 ({data['summary']['filings']} filings)")
    print(data["source"])
    for item in data["items"]:
        who = item["owner"] + (f" ({item['title']})" if item["title"] else "")
        print()
        print(f"{item['filed']}  {who}")
        for t in item["transactions"]:
            value = f"{t['value']:,.0f}" if t["value"] is not None else "n/a"
            shares = f"{t['shares']:,.0f}" if t["shares"] is not None else "n/a"
            price = f"{t['price']:,.2f}" if t["price"] is not None else "n/a"
            print(f"   {t['code']} {t['meaning']:<20s} {shares:>10s} sh @ {price:>9s} = {value:>12s}  ({t['date']})")
    s = data["summary"]
    print()
    print(f"purchases: {s['purchases']} worth {s['purchase_value']:,.0f} | sales: {s['sales']} worth {s['sale_value']:,.0f}")
    if data.get("failures"):
        print(f"filings that could not be parsed: {len(data['failures'])} (first: {data['failures'][0]['error'][:80]})")
    print(data["note"])
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_collect(args) -> int:
    from . import collect as collect_mod
    from . import store as store_mod
    from .ml import universe

    conn = store_mod.connect(args.db or store_mod.DEFAULT_DB)
    symbols = list(args.symbols or []) or universe.basket(args.market)
    report = collect_mod.collect(
        conn, symbols, range_=args.range, form_d_source=None if args.no_form_d else collect_mod._default_form_d,
        insider_source=collect_mod._default_insiders if args.insiders else None,
        log=lambda symbol, entry: print(
            f"  {symbol:<10s} {entry['prices']:>5d} price days  {entry['fundamentals']} report  "
            f"{entry['filings']:>2d} filings  {entry['news']:>2d} headlines"
            + (f"  | {entry['notes'][0]}" if entry["notes"] else "")),
    )
    print()
    print(f"collected {report['date']}: {report['covered']} symbols, "
          f"{report['totals']['prices']} price rows, {report['totals']['fundamentals']} reports, "
          f"{report['totals']['filings']} filings, {report['totals']['news']} headlines, "
          f"{report.get('market_filings', 0)} Form D rounds")
    if report.get("market_filings_error"):
        print(f"Form D feed failed: {report['market_filings_error']}")
    if report["failed"]:
        print(f"symbols with a note: {', '.join(report['failed'])}")
    coverage = store_mod.coverage(conn)
    print()
    print(f"{'symbol':10s} {'days':>6} {'first':>12} {'last':>12} {'reports':>8} {'filings':>8} {'news':>6}")
    for symbol, row in coverage.items():
        print(f"{symbol:10s} {row['price_days']:>6d} {str(row['first'] or '-'):>12s} {str(row['last'] or '-'):>12s} "
              f"{row['fundamentals']:>8d} {row['filings']:>8d} {row['news_days']:>6d}")
    print()
    print("one row per symbol per day; nothing here back-fills headlines, because the feed has no archive.")
    if args.json:
        print(json.dumps({"report": report, "coverage": coverage}, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_kronos(args) -> int:
    from . import kronos_forecast as kf

    ok, why = kf.available()
    if not ok:
        print(why)
        print("this layer stays off until that is installed; it is not part of screening, purification or zakat.")
        return 1
    try:
        predictor = kf.load_predictor(args.model, repo_path=args.repo)
    except Exception as exc:
        print(exc)
        return 1
    result = kf.evaluate(args.symbol, dates=args.dates, horizon=args.horizon, lookback=args.lookback,
                         range_=args.range, cost=args.cost, predictor=predictor,
                         progress=lambda i, n: print(f"  forecasting {i}/{n}", end="\r", flush=True))
    print(" " * 40, end="\r")
    if result["status"] != "ok":
        print(f"{args.symbol}: {result.get('detail', result['status'])}")
        return 1
    print(f"{result['symbol']} - Kronos-mini vs persistence, {result['dates']} evaluation dates, "
          f"lookback {result['lookback']} bars, cost {result['cost']:.1%}")
    print(f"{'h':>3} {'dates':>6} {'kronos MAPE':>12} {'persist MAPE':>13} {'dir acc':>8} "
          f"{'signals':>8} {'hit rate':>9} {'mean ret':>9}")
    for h, row in result["horizons"].items():
        if row["kronos_mape"] is None:
            continue
        hit = f"{row['signal_hit_rate']:.1%}" if row["signal_hit_rate"] is not None else "n/a"
        mean_ret = f"{row['mean_signal_return']:+.2%}" if row["mean_signal_return"] is not None else "n/a"
        print(f"{h:>3} {row['dates']:>6} {row['kronos_mape']:>11.2%} {row['persistence_mape']:>12.2%} "
              f"{row['direction_accuracy']:>7.1%} {row['signals_over_cost']:>8} {hit:>9} {mean_ret:>9}")
    print()
    print(f"verdict: {result['verdict'].upper()}")
    print(result["rule"])
    print(result["note"])
    print("research only: this does not touch the screen, purification, zakat or any entry/exit rule.")
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_mlab(args) -> int:
    import time

    from . import store as store_mod
    from .ml import compare, universe

    conn = store_mod.connect(args.db or store_mod.DEFAULT_DB)
    symbols = universe.basket(args.market)
    if args.import_:
        for symbol in symbols:
            out = store_mod.import_symbol(conn, symbol, range_=args.range)
            line = f"import {symbol}: {out['price_days']} price days"
            if out["error"]:
                line += f" | not stored: {out['error']}"
            print(line)
            time.sleep(0.5)
    model_names = {"logistic": ("logistic",), "gbm": ("gbm",), "both": ("logistic", "gbm")}[args.models]
    result = compare.run(conn, symbols, horizon=args.horizon, cost=args.cost, n_folds=args.folds,
                         use_context=args.context, model_names=model_names)
    if result["status"] != "ok":
        print(f"{args.market}: {result.get('detail', result['status'])}")
        for symbol, why in (result.get("skipped") or {}).items():
            print(f"  skipped {symbol}: {why}")
        return 1
    print()
    print(f"{args.market}: {result['rows']} pooled rows, {result['symbols']} symbols, "
          f"{len(result['folds'])} folds, horizon {args.horizon} sessions, cost {args.cost:.1%}")
    print(f"{'model':10s} {'median AUC':>11} {'top decile':>11} {'edge vs best':>13}  verdict")
    for name, stats in result["summary"].items():
        auc = f"{stats['median_auc']:.3f}" if stats["median_auc"] is not None else "n/a"
        print(f"{name:10s} {auc:>11} {stats['mean_top_decile_return']:>10.2%} "
              f"{stats['edge_over_best_baseline']:>12.2%}  {stats['verdict']}")
    base = result["baselines"]
    print(f"baselines: always-up {base['always_up']:+.2%} | buy and hold {base['buy_and_hold']:+.2%} | "
          f"SMA200 filter {base['sma200']:+.2%}")
    print()
    for caveat in result["caveats"]:
        print(f"- {caveat}")
    if result["skipped"]:
        print()
        for symbol, why in result["skipped"].items():
            print(f"skipped {symbol}: {why}")
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_store(args) -> int:
    from . import store

    db_path = args.db or store.DEFAULT_DB
    conn = store.connect(db_path)
    for symbol in args.import_symbols or []:
        out = store.import_symbol(conn, symbol, range_=args.range)
        line = f"{out['symbol']}: {out['price_days']} price days, {out['fundamentals']} report(s)"
        if out["error"]:
            line += f" | not stored: {out['error']}"
        print(line)
    cov = store.coverage(conn)
    if not cov:
        print(f"store is empty ({db_path})")
    else:
        print()
        print(f"{'symbol':10s} {'days':>6} {'first':>12} {'last':>12} {'reports':>8} {'filings':>8} {'news':>6}")
        for symbol, row in cov.items():
            print(f"{symbol:10s} {row['price_days']:>6d} {str(row['first'] or '-'):>12s} {str(row['last'] or '-'):>12s} "
                  f"{row['fundamentals']:>8d} {row['filings']:>8d} {row['news_days']:>6d}")
    print()
    print("note: one row per symbol per day, stamped with the date it describes. Fundamentals are keyed by")
    print("the day they became public, so a feature read on date t cannot see a report filed after t.")
    if args.json:
        print(json.dumps(cov, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_market(args) -> int:
    from . import market_backtest

    result = market_backtest.run_market(args.market, range_=args.range, split=args.split, offline=args.offline)
    print(f"{result['market']} - {result['market_name']} ({result['currency']})")
    print(f"session: {result['session']}")
    print(f"tuning: trend SMA {result['tuning']['trend_slow_sma']}, breakout {result['tuning']['breakout_lookback']}, "
          f"ATR mult {result['tuning']['atr_mult']}")
    print()
    print(f"{'strategy':22s} {'symbols':>8} {'trades':>7} {'median OOS':>11} {'mean OOS':>9} {'share +':>8}")
    for row in result["summary"]:
        median = f"{row['median_oos_return']:+.1%}" if row["median_oos_return"] is not None else "n/a"
        mean = f"{row['mean_oos_return']:+.1%}" if row["mean_oos_return"] is not None else "n/a"
        share = f"{row['share_positive']:.0%}" if row["share_positive"] is not None else "n/a"
        print(f"{row['strategy']:22s} {row['symbols']:>8} {row['oos_trades']:>7} {median:>11} {mean:>9} {share:>8}")
    if result["failures"]:
        print("\nskipped:", ", ".join(f"{f['symbol']} ({f['error']})" for f in result["failures"]))
    print(f"\nVERDICT: {result['verdict'].upper()}")
    for caveat in result["caveats"]:
        print(f"- {caveat}")
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_presets(args) -> int:
    for row in presets.summary_table():
        print(f"{row['id']:8s} risk/trade {row['risk_per_trade']:.2%}  max position {row['max_position']:.0%}  "
              f"open risk {row['max_open_risk']:.0%}  daily {row['daily_limit']:.0%}  drawdown {row['drawdown_limit']:.0%}  "
              f"({row['documented_rules']} documented, {row['anecdotal_rules']} anecdotal, {row['translation_rules']} ours)")
    if args.detail:
        preset = presets.get(args.detail)
        print(f"\n{preset.name}\n{preset.style}\n")
        for rule in preset.rules:
            print(f"[{rule.status}] {rule.text}\n    source: {rule.source} <{rule.source_url}>")
        print(f"\ncaution: {preset.caution}")
    print("\nNone of these is backtested here, and none of them is a claim that anyone makes money.")
    return 0


def cmd_strategies(args) -> int:
    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    result = strategies.scan(series, split=args.split)
    print(result["summary"])
    for row in result["rows"]:
        evaluation = row["evaluation"]
        oos = evaluation["out_of_sample"]["metrics"]
        ins = evaluation["in_sample"]["metrics"]
        print(
            f"{evaluation['strategy'].id:22s} IS n={ins['trades']:2d} ret={ins['total_return']:+.1%} | "
            f"OOS n={oos['trades']:2d} ret={oos['total_return']:+.1%} win={oos['win_rate']} | {evaluation['verdict']}"
        )
    for row in result["firing"]:
        signal = row["signal"]
        print(f"\nFIRED: {signal['strategy_name']}")
        print(f"  rule: {signal['entry_rule']}")
        print(f"  entry {signal['entry']:,.4f} | stop {signal['stop']:,.4f} | 2R {signal['target_2r']:,.4f} | 3R {signal['target_3r']:,.4f}")
        print(f"  out-of-sample record: {row['evaluation']['out_of_sample']['metrics']['trades']} trades, "
              f"{row['evaluation']['out_of_sample']['metrics']['total_return']:+.1%}, {row['evaluation']['verdict']}")
    if args.json:
        print(json.dumps(
            {
                "symbol": result["symbol"],
                "summary": result["summary"],
                "rows": [
                    {
                        "strategy": row["evaluation"]["strategy"].id,
                        "verdict": row["evaluation"]["verdict"],
                        "in_sample": row["evaluation"]["in_sample"]["metrics"],
                        "out_of_sample": row["evaluation"]["out_of_sample"]["metrics"],
                        "fired": row["signal"]["fired"],
                        "signal": row["signal"],
                    }
                    for row in result["rows"]
                ],
            },
            indent=2,
            ensure_ascii=False,
            default=str,
        ))
    return 0


def cmd_technical(args) -> int:
    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    analysis = technical.analyse(series)
    reading = technical.reading(analysis)
    print(f"{analysis['symbol']} {analysis['price']:,.4f} {analysis['currency']} on {analysis['last_date']}")
    print(f"daily {analysis['daily']['score']} | weekly {analysis['weekly']['score']} | "
          f"agreement: {(analysis.get('agreement') or {}).get('verdict')}")
    print(f"RSI(14) {analysis['rsi']['value']:.1f} | MACD {analysis['macd'].get('macd'):.4f} | "
          f"ATR(14) {analysis['atr']['value']:.4f}")
    levels_block = analysis["levels"]
    if levels_block.get("status") == "ok":
        for zone in levels_block["resistances"][:2]:
            print(f"resistance {zone['price']:,.2f} ({zone['distance_pct']:+.2%}, {zone['touches']} touches)")
        for zone in levels_block["supports"][:2]:
            print(f"support    {zone['price']:,.2f} ({zone['distance_pct']:+.2%}, {zone['touches']} touches)")
    for line in reading["bullish"]:
        print(f"+ {line}")
    for line in reading["tired"]:
        print(f"- {line}")
    for line in reading["neutral"]:
        print(f"~ {line}")
    if args.json:
        print(json.dumps({"analysis": analysis, "reading": reading}, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_forecast(args) -> int:
    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    result = forecast_mod.forecast(series, cost=args.cost)
    print(result["headline"])
    print(f"condition: {result['condition']} - {result['condition_text']}")
    for row in result["horizons"]:
        if row.get("status") != "measured":
            print(f"  {row['horizon']} sessions: {row.get('detail') or row['status']}")
            continue
        low, high = row["interval_95"]
        print(
            f"  {row['horizon']} sessions: {row['probability']:.1%} up "
            f"(n={row['cases']}, 95% CI {low:.1%}-{high:.1%}), "
            f"unconditional {row['unconditional_probability']:.1%} -> {row['verdict']}"
        )
    print(result["disclaimer"])
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_startups(args) -> int:
    data = trend.startup_radar(limit=args.limit, offline=args.offline)
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_backtest(args) -> int:
    series = prices.fetch(args.symbol, range_=args.range, offline=args.offline)
    params = {
        "slow_sma": args.slow,
        "breakout": args.breakout,
        "atr_period": args.atr,
        "atr_mult": args.atr_mult,
        "commission_bps": args.costs,
    }
    result = backtest.run(series, params)
    print(json.dumps(
        {
            "symbol": result.symbol,
            "params": result.params,
            "metrics": result.metrics,
            "trades": [t.__dict__ for t in result.trades],
            "caveats": result.caveats,
        },
        indent=2,
        ensure_ascii=False,
        default=str,
    ))
    return 0


def cmd_dcf(args) -> int:
    net_debt = (args.debt or 0) - (args.cash or 0)
    out = valuation.dcf(
        fcf_base=args.fcf,
        growth_rate=args.growth,
        years=args.years,
        terminal_growth=args.terminal,
        discount_rate=args.discount,
        shares=args.shares,
        net_debt=net_debt,
    )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


def cmd_sources(args) -> int:
    print("## Trend factors")
    for row in trend.availability():
        print(f"- {row['factor']}: {row['status']} ({row['source']})")
    print("\n## Valuation inputs")
    for row in valuation.INPUT_SOURCES:
        print(f"- {row['input']}: free={row['free']} | paid={row['paid'] or '-'}")
    print("\n## Sharia rules")
    for rule in sharia.RULES:
        print(f"- {rule.standard} | {rule.name} | limit {rule.threshold:.2%} | {rule.source_name}")
    return 0


def cmd_selftest(args) -> int:
    from . import selftest

    return selftest.main()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hs", description="halal-signals: trade filter, Sharia screen, trend factors and a backtest.")
    parser.add_argument("--version", action="version", version=f"halal-signals {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("screen", help="full report for one or more symbols")
    p.add_argument("symbols", nargs="+")
    p.add_argument("--out", default="reports")
    p.add_argument("--range", default="2y")
    p.add_argument("--provider", choices=["edgar", "yahoo"], default=None)
    p.add_argument("--override", default=None, help="JSON file with hand-checked fields and their source")
    p.add_argument("--no-backtest", action="store_true")
    p.add_argument("--no-news", action="store_true")
    p.add_argument("--events", default=None, help="CSV of dated events: date,event,importance")
    p.add_argument("--account", type=float, default=None, help="account size, to add a capital plan section")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_screen)

    p = sub.add_parser("trend", help="trend factors for one symbol")
    p.add_argument("symbol")
    p.add_argument("--range", default="1y")
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_trend)

    p = sub.add_parser("startups", help="new US Form D rounds and S-1 IPO filings, with offering amounts parsed")
    p.add_argument("--limit", type=int, default=15)
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_startups)

    p = sub.add_parser("backtest", help="one entry/exit rule on one symbol")
    p.add_argument("symbol")
    p.add_argument("--range", default="5y")
    p.add_argument("--slow", type=int, default=200)
    p.add_argument("--breakout", type=int, default=20)
    p.add_argument("--atr", type=int, default=14)
    p.add_argument("--atr-mult", dest="atr_mult", type=float, default=3.0)
    p.add_argument("--costs", type=float, default=10.0, help="commission in basis points per side")
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_backtest)

    p = sub.add_parser("dcf", help="fair value from assumptions you supply")
    p.add_argument("--fcf", type=float, required=True)
    p.add_argument("--growth", type=float, required=True)
    p.add_argument("--years", type=int, required=True)
    p.add_argument("--terminal", type=float, required=True)
    p.add_argument("--discount", type=float, required=True)
    p.add_argument("--shares", type=float, required=True)
    p.add_argument("--debt", type=float, default=None)
    p.add_argument("--cash", type=float, default=None)
    p.set_defaults(func=cmd_dcf)

    p = sub.add_parser("purify", help="dividend purification for a holdings file, payment by payment")
    p.add_argument("holdings_file")
    p.add_argument("--range", default="2y")
    p.add_argument("--provider", choices=["edgar", "yahoo"], default=None)
    p.add_argument("--year", default=None, help="only this calendar year, e.g. 2026")
    p.add_argument("--detail", action="store_true", help="print every dividend payment, not just yearly totals")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_purify)

    p = sub.add_parser("zakat", help="zakat on a holdings file")
    p.add_argument("holdings_file")
    p.add_argument("--method", choices=["market", "assets"], default="market")
    p.add_argument("--calendar", choices=["lunar", "solar"], default="lunar")
    p.add_argument("--currency", default="USD")
    p.add_argument("--metal", choices=["gold", "silver"], default="gold")
    p.add_argument("--range", default="1y")
    p.add_argument("--provider", choices=["edgar", "yahoo"], default=None)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_zakat)

    p = sub.add_parser("batch", help="screen many symbols and write a CSV")
    p.add_argument("symbols", nargs="*")
    p.add_argument("--symbols-file", dest="symbols_file", default=None)
    p.add_argument("--out", default="screening.csv")
    p.add_argument("--range", default="2y")
    p.add_argument("--provider", choices=["edgar", "yahoo"], default=None)
    p.add_argument("--offline", action="store_true")
    p.set_defaults(func=cmd_batch)

    p = sub.add_parser("risk", help="position size and capital rules for one trade")
    p.add_argument("--account", type=float, required=True)
    p.add_argument("--entry", type=float, required=True)
    p.add_argument("--stop", type=float, required=True)
    p.add_argument("--positions-file", dest="positions_file", default=None)
    p.add_argument("--equity-file", dest="equity_file", default=None)
    p.add_argument("--preset", default=None, help="bnf, cis or project (see: python -m hs presets)")
    p.add_argument("--realised", type=float, default=0.0)
    p.add_argument("--open", type=float, default=0.0)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_risk)

    p = sub.add_parser("strategies", help="four written strategies, their out-of-sample record and what fires today")
    p.add_argument("symbol")
    p.add_argument("--range", default="10y")
    p.add_argument("--split", type=float, default=0.7)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_strategies)

    p = sub.add_parser("split", help="check a hand-built revenue split against the 5% rule")
    p.add_argument("file")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_split)

    p = sub.add_parser("wfparams", help="walk-forward parameter selection: does choosing parameters beat a fixed choice?")
    p.add_argument("symbol")
    p.add_argument("--strategy", default="trend_ma_macd",
                   choices=["trend_ma_macd", "breakout_20d_volume"])
    p.add_argument("--folds", type=int, default=4)
    p.add_argument("--range", default="10y")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_wfparams)

    p = sub.add_parser("mena", help="what Tadawul/EGX do and do not give, and the override template to fill")
    p.add_argument("symbol")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_mena)

    p = sub.add_parser("mseries", help="MSCI Islamic M-Series ratios (average market cap denominator)")
    p.add_argument("symbol")
    p.add_argument("--monthly-file", default=None, help="JSON list of month-end market caps, oldest first")
    p.add_argument("--from-store", action="store_true", help="build month-end market caps from stored prices x shares")
    p.add_argument("--override", default=None, help="JSON file with hand-checked fields and their source")
    p.add_argument("--db", default=None, help="store file when --from-store is used")
    p.add_argument("--existing", action="store_true", help="apply the retention threshold instead of the entry buffer")
    p.add_argument("--exclude-debt", dest="exclude_debt", action="store_true",
                   help="exclude Sharia-compliant debt from the numerator (section 2.2 countries)")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_mseries)

    p = sub.add_parser("insiders", help="recent insider purchases and sales from Form 4 XML (US issuers)")
    p.add_argument("symbol")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_insiders)

    p = sub.add_parser("collect", help="daily collector: append one day of prices, reports, filings and headlines")
    p.add_argument("--market", default="ALL", help="US, SA, EG or ALL (default ALL)")
    p.add_argument("--symbols", nargs="+", default=None, help="explicit symbols instead of a market basket")
    p.add_argument("--range", default="5y")
    p.add_argument("--db", default=None, help="store file (default: data/snapshots.sqlite3)")
    p.add_argument("--no-form-d", action="store_true", help="skip the market-wide Form D feed")
    p.add_argument("--insiders", action="store_true", help="also parse Form 4 insider totals (slower)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_collect)

    p = sub.add_parser("kronos", help="EXPERIMENTAL: Kronos-mini candle forecasts scored against persistence")
    p.add_argument("symbol")
    p.add_argument("--dates", type=int, default=40, help="how many trading days to forecast from")
    p.add_argument("--horizon", type=int, default=20)
    p.add_argument("--lookback", type=int, default=400)
    p.add_argument("--range", default="3y")
    p.add_argument("--cost", type=float, default=0.002)
    p.add_argument("--model", default="NeoQuasar/Kronos-mini")
    p.add_argument("--repo", default=None, help="path to a clone of github.com/shiyu-coder/Kronos")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_kronos)

    p = sub.add_parser("mlab", help="pooled walk-forward: logistic vs gradient boosting against three baselines")
    p.add_argument("--market", default="US", help="US, SA, EG or ALL")
    p.add_argument("--db", default=None, help="store file (default: data/snapshots.sqlite3)")
    p.add_argument("--range", default="5y", help="history to import when --import is used")
    p.add_argument("--horizon", type=int, default=20)
    p.add_argument("--cost", type=float, default=0.002)
    p.add_argument("--folds", type=int, default=5)
    p.add_argument("--import", dest="import_", action="store_true", help="fetch the basket into the store first")
    p.add_argument("--context", action="store_true", help="add cross-asset and seasonal features")
    p.add_argument("--models", choices=["logistic", "gbm", "both"], default="both",
                   help="which model(s) to fit; the logistic baseline alone is the cheap first run")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_mlab)

    p = sub.add_parser("store", help="daily snapshot store: import price days and print what is held")
    p.add_argument("--db", default=None, help="sqlite file (default: data/snapshots.sqlite3)")
    p.add_argument("--import", dest="import_symbols", nargs="+", metavar="SYMBOL",
                   help="fetch and store these symbols now (network)")
    p.add_argument("--range", default="2y")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_store)

    p = sub.add_parser("market", help="one market's strategies on its own basket of real symbols")
    p.add_argument("market", choices=["US", "SA", "EG"])
    p.add_argument("--range", default="10y")
    p.add_argument("--split", type=float, default=0.7)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_market)

    p = sub.add_parser("ml", help="trend-score model: walk-forward evaluation, purge and embargo")
    p.add_argument("symbol")
    p.add_argument("--source", choices=["live", "store"], default="live",
                   help="read features live from the vendor, or from the snapshot store (as-of)")
    p.add_argument("--db", default=None, help="store file when --source store (default: data/snapshots.sqlite3)")
    p.add_argument("--range", default="10y")
    p.add_argument("--horizon", type=int, default=20)
    p.add_argument("--cost", type=float, default=0.002)
    p.add_argument("--folds", type=int, default=5)
    p.add_argument("--l2", type=float, default=1.0)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_ml)

    p = sub.add_parser("presets", help="capital-management presets, with sources and their status")
    p.add_argument("--detail", default=None, help="preset id to print in full: bnf, cis, project")
    p.set_defaults(func=cmd_presets)

    p = sub.add_parser("technical", help="indicators, levels and multi-timeframe agreement")
    p.add_argument("symbol")
    p.add_argument("--range", default="2y")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_technical)

    p = sub.add_parser("forecast", help="measured base-rate probability for a symbol")
    p.add_argument("symbol")
    p.add_argument("--range", default="5y")
    p.add_argument("--cost", type=float, default=0.002)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_forecast)

    p = sub.add_parser("sources", help="list every source, rule and known gap")
    p.set_defaults(func=cmd_sources)

    p = sub.add_parser("selftest", help="offline checks of the maths")
    p.set_defaults(func=cmd_selftest)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
