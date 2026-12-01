"""D7's annealing keep-list (`--anneal-keep`): held back before the switch, served alone after it, no repeats, shares unchanged, the switch
step, refusals, and nothing changed without the file."""
import os
from pathlib import Path

import numpy as np
import pytest

from common import anneal_arm, anneal_from_step, discover_shards
from conftest import BOS, LANE_PACKS, write_synthetic_shards
from mixture import AnnealKeep, MixtureSampler, MixWeights, load_anneal_keep, load_doc_weights

W = {"english": 0.5, "code": 0.22, "code-adjacent": 0.05, "math": 0.08, "science": 0.07, "indic": 0.08}
KEEP = {"en-a": range(0, 300, 10), "code-a": range(0, 200, 10)}   # a tenth of two packs, by document index


def mix():
    return MixWeights("t", dict(W), None, (), "x", "x")


def keep_csv(path, keep=KEEP, extra=()):
    rows = [(f"{k}-{i}", k) for k, idx in keep.items() for i in idx] + list(extra)
    path.write_text("doc_id,pack_id\n" + "".join(f"{d},{k}\n" for d, k in rows))
    return path


def sampler(root, ak=None, from_step=None, seed=1, dw=None):
    return MixtureSampler(discover_shards(root, "train"), mix(), seed=seed, rows=4, seq_len=256, bos_id=BOS, doc_weights=dw,
                          anneal_keep=ak, anneal_from_step=from_step)


def recording(s):
    """(step, document bytes) of every document each pack serves."""
    log = {k: [] for k in s.packs}
    for k, p in s.packs.items():
        orig = p.next_doc
        p.next_doc = (lambda orig=orig, k=k: (lambda d: (log[k].append((s.step, d.astype("<u4").tobytes())), d)[1])(orig()))
    return log


def names(docs, pack):
    return {d.astype("<u4").tobytes(): f"{pack}-{i}" for i, d in enumerate(docs[pack])}


@pytest.fixture(scope="module")
def shards(tmp_path_factory):
    root = tmp_path_factory.mktemp("anneal_shards")
    return root, write_synthetic_shards(root, LANE_PACKS, "train", seed=3)


def test_held_back_before_the_switch_and_alone_after_it(shards, tmp_path):
    root, docs = shards
    s = sampler(root, load_anneal_keep(keep_csv(tmp_path / "k.csv")), from_step=28)   # a short decay the listed documents can fill
    log = recording(s)
    for _ in range(30):
        s.next_batch()
    for pack, idx in KEEP.items():
        listed = {f"{pack}-{i}" for i in idx}
        by = names(docs, pack)
        before = [by[b] for st, b in log[pack] if st < 28]
        after = [by[b] for st, b in log[pack] if st >= 28]
        assert before and after
        assert not set(before) & listed                       # held back
        assert set(after) <= listed                            # alone after the switch
        assert len(after) == len(set(after))                  # no repeat inside the annealing phase
        assert not set(before) & set(after)                    # nothing read twice across the switch


def test_a_long_decay_reads_the_listed_documents_again(shards, tmp_path):
    root, docs = shards
    s = sampler(root, load_anneal_keep(keep_csv(tmp_path / "k.csv")), from_step=25)
    log = recording(s)
    for _ in range(60):
        s.next_batch()
    by = names(docs, "en-a")
    after = [by[b] for st, b in log["en-a"] if st >= 25]
    assert set(after) == {f"en-a-{i}" for i in KEEP["en-a"]} and len(after) > len(set(after))   # only listed ones, in new epochs


def test_other_packs_and_lane_shares_unchanged(shards, tmp_path):
    root, _ = shards
    plain, ann = sampler(root), sampler(root, load_anneal_keep(keep_csv(tmp_path / "k.csv")), from_step=25)
    for lane in plain.lanes:
        assert np.allclose(plain.lanes[lane].target, ann.lanes[lane].target)  # pack targets: full token counts in both
    lp, la = recording(plain), recording(ann)
    for _ in range(60):
        plain.next_batch(), ann.next_batch()
    assert lp["sci-a"] == la["sci-a"] and lp["math-a"] == la["math-a"]       # untouched packs: same documents, same order
    for lane in plain.lanes:
        assert abs(plain.lanes[lane].delivered - ann.lanes[lane].delivered) <= 2 * 256   # lane shares as without the file


