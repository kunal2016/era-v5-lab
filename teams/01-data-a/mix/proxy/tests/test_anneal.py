"""D7's annealing keep-list (`--anneal-keep`): held back before the switch, served alone after it, no repeats, shares unchanged, the switch
step, refusals, and nothing changed without the file."""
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

