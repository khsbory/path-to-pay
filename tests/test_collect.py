import importlib.util
import unittest

class CollectorTests(unittest.TestCase):
    def test_chrome_remembers_named_and_unnamed_controls_and_observed_transitions(self):
        self.assertIsNotNone(importlib.util.find_spec('pathpay.collect'), 'Chrome collection entry point not implemented')
        from pathpay.collect import collect
        good, bad = collect()
        self.assertEqual(good['tab'], ['skip','overview','summary-link','details-toggle','pay'])
        self.assertEqual(bad['tab'], ['overview','summary-link','unnamed','details-toggle','pay'])
        self.assertEqual(good['skip'], ['skip', 'payment', 'pay'])
        self.assertIsNone(bad['skip'])
        self.assertEqual(bad['nodes']['unnamed']['role'], 'button')
        self.assertEqual(bad['nodes']['unnamed']['name'], '')
        self.assertEqual(bad['nodes']['receipt-help']['name'], 'Receipt help')
        self.assertNotIn('receipt-help', bad['tab'])
        self.assertTrue(bad['nodes']['pay']['name'].startswith('Pay'))
        self.assertEqual(good['activation'], ['pay','confirmation'])
        self.assertEqual(bad['activation'], ['pay','confirmation'])
