import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class ReviewTests(unittest.TestCase):
    def test_query_command_reopens_bundled_store_and_prints_selected_results(self):
        proc = subprocess.run([sys.executable, '-m','pathpay','query','shortest','unnamed'], cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        output = json.loads(proc.stdout)
        self.assertEqual(set(output), {'shortest','unnamed'})
        self.assertEqual(len(output['shortest']), 2)
        self.assertEqual(output['unnamed'][0]['criterion'], '4.1.2')

    def test_brief_compare_prints_only_verified_summary_fields(self):
        proc = subprocess.run([sys.executable,'-m','pathpay','query','compare','--brief'],cwd=ROOT,capture_output=True,text=True,timeout=15)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(proc.stdout.splitlines(),[
            'BAD   Keyboard: 24  |  Pay VO utterance: #56  |  Spoken edges: 24',
            'GOOD  Keyboard: 3  |  Pay VO utterance: #3  |  Spoken edges: 1',
        ])
        self.assertNotIn('observed_voiceover',proc.stdout)
