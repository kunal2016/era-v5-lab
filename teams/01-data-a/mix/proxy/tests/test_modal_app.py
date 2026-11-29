"""modal_app.py without Modal: a stub `modal` module records how the functions are declared; the cost guard, staging and the
failure reporting of `main` are exercised directly. Nothing here talks to Modal."""
import importlib
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

PROXY = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def M():
    calls = {}

    def function(**kw):
        def deco(f):
            calls[f.__name__] = kw
            return f
        return deco
    fake = MagicMock()
    fake.App.return_value.function = function
    fake.App.return_value.local_entrypoint = lambda: (lambda f: f)
    saved = sys.modules.get("modal")
    sys.modules["modal"] = fake
    sys.modules.pop("modal_app", None)
    mod = importlib.import_module("modal_app")
    mod.DECLARED = calls
    yield mod
    sys.modules.pop("modal_app", None)
    if saved is not None:
        sys.modules["modal"] = saved
    else:
        sys.modules.pop("modal", None)


@pytest.fixture(autouse=True)
def nothing_on_the_volume(M, monkeypatch):
    """Unless a test says otherwise the Volume holds no finished runs (and nothing here reaches Modal)."""
    monkeypatch.setattr(M, "_volume_run_files", lambda arm, seed: set())


def test_functions_have_timeouts_no_retries_cpu_and_a_container_cap(M):
    run, probe = M.DECLARED["run_arm"], M.DECLARED["probe_job"]
    assert probe["timeout"] == 20 * 60 and run["timeout"] == 75 * 60
    for kw in (run, probe):
        assert kw["retries"] == 0 and kw["cpu"] == 4 and kw["gpu"] == "H100" and kw["max_containers"] >= 1
        assert kw["startup_timeout"] == 15 * 60
    assert run["max_containers"] == 4 and probe["max_containers"] == 1


def test_defaults_are_100m_tokens_two_seeds_eight_arms_and_no_1b(M):
    assert M.DEFAULT_TOKENS == 100_000_000 and M.DEFAULT_SEEDS == "1234,1235"
    assert M.DEFAULT_ARMS.split(",") == ["B0", "Cup", "Mup", "Sup", "Aup", "Eup", "Cdn", "E30C42"]
    src = (PROXY / "modal_app.py").read_text()
    assert "1000000000" not in src and "1,000,000,000" not in src and "1_000_000_000" not in src
    assert M.H100_USD_PER_HOUR == 4.30 and M.DEFAULT_MAX_USD == 10.0 and M.DEFAULT_MAX_WORST_USD == 25.0


def test_cost_formula_and_refusals(M):
    assert M.estimate_cost_usd(16, 100e6, 100_000) == pytest.approx(16 * (100e6 / 100_000 / 3600 + 0.05) * 4.30)
    with pytest.raises(SystemExit, match="no probe throughput"):
        M.check_budget(16, 100e6, None)
    with pytest.raises(SystemExit, match="no probe throughput"):
        M.check_budget(16, 100e6, 0)
    with pytest.raises(SystemExit, match="REFUSED.*max-usd"):
        M.check_budget(16, 100e6, 100_000, max_usd=10)  # about $27
    est, msg = M.check_budget(16, 100e6, 300_000, max_usd=10, timeout_min=20)  # 16 x (0.0926 + 0.05) h x 4.30 = $9.8; worst 16 x 20/60 x 4.3 = $22.9
    assert est == pytest.approx(16 * (100e6 / 300_000 / 3600 + 0.05) * 4.30) and est < 10 and "worst case" in msg
    est, _ = M.check_budget(16, 100e6, 100_000, max_usd=100, usd_per_hour=2.0, max_worst_usd=100)  # --h100-usd-h and --max-usd are overridable
    assert est == pytest.approx(16 * (100e6 / 100_000 / 3600 + 0.05) * 2.0)
    with pytest.raises(SystemExit, match="longer than --timeout-min"):
        M.check_budget(1, 100e6, 20_000, max_usd=100, timeout_min=75)  # 83 min + overhead > 75


