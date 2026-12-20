# Gezamenlijke Kraken-portefeuilletest

Opgevraagd 2026-12-20T10:59:14.887893+00:00 UTC. Eén fictieve rekening van €250 per testvenster; vier EUR-spotparen. Maximaal drie posities, 0,5% gepland risico per trade, 1,5% totaal open risico; geen leverage. Benchmark: 25% passieve buy & hold per paar, elke testperiode opnieuw gestart; selectie uitsluitend op voorafgaande 180 dagen. Kosten 0,4% en slippage 0,2% per zijde geschat. Onderzoekssimulaties, geen echte resultaten of orders.

| Periode (UTC, einde exclusief) | Strategie | Benchmark | Drawdown strategie | Drawdown benchmark | Trades | Geslaagd |
|---|---:|---:|---:|---:|---:|---|
| 2025-08-07 – 2025-11-05 | -0.93% | -12.50% | 1.00% | 35.12% | 4 | Nee |
| 2025-11-05 – 2026-02-03 | 0.00% | -32.01% | 0.00% | 40.97% | 0 | Nee |
| 2026-02-03 – 2026-05-04 | -0.43% | -5.70% | 1.20% | 28.09% | 3 | Nee |
| 2026-05-04 – 2026-08-02 | -1.49% | -22.33% | 1.49% | 31.70% | 3 | Nee |
| 2026-08-02 – 2026-10-31 | 0.25% | 24.54% | 1.99% | 20.02% | 8 | Nee |

**0/5 gekwalificeerd.** Vier periodes relatief beter dan benchmark maar verlies of te weinig trades; vijfde periode aanzienlijk achter benchmark. Geen strategie vrijgegeven. Dagelijkse bars en 720 dagen historie zijn onvoldoende voor 60-minuten paper-strategieën en de volledige multi-market-eis. Conservatieve drawdown gebruikt gezamenlijke intraday-lows; de werkelijke volgorde binnen een candle is onbekend. Hypothetische stop-first en end-of-window liquidatie. Funding niet van toepassing op deze spot-test.

Bron: [Kraken OHLC API](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data). Exacte request-URL's en genormaliseerde dataset-hashes in [portfolio-validation.json](portfolio-validation.json). Aanvullende poging via CryptoCompare vereiste authenticatie (HTTP 401); niet gebruikt.
