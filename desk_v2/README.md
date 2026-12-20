# AI Trading Desk V2 — Bernard
**START HERE: lees eerst [de gezamenlijke Kraken-portefeuilletest](reports/portfolio-validation.md) en [de individuele backtest](reports/validation.md). De Lab-gate is dicht. Er is geen echt geld, geen brokerorder en geen automatische paper-order vrijgegeven.**

## Stand van zaken
De zes Codex-rollen staan in .codex/agents/; Coordinator is beschreven in AGENTS.md. De draaiende Python-modules zijn deterministische regels, geen zes zelfstandig draaiende LLM-processen. Een Codex-sessie kan de rolkaarten gebruiken; het beschikbare model moet op de host worden vastgesteld. Geen GPT-6.3 Astra of Persistent-mode sessie is geclaimd.

- Werkende read-only Kraken-scanner (BTC, ETH, SOL, DOGE tegen EUR; 1, 5, 15, 60, 240, 1440 minuten). Alleen 60m kandidaat-orders in huidige implementatie; backtest in bijgevoegd rapport gebruikt 1d, dus **geen 60m kwalificatie**. Geen auto-discovery van alle coins.
- Polymarket: publieke marktbeschrijvingen/indicatieve waardes, uitsluitend onderzoek; controleer geografie en regelgeving, geen handel. DEX Screener: Solana-zoekgegevens, indien bereikbaar; geen wallet/DEX-handel. IBKR vereist nog een toegestaan paper-account en Gateway/TWS met data-abonnementen. Geen aandelen-, forex-, index- of grondstoffenfeeds verbonden.
- Lab: walk-forward per spot-paar; 180 dagen tuning, daarna 90 dagen ongeziene test, doorrollen; minimum vier jaar + crashperiode + elke test winstgevend, minstens vijf trades, benchmark overtreffen en lagere drawdown. Werkelijke historische bars; 0,4% fee en 0,2% slippage per zijde zijn conservatieve **schattingen**, niet actuele tarieven. Geen funding op ongeleveragede spot. Aanvullend is één gesynchroniseerde €250-portefeuilletest uitgevoerd op de vier Kraken-markten (0/5 geslaagd), met 25% per paar als passieve benchmark. Geen futures, shorting, opties, belasting, werkelijke fills, orderboek, survivorship- of volledige multi-venue-portefeuillevalidatie. Die ontbreken voor kwalificatie.
- Shield: unieke order-ID, toestemming voor bracket, stale data, max. drie posities en 1,5% totaal gepland open risico. Dagverlieslimiet €7,50 bij start en 15% drawdown vanaf equity-piek (€37,50 bij start); geplande risicolimiet €1,25. Gaps kunnen verlies overschrijden. De stop op een open candle is ambigu; markeer als blokkade, reconcilieer handmatig. Geen echte uitvoeringscode. Het gate-resultaat staat bewust vast op false totdat een beoordeelde volledige gedeelde multi-market-validatie is gebouwd. Geen mogelijkheid om die via de gebruikersinterface aan te zetten.
- Pilot: lokale SQLite-ledgersimulator voor hypothetische fills, getest met synthetische fixtures. Geen automatische exit behalve vooraf expliciet goedgekeurde bracket, ook dan simulatie.
- Journal/Coordinator: atomische ledger (privé), lokale dagelijkse review om 02:00 Europe/Amsterdam wanneer proces draait; catch-up bij later starten of zomertijdsprong; scanvertraging mogelijk. Optionele Codex exec review alleen met geïnstalleerde/ingelogde CLI en ENABLE_CODEX_REVIEW=1; geen wijzigingen. Optionele Telegram-dagmelding via server secrets. Nog niet gekoppeld of op een permanent draaiende server.
- Alle instellingen staan in config.json, met Nederlandse sleutels; risicowijzigingen vereisen expliciete toestemming en review.

## Openen zonder zelf te programmeren
Op een computer met Python 3.11+ kan een beheerder op de CLI vanuit deze map "python3 coordinator.py serve" starten. Open daarna http://127.0.0.1:8765 op diezelfde computer. Dashboard toont status, rapport en noodstop. Niet publiek blootstellen. Voor een permanente private Linux-host: Docker Compose-config is voorbereid voor de scan/review-loop (geen dashboardpoort), met automatische herstart en een persistent volume via de projectmap. Host moet nog worden gekozen, ingericht en getest. Deel nooit sleutels in chat of GitHub. Start het legacy GitHub-workflow niet als vervanging voor de nieuwe desk.