def test_worst_case_guard_and_the_timeout_recommendation(M):
    # 16 jobs, 100M tokens at 300k tok/s: 5.6 + 3 = 8.6 min each -> recommend 2 x 9 + 5 = 23 min (2 x 8.6 + 5 = 22.2, rounded up)
    with pytest.raises(SystemExit) as e:  # the default 75 min timeout: worst case 16 x 1.25 h x 4.30 = $86
        M.check_budget(16, 100e6, 300_000, max_usd=10)
    assert "REFUSED: worst case $86.00 above --max-worst-usd 25.0" in str(e.value) and "recommended --timeout-min 23" in str(e.value)
    est, msg = M.check_budget(16, 100e6, 300_000, max_usd=10, timeout_min=23, max_worst_usd=26.5)  # 16 x 23/60 x 4.3 = $26.4
    assert "recommended --timeout-min 23 (2 x 9 + 5)" in msg and "$26.37" in msg
    with pytest.raises(SystemExit, match="worst case"):
        M.check_budget(16, 100e6, 300_000, max_usd=10, timeout_min=23, max_worst_usd=26.0)
    assert M.recommended_timeout_min(8.6) == 23 and M.recommended_timeout_min(10) == 25


def fake_fn(results):
    fn = MagicMock()
    fn.starmap = lambda jobs, return_exceptions=False: iter(results[:len(jobs)])
    fn.with_options.return_value = fn
    return fn


def test_main_runs_the_guard_first_reports_failures_and_uses_cli_overrides(M, monkeypatch, capsys):
    fn = fake_fn([{"arm": "B0", "seed": 1234, "h1_bpb": 1.0}, RuntimeError("OOM"), {"arm": "Cup", "seed": 1234, "h1_bpb": 1.1}])
    monkeypatch.setattr(M, "run_arm", fn)
    with pytest.raises(SystemExit) as e:  # no throughput known: nothing launched
        monkeypatch.setattr(M, "_latest_probe_tok_s", lambda: None)
        M.main(arms="B0,Cup", seeds="1234,1235", tokens=1_000_000)
    assert "no probe throughput" in str(e.value) and not fn.with_options.called
    with pytest.raises(SystemExit) as e:  # a failed job: reported by name, exit status 1, the others are still printed
        M.main(arms="B0,Cup", seeds="1234", tokens=1_000_000, tok_s=200_000, timeout_min=30, max_containers=2)
    assert e.value.code == 1
    fn.with_options.assert_called_once_with(timeout=30 * 60, max_containers=2, retries=0)
    out = capsys.readouterr().out
    assert "FAILED Cup seed 1234: RuntimeError: OOM" in out
    assert '"h1_bpb": 1.0' in out


def test_main_reports_each_failure(M, monkeypatch, capsys):
    results = [{"arm": "B0", "seed": 1234, "h1_bpb": 1.0}, ValueError("bad shard")]
    monkeypatch.setattr(M, "run_arm", fake_fn(results))
    with pytest.raises(SystemExit):
        M.main(arms="B0,Cup", seeds="1234", tokens=1_000_000, tok_s=200_000)
    out = capsys.readouterr().out
    assert "FAILED Cup seed 1234: ValueError: bad shard" in out and "1 of 2 jobs finished" in out


def test_dry_run_launches_nothing(M, monkeypatch, capsys):
    fn = fake_fn([])
    monkeypatch.setattr(M, "run_arm", fn)
    M.main(tokens=1_000_000, tok_s=200_000, dry_run=True, max_worst_usd=100)
    assert not fn.with_options.called and "dry run" in capsys.readouterr().out


def test_finished_runs_on_the_volume_are_skipped_and_the_guard_counts_only_the_rest(M, monkeypatch, capsys):
    done = {("B0", 1234): {"run_manifest.json", "eval/h1_summary.json", "eval/h2_summary.json"},
            ("Cup", 1234): {"run_manifest.json", "eval/h1_summary.json"},  # no H2 output: not complete
            ("Mup", 1234): {"eval/h1_summary.json", "eval/h2_summary.json"}}  # no manifest (killed half way): not complete
    monkeypatch.setattr(M, "_volume_run_files", lambda arm, seed: done.get((arm, seed), set()))
    seen = {}
    real = M.check_budget
    monkeypatch.setattr(M, "check_budget", lambda n, *a, **k: (seen.setdefault("n", n), real(n, *a, **k))[1])
    fn = fake_fn([{"arm": "Cup", "seed": 1234, "h1_bpb": 1.0}, {"arm": "Mup", "seed": 1234, "h1_bpb": 1.0}])
    monkeypatch.setattr(M, "run_arm", fn)
    M.main(arms="B0,Cup,Mup", seeds="1234", tokens=1_000_000, tok_s=200_000)
    out = capsys.readouterr().out
    assert seen["n"] == 2 and "skipped, already complete on the Volume" in out and "['B0 s1234']" in out and "cost guard: 2 jobs" in out
    monkeypatch.setattr(M, "run_arm", fake_fn([{"arm": "Cup", "seed": 1234, "h1_bpb": 1.0}]))
    M.main(arms="B0,Cup", seeds="1234", tokens=1_000_000, tok_s=200_000, no_h2=True)  # without H2 the Cup run is complete too
    assert "['B0 s1234', 'Cup s1234']" in capsys.readouterr().out


