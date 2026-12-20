"""Scout: public Kraken Spot AssetPairs inventory, never order eligibility."""
import argparse
import collections
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import tempfile
from market import read, utc

SOURCE = 'https://api.kraken.com/0/public/AssetPairs?aclass_base=currency'
# Known fiat display symbols: used only to label obvious FX pairs. An unlisted
# symbol is not automatically certified crypto. Preserve every API record.
FIAT = frozenset('EUR USD GBP CHF CAD AUD JPY NZD SEK NOK DKK PLN CZK HUF BRL MXN SGD HKD TRY ZAR INR KRW CNY AED ILS'.split())

def positive_decimal(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return False
    try:
        n = Decimal(str(value))
        return n.is_finite() and n > 0
    except (InvalidOperation, ValueError):
        return False


def valid_precision(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def normalize(payload):
    if not isinstance(payload, dict) or payload.get('error') != []:
        raise ValueError('Kraken AssetPairs returned an API error or invalid envelope')
    raw = payload.get('result')
    if not isinstance(raw, dict) or not raw:
        raise ValueError('Kraken AssetPairs returned no inventory')
    records = []
    status_counts = collections.Counter()
    research_counts = collections.Counter()
    for key, value in sorted(raw.items()):
        v = value if isinstance(value, dict) else {}
        ws = v.get('wsname')
        parts = ws.split('/') if isinstance(ws, str) else []
        base_display, quote_display = parts if len(parts) == 2 and all(parts) else (None, None)
        status = v.get('status') if isinstance(v.get('status'), str) else 'unknown'
        # Do not silently drop non-EUR, non-online, or incomplete rows.
        fields_ok = (all(isinstance(v.get(k), str) and v[k] for k in ('altname', 'base', 'quote'))
                     and base_display is not None
                     and all(positive_decimal(v.get(k)) for k in ('ordermin','costmin','tick_size'))
                     and all(valid_precision(v.get(k)) for k in ('lot_decimals','pair_decimals')))
        is_eur = v.get('quote') in ('ZEUR','EUR') and quote_display == 'EUR'
        if status != 'online': reason = 'status_not_online'
        elif not fields_ok: reason = 'metadata_missing_or_invalid'
        elif base_display in FIAT and quote_display in FIAT: reason = 'known_fiat_fx_outside_crypto_scope'
        elif not is_eur: reason = 'quote_to_eur_conversion_required'
        else: reason = 'eur_metadata_complete_research_only'
        status_counts[status] += 1
        research_counts[reason] += 1
        records.append(dict(pair_key=key, altname=v.get('altname'), wsname=ws,
            base=v.get('base'), quote=v.get('quote'), base_display=base_display,
            quote_display=quote_display, status=status, ordermin=v.get('ordermin'),
            costmin=v.get('costmin'), tick_size=v.get('tick_size'),
            lot_decimals=v.get('lot_decimals'), pair_decimals=v.get('pair_decimals'),
            cost_decimals=v.get('cost_decimals'), research_reason=reason,
            execution_eligible=False))
    return dict(source=SOURCE, retrieved_utc=utc(), mode='research_only', live_orders=False,
                execution_eligible=False, pair_count=len(records), status_counts=dict(status_counts),
                research_counts=dict(research_counts),
                limitations=['Spot currency inventory includes possible non-crypto instruments; known fiat-FX label is not a comprehensive classification.',
                             'No account/region eligibility, liquidity, current quotes, costs, or strategy validation. EUR metadata is not an execution signal.'],
                pairs=records)


def discover(fetch=read):
    return normalize(fetch(SOURCE))


def save_report(report, path):
    """Publish complete snapshot atomically; failed discovery never overwrites it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            json.dump(report, f, indent=2, allow_nan=False, ensure_ascii=False)
            f.write('\n')
        temp.replace(path)
    finally:
        if temp is not None and temp.exists(): temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='optional independent research JSON snapshot; no ledger writes')
    args = parser.parse_args()
    try:
        result = discover()
        if args.out: save_report(result, args.out)
        print(json.dumps({k:v for k,v in result.items() if k != 'pairs'}, indent=2, ensure_ascii=False))
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f'Scout inventory blocked: {type(exc).__name__}: {exc}\n')


if __name__ == '__main__': main()
