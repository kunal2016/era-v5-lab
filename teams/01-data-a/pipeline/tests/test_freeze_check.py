"""Tests for pipeline/freeze_check.py (D3, freeze before tokenizing): a made-up repository with a tiny tokenizer, where
every pin agrees, then one change at a time that the check must catch. No real data and no network."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import freeze_check as fc  # noqa: E402

pytest.importorskip("tokenizers")

EOS = "<|endoftext|>"
SRC = "teams/10-post-training/licences/licence_table.md@ecb9a27d (Stage 0)"
PACK = {"pack_id": "code-go", "language": "go", "script": "Latn", "domain": "code", "lane": "code",
        "license": "mit", "license_source": SRC, "licence_usable": True}


def tokenizer(path):
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    tok = Tokenizer(WordLevel({"a": 0, "b": 1, EOS: 2, "<unk>": 3}, unk_token="<unk>"))
    tok.add_special_tokens([EOS])
    tok.save(str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repo(tmp_path, **change):
    """A repository root where every pin agrees; change={...} edits one value."""
    root = tmp_path / "repo"
    tmp_path.mkdir(parents=True, exist_ok=True)
    tok = tmp_path / "tokenizer.json"
    sha = tokenizer(tok)
    v = {"writer_sha": sha, "prepare_sha": sha, "g3_sha": sha, "ke2_sha": sha, "table_sha": sha, "vocab": 4,
         "eos_id": 2, "split": '{"train": "train", "heldout": "validation"}', "slots": [{"id": 2, "token": EOS}],
         "pack": dict(PACK), "table_row": {k: PACK[k] for k in ("language", "script", "domain", "lane", "license", "license_source")}}
    v.update(change)
    files = {
        fc.PATHS["shard_writer"]: f'TOKENIZER_SHA256 = "{v["writer_sha"]}"\nVOCAB = {v["vocab"]}\n'
                                  f'EOS_ID, EOS = {v["eos_id"]}, "{EOS}"\nSHARD_SPLIT = {v["split"]}\n',
        fc.PATHS["prepare_run"]: f'TOKENIZER_SHA256 = "{v["prepare_sha"]}"\n',
        fc.PATHS["g3_sums"]: f"{v['g3_sha']}  release/tokenizer.json\n",
        fc.PATHS["g3_slots"]: json.dumps({"tokenizer_sha256": sha, "vocab_size": 4, "special_count": len(v["slots"]),
                                          "roles": {"eos": 2}, "tokens": v["slots"]}),
        fc.PATHS["g3_generation"]: json.dumps({"eos_token_id": [2]}),
        fc.PATHS["ke2_config"]: f'FROZEN_TOKENIZER_SHA256 = "{v["ke2_sha"]}"\n',
        fc.PATHS["ke2_tables"]: json.dumps({"tokenizer": {"sha256": sha, "vocab_size": 4, "special_ids": 1},
                                            "tables": {"raw_table_P32.npz": {"sha256": "t" * 64, "tokenizer_sha256": v["table_sha"]}}}),
        fc.PATHS["approved"]: json.dumps({"packs": [v["pack"]], "split_policy": {
            "heldout_output_split": "validation", "validation_fraction": 1.0, "validation_seed": 20261101}}),
        fc.PATHS["repo_pack_table"]: json.dumps({"packs": {"code-go": v["table_row"]}}),
    }
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    (root / "out").mkdir()
    return root, tok


def run(root, tok, *extra):
    out = root / "out" / "freeze.json"
    code = fc.main(["--tokenizer", str(tok), "--root", str(root), "--approved", str(root / fc.PATHS["approved"]),
                    "--out", str(out), *extra])
    return code, json.loads(out.read_text(encoding="utf-8"))


def failed(report):
    return {k for k, v in report["items"].items() if not v["passed"]}


def test_everything_agrees(tmp_path):
    code, r = run(*repo(tmp_path))
    assert code == 0 and r["passed"] and not failed(r)
    assert r["items"]["2_dictionary"]["frozen"]["units"] == 4
    assert r["items"]["2_dictionary"]["frozen"]["eos_token_id"] == 2
    assert r["items"]["5_mix"]["frozen"]["weights"].startswith("not frozen")


def test_same_inputs_same_freeze_sha(tmp_path):
    root, tok = repo(tmp_path)
    assert run(root, tok)[1]["freeze_sha256"] == run(root, tok)[1]["freeze_sha256"]


@pytest.mark.parametrize("change, item", [
    ({"writer_sha": "0" * 64}, "1_tokenizer_hash"),           # shard writer pinned to another tokenizer
    ({"ke2_sha": "0" * 64}, "1_tokenizer_hash"),              # KE2 built for another tokenizer
    ({"table_sha": "0" * 64}, "1_tokenizer_hash"),            # a KE2 byte table from another tokenizer
    ({"vocab": 5}, "2_dictionary"),                           # writer expects another vocabulary size
    ({"eos_id": 1}, "2_dictionary"),                          # writer appends another EOS
    ({"slots": [{"id": 2, "token": EOS}, {"id": 3, "token": "<x>"}]}, "2_dictionary"),  # G3's specials differ
    ({"table_row": {**{k: PACK[k] for k in ("language", "script", "domain", "license", "license_source")},
                    "lane": "web"}}, "3_pack_table_rows"),     # a lane that is not one of LANES
    ({"table_row": {**{k: PACK[k] for k in ("language", "script", "domain", "lane", "license")},
                    "license_source": None}}, "4_licence_rows"),  # licence source not settled
    ({"pack": {**PACK, "licence_usable": False}}, "4_licence_rows"),
    ({"split": '{"train": "train", "heldout": "heldout"}'}, "5_mix"),   # held-out would not become validation
])
def test_each_change_is_caught(tmp_path, change, item):
    code, r = run(*repo(tmp_path, **change))
    assert code == 1 and item in failed(r)


def test_a_change_changes_the_freeze_sha(tmp_path):
    a = run(*repo(tmp_path / "a"))[1]["freeze_sha256"]
    b = run(*repo(tmp_path / "b", pack={**PACK, "license": "apache-2.0"},
                  table_row={**{k: PACK[k] for k in ("language", "script", "domain", "lane", "license_source")},
                             "license": "apache-2.0"}))[1]["freeze_sha256"]
    assert a != b


def test_run_config_must_use_the_real_tokenizer(tmp_path):
    root, tok = repo(tmp_path)
    cfg = root / "out" / "run.json"
    cfg.write_text(json.dumps({"stages": {"shards": {"any_tokenizer": True}}}))
    code, r = run(root, tok, "--run-config", str(cfg))
    assert code == 1 and "5_mix" in failed(r)


def manifest(folder, **change):
    m = {"schema_version": "shard-v1", "shard_id": "code-go-train-000000", "dataset_version": "sample",
         "pack_id": "code-go", "language": "go", "script": "Latn", "domain": "code", "capability_lane": "code",
         "license": "mit", "license_source": SRC, "split": "train", "eos_token_id": 2}
    m.update(change)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{m['shard_id']}.json").write_text(json.dumps(m))
    (folder / "cleaning_pipeline.json").write_text(json.dumps({"not": "a manifest"}))   # skipped


def test_manifests_with_the_frozen_values_pass(tmp_path):
    root, tok = repo(tmp_path)
    shards = root / "out" / "shards"
    manifest(shards, tokenizer_sha256=hashlib.sha256(tok.read_bytes()).hexdigest())
    code, r = run(root, tok, "--manifests", str(shards))
    assert code == 0 and r["inputs"]["manifests_checked"] == 1


@pytest.mark.parametrize("change", [{"tokenizer_sha256": "0" * 64}, {"license": None}, {"capability_lane": "math"},
                                    {"dataset_version": "test"}, {"split": "heldout"}])
def test_a_manifest_off_the_freeze_fails(tmp_path, change):
    root, tok = repo(tmp_path)
    shards = root / "out" / "shards"
    manifest(shards, **{"tokenizer_sha256": hashlib.sha256(tok.read_bytes()).hexdigest(), **change})
    code, r = run(root, tok, "--manifests", str(shards))
    assert code == 1 and "proof_manifests" in failed(r)


def test_no_manifest_found_fails(tmp_path):
    root, tok = repo(tmp_path)
    (root / "out" / "empty").mkdir()
    code, r = run(root, tok, "--manifests", str(root / "out" / "empty"))
    assert code == 1 and "proof_manifests" in failed(r)


def test_out_must_be_inside_out(tmp_path):
    root, tok = repo(tmp_path)
    with pytest.raises(SystemExit, match="inside the repository's out/"):
        fc.main(["--tokenizer", str(tok), "--root", str(root), "--out", str(tmp_path / "x.json")])
