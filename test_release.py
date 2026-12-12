import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from build import build, payload
from model_eval import GOLD, TRAIN, evaluate, tokens

class ReleaseTests(unittest.TestCase):
    def test_reference_labels_are_disjoint(self):
        training={tuple(tokens(x)) for rows in TRAIN.values() for x in rows}
        self.assertFalse(training.intersection(tuple(tokens(x)) for x,_ in GOLD))
        self.assertEqual(18,len(GOLD))
    def test_reference_score_and_negative_result_preserved(self):
        r=evaluate()
        self.assertEqual(r['rules']['correct'],12)
        self.assertEqual(r['naive_bayes']['correct'],17)
        self.assertTrue(r['naive_bayes']['errors'])
        self.assertTrue(r['naive_bayes']['repeat_consistent'])
    def test_five_reports_have_urls_and_evidence(self):
        p=payload()
        self.assertEqual(5,len(p['scenarios']))
        for x in p['scenarios']:
            r=x['report']
            self.assertEqual('fixture',r['mode'])
            self.assertTrue(Path(r['fixture_file']).is_file())
            self.assertTrue(r['collected_at'])
            self.assertIn('.example/',r['url'])
            self.assertTrue(r['findings'])
            for f in r['findings']:
                self.assertTrue(f['evidence'] and f['method'] and f['url'])
                self.assertIn(f['classification'],('observed','derived','inference','unverified'))
    def test_static_build_is_deterministic(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'1.html'
            q=Path(d)/'2.html'
            build(p); build(q)
            self.assertEqual(p.read_bytes(),q.read_bytes())
            self.assertNotIn('/* REPORTS */',p.read_text())
            self.assertIn('cta-inference',p.read_text())
if __name__=='__main__': unittest.main()