def test_nothing_to_launch_when_everything_is_finished_even_without_a_throughput(M, monkeypatch, capsys):
    full = {"run_manifest.json", "eval/h1_summary.json", "eval/h2_summary.json"}
    monkeypatch.setattr(M, "_volume_run_files", lambda arm, seed: full)
    monkeypatch.setattr(M, "_latest_probe_tok_s", lambda: None)
    fn = fake_fn([])
    monkeypatch.setattr(M, "run_arm", fn)
    M.main(arms="B0,Cup", seeds="1234,1235", tokens=1_000_000)
    assert not fn.with_options.called and "nothing to launch" in capsys.readouterr().out


def test_worst_case_refusal_in_main_launches_nothing(M, monkeypatch):
    fn = fake_fn([])
    monkeypatch.setattr(M, "run_arm", fn)
    with pytest.raises(SystemExit, match="worst case"):
        M.main(tokens=100_000_000, tok_s=300_000, max_usd=10)  # 16 jobs, default 75 min timeout
    assert not fn.with_options.called


def test_run_is_complete_and_volume_run_files(M, monkeypatch):
    assert M.run_is_complete({"run_manifest.json", "eval/h1_summary.json"}, eval_h2=False)
    assert not M.run_is_complete({"run_manifest.json", "eval/h1_summary.json"}, eval_h2=True)
    assert not M.run_is_complete({"eval/h1_summary.json"}, eval_h2=False)
    monkeypatch.undo()  # the autouse stub off: read the Volume stub below
    ents = [SimpleNamespace(path=p) for p in ("runs/B0/s1234/run_manifest.json", "/runs/B0/s1234/eval/h1_summary.json", "eval/h2_summary.json")]
    monkeypatch.setattr(M, "volume", SimpleNamespace(listdir=lambda path, recursive=False: ents if path == "/runs/B0/s1234/" and recursive else 1 / 0))
    assert M._volume_run_files("B0", 1234) == {"run_manifest.json", "eval/h1_summary.json", "eval/h2_summary.json"}
    assert M._volume_run_files("B0", 9) == set()  # a listing error (a missing folder) is "not complete"


def test_probe_throughput_for_the_guard_is_the_wall_clock_one_with_a_fallback_for_old_probes(M, monkeypatch, capsys):
    results = {"p1": {"tokens_per_s": 400_000, "wall_tokens_per_s": 300_000.0, "selftest": {"pass": True}},
               "p0": {"tokens_per_s": 350_000, "selftest": {"pass": True}}}  # an old probe: compute-only figure
    files = {}
    monkeypatch.setattr(M, "volume", SimpleNamespace(
        listdir=lambda path: [SimpleNamespace(path=f"probe/{n}/") for n in files],
        read_file=lambda path: [json.dumps(results[path.split("/")[2]]).encode()]))
    files["p1"] = 1
    assert M._latest_probe_tok_s() == 300_000.0 and "WARNING" not in capsys.readouterr().out
    files.clear()
    files["p0"] = 1
    assert M._latest_probe_tok_s() == 350_000.0
    out = capsys.readouterr().out
    assert "WARNING" in out and "no wall_tokens_per_s" in out


def test_wall_tokens_per_s_counts_everything_between_the_warmup_row_and_the_last_row(M):
    # 12 logged rows, step i at i x 10 steps; warm-up = first third = 4 rows; elapsed 1 s per step-block of 10 steps + a 6 s startup
    rows = [{"step": 10 * i, "elapsed_s": 6.0 + 1.0 * i, "tokens_per_s": 1e9} for i in range(1, 13)]
    # rows[3] is the last warm-up row (step 40, t 10 s), the last row is step 120 at 18 s: 80 steps x 100 tokens in 8 s = 1,000 tok/s
    assert M.wall_tokens_per_s(rows, 100) == pytest.approx(1000.0)
    assert M.wall_tokens_per_s(rows[:2], 100) == pytest.approx(20 * 100 / 8.0)  # fewer than 3 rows: from the start of the loop


