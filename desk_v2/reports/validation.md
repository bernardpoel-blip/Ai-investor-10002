# Echte Kraken walk-forward test

Opgevraagd: 2026-12-20T10:48:11.640978+00:00 (UTC). Ongeleveragede spot; simulaties op historische candles, geen echte fills. 0,4% fee plus 0,2% slippage per zijde (schattingen). Elke markt/periode start onafhankelijk op €250; géén gecombineerde portefeuille.

| Markt | Testperiode UTC (einde exclusief) | Strategie | Buy & hold | DD strategie | DD benchmark | Trades | Geslaagd |
|---|---|---:|---:|---:|---:|---:|---|
| XBTEUR | 2025-08-07 – 2025-11-05 | -0.43% | -11.45% | 0.72% | 18.98% | 3 | Nee |
| XBTEUR | 2025-11-05 – 2026-02-03 | 0.00% | -25.45% | 0.00% | 31.48% | 0 | Nee |
| XBTEUR | 2026-02-03 – 2026-05-04 | -0.50% | -0.81% | 0.50% | 23.49% | 1 | Nee |
| XBTEUR | 2026-05-04 – 2026-08-02 | -0.50% | -19.60% | 0.50% | 27.46% | 1 | Nee |
| XBTEUR | 2026-08-02 – 2026-10-31 | 0.13% | 25.53% | 1.00% | 11.27% | 4 | Nee |
| ETHEUR | 2025-08-07 – 2025-11-05 | -0.50% | -10.49% | 0.50% | 35.01% | 1 | Nee |
| ETHEUR | 2025-11-05 – 2026-02-03 | 0.00% | -31.36% | 0.00% | 41.36% | 0 | Nee |
| ETHEUR | 2026-02-03 – 2026-05-04 | 0.00% | -1.60% | 0.00% | 26.25% | 0 | Nee |
| ETHEUR | 2026-05-04 – 2026-08-02 | 0.00% | -20.13% | 0.00% | 35.06% | 0 | Nee |
| ETHEUR | 2026-08-02 – 2026-10-31 | 0.07% | 24.08% | 0.50% | 20.02% | 2 | Nee |
| SOLEUR | 2025-08-07 – 2025-11-05 | 0.00% | -7.41% | 0.00% | 39.62% | 0 | Nee |
| SOLEUR | 2025-11-05 – 2026-02-03 | 0.00% | -35.20% | 0.00% | 44.16% | 0 | Nee |
| SOLEUR | 2026-02-03 – 2026-05-04 | 0.00% | -20.19% | 0.00% | 35.96% | 0 | Nee |
| SOLEUR | 2026-05-04 – 2026-08-02 | -1.00% | -13.78% | 1.00% | 36.76% | 2 | Nee |
| SOLEUR | 2026-08-02 – 2026-10-31 | 0.07% | 36.52% | 0.50% | 23.66% | 2 | Nee |
| DOGEEUR | 2025-08-07 – 2025-11-05 | 0.00% | -20.62% | 0.00% | 66.93% | 0 | Nee |
| DOGEEUR | 2025-11-05 – 2026-02-03 | 0.00% | -36.04% | 0.00% | 48.99% | 0 | Nee |
| DOGEEUR | 2026-02-03 – 2026-05-04 | 0.07% | -0.20% | 0.70% | 26.67% | 2 | Nee |
| DOGEEUR | 2026-05-04 – 2026-08-02 | 0.00% | -35.80% | 0.00% | 40.57% | 0 | Nee |
| DOGEEUR | 2026-08-02 – 2026-10-31 | 0.64% | 12.05% | 0.50% | 26.47% | 3 | Nee |

**Conclusie: GEBLOKKEERD.** 0/20 periodes voldeden aan alle eisen. Kraken leverde 720 dagelijkse candles per paar, korter dan de vereiste vier jaar. Alle benchmark- en handelsresultaten zijn simulaties. Historische resultaten garanderen niets.

Bronnen:
- [XBTEUR](https://api.kraken.com/0/public/OHLC?pair=XBTEUR&interval=1440) — 2024-12-30T00:00:00+00:00 t/m 2026-12-19T00:00:00+00:00; 720.0 dagen.
- [ETHEUR](https://api.kraken.com/0/public/OHLC?pair=ETHEUR&interval=1440) — 2024-12-30T00:00:00+00:00 t/m 2026-12-19T00:00:00+00:00; 720.0 dagen.
- [SOLEUR](https://api.kraken.com/0/public/OHLC?pair=SOLEUR&interval=1440) — 2024-12-30T00:00:00+00:00 t/m 2026-12-19T00:00:00+00:00; 720.0 dagen.
- [DOGEEUR](https://api.kraken.com/0/public/OHLC?pair=DOGEEUR&interval=1440) — 2024-12-30T00:00:00+00:00 t/m 2026-12-19T00:00:00+00:00; 720.0 dagen.

Documentatie: [Kraken historisch archief en limieten](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data).
