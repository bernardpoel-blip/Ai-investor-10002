"""Synthetic metadata fixtures; no market orders, fees or performance claims."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from market_inventory import SOURCE, discover, normalize, save_report


def pair(name='XBT/EUR', base='XXBT', quote='ZEUR', **changes):
    return dict(altname=name.replace('/',''), wsname=name, base=base, quote=quote,
                status='online', ordermin='0.0001', costmin='0.5', tick_size='0.1',
                lot_decimals=8, pair_decimals=1) | changes


class MarketInventory(unittest.TestCase):
    def test_inventory_preserves_all_rows_and_no_execution(self):
        p={'error':[],'result':{'a':pair(), 'b':pair('ETH/USD','XETH','ZUSD'),
            'c':pair(status='cancel_only'), 'd':pair('GBP/EUR','ZGBP','ZEUR'), 'e':None}}
        result=normalize(p);self.assertEqual(result['pair_count'],5)
        self.assertEqual(result['research_counts'],{'eur_metadata_complete_research_only':1,
            'quote_to_eur_conversion_required':1,'status_not_online':2,'known_fiat_fx_outside_crypto_scope':1})
        self.assertFalse(result['live_orders']);self.assertFalse(any(x['execution_eligible'] for x in result['pairs']))
        self.assertEqual(result['status_counts'],{'online':3,'cancel_only':1,'unknown':1})
    def test_incomplete_precision_or_minimum_blocks_research_priority(self):
        for override in ({'costmin':'NaN'},{'ordermin':'0'},{'tick_size':'Infinity'}, {'lot_decimals':True}, {'pair_decimals':-1}, {'wsname':None}):
            with self.subTest(override=override):
                r=normalize({'error':[],'result':{'a':pair(**override)}})
                self.assertEqual(r['pairs'][0]['research_reason'],'metadata_missing_or_invalid')
    def test_endpoint_and_ids(self):
        def fetch(url):
            self.assertEqual(url,SOURCE);return {'error':[],'result':{'XXBTZEUR':pair()}}
        row=discover(fetch)['pairs'][0];self.assertEqual(row['pair_key'],'XXBTZEUR');self.assertEqual(row['altname'],'XBTEUR')
    def test_error_or_empty_fails_closed(self):
        for p in (None, {}, {'error':['EGeneral:error'],'result':{}},{'error':[],'result':{}}):
            with self.assertRaises(ValueError):normalize(p)
    def test_snapshot_is_independent_and_json(self):
        result=normalize({'error':[],'result':{'a':pair()}})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'snapshot.json';save_report(result,path)
            self.assertEqual(json.loads(path.read_text()),result)
            self.assertEqual(list(Path(d).iterdir()),[path])

if __name__=='__main__':unittest.main()