def test_stage_copies_only_the_needed_files(M, tmp_path):
    src, dst = tmp_path / "vol", tmp_path / "local"
    for name in ("a-train-000000.bin", "a-train-000000.idx.npy", "a-train-000000.json", "a-train-000000.docs.parquet",
                 "a-train-000000.quality_report.json", "a-train-000000.dump.md", "a-validation-000000.bin",
                 "a-validation-000000.docs.parquet", "x-train-000000.bin", "x-y-train-000000.bin", "x-y-train-000000.json", "x-y-validation-000000.bin"):
        (src / "deep").mkdir(parents=True, exist_ok=True)
        (src / "deep" / name).write_bytes(b"123")
    r = M.stage(src, dst, ["train"], exclude_packs=["x"])
    # pack `x` is excluded by its exact id: `x-y` (whose files also start with "x-") stays
    assert sorted(p.name for p in dst.iterdir()) == ["a-train-000000.bin", "a-train-000000.idx.npy", "a-train-000000.json",
                                                      "x-y-train-000000.bin", "x-y-train-000000.json"]
    assert r["files"] == 5
    assert M.shard_pack_id("x-y-train-000000.bin", ["train"]) == "x-y" and M.shard_pack_id("x-train-train-000003.idx.npy", ["train"]) == "x-train"
    assert M.shard_pack_id("heldout_v1.jsonl", ["train"]) is None
    M.stage(src, dst, ["validation"])
    assert (dst / "a-validation-000000.docs.parquet").exists()
    h = tmp_path / "heldout"
    h.mkdir()
    (h / "heldout_v1.jsonl").write_text("{}")
    M.stage(h, tmp_path / "hl", None)
    assert (tmp_path / "hl" / "heldout_v1.jsonl").exists()


def test_publish_writes_the_manifest_last(M, monkeypatch, tmp_path):
    local = tmp_path / "run"
    (local / "eval").mkdir(parents=True)
    for rel in ("model.pt", "metrics.jsonl", "eval/h1_docs.csv", "run_manifest.json"):
        (local / rel).write_text("x")
    order = []
    real = M.shutil.copyfile
    monkeypatch.setattr(M.shutil, "copyfile", lambda a, b: (order.append(Path(b).name), real(a, b))[1])
    M.volume.commit = lambda: order.append("commit")
    M._publish(local, tmp_path / "final")
    assert order[-2:] == ["run_manifest.json", "commit"] and "run_manifest.json" not in order[:-2]


def test_the_file_imports_inside_the_container():
    """Modal copies this file to /root/modal_app.py in the container and imports it there (HERE has one parent)."""
    fake = MagicMock()
    fake.is_local.return_value = False
    fake.App.return_value.function = lambda **kw: (lambda f: f)
    fake.App.return_value.local_entrypoint = lambda: (lambda f: f)
    saved = sys.modules.get("modal")
    sys.modules["modal"] = fake
    try:
        g = {"__file__": "/root/modal_app.py", "__name__": "modal_app_in_container"}
        exec(compile((PROXY / "modal_app.py").read_text(), "/root/modal_app.py", "exec"), g)
        assert str(g["REPO"]) == g["REMOTE_REPO"] == "/root/repo"
    finally:
        if saved is not None:
            sys.modules["modal"] = saved
        else:
            sys.modules.pop("modal", None)


SHA = "ab12cd34" + "0" * 56  # sha256 of the weight file on the (fake) Volume


def test_doc_weights_in_main_and_run_arm(M, monkeypatch, capsys):
    monkeypatch.setattr(M, "_volume_doc_weights_sha", lambda name: SHA if name == "d5.csv" else None)
    seen = []
    monkeypatch.setattr(M, "_volume_run_files", lambda arm, seed: (seen.append(arm), set())[1])
    fn = fake_fn([{"arm": "B0+d5-ab12cd34", "seed": 1234, "h1_bpb": 1.0}])
    plain = fn.starmap
    fn.starmap = MagicMock(side_effect=plain)  # records the job tuples
    monkeypatch.setattr(M, "run_arm", fn)
    M.main(arms="B0", seeds="1234", tokens=1_000_000, tok_s=200_000, doc_weights="d5.csv")
    assert seen == ["B0+d5-ab12cd34"]  # its own run folder, named by the file's hash too: a finished plain B0 does not make the D5 run "complete"
    jobs = fn.starmap.call_args[0][0]
    assert jobs == [("B0", 1234, 1_000_000, True, 0, "d5.csv")]
    with pytest.raises(SystemExit, match="not on the Volume"):
        M.main(arms="B0", seeds="1234", tokens=1_000_000, tok_s=200_000, doc_weights="other.csv")
    for bad in ("../x.csv", "a/b.csv", "w.txt"):
        with pytest.raises(SystemExit, match="plain|file name"):
            M.check_doc_weights_name(bad)
    assert M.check_doc_weights_name("") == "" and M.doc_weights_label("B0") == "B0"
    assert M.doc_weights_label("B0", "d5.csv", SHA) == "B0+d5-ab12cd34"
    with pytest.raises(ValueError, match="sha256"):
        M.doc_weights_label("B0", "d5.csv")
    M.main(arms="B0", seeds="1234", tokens=1_000_000, tok_s=200_000)  # without the option the jobs end in ""
    assert fn.starmap.call_args[0][0] == [("B0", 1234, 1_000_000, True, 0, "")]


