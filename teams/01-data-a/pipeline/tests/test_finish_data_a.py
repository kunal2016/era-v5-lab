"""finish_data_a.py: Data A's post-stream phase as one command, on a made-up streamed store.

The store is laid out as stream_v1.py leaves it (test_store_invariants.py's add_part), with real MinHash signature files
(part_signature.py, as the clean job writes them), so every step is the real script: part_invariants.py, R2b
(global_dedup_sharded.py), reconcile_drop_list.py (check, then --stamp), part_invariants.py --stamped and
verify_shards.py. pk-a and pk-b hold the same three texts, so R2b drops pk-b's three copies (H1, across lanes).
R2b takes repository-relative paths inside out/, so the store and the outputs are made under out/ in the repository and
removed afterwards. Made-up documents only.

  python -m pytest teams/01-data-a/pipeline/tests/test_finish_data_a.py -q
"""
import csv
import json
import shutil
import sys
import uuid
from pathlib import Path

import pytest

pytest.importorskip("numpy")
pytest.importorskip("scipy")
pytest.importorskip("pyarrow")
pytest.importorskip("tokenizers")

HERE = Path(__file__).resolve().parent
PIPELINE = HERE.parent
REPO = PIPELINE.parents[2]
SHARDS_TESTS = REPO / "teams/01-data-a/shards/tests"
sys.path.insert(0, str(PIPELINE))
sys.path.insert(0, str(SHARDS_TESTS))
sys.path.insert(0, str(REPO / "teams/01-data-a/dedup"))
import finish_data_a as fin  # noqa: E402
import part_signature as ps  # noqa: E402
from test_streaming_provenance import TABLE, cfg, dictionary, raw_sha, rows, run, sha, shards, spec_argv, stream_part  # noqa: E402,F401
from test_store_invariants import COMMIT, stream_v1  # noqa: E402

PARTS = (("pk-a", "a", ("a1",), "code"), ("pk-b", "b", (), "english"))  # (pack, doc tag, F2 drops, lane)


def torch_importable():
    import subprocess
    return subprocess.run([sys.executable, "-I", "-c", "import torch"], capture_output=True).returncode == 0


# verify_shards.py and part_invariants.py import Team 6's loader, which imports torch; the steps run as python -I
pytestmark = pytest.mark.skipif(not torch_importable(), reason="the steps run with python -I and need torch importable")


def part_id(pack):
    return f"train--{pack}--part-00000"


def add_part(store, work_root, cfg, table, dictionary, pack, tag, f2_drop, lane):
    """One streamed part: the clean job's output with real signature files, the shards stage, the upload, its done
    marker and its queue line (with its lane, as make-queue --lanes writes it)."""
    pid, rel = part_id(pack), f"{pack}/part-00000.parquet"
    work = work_root / pid
    stream_part(work, cfg, "train", rel, rows(pack, tag), f2_drop=f2_drop, minhash=False)
    clean = work / "00-clean"
    record = ps.sign_cleaned_part((str(clean / "train" / rel), f"train/{rel}", "train", str(clean / "minhash"),
                                   ps.check_settings({})))
    job = json.loads((clean / "job_summary.json").read_text(encoding="utf-8"))
    job["parts"][0]["minhash"] = {"documents": record["documents"], "code_documents": record["code_documents"],
                                  "files": record["files"]}
    (clean / "job_summary.json").write_text(json.dumps(job), encoding="utf-8")
    report = clean / "reports" / f"train/{rel}.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"rule_counts": {"DA-E1-001": {"drop": 1, "keep": 3}}}), encoding="utf-8")
    out = store / "out" / pid
    assert shards(work, cfg, table, out, dictionary) == 0
    (store / "done").mkdir(parents=True, exist_ok=True)
    outputs = [{"key": f"out/{pid}/{f.relative_to(out).as_posix()}", "bytes": f.stat().st_size, "sha256": sha(f)}
               for f in sorted(out.rglob("*")) if f.is_file()]
    (store / "done" / f"{pid}.json").write_text(json.dumps({"part": pid, "outputs": outputs,
                                                            **stream_v1.done_record(out, COMMIT)}), encoding="utf-8")
    with open(store / "queue.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"part": pid, "files": [{"name": "part-00000.parquet", "sha256": raw_sha(f"train/{rel}")}],
                            "worker": "shared", "lane": lane}) + "\n")