def test_the_switch_happens_at_its_step_and_is_reported(shards, tmp_path):
    root, _ = shards
    s = sampler(root, load_anneal_keep(keep_csv(tmp_path / "k.csv")), from_step=25)
    for _ in range(24):
        s.next_batch()
    assert s.anneal_switch is None and all(s.packs[k].phase == "hold" for k in KEEP)
    s.next_batch()
    assert s.anneal_switch["step"] == 25 and all(s.packs[k].phase == "anneal" for k in KEEP)
    assert set(s.anneal_switch["tokens_taken_before_switch"]) == set(s.lanes)
    summ = s.summary()["anneal"]
    assert summ["from_step"] == 25 and set(summ["tokens_served_after_switch"]) == set(KEEP)


def test_without_the_file_nothing_changes(shards):
    root, _ = shards
    a, b = sampler(root), sampler(root)
    for _ in range(30):
        x, y = a.next_batch(), b.next_batch()
        assert np.array_equal(x.targets, y.targets) and np.array_equal(x.inputs, y.inputs)
    assert "anneal" not in a.summary()


def test_with_doc_weights_too(shards, tmp_path):
    root, docs = shards
    (tmp_path / "w.csv").write_text("doc_id,weight\n" + "".join(f"en-a-{i},0\n" for i in range(1, 300, 10)))
    s = sampler(root, load_anneal_keep(keep_csv(tmp_path / "k.csv")), from_step=25, dw=load_doc_weights(tmp_path / "w.csv"))
    log = recording(s)
    for _ in range(60):
        s.next_batch()
    served = {names(docs, "en-a")[b] for _, b in log["en-a"]}
    assert not served & {f"en-a-{i}" for i in range(1, 300, 10)}     # dropped stays dropped in both phases


@pytest.mark.parametrize("bad, match", [
    ("doc_id,weight\nen-a-0,1\n", "need columns doc_id,pack_id"),
    ("doc_id,pack_id\n", "no rows"),
    ("doc_id,pack_id\nen-a-0,en-a\nen-a-0,en-a\n", "more than once"),
    ("doc_id,pack_id\n en-a-0,en-a\n", "padded"),
])
def test_the_file_is_checked(tmp_path, bad, match):
    (tmp_path / "k.csv").write_text(bad)
    with pytest.raises(ValueError, match=match):
        load_anneal_keep(tmp_path / "k.csv")


@pytest.mark.parametrize("keep, extra, match", [
    ({"en-a": range(0, 300, 10)}, [("zz-1", "zz")], "no train shards"),
    ({"ind-hi": range(0, 200, 10)}, [], "Indic"),
    ({"en-a": range(0, 300, 10)}, [("en-b-0", "en-a")], "not train documents of this pack"),
    ({"en-a": range(300)}, [], "both phases"),
])
def test_the_run_refuses(shards, tmp_path, keep, extra, match):
    root, _ = shards
    with pytest.raises(ValueError, match=match):
        sampler(root, load_anneal_keep(keep_csv(tmp_path / "k.csv", keep, extra)), from_step=25)


def test_doc_weights_must_keep_a_listed_and_an_unlisted_document(shards, tmp_path):
    """With both flags, a pack whose listed documents all have weight 0 is refused at init, not 5,000 steps later at the switch."""
    root, _ = shards
    ak = load_anneal_keep(keep_csv(tmp_path / "k.csv"))
    (tmp_path / "w0.csv").write_text("doc_id,weight\n" + "".join(f"en-a-{i},0\n" for i in KEEP["en-a"]))      # every listed en-a document dropped
    with pytest.raises(ValueError, match="weight > 0"):
        sampler(root, ak, from_step=25, dw=load_doc_weights(tmp_path / "w0.csv"))
    (tmp_path / "w1.csv").write_text("doc_id,weight\n" + "".join(f"en-a-{i},0\n" for i in range(300) if i not in set(KEEP["en-a"])))  # every unlisted one
    with pytest.raises(ValueError, match="weight > 0"):
        sampler(root, ak, from_step=25, dw=load_doc_weights(tmp_path / "w1.csv"))


