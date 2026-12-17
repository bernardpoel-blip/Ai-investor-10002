import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import bot


def bars(start=0):
    return [[start + i * 3600, 100, 101, 99, 100, 10] for i in range(20)]


def signal(start=0):
    return [start + 20 * 3600, 100, 104, 99, 103, 30]


def entry(start=0):
    return [start + 21 * 3600, 104, 110, 103, 109, 10]


class TradingResearchTests(unittest.TestCase):
    def test_scanner_needs_full_baseline_and_completed_signal(self):
        history = bars()
        self.assertFalse(bot.scout(history[1:] + [signal()]))
        self.assertFalse(bot.scout(history + [[20 * 3600, 100, 101, 99, 100, 10]]))
        self.assertTrue(bot.scout(history + [signal()]))

    def test_breakout_enters_at_following_open_and_reaches_target(self):
        result = bot.backtest(bars() + [signal(), entry()])
        opened_at = 104
        target = opened_at * 1.04
        cost = bot.CONFIG['cost_per_side']
        qty = bot.risk_size(bot.CONFIG['capital'], opened_at, opened_at * 0.98, cost)
        self.assertGreater(qty, 0)
        self.assertEqual(result['trades'], 1)
        self.assertAlmostEqual(result['pnl'], qty * (target - opened_at - cost * (opened_at + target)))
        self.assertEqual(result['sample']['bars'], 1)

    def test_signal_in_last_bar_cannot_open_an_order(self):
        history = bars() + [[20 * 3600, 100, 101, 99, 100, 10]]
        last_bar = [21 * 3600, 100, 106, 99, 105, 30]
        self.assertTrue(bot.scout(history + [last_bar]))
        self.assertEqual(bot.backtest(history + [last_bar])['trades'], 0)

    def test_short_history_has_no_simulation_window(self):
        result = bot.backtest(bars() + [signal()])
        self.assertEqual(result['trades'], 0)
        self.assertEqual(result['sample'], {'bars': 0, 'first_bar_utc': None, 'last_bar_utc': None})

    def test_main_writes_research_only_summary_and_json_without_network(self):
        start = int(time.time()) - 22 * 3600

        def fake_candles(pair):
            if pair == 'ETHEUR':
                raise ValueError('synthetic unavailable market')
            return bars(start) + [signal(start), entry(start)]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            summary_path = root / 'summary.md'
            with patch.object(bot, 'ROOT', root), patch.object(bot, 'candles', side_effect=fake_candles):
                with patch.dict(os.environ, {'GITHUB_STEP_SUMMARY': str(summary_path)}):
                    with contextlib.redirect_stdout(io.StringIO()):
                        bot.main()
            report = json.loads((root / 'reports' / 'runs.jsonl').read_text())
            self.assertFalse(report['live'])
            self.assertEqual(report['mode'], 'research_only')
            self.assertEqual(report['markets']['XBTEUR']['backtest']['trades'], 1)
            summary = summary_path.read_text(encoding='utf-8')
            self.assertIn('Echt handelen staat uit', summary)
            self.assertIn('| XBTEUR | OK | Nee |', summary)
            self.assertIn('| ETHEUR | Geblokkeerd', summary)
            self.assertIn('(uren: 1) | 1 |', summary)