@pytest.fixture
def area():
    """A folder under out/ in the repository (R2b's out must be there), removed afterwards."""
    root = REPO / "out" / f".finish_data_a_test-{uuid.uuid4().hex[:12]}"
    root.mkdir(parents=True)
    yield root
    shutil.rmtree(root)
    if (REPO / "out").is_dir() and not any((REPO / "out").iterdir()):
        (REPO / "out").rmdir()


@pytest.fixture
def setup(area, tmp_path, cfg, dictionary):
    """(finish config path, the config): a two-part store, R2b's config, the pins and the shard values."""
    table = tmp_path / "pack_table.json"
    table.write_text(json.dumps(TABLE), encoding="utf-8")
    store = area / "store"
    for pack, tag, drop, lane in PARTS:
        add_part(store, tmp_path / "work", cfg, table, dictionary, pack, tag, drop, lane)
    rel = lambda p: p.relative_to(REPO).as_posix()  # noqa: E731
    r2b = area / "r2b.json"
    r2b.write_text(json.dumps({"store": rel(store), "queue": rel(store / "queue.jsonl"), "out": rel(area / "r2b"),
                               "splits": ["train"], "bands": 21, "rows_per_band": 6, "pack_order": ["pk-a", "pk-b"],
                               "default_licence_usable": True}), encoding="utf-8")
    pins = tmp_path / "pins.json"
    pins.write_text(json.dumps({"tokenizer_sha256": sha(dictionary)}), encoding="utf-8")
    spec = dict(zip(spec_argv(dictionary)[0::2], spec_argv(dictionary)[1::2]))
    config = {"_comment": "test", "store": rel(store), "queue": rel(store / "queue.jsonl"), "r2b_config": rel(r2b),
              "run_of_record": str(cfg.parent.parent), "expect_pins": str(pins), "pack_table": str(table),
              "final": str(tmp_path / "work" / "{part}" / "01-f2"), "out": rel(area / "finish"),
              "shards": {"tokenizer": str(dictionary), "tokenizer_sha256": spec["--tokenizer-sha256"],
                         "vocab_size": int(spec["--vocab-size"]), "eos_id": int(spec["--eos-id"]), "special_start": None,
                         "special_end": None, "forced_rows": None, "forced_start": None, "forced_placeholders": None}}
    path = area / "finish.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path, config


def write(path, config):
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def receipt(config):
    return json.loads((REPO / config["out"] / fin.RECEIPT).read_text(encoding="utf-8"))


def test_every_step_runs_in_order_and_the_receipt_links_them(setup, capsys):
    path, config = setup
    assert fin.main(["--config", str(path)]) == 0
    r = receipt(config)
    assert r["status"] == "complete" and list(r["steps"]) == list(fin.STEPS)
    assert all(s["status"] == "passed" and set(s["exit"]) == {0} for s in r["steps"].values())
    s = {k: v["checked"] for k, v in r["steps"].items()}
    dl = REPO / json.loads((REPO / config["r2b_config"]).read_text())["out"] / "drop_list.csv"
    assert s["r2b"]["drop_list_sha256"] == sha(dl) and s["r2b"]["documents_dropped"] == 3 == s["r2b"]["drop_list_rows"]
    assert {row["pack_id"] for row in csv.DictReader(open(dl, encoding="utf-8"))} == {"pk-b"}
    assert s["reconcile_stamp"]["stamped"] is True and s["stamped_check"]["part_manifests_stamped_with_this_list"] == 2
    assert s["store_check"]["parts"] == s["r2b"]["documents_in"] // 3 == s["reconcile_check"]["parts"] == 2
    assert s["verify_shards"]["folders"] == 2 and r["queue_parts"] == 2
    for pack, *_ in PARTS:   # every part manifest names the drop list, applied
        m = json.loads((REPO / config["store"] / "out" / part_id(pack) / "parts/train" / pack / "part-00000.parquet.json")
                       .read_text())
        assert m["drop_list"]["sha256"] == sha(dl) and m["drop_list"]["status"] == "applied"
    assert "complete" in capsys.readouterr().out