def test_stage_copies_train_docs_parquet_only_when_asked(M, tmp_path):
    src = tmp_path / "vol"
    src.mkdir()
    for name in ("a-train-000000.bin", "a-train-000000.docs.parquet", "a-validation-000000.docs.parquet"):
        (src / name).write_bytes(b"1")
    M.stage(src, tmp_path / "off", ["train"])
    assert sorted(p.name for p in (tmp_path / "off").iterdir()) == ["a-train-000000.bin"]
    M.stage(src, tmp_path / "on", ["train"], train_docs=True)
    assert sorted(p.name for p in (tmp_path / "on").iterdir()) == ["a-train-000000.bin", "a-train-000000.docs.parquet"]


def test_run_arm_passes_the_staged_file_to_train_proxy(M, monkeypatch, tmp_path):
    vol, local = tmp_path / "vol", tmp_path / "local"
    (vol / "doc_weights").mkdir(parents=True)
    (vol / "doc_weights" / "d5.csv").write_text("doc_id,weight\n")
    sha8 = hashlib.sha256(b"doc_id,weight\n").hexdigest()[:8]
    monkeypatch.setattr(M, "VOL_PATH", str(vol))
    monkeypatch.setattr(M, "LOCAL", local)
    cmds, prep = [], {}
    monkeypatch.setattr(M, "_run", lambda cmd: cmds.append(cmd))
    monkeypatch.setattr(M, "_prepare", lambda w, v, train_docs=False: prep.update(train_docs=train_docs) or {})
    monkeypatch.setattr(M, "_publish", lambda *a, **k: None)
    monkeypatch.setattr(M, "volume", SimpleNamespace(reload=lambda: None, commit=lambda: None))
    monkeypatch.setattr(M.json, "loads", lambda s: {"pooled": {"bpb": 1.0}})
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: "x")
    r = M.run_arm("B0", 1234, 1000, True, 0, "d5.csv")
    train = cmds[0]
    assert train[train.index("--doc-weights") + 1] == str(local / "doc_weights" / "d5.csv") and (local / "doc_weights" / "d5.csv").exists()
    assert prep["train_docs"] is True and r["arm"] == f"B0+d5-{sha8}"
    assert str(local / "out" / f"B0+d5-{sha8}" / "s1234") in train
    cmds.clear()
    M.run_arm("B0", 1234, 1000, True, 0)
    assert "--doc-weights" not in cmds[0] and prep["train_docs"] is False


def test_label_and_manifest_arm_agree_and_a_changed_file_is_another_arm(M, tmp_path):
    import common
    f = tmp_path / "d5.csv"
    f.write_text("doc_id,weight\na,0\n")
    sha = common.sha256_file(f)
    assert M.doc_weights_label("B0", "d5.csv", sha) == common.doc_weights_arm("B0", f, sha) == f"B0+d5-{sha[:8]}"
    assert M._sha256_of_file(f) == sha == M._sha256_of_chunks([b"doc_id,weight\n", b"a,0\n"])
    f.write_text("doc_id,weight\na,0.5\n")  # same name, new content
    assert M.doc_weights_label("B0", "d5.csv", common.sha256_file(f)) != M.doc_weights_label("B0", "d5.csv", sha)


