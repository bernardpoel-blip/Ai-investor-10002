# Stress-test — 20 december 2026
Uitgevoerde unit-tests gebruiken uitsluitend synthetische fixtures. Geen bewering over echte beursfills of live brokerstabiliteit.

| Scenario | Waargenomen resultaat | Beveiliging |
|---|---|---|
| Flash crash / gap | Verlies groter dan nominaal €1,25; dagstop geactiveerd | Gapfill tegen slechtere openingsprijs, verlieslimiet geblokkeerd |
| Dubbele order | Tweede identieke order-ID geweigerd; cash niet opnieuw afgeschreven | Idempotente ID en atomische SQLite-transactie |
| Gemiste stop | Ontbrekende candle markeert positie stale, geen fictieve fill | Noodstop en handmatige reconciliatie |
| Stale feed | Oude prijs geweigerd | Shield controleert candle-tijd |
| API-timeout | Timeout doorgegeven, kandidaat geweigerd | Fail closed; geen orders op ontbrekende data |
| Tijdzonefout | Amsterdamse lokale daggrens en wintertijd juist in fixtures | UTC-bronnen en IANA Europe/Amsterdam |
| Gedeeltelijke fill | Alleen 40% hypothetische fill geboekt; rest vervalt en halt actief | Nooit ongezien opnieuw sturen |
| Geen toestemming | Cash blijft €250; order geweigerd | Exacte unieke ID en vooraf afgesproken bracket |
| Gate dicht | Geen nieuwe order als Lab niet gevalideerd | Hard fail-closed in Coordinator |
| Dagverlies / drawdown | 3% dagstop en 15% permanente halt geactiveerd | Dagstop reset op volgende lokale dag; hard-halt blijft |
| Kosten inclusief sizing | Gebudgetteerd verlies maximaal €1,25 in fixture | Kosten en slippage verwerkt in sizing |
| Restart | Noodstop en journal bewaard na heropenen SQLite | Persistente ledger |
| Onderbroken transactie | Cash ongewijzigd na fout | Atomische rollback |
| Slechte candles | Gat in OHLCV-reeks afgewezen | Chronologievalidatie |

**14/14 geslaagd.** Zie [ruwe testuitvoer](stress-tests.txt). Testen zijn lokaal, geen productie-end-to-end of onafhankelijke audit.