def test_a_second_run_is_a_resume_and_changes_nothing(setup):
    path, config = setup
    assert fin.main(["--config", str(path)]) == 0
    store = REPO / config["store"]
    before = {p: sha(p) for p in sorted(store.rglob("*")) if p.is_file()}
    first = receipt(config)["steps"]["r2b"]["checked"]["drop_list_sha256"]
    assert fin.main(["--config", str(path)]) == 0
    assert {p: sha(p) for p in sorted(store.rglob("*")) if p.is_file()} == before
    assert receipt(config)["steps"]["r2b"]["checked"]["drop_list_sha256"] == first


def test_a_failed_store_check_stops_before_r2b(setup, capsys):
    path, config = setup
    with open(REPO / config["queue"], "a", encoding="utf-8") as f:   # a queued part that never streamed
        f.write(json.dumps({"part": "train--pk-c--part-00000", "files": [], "lane": "code"}) + "\n")
    assert fin.main(["--config", str(path)]) == 1
    r = receipt(config)
    assert r["status"] == "failed" and r["failed_step"] == "store_check" and list(r["steps"]) == ["store_check"]
    assert not (REPO / json.loads((REPO / config["r2b_config"]).read_text())["out"] / "drop_list.csv").exists()
    assert "FAILED at store_check" in capsys.readouterr().err


def test_a_broken_shard_stops_at_verify_shards_after_the_stamp(setup):
    path, config = setup
    final = Path(config["final"].replace("{part}", part_id("pk-b"))) / "train/pk-b/part-00000.parquet"
    import pyarrow as pa
    import pyarrow.parquet as pq
    t = pq.read_table(final).to_pylist()
    t[0]["text"] = "another text\n"   # the cleaned part no longer is what the shard holds
    pq.write_table(pa.Table.from_pylist(t), final)
    assert fin.main(["--config", str(path)]) == 1
    r = receipt(config)
    assert r["failed_step"] == "verify_shards" and r["steps"]["verify_shards"]["exit"] == [0, 1]
    assert "train--pk-b--part-00000" in r["reason"] and r["steps"]["stamped_check"]["status"] == "passed"


def test_another_drop_list_in_r2b_out_is_caught_by_the_link(setup, monkeypatch):
    path, config = setup
    real = fin.check_step

    def swap(step, cfg, r2b, parts, state):
        if step == "reconcile_check":
            state["drop_list_sha256"] = "0" * 64
        return real(step, cfg, r2b, parts, state)

    monkeypatch.setattr(fin, "check_step", swap)
    assert fin.main(["--config", str(path)]) == 1
    r = receipt(config)
    assert r["failed_step"] == "reconcile_check" and "another drop list" in r["reason"]
    assert "reconcile_stamp" not in r["steps"]


@pytest.mark.parametrize("change, message", [
    (lambda c: c.pop("final"), "missing keys \\['final'\\]"),
    (lambda c: c.update(extra=1), "unknown keys \\['extra'\\]"),
    (lambda c: c["shards"].pop("eos_id"), "missing keys \\['eos_id'\\]"),
    (lambda c: c["shards"].update(vocab_size="400"), "vocab_size must be an integer"),
    (lambda c: c["shards"].update(forced_rows=12), "all null or all set"),
    (lambda c: c.update(final="out/kept"), "must hold \\{part\\}"),
    (lambda c: c.update(final=""), "must hold \\{part\\}"),
    (lambda c: c.update(queue=c["store"] + "/other.jsonl"), "queue: .* does not exist"),
])
def test_the_config_is_checked_before_anything_runs(setup, change, message, capsys):
    path, config = setup
    change(config)
    write(path, config)
    with pytest.raises(fin.Refused, match=message):
        fin.load_config(path)
    assert fin.main(["--config", str(path)]) == 2
    assert not (REPO / setup[1]["out"]).exists()