def test_a_changed_file_of_the_same_name_does_not_reuse_the_old_results(M, monkeypatch, capsys):
    """The skip looks in the folder of the file's hash: runs finished under the old content are not found."""
    old, new = "11" * 32, "22" * 32
    done = {M.doc_weights_label("B0", "d5.csv", old) + "/s1234"}
    full = {"run_manifest.json", "eval/h1_summary.json", "eval/h2_summary.json"}
    monkeypatch.setattr(M, "_volume_run_files", lambda arm, seed: full if f"{arm}/s{seed}" in done else set())
    fn = fake_fn([{"arm": "x", "seed": 1234, "h1_bpb": 1.0}])
    fn.starmap = MagicMock(side_effect=fn.starmap)
    monkeypatch.setattr(M, "run_arm", fn)
    monkeypatch.setattr(M, "_volume_doc_weights_sha", lambda name: old)
    M.main(arms="B0", seeds="1234", tokens=1_000_000, tok_s=200_000, doc_weights="d5.csv")  # unchanged file: finished, skipped
    assert not fn.starmap.called and "B0+d5-11111111 s1234" in capsys.readouterr().out
    monkeypatch.setattr(M, "_volume_doc_weights_sha", lambda name: new)  # re-uploaded under the same name
    M.main(arms="B0", seeds="1234", tokens=1_000_000, tok_s=200_000, doc_weights="d5.csv")
    assert fn.starmap.call_args[0][0] == [("B0", 1234, 1_000_000, True, 0, "d5.csv")]


def test_upload_doc_weights_refuses_to_overwrite_a_different_file(M, monkeypatch, tmp_path, capsys):
    f = tmp_path / "d5.csv"
    f.write_text("doc_id,weight\na,0\n")
    local = M._sha256_of_file(f)
    puts = []
    batch = MagicMock()
    batch.__enter__.return_value.put_file = lambda src, dst: puts.append((src, dst))
    monkeypatch.setattr(M, "volume", SimpleNamespace(batch_upload=lambda force=False: batch))
    monkeypatch.setattr(M, "_volume_doc_weights_sha", lambda name: "33" * 32)  # a different file of that name is on the Volume
    with pytest.raises(SystemExit, match="REFUSED.*different content"):
        M.upload_doc_weights(str(f))
    assert not puts
    M.upload_doc_weights(str(f), force=True)
    assert puts == [(str(f), "/doc_weights/d5.csv")] and "--force: overwriting" in capsys.readouterr().out
    puts.clear()
    monkeypatch.setattr(M, "_volume_doc_weights_sha", lambda name: local)  # the same content: nothing to do
    M.upload_doc_weights(str(f))
    assert not puts and "already on the Volume" in capsys.readouterr().out
    monkeypatch.setattr(M, "_volume_doc_weights_sha", lambda name: None)  # not there yet: uploaded
    M.upload_doc_weights(str(f))
    assert puts == [(str(f), "/doc_weights/d5.csv")]


def test_volume_doc_weights_sha_reads_the_volume_and_does_not_hide_errors(M, monkeypatch):
    entry = SimpleNamespace(path="doc_weights/d5.csv")
    vol = SimpleNamespace(listdir=lambda p: [entry], read_file=lambda p: iter([b"doc_id,weight\n", b"a,0\n"]))
    monkeypatch.setattr(M, "volume", vol)
    assert M._volume_doc_weights_sha("d5.csv") == hashlib.sha256(b"doc_id,weight\na,0\n").hexdigest()
    assert M._volume_doc_weights_sha("other.csv") is None

    def missing(p):
        raise FileNotFoundError(p)
    monkeypatch.setattr(M, "volume", SimpleNamespace(listdir=missing))
    assert M._volume_doc_weights_sha("d5.csv") is None  # no /doc_weights folder yet

    def broken(p):
        raise RuntimeError("network")
    monkeypatch.setattr(M, "volume", SimpleNamespace(listdir=broken))
    with pytest.raises(RuntimeError, match="network"):
        M._volume_doc_weights_sha("d5.csv")


def test_failed_list_names_the_doc_weights_label(M, monkeypatch, capsys):
    monkeypatch.setattr(M, "_volume_doc_weights_sha", lambda name: SHA)
    monkeypatch.setattr(M, "_volume_run_files", lambda arm, seed: set())
    monkeypatch.setattr(M, "run_arm", fake_fn([RuntimeError("OOM")]))
    with pytest.raises(SystemExit):
        M.main(arms="B0", seeds="1234", tokens=1_000_000, tok_s=200_000, doc_weights="d5.csv")
    out = capsys.readouterr().out
    assert "FAILED B0+d5-ab12cd34 seed 1234" in out and "failed: [('B0+d5-ab12cd34', 1234)]" in out
