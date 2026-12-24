# Roadmap

## Done in v0.2 (this version)

- [x] Tradability filter on real daily data (price, turnover, volume, freshness, history)
- [x] Sharia screen with two published standards, every threshold cited
- [x] Business activity proxy from the SEC SIC code, with the proxy stated in the output
- [x] Fundamentals from SEC EDGAR (full provenance) and Yahoo (global, best effort)
- [x] "Unknown" is a real outcome: a missing field never becomes a pass
- [x] Purification figures per AAOIFI 3/4/6 and the MSCI dividend adjustment factor
- [x] Multiples from reported figures; DCF only with assumptions you supply
- [x] Trend factors: momentum, filings, news headlines, US funding rounds and IPOs
- [x] A long-only trend rule with next-bar fills, costs and honest caveats
- [x] Markdown report per symbol, offline test suite, Egyptian Arabic walkthrough

## Next

- [ ] Parse Form D XML for offering size and industry (the feed only gives links today)
- [ ] Parse Form 4 XML for insider transaction amounts
- [ ] Revenue-split input file: let the user paste segment revenue from the 10-K and screen on it
- [ ] MSCI M-Series thresholds (average market cap denominator, 49% receivables)
- [ ] Egyptian and Saudi fundamentals from the exchange filings (Tadawul, EGX) instead of Yahoo
- [ ] Dividend events from the Yahoo chart API, wired into the purification section
- [ ] Walk-forward parameter test instead of one in-sample run
- [ ] A small local database so daily runs build history instead of overwriting a report

## Explicitly out of scope

- Order execution, broker connections, MT5 bridges. Signals are for Abdo to
  place on a demo account by hand. There is no code path here that can send an
  order, and there will not be one.
- A "haram/halal score". Two standards, printed side by side, is the honest
  output; a blended score hides the disagreement.
