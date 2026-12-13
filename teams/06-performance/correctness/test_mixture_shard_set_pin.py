"""#1928: the stage config can pin the release's shard list, so a run started before every part is committed is refused.

A synced store is read through its done markers: every committed part, nothing else (V2-LD-004). Without a pin, a run
started while some parts of the release are still uploading trains on the parts that are there: a pack with half its
parts gets half its weight, and reaches its cap after half its tokens. The next restart, after the last parts commit,
sees another shard list and is refused, but by then the run has trained on the partial set.

`shards.shard_list_sha256` (optional) pins the shard list (the loader's `manifest`, the same value as Data A's
leak_summary.json `sets.train.shard_list_sha256`). The loader refuses at start when the committed shards give another.
Without the key nothing changes. CPU only, no download.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from dataio.mixture import loader as ml
from dataio.mixture.shards import manifest_sha256, read_shards
from test_mixture_loader import DICT_SHA256, EOS_ID, P1536_SHA256, Corpus

PARTS = {"part-a": "000000", "part-b": "000001"}     # part -> shard number it holds (every pack has shards 0 and 1)
ATTEMPT = "aaaaaaaaaaaa-000"


def release(tmp_path):
    """A corpus split into two parts of a synced store: (corpus, store). No part is committed yet."""
    c = Corpus(tmp_path / "corpus")
    store = tmp_path / "store"
    (store / "done").mkdir(parents=True)
    for part, num in PARTS.items():
        folder = store / "out" / part / ATTEMPT
        folder.mkdir(parents=True)
        for p in sorted(c.root.glob(f"*-train-{num}.*")):
            shutil.move(str(p), folder / p.name)
    return c, store


def commit(store, part):
    """Write the part's done marker, as Team 1's store does when the part's upload is complete."""
    folder = store / "out" / part / ATTEMPT
    outs = [{"key": f"out/{part}/{ATTEMPT}/{p.name}", "bytes": p.stat().st_size,
             "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(folder.iterdir()) if p.is_file()]
    (store / "done" / f"{part}.json").write_text(json.dumps({"part": part, "outputs": outs}))


def full_list(store):
    """The release's shard list, as Data A would publish it once every part is committed."""
    marker = {p: (store / "done" / f"{p}.json").exists() for p in PARTS}
    for part in PARTS:
        commit(store, part)
    pin = manifest_sha256(read_shards(store, P1536_SHA256, EOS_ID, dictionary_sha256=DICT_SHA256))
    for part, had in marker.items():
        if not had:
            (store / "done" / f"{part}.json").unlink()
    return pin


def config(c, store, pin=None):
    cfg = c.config(rows=4, seq_len=64)
    cfg["shards"]["roots"] = [str(store)]
    if pin is not None:
        cfg["shards"]["shard_list_sha256"] = pin
    return cfg


def test_a_run_started_before_the_last_part_is_committed_is_refused(tmp_path):
    c, store = release(tmp_path)
    pin = full_list(store)
    commit(store, "part-a")                          # part-b is still uploading
    with pytest.raises(ValueError, match="shards.shard_list_sha256 pins") as e:
        ml.MixtureLoader(config(c, store, pin))
    assert pin in str(e.value) and "is not committed yet" in str(e.value)


def test_without_the_pin_the_partial_set_still_loads(tmp_path):
    """Today's behaviour, kept for configs that do not pin: the loader reads the committed half."""
    c, store = release(tmp_path)
    pin = full_list(store)
    commit(store, "part-a")
    loader = ml.MixtureLoader(config(c, store))
    assert loader.manifest != pin
    assert {s.split("-train-")[1] for t in loader.tables.values() for s in (x.shard_id for x in t.shards)} == {"000000"}


def test_once_every_part_is_committed_the_pinned_run_starts(tmp_path):
    c, store = release(tmp_path)
    pin = full_list(store)
    for part in PARTS:
        commit(store, part)
    loader = ml.MixtureLoader(config(c, store, pin))
    assert loader.manifest == pin
    assert loader.next().shape[0] == 4


def test_a_store_with_more_than_the_release_is_refused_too(tmp_path):
    c, store = release(tmp_path)
    commit(store, "part-a")
    pin = manifest_sha256(read_shards(store, P1536_SHA256, EOS_ID, dictionary_sha256=DICT_SHA256))
    commit(store, "part-b")                          # the roots now hold a later, larger release
    with pytest.raises(ValueError, match="shards.shard_list_sha256 pins"):
        ml.MixtureLoader(config(c, store, pin))


def test_the_pin_does_not_change_the_batches_or_the_config_hash(tmp_path):
    c = Corpus(tmp_path / "corpus")
    plain = ml.MixtureLoader(c.config(rows=4, seq_len=64))
    pinned_cfg = c.config(rows=4, seq_len=64)
    pinned_cfg["shards"]["shard_list_sha256"] = plain.manifest
    pinned = ml.MixtureLoader(pinned_cfg)
    assert pinned.config_sha256 == plain.config_sha256
    assert all(bool((pinned.next() == plain.next()).all()) for _ in range(3))


def test_an_unknown_shards_key_is_still_refused(tmp_path):
    c = Corpus(tmp_path / "corpus")
    cfg = c.config(rows=4, seq_len=64)
    cfg["shards"]["shard_list"] = "x"
    with pytest.raises(ValueError, match="unknown \\['shard_list'\\]"):
        ml.MixtureLoader(cfg)