def test_file_and_step_go_together(shards, tmp_path):
    root, _ = shards
    ak = load_anneal_keep(keep_csv(tmp_path / "k.csv"))
    with pytest.raises(ValueError, match="go together"):
        sampler(root, ak, None)
    with pytest.raises(ValueError, match="at least one step"):
        sampler(root, ak, 1)


def test_the_switch_is_the_first_decay_step():
    assert anneal_from_step(6103, 0.1) == 5494             # D5/D6's runs: 6,103 steps, the last 610 decay
    assert anneal_from_step(100, 0.1) == 91
    with pytest.raises(ValueError):
        anneal_from_step(100, 0.0)


def test_the_switch_matches_the_learning_rate_schedule():
    pytest.importorskip("torch.nn")
    pytest.importorskip("resource", reason="train_proxy imports resource (Linux and macOS only)")
    import train_proxy  # noqa: F401  (puts Team 5's harness on sys.path)
    from train_proxy import OPTIM
    from week2.optim import lr_scale
    for steps in (6103, 1000, 37):
        k = anneal_from_step(steps, OPTIM["decay_frac"])
        assert lr_scale(k - 1, steps, OPTIM) == 1.0 and lr_scale(k, steps, OPTIM) < 1.0


def test_arm_label():
    assert anneal_arm("B0", "/x/d7_anneal_top10.csv", "abcdef0123") == "B0+d7_anneal_top10-abcdef01"



# ---------------------------------------------------------------------------------- the queued tail of a held-phase document (B1)
LONG_PACKS = {**LANE_PACKS, "en-a": ("english", 60, 3000), "en-b": ("english", 20, 3000), "sci-a": ("science", 60, 3000)}  # documents of ~12 pieces
LONG_KEEP = {"en-a": range(0, 60, 10), "sci-a": range(0, 60, 10)}


def queued_tokens(s, named):
    return {lane: sum(len(p.tokens) for p in ls.queue if p.pack in named) for lane, ls in s.lanes.items()}


def test_the_queued_tail_of_an_unlisted_document_is_not_served_after_the_switch(tmp_path):
    """A lane in the middle of an unlisted document of an annealed pack at the switch: the untaken rest of it is dropped (and reported), so
    from the switch on only listed documents are served, apart from the pieces already taken (ready)."""
    root = tmp_path / "long"
    docs = write_synthetic_shards(root, LONG_PACKS, "train", seed=5)
    ak = load_anneal_keep(keep_csv(tmp_path / "k.csv", LONG_KEEP))
    named = set(LONG_KEEP)
    for from_step in range(14, 40):   # a switch step at which some lane has such a tail queued
        s = sampler(root, ak, from_step=from_step)
        for _ in range(from_step - 1):
            s.next_batch()
        queued = {lane: n for lane, n in queued_tokens(s, named).items() if n}
        if queued:
            break
    else:
        pytest.fail("no switch step with a queued tail in 26 tries: the synthetic shards do not exercise the case")
    ready = {id(p) for ls in s.lanes.values() for p in ls.ready}
    listed = {k: [d.astype("<u4").tobytes() for i, d in enumerate(docs[k]) if i in set(LONG_KEEP[k])] for k in named}
    delivered, orig = [], s._select

    def select(n):
        kept = orig(n)
        delivered.extend((p.pack, id(p), p.tokens.astype("<u4").tobytes()) for p in kept if p.pack in named)
        return kept
    s._select = select
    for _ in range(20):
        s.next_batch()
    late = [pack for pack, pid, b in delivered if pid not in ready and not any(b in d for d in listed[pack])]
    assert not late, f"{len(late)} piece(s) of unlisted documents of annealed packs served after the switch"
    assert s.anneal_switch["queued_tokens_dropped"] == queued                         # reported, per lane, in tokens
    assert all((ls.drawn >= 0).all() for ls in s.lanes.values())
    assert any(pid not in ready for _, pid, _ in delivered)                          # the annealed packs do serve their listed documents


