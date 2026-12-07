import importlib.util
import tempfile
import unittest
from pathlib import Path

class GraphTests(unittest.TestCase):
    def test_persist_real_observations_and_reopen_for_review(self):
        self.assertIsNotNone(importlib.util.find_spec('pathpay.graph'), 'Persistent graph not implemented')
        from pathpay.collect import collect
        from pathpay.graph import build, review
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'test.rl'
            build(collect(), dest)
            self.assertGreater(dest.stat().st_size, 0)
            out = review(dest)
        self.assertEqual({r['variant']:r['actions'] for r in out['shortest']}, {'bad':24, 'good':3})
        self.assertEqual([(r['element'],r['criterion'],r['unnamed_at_action']) for r in out['unnamed']], [('summary-help','4.1.2',8),('coupon-help','4.1.2',19)])
        self.assertEqual([r['element'] for r in out['unreachable']], ['receipt-help'])
        self.assertEqual(out['landmark'][0]['saved_actions'], 22)
        self.assertEqual({r['variant']:r['tab_actions'] for r in out['compare']}, {'bad':24,'good':25})
        self.assertEqual(out['compare'][0]['first_tabindex'], 1)
        self.assertEqual(out['compare'][0]['first_focus'], 'coupon-apply')
        self.assertEqual([r['spoken_edges'] for r in out['compare']], [0,0])
