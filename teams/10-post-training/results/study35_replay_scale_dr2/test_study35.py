import importlib.util
import json
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "audit35", Path(__file__).with_name("verify.py")
)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)


class TestAudit(unittest.TestCase):
    def test_saved(self):
        self.assertEqual(v.audit(json.loads(v.REPORT.read_bytes())), (False, False))

    def test_hide_slice(self):
        data = json.loads(v.REPORT.read_bytes())
        data["metrics"]["mixed_4242"]["breaches"] = 0
        with self.assertRaisesRegex(ValueError, "slices"):
            v.audit(data)

    def test_reverse_decision(self):
        data = json.loads(v.REPORT.read_bytes())
        data["advance"] = True
        with self.assertRaisesRegex(ValueError, "verdict"):
            v.audit(data)