def test_r2b_must_read_this_store_and_queue(setup, area):
    path, config = setup
    r2b = json.loads((REPO / config["r2b_config"]).read_text())
    other = area / "other_queue.jsonl"
    shutil.copy(REPO / config["queue"], other)
    write(REPO / config["r2b_config"], {**r2b, "queue": other.relative_to(REPO).as_posix()})
    with pytest.raises(fin.Refused, match="r2b_config's queue is"):
        fin.load_config(path)


def test_a_receipt_of_another_config_is_refused(setup):
    path, config = setup
    assert fin.main(["--config", str(path)]) == 0
    write(path, {**config, "_comment": "another config"})
    with pytest.raises(fin.Refused, match="receipt of another config"):
        fin.finish(path)


def test_plan_prints_every_command_and_writes_nothing(setup, capsys):
    path, config = setup
    assert fin.main(["--config", str(path), "--plan"]) == 0
    out = capsys.readouterr().out
    assert [line[3:] for line in out.splitlines() if line.startswith("== ")] == list(fin.STEPS)
    assert out.count("verify_shards.py") == 2 and "--stamp" in out and "--stamped" in out
    assert "--special-start" not in out and "--forced-rows" not in out
    assert not (REPO / config["out"]).exists()


def test_indic3s_forced_rows_go_to_verify_shards_as_given():
    sh = {"tokenizer": "t.json", "tokenizer_sha256": "s", "vocab_size": 1287967, "eos_id": 130822, "special_start": 130725,
          "special_end": 131072, "forced_rows": 12, "forced_start": 1131072, "forced_placeholders": "spec.json"}
    argv = fin.spec_argv(sh)
    assert argv[argv.index("--forced-rows") + 1] == "12" and argv[argv.index("--forced-start") + 1] == "1131072"
    assert argv[argv.index("--forced-placeholders") + 1] == "spec.json"
    assert argv[argv.index("--special-start") + 1] == "130725" and argv[argv.index("--special-end") + 1] == "131072"


def test_every_flag_the_steps_get_is_one_their_scripts_take(setup, monkeypatch):
    """The commands are checked against each script's own argparse, so a renamed option fails here, not at run time."""
    import argparse
    path, config = setup
    cfg, r2b = fin.load_config(path)
    cmds = fin.commands(cfg, r2b, fin.queue_parts(cfg["queue"]))
    seen = {}

    class Stop(Exception):
        pass

    def capture(self, args=None, namespace=None):
        seen["ns"] = argparse.ArgumentParser.parse_known_args(self, args, namespace)
        raise Stop

    import importlib.util
    for step, cs in cmds.items():
        script = REPO / cs[0][2]
        spec = importlib.util.spec_from_file_location(f"_fin_{step}", script)
        mod = importlib.util.module_from_spec(spec)
        monkeypatch.syspath_prepend(str(script.parent))
        spec.loader.exec_module(mod)
        monkeypatch.setattr(argparse.ArgumentParser, "parse_args", capture)
        with pytest.raises(Stop):
            mod.main(cs[0][3:])
        monkeypatch.undo()
        ns, unknown = seen.pop("ns")
        assert unknown == [], (step, unknown)


def test_with_final_null_verify_shards_does_not_run_and_the_receipt_says_so(setup):
    path, config = setup
    write(path, {**config, "final": None})
    assert fin.main(["--config", str(path)]) == 0
    r = receipt(config)
    assert r["status"] == "complete" and r["steps"]["verify_shards"] == {"status": "not_run",
                                                                         "reason": "final is null: no cleaned parts to read"}
    assert all(r["steps"][s]["status"] == "passed" for s in fin.STEPS[:-1])