def test_a_switch_with_nothing_queued_reports_nothing_dropped(shards, tmp_path):
    root, _ = shards
    s = sampler(root, load_anneal_keep(keep_csv(tmp_path / "k.csv")), from_step=25)
    for _ in range(25):
        s.next_batch()
    assert set(s.anneal_switch["queued_tokens_dropped"]) <= set(s.lanes) and all(n > 0 for n in s.anneal_switch["queued_tokens_dropped"].values())


# the real D6 shards and the real D7 keep-list (set D6_REAL_SHARDS, PROXY_TOKENIZER and D7_KEEP_LIST; the test skips without them)
REAL = Path(os.environ["D6_REAL_SHARDS"]).expanduser() if os.environ.get("D6_REAL_SHARDS") else None
REAL_KEEP = Path(os.environ["D7_KEEP_LIST"]).expanduser() if os.environ.get("D7_KEEP_LIST") else None


def test_real_shards_b0_seed_1236_serves_no_queued_tail_after_the_switch():
    """B0 seed 1236 at the real switch step (5,494): one science document of 301,369 tokens was queued, and without the drop it kept being
    served for 263 decay steps. Now the unlisted tokens served from the switch on are only the pieces already taken (about one piece per lane)."""
    if not (REAL and REAL_KEEP and REAL_KEEP.is_file()):
        pytest.skip("D6_REAL_SHARDS / D7_KEEP_LIST not set")
    from common import load_tokenizer_info
    from mixture import load_weights
    tok = load_tokenizer_info(None)
    ak, steps = load_anneal_keep(REAL_KEEP), 100_000_000 // (16 * 1024)
    from_step = anneal_from_step(steps, 0.1)
    s = MixtureSampler(discover_shards(REAL, "train", tokenizer_sha=tok.sha256), load_weights(Path(__file__).resolve().parents[2] / "weights" / "B0.yaml"),
                       seed=1236, rows=16, seq_len=1024, bos_id=tok.bos_id, eos_id=tok.eos_id, anneal_keep=ak, anneal_from_step=from_step)
    for _ in range(from_step - 1):
        s.next_batch()
    queued = queued_tokens(s, set(ak.by_pack))
    assert queued["science"] > 100_000                                     # the long document is in the lane's queue at the switch
    packs = {k: s.packs[k] for k in ak.by_pack}
    bases = {k: [(t.__array_interface__["data"][0], len(t), np.asarray(ix), int(p.cum[i])) for i, (t, ix) in enumerate(zip(p.tokens, p.idx))]
             for k, p in packs.items()}

    def doc_of(piece):          # global document index of a piece, by its address in the pack's memmaps
        a = piece.tokens.__array_interface__["data"][0]
        for base, n, ix, off in bases[piece.pack]:
            if base <= a < base + 4 * n:
                return off + int(np.searchsorted(ix, (a - base) // 4, side="right")) - 1
        raise RuntimeError("piece not in its pack")
    unlisted, orig = {}, s._select

    def select(n):
        kept = orig(n)
        for p in kept:
            if p.pack in packs and not packs[p.pack].anneal_mask[doc_of(p)]:
                unlisted[p.lane] = unlisted.get(p.lane, 0) + len(p.tokens)
        return kept
    s._select = select
    for _ in range(60):                                                    # the queued science tail would show within the first steps
        s.next_batch()
    assert all(n <= 2 * 1024 for n in unlisted.values()), unlisted         # review: at most 1,108 per lane, all at the switch step
    assert s.anneal_switch["queued_tokens_dropped"]["science"] == queued["science"]
