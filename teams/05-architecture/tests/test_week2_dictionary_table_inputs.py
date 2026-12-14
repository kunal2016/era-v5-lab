"""The trainer can load the final dictionary's byte table (#1510: a plain byte table folder with duplicate_rows.tsv).

Artifacts already reads a plain byte table when given expected_vocab, duplicate_rows and pos_dim
(tests/test_week2_artifacts_plain_table.py). train_week2.py built Artifacts with none of them: expected_vocab stayed
the 131,072 default and a folder byte table raised "needs duplicate_rows and pos_dim", so the dictionary
(1,287,967 rows) could not be loaded from the command line at all. The config's vocabulary value itself is a
separate change (the signed config_v1.yaml, TSAI's sign-off); this file tests only the trainer's inputs.

    python -m pytest teams/05-architecture/tests/test_week2_dictionary_table_inputs.py -q
"""
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
import train_week2  # noqa: E402
from test_week2_model import fixture  # noqa: E402


class DictionaryTableInputsTests(unittest.TestCase):
    def run_trainer(self, root, byte_table, extra=()):
        cfg, byte_rows, _ = fixture()
        cfg["model"]["ke_max_pos"] = byte_rows.shape[1]
        artifacts = SimpleNamespace(
            bytes=byte_rows, lengths=np.ones(len(byte_rows), dtype=np.int16), pos_dim=byte_rows.shape[1],
            bos_id=0, pad_id=1, normalize_input=False,
            encode=lambda text: [ord(c) - ord("a") + 2 for c in text], identity=lambda: {},
        )
        calls = []

        def recording(*args, **kwargs):
            calls.append((args, kwargs))
            return artifacts

        train, heldout = root / "train.jsonl", root / "heldout.jsonl"
        train.write_text('{"text":"aaaa"}\n', encoding="utf8")
        heldout.write_text('{"text":"bbbb"}\n', encoding="utf8")
        argv = ["train_week2.py", "--config", "fixture.yaml", "--tokenizer", "fixture.json",
                "--byte-table", str(byte_table), "--train-data", str(train), "--heldout-data", str(heldout),
                "--eval-batch-tokens", "64", "--smoke", "--smoke-steps", "1", "--no-checkpoint",
                "--out", str(root / "out"), *extra]
        with (
            patch.object(sys, "argv", argv),
            patch.object(train_week2, "load_runtime", return_value=cfg),
            patch.object(train_week2, "Artifacts", side_effect=recording),
        ):
            train_week2.main()
        return cfg, calls

    def test_a_plain_table_folder_passes_the_config_vocab_duplicate_rows_and_pos_dim(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "byte_table"
            folder.mkdir()
            tsv = root / "duplicate_rows.tsv"
            tsv.write_text("id\tfirst_id_with_same_bytes\n", encoding="ascii")
            cfg, calls = self.run_trainer(root, folder, ["--duplicate-rows", str(tsv)])
        self.assertEqual(len(calls), 1)
        args, kwargs = calls[0]
        self.assertEqual(args[1], folder)
        self.assertEqual(kwargs["expected_vocab"], cfg["model"]["vocab_size"])
        self.assertEqual(kwargs["duplicate_rows"], tsv)
        self.assertEqual(kwargs["pos_dim"], cfg["model"]["ke_max_pos"])

    def test_an_npz_table_passes_the_config_vocab_and_no_folder_inputs(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            cfg, calls = self.run_trainer(root, root / "table.npz")
        args, kwargs = calls[0]
        self.assertEqual(kwargs["expected_vocab"], cfg["model"]["vocab_size"])
        self.assertIsNone(kwargs.get("duplicate_rows"))
        self.assertIsNone(kwargs.get("pos_dim"))

    def test_a_plain_table_folder_without_duplicate_rows_is_refused_before_loading(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "byte_table"
            folder.mkdir()
            with patch("sys.stderr", new_callable=io.StringIO) as err, self.assertRaises(SystemExit) as failure:
                self.run_trainer(root, folder)
        self.assertEqual(failure.exception.code, 2)
        self.assertIn("--duplicate-rows", err.getvalue())


if __name__ == "__main__":
    unittest.main()
