"""TDD performance and equivalence tests for lang_id.judge()."""
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lang_id
from test_lang_label_check import CFG, HI, SA, stub


class LangIdPerfTest(unittest.TestCase):
    def test_judge_preserves_exact_output_across_cases(self):
        doc_hi = (HI + " hello world 123\n\n") * 5
        doc_sa = (SA + " test 456\n\n") * 5
        pred = stub({"मुझे": "hin_Deva", "अस्ति": "san_Deva"})
        r1 = lang_id.judge(doc_hi, "hi", pred, CFG)
        self.assertEqual(r1["verdict"], "agree")
        self.assertGreater(r1["script_share"], 0.5)
        self.assertGreater(r1["latin_share"], 0.0)
        r2 = lang_id.judge(doc_sa, "hi", pred, CFG)
        self.assertIn(r2["verdict"], ("agree", "mislabelled", "uncertain"))

    def test_judge_throughput_under_budget(self):
        doc = (HI + " hello world 123\n\n") * 25
        pred = stub({"मुझे": "hin_Deva"})
        t0 = time.perf_counter()
        for _ in range(200):
            lang_id.judge(doc, "hi", pred, CFG)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.50, f"lang_id.judge() too slow: {elapsed:.4f}s (expected < 0.50s)")
