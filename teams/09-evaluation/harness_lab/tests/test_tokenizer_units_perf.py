"""TDD performance tests for tokenizer_units.check_segmentation()."""
import hashlib
import json
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("tokenizers")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tokenizer_units as tu
from test_tokenizer_units import SHORT, WORDS


def test_check_segmentation_scales_linearly_with_docs(tmp_path):
    """Checking 6,000 docs (12,000 pieces x 2 tokenizers) must complete in < 0.65s on CPU."""
    n = 6000
    text = "alpha beta gamma delta epsilon zeta eta theta " * 4
    text_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    mid = len(text) // 2
    docs = [{"id": f"d{i}", "text": text} for i in range(n)]
    rows = [{"id": f"d{i}", "text_sha256": text_sha, "offsets": [mid]} for i in range(n)]
    header = {
        "kind": tu.SEGMENTATION_KIND,
        "budget": 100,
        "window": 120,
        "cuts_sha256": tu.cuts_sha256(rows),
    }
    seg = tmp_path / "seg.jsonl"
    seg.write_text(
        "\n".join([json.dumps(header)] + [json.dumps(r) for r in rows]),
        encoding="utf-8",
    )

    t0 = time.perf_counter()
    _, failures, warnings = tu.check_segmentation(seg, docs, {"words": WORDS, "short": SHORT})
    elapsed = time.perf_counter() - t0

    assert failures == []
    assert warnings == []
    assert elapsed < 0.65, f"check_segmentation() too slow: {elapsed:.4f}s (expected < 0.65s)"
