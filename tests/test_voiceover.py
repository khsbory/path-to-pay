import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class VoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pathpay.collect import collect
        from pathpay.graph import build
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.empty = Path(cls.work.name)/'keyboard-only.rl'
        build(collect(), cls.empty)

    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec('pathpay.voiceover'), 'VoiceOver import not implemented')
        from pathpay.graph import site_fingerprint
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'copy.rl'
        self.source = Path(self.tmp.name)/'synthetic.json'
        shutil.copyfile(self.empty, self.path)
        self.payload = {'variant':'good', 'site_sha256':site_fingerprint(), 'trace_id':'isolated-unit-test',
                        'records':[{'order':1,'utterance':'synthetic 1','element_id':'skip'},
                                   {'order':2,'utterance':'synthetic unknown','element_id':None},
                                   {'order':3,'utterance':'synthetic 3','element_id':'payment'},
                                   {'order':4,'utterance':'synthetic 4','element_id':'pay'}]}

    def run_import(self):
        self.source.write_text(json.dumps(self.payload), encoding='utf8')
        return subprocess.run([sys.executable,'-m','pathpay','import-voiceover',str(self.source),'--db',str(self.path)], cwd=ROOT, capture_output=True, text=True, timeout=15)

    def test_preserves_unmapped_without_bridging_and_reopen_is_idempotent(self):
        from pathpay.graph import review
        first = self.run_import()
        self.assertEqual(first.returncode,0,first.stderr)
        after_import = self.path.read_bytes()
        second = self.run_import()
        self.assertEqual(second.returncode,0,second.stderr)
        self.assertEqual(json.loads(second.stdout)['status'],'already_imported')
        self.assertEqual(self.path.read_bytes(), after_import)
        report = review(self.path, ['compare'])['compare']
        self.assertEqual(report[0]['voiceover_status'],'not_measured')
        row = report[1]
        self.assertEqual(row['voiceover_status'],'imported')
        self.assertEqual((row['utterances'],row['unmapped'],row['pay_utterance_order']), (4,1,4))
        self.assertEqual(row['spoken_edges'],1)
        self.assertEqual([u['element_id'] for u in row['observed_voiceover']], ['skip',None,'payment','pay'])
        self.assertEqual(row['observed_voiceover'][1]['utterance'], 'synthetic unknown')

    def test_capture_refuses_to_replace_store_with_voiceover_trace(self):
        from pathpay.graph import build
        result = self.run_import()
        self.assertEqual(result.returncode,0,result.stderr)
        original = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'contains a VoiceOver trace'):
            build([], self.path)
        self.assertEqual(self.path.read_bytes(), original)

    def test_refuses_wrong_site_hash_false_order_and_unknown_explicit_mapping_without_writing(self):
        from pathpay.graph import site_fingerprint
        original = self.path.read_bytes()
        for category in ('wrong_site','bad_order','bad_mapping'):
            with self.subTest(category=category):
                self.payload['site_sha256'] = '0'*64 if category=='wrong_site' else site_fingerprint()
                self.payload['records'][0]['order'] = True if category=='bad_order' else 1
                self.payload['records'][0]['element_id'] = 'unknown' if category=='bad_mapping' else 'skip'
                result = self.run_import()
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.path.read_bytes(),original)


class CommittedVoiceTests(unittest.TestCase):
    def test_reopened_store_matches_the_reviewed_real_traces(self):
        from pathpay.graph import review
        result = review(names=['compare','divergence'])
        self.assertEqual([(r['variant'],r['spoken_edges'],r['pay_utterance_order'],r['unmapped'])
                          for r in result['compare']], [('bad',24,56,20),('good',1,3,1)])
        for row in result['compare']:
            recorded = json.loads((ROOT/'evidence'/'voiceover'/(row['variant']+'-voiceover-mapped.json')).read_text(encoding='utf8'))
            self.assertEqual(row['observed_voiceover'],[
                dict(sequence=r['order'],utterance=r['utterance'],element_id=r['element_id'])
                for r in recorded['records']])
        self.assertEqual(result['divergence'], [dict(variant='bad',first_tab_element='coupon-apply',
            first_tab_order=1,same_element_vo_utterance_order=39,first_shared_vo_element='overview',
            first_shared_vo_utterance_order=3,first_step_differs=True)])
