# AI Investor 10002

**Nieuwe Trading Desk V2**: [START HERE](desk_v2/README.md) · [gezamenlijke Kraken-portefeuilletest](desk_v2/reports/portfolio-validation.md) · [individuele backtest](desk_v2/reports/validation.md) · [stress-test](desk_v2/reports/stress-test.md). De Lab-gate is dicht, geen live orders en geen permanente server actief.

## Legacy prototype (behouden)
# AI Investor 10002 — research prototype
Python 3, no dependencies. Run `python bot.py` to fetch public Kraken hourly candles and simulate a fixed breakout rule on the last 30% of available candles. No API keys, no orders, no persistent paper portfolio. Each market is an independent hypothetical EUR250 test, not a shared account. Costs are assumptions, not verified Kraken fees. Risk sizing is nominal and gaps may exceed limits. The three-position cap is configuration only, not a portfolio control. No AI agents, independent verifier, statistical gates, night shift, other market feeds or server yet. Do not use for live trading. Kraken OHLC history is limited; this is not a four-year backtest. The fixed rule is illustrative and not validated. Reports are appended to reports/runs.jsonl. Schedule only after verifying network access and data quality.