## Beheerder / Codex
- "python3 -m unittest discover -s tests -v": reproduceerbare fouttests (synthetische fixtures).
- "python3 portfolio_lab.py": gezamenlijke Kraken-spotportefeuilletest.
- "python3 lab.py": dagelijkse Kraken-candles opvragen (maximaal ongeveer 720), echte nieuwe test uitvoeren; overschrijft lokaal validatie-JSON. Historische archieven: "python3 lab.py --archive /pad/naar/Kraken.csv --source https://... --pair XBTEUR --minutes 1440 --out reports/validation.local.json". Bron/interval/provenance controleren.
- "python3 coordinator.py scan", "summary", "review", "halt": eenmalige acties; "loop": doorlopend. "approve --id ..." is nog geblokkeerd door Lab. De dagmelding is uitsluitend notificatie, geen Telegram-handel.
- Optioneel Telegram: beheerder stelt TELEGRAM_BOT_TOKEN en TELEGRAM_CHAT_ID via privé hostomgeving in (niet in Compose of repo), test de verzending afzonderlijk. 
- Codex review: installeer en authenticeer Codex op host met read-only sandbox; opt-in via ENABLE_CODEX_REVIEW=1. Model erft ondersteunde hostconfig (high effort). Nightly report bevat status of de AI review wel/niet draaide.
- Eén proces per ledger; scheid testdata van echte feeds. Maak beveiligde backups van SQLite en draai restore-tests; deployment nog niet getest.
- [Stress tests](reports/stress-test.md) en [backtestperiode-tabel](reports/validation.md).

## WHY THIS COULD FAIL
| Risico | Fix / vrijgave-eis |
|---|---|
| Overfit, te weinig trades of geschiedenis | Vier-plus jaar volledige point-in-time-data, rolling tests, nieuwe holdout; ieder tijdvak geslaagd. |
| Onafhankelijke markttests maskeren correlatie | Kraken-portefeuilletest bestaat; uitbreiden naar alle markten, benchmarkallocatie vooraf vastleggen. |
| Gaps, stale feeds, gedeeltelijke fills | Stop-first conservatief, freeze bij ambiguïteit; echte brokerreconciliatie en orderboekvalidatie vereist. |
| Fee/slippage en minimumorders onrealistisch | Verifieer feitelijke kosten, spreads, liquiditeit en minimumgroottes per markt. |
| Databronnen en regelgeving ontbreken | Alleen gelicentieerde, toegankelijke gegevens en paper-accounts; geen geoblock-omzeiling. |
| Server- of procesuitval | Permanente host, supervisie, backups en hersteltest; geen live toegang. |
| LLM beïnvloed door marktnieuws | Onbetrouwbare data nooit uitvoeren, read-only AI-reviews; deterministische Shield blokkeert. |

## Scout: dynamische marktinventaris (research-only)

Run vanaf `desk_v2/`:

```bash
python3 market_inventory.py --out private/market-inventory.json
```

Ontdekt alle records uit Kraken Spot AssetPairs (`aclass_base=currency`), inclusief niet-online, niet-EUR en onvolledige markten. Het rapport bevat bron/tijd, status, pair-ID/alias, quotevaluta, minimale orderwaarde en precisie, en een reden per record. Bekende fiat/fiat-paren worden gelabeld; dit is geen volledige crypto-classificatie en geen bewijs van account- of regiotoegang. EUR-paren met complete metadata krijgen alleen researchprioriteit; andere quotes vereisen EUR-conversie. **Alle records hebben execution_eligible=false.** De inventory verandert geen strategie, risico, paperledger, vaste OHLC-scan of Lab-gate. Bij API-fout stopt de opdracht met een niet-nul exitcode en blijft het vorige snapshot intact; gebruik oude metadata nooit voor orderkwalificatie. Volgende stap: gefilterde, rate-limited candle-scanning en verificatie van liquiditeit/fees, EUR-conversie en crypto-classificatie.

Bron: https://docs.kraken.com/api-reference/market-data/get-tradable-asset-pairs
