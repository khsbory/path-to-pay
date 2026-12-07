import importlib.util
import unittest

class CollectorTests(unittest.TestCase):
    def test_chrome_remembers_named_and_unnamed_controls_and_observed_transitions(self):
        self.assertIsNotNone(importlib.util.find_spec('pathpay.collect'), 'Chrome collection entry point not implemented')
        from pathpay.collect import collect
        good, bad = collect()
        self.assertEqual(good['tab'].index('pay') + 1, 25)
        self.assertEqual(bad['tab'].index('pay') + 1, 24)
        self.assertEqual(bad['tab'][0], 'coupon-apply')
        self.assertEqual(bad['nodes']['coupon-apply']['tabindex'], 1)
        self.assertEqual(good['skip'], ['skip', 'payment', 'pay'])
        self.assertIsNone(bad['skip'])
        for k in ('summary-help','coupon-help'):
            self.assertEqual(bad['nodes'][k]['role'], 'button')
            self.assertEqual(bad['nodes'][k]['name'], '')
            self.assertTrue(good['nodes'][k]['name'])
        self.assertIn(['delivery-standard','delivery-pickup'], good['arrow_moves'])
        self.assertIn(['delivery-standard','delivery-pickup'], bad['arrow_moves'])
        self.assertEqual(bad['nodes']['receipt-help']['name'], 'Receipt help')
        self.assertNotIn('receipt-help', bad['tab'])
        self.assertTrue(bad['nodes']['pay']['name'].startswith('Pay'))
        self.assertEqual(good['activation'], ['pay','confirmation'])
        self.assertEqual(bad['activation'], ['pay','confirmation'])
