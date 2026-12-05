"""CPU tests for sample_special.py, with a local stand-in for the Hub file system (no network).

    python -m pytest -q teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/test_sample_special.py
"""
import importlib.util, json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("sample_special", Path(__file__).with_name("sample_special.py"))
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)

HUB, REV = "org/repo", "a" * 40
LINES = [{"text": "def f(): pass", "evaluation": "<think>ok</think> fine", "old_text": "x"},
         {"text": "", "evaluation": "<think>ok</think>", "old_text": "y <|endoftext|>"},
         {"text": None, "evaluation": "<think>", "old_text": "z"},
         {"evaluation": "<think>", "old_text": "w"},
         {"text": "print(1)", "evaluation": "plain", "old_text": "v", "size": 0}]


class FakeFS:
    """Opens datasets/<hub>@<rev>/<path> under a local folder; `deny` paths raise a 403, `flaky` paths fail once."""
    def __init__(self, root, deny=(), flaky=()):
        self.root, self.deny, self.flaky, self.opens = Path(root), set(deny), set(flaky), []

    def open(self, p, mode="rb", block_size=None):
        self.opens.append(p)
        name = p.split("/", 3)[3]
        if name in self.deny:
            raise OSError("403 Client Error. (Request ID: Root=1-abc;Parent=def)")
        if name in self.flaky:
            self.flaky.discard(name)
            raise OSError("Connection reset (Request ID: Root=1-xyz)")
        return open(self.root / p, mode)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    d = tmp_path / "hub" / "datasets" / f"{HUB}@{REV}"
    d.mkdir(parents=True)
    (d / "a.jsonl").write_text("".join(json.dumps(r) + "\n" for r in LINES), encoding="utf-8")
    (d / "b.jsonl").write_text(json.dumps(LINES[0]) + "\n", encoding="utf-8")
    files = {"p": [(HUB, REV, "a.jsonl", 1), (HUB, REV, "b.jsonl", 1)]}
    monkeypatch.setattr(ss, "plan", lambda packs, k: {p: files.get(p, []) for p in packs})
    return tmp_path


def run(tmp, fs, *extra):
    ev = tmp / "evidence.json"
    assert ss.main(["--out", str(tmp / "out"), "--packs", "p", "--evidence", str(ev), *extra], fs=fs) == 0
    return json.loads(ev.read_text(encoding="utf-8"))


def test_literal_counts_fields_and_converter_field(setup):
    ev = run(setup, FakeFS(setup / "hub"), "--field", "p=text")
    s = ev["packs"]["p"]
    assert (s["docs"], s["docs_with_special"]) == (6, 5)
    assert s["per_tag"] == {"</think>": 3, "<think>": 5, "<|endoftext|>": 1}
    assert s["fields"]["text"] == {"nonempty": 3, "empty": 1, "null": 1, "missing": 1, "docs_with_special": 0}
    assert s["fields"]["size"] == {"nonempty": 1, "empty": 0, "null": 0, "missing": 5, "docs_with_special": 0}
    assert s["fields"]["evaluation"]["docs_with_special"] == 5 and s["fields"]["old_text"]["docs_with_special"] == 1
    assert s["converter_field_counts"] == {"docs": 6, "nonempty": 3, "empty_null_or_missing": 3, "docs_with_special": 0}


def test_encoding_check_is_separate_and_capped(setup):
    ev = run(setup, FakeFS(setup / "hub"), "--encode-max", "2")
    s, a = ev["packs"]["p"], next(r for r in ev["files"] if r["path"] == "a.jsonl")
    assert a["affected_docs"] == [1, 2, 3, 4] and a["docs_with_special"] == 4
    assert (a["encoding_checked"], a["encoding_confirmed"]) == (2, 2)
    assert a["encoded"][0]["special_ids"] == {"evaluation": [128512, 128601]}
    assert a["encoded"][1]["special_ids"]["old_text"] == [130822]
    assert (s["encoding_checked"], s["docs_with_special"]) == (3, 5)


def test_cache_reused_only_when_key_matches(setup):
    fs = FakeFS(setup / "hub")
    run(setup, fs)
    assert len(fs.opens) == 2
    run(setup, fs)
    assert len(fs.opens) == 2                       # same key: both reused
    run(setup, fs, "--docs", "3")
    assert len(fs.opens) == 4                       # sample size changed: both read again
    f = setup / "out" / "p__a.jsonl.json"
    rec = json.loads(f.read_text(encoding="utf-8"))
    rec["key"]["tokenizer_sha256"] = "0" * 64
    f.write_text(json.dumps(rec), encoding="utf-8")
    run(setup, fs, "--docs", "3")
    assert len(fs.opens) == 5                       # tokenizer changed for one file: that file read again


def test_failures_retried_and_evidence_reproducible(setup, monkeypatch):
    monkeypatch.setattr(ss.time, "sleep", lambda s: None)
    ev1 = run(setup, FakeFS(setup / "hub", deny={"b.jsonl"}, flaky={"a.jsonl"}))
    b = next(r for r in ev1["files"] if r["path"] == "b.jsonl")
    assert b["status"] == "no access" and "Request ID" not in b["error"]
    assert ev1["packs"]["p"]["not_read"] == {"b.jsonl": "no access"}
    assert next(r for r in ev1["files"] if r["path"] == "a.jsonl")["status"] == "read"   # network error retried
    first = (setup / "evidence.json").read_bytes()
    run(setup, FakeFS(setup / "hub", deny={"b.jsonl"}))
    assert (setup / "evidence.json").read_bytes() == first          # same inputs, same evidence bytes
    ev3 = run(setup, FakeFS(setup / "hub"))                           # access granted: the cached refusal is retried
    assert ev3["packs"]["p"]["files_read"] == 2 and "seconds" not in json.dumps(ev3["files"])


def test_parquet_nulls_and_empty(setup, monkeypatch):
    import pyarrow as pa, pyarrow.parquet as pq
    d = setup / "hub" / "datasets" / f"{HUB}@{REV}"
    pq.write_table(pa.table({"text": ["a <tool_call>", "", None, "b"]}), d / "c.parquet")
    monkeypatch.setattr(ss, "plan", lambda packs, k: {"p": [(HUB, REV, "c.parquet", 1)]})
    s = run(setup, FakeFS(setup / "hub"))["packs"]["p"]
    assert s["fields"]["text"] == {"nonempty": 2, "empty": 1, "null": 1, "missing": 0, "docs_with_special": 1}
    assert s["per_tag"] == {"<tool_call>": 1} and s["encoding_confirmed"] == 1
