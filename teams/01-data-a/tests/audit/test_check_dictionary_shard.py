"""Tests for audit/check_dictionary_shard.py on made-up shards (token ids only, no text): a dictionary shard as
shard_writer.py --dictionary writes it (#1540), and p1536 shards, which must get check_shard.py's rows unchanged. The shard
and run fixtures are test_check_shard.py's.

    python -m pytest teams/01-data-a/tests/audit -q
"""
import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

TEAM = Path(__file__).resolve().parents[2]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cds = _load("check_dictionary_shard", TEAM / "audit" / "check_dictionary_shard.py")
fx = _load("_check_shard_fixtures", Path(__file__).with_name("test_check_shard.py"))  # write_shard, make_run, set_header_slots
cs, SID, by_status = cds.cs, fx.SID, fx.by_status
_ts = importlib.util.spec_from_file_location("tokenize_stage", TEAM / "pipeline" / "tokenize_stage.py")
tokenize_stage = sys.modules.setdefault("tokenize_stage", importlib.util.module_from_spec(_ts))  # its dataclass needs it there
if not hasattr(tokenize_stage, "manifest_digest"):
    _ts.loader.exec_module(tokenize_stage)  # the writer's side: its manifest_digest seals the test dictionary

P1536_FILE = TEAM.parent / "03-tokenizer" / "release" / "tokenizer.json"  # G3's frozen p1536: the dictionary's tokenizer_p1536.json
EOS, LOW_SPECIALS = cs.EOS_ID, fx.LOW_SPECIALS
VOCAB, FORCED_START = 1_287_967, 1_131_072  # indic3: p1536 ids unchanged, units from 131,072, 12 forced rows from 1,131,072
DOCS = [[11, 131_072, FORCED_START, EOS], [VOCAB - 1, EOS], [500_000, 32, EOS]]  # ids past p1536's vocab
DICT_ROWS = (cds.PIN_ROW, cds.TOKENIZER_ROW, cds.EOS_ROW, cds.ID_ROW, "every document ends with EOS", cds.SPECIAL_ROW)
OUTSIDE = "no fields outside the template"  # dictionary_sha256 and encoder_sha256: template fields only with #2002 (task 3)


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_dictionary_shard(d, docs=DOCS, pin=cds.INDIC3_SHA256):
    """A dictionary shard as shard_writer.py --dictionary writes it: the manifest adds dictionary_sha256 and encoder_sha256,
    header slots 3-10 hold the dictionary_sha256, and tokenizer_sha256 stays the p1536 file inside the dictionary."""
    d.mkdir(parents=True, exist_ok=True)
    fx.write_shard(d, docs=docs)
    fx.set_header_slots(d, bytes.fromhex(pin))
    man = json.loads((d / f"{SID}.json").read_text())
    man.update({"dictionary_sha256": pin, "encoder_sha256": "e" * 64})
    (d / f"{SID}.json").write_text(json.dumps(man))
    return d


def write_dictionary(d, vocab=VOCAB):
    """A dictionary folder as the auditor reads it: tokenizer_p1536.json (p1536 itself) and MANIFEST.json with
    make_dictionary_manifest.py's fields, sealed by tokenize_stage.manifest_digest. The encoder tables are left out."""
    d.mkdir(parents=True)
    shutil.copyfile(P1536_FILE, d / "tokenizer_p1536.json")
    man = {"dictionary_version": "test", "vocab_size": vocab, "eos_token_id": EOS, "forced_placeholders": ["<EMAIL>"],
           "id_space": "dictionary order: 0..131071 p1536 ids unchanged, then units, then forced rows",
           "files": {"tokenizer_p1536.json": {"sha256": _sha(d / "tokenizer_p1536.json"), "bytes": P1536_FILE.stat().st_size}}}
    man["dictionary_sha256"] = tokenize_stage.manifest_digest(man)
    man["built_with_encoder_sha256"] = "e" * 64  # outside the sealed body
    (d / "MANIFEST.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    return d


@pytest.fixture(scope="module")
def dictionary(tmp_path_factory):
    """A test dictionary folder (not indic3: its MANIFEST.json is not public) and its pin."""
    if not P1536_FILE.is_file() or _sha(P1536_FILE) != cs.P1536_SHA256:
        pytest.skip("G3's frozen p1536 tokenizer.json is not in this checkout")
    d = write_dictionary(tmp_path_factory.mktemp("dictionary") / "test-dictionary")
    return d, json.loads((d / "MANIFEST.json").read_text())["dictionary_sha256"]


def statuses(rows):
    return {r["check"]: r["status"] for r in rows}


# --- p1536 shards: check_shard.py's rows, unchanged

@pytest.mark.parametrize("change", ["none", "id at vocab", "zeros in the header", "a C3 pin in the header"])
@pytest.mark.parametrize("kw", [{}, {"special_ids": LOW_SPECIALS, "expect_dataset_version": "test"},
                                {"allow_no_header_sha": True, "expect_tokenizer": cs.P1536_SHA256}])
def test_a_tokenizer_shard_gets_check_shards_rows_unchanged(tmp_path, change, kw):
    fx.write_shard(tmp_path, docs=[[11, cs.VOCAB, EOS], [36, EOS]] if change == "id at vocab" else fx.DOCS)
    if change == "zeros in the header":
        fx.set_header_slots(tmp_path, bytes(32))
    elif change == "a C3 pin in the header":
        fx.set_header_slots(tmp_path, bytes.fromhex(cs.C3_SHA256))
    assert cds.run_checks(tmp_path, SID, **kw) == cs.run_checks(tmp_path, SID, **kw)


def test_a_tokenizer_folder_gets_check_shards_output_unchanged(tmp_path, capsys):
    fx.make_run(tmp_path)
    fx.write_shard(tmp_path, docs=[[11, cs.VOCAB, EOS]], sid="code-go-train-000009")  # an unlisted shard with an id at vocab
    out = {}
    for name, mod in (("check_shard", cs), ("check_dictionary_shard", cds)):
        report = tmp_path.parent / f"{tmp_path.name}-{name}.json"
        code = mod.main([str(tmp_path), "--verbose", "--json", str(report)])
        out[name] = (code, capsys.readouterr().out, report.read_text())
    assert out["check_shard"] == out["check_dictionary_shard"]
    assert out["check_shard"][0] == 1


def test_a_tokenizer_shard_audited_with_a_dictionary_fails_the_pin(tmp_path, dictionary):
    folder, pin = dictionary
    fx.write_shard(tmp_path)
    rows = cds.run_checks(tmp_path, SID, dictionary=cds.dictionary_from(folder))
    assert rows[:-1] == cs.run_checks(tmp_path, SID)
    assert rows[-1]["check"] == cds.PIN_GIVEN and rows[-1]["observed"] == "none: a tokenizer shard"
    assert by_status(rows, cs.FAIL) == [cds.PIN_GIVEN]


def test_check_shard_fails_a_good_dictionary_shard(tmp_path):
    """Why this script exists: check_shard.py checks a dictionary shard's header, vocab and special ids against p1536."""
    write_dictionary_shard(tmp_path)
    failed = set(by_status(cs.run_checks(tmp_path, SID, special_ids=LOW_SPECIALS), cs.FAIL)) - {OUTSIDE}
    assert failed == {".bin header slots 3-10 = tokenizer_sha256", f"every id < vocab {cs.VOCAB}",
                      f"no special id >= {cs.SPECIAL_LO} inside a document"}


# --- dictionary shards

def test_a_dictionary_shard_passes_against_the_frozen_indic3_entry(tmp_path):
    write_dictionary_shard(tmp_path)
    rows = cds.run_checks(tmp_path, SID, special_ids=LOW_SPECIALS, expect_dataset_version="test")
    assert set(by_status(rows, cs.FAIL)) <= {OUTSIDE} and by_status(rows, cs.NOT_CHECKED) == []
    assert set(DICT_ROWS) | {cds.PIN_FROZEN} <= set(by_status(rows, cs.PASS))
    assert not set(statuses(rows)) & (cds.P1536_ROWS - {cds.EOS_ROW, "every document ends with EOS"})
    assert not [r for r in rows if r["check"].startswith("none of the ")]  # check_shard.py's row for LOW_SPECIALS
    seen = {r["check"]: (r["expected"], r["observed"]) for r in rows}
    assert seen[cds.ID_ROW] == (f"< {VOCAB}", str(VOCAB - 1))
    assert seen[cds.SPECIAL_ROW] == ("0 (of its 349 special ids)", "0")  # 130,725..131,071 and the two LOW_SPECIALS


def test_without_specials_from_the_ids_below_the_block_are_not_checked(tmp_path):
    write_dictionary_shard(tmp_path)
    rows = cds.run_checks(tmp_path, SID, expect_dataset_version="test")
    assert by_status(rows, cs.NOT_CHECKED) == [f"special ids below {cs.SPECIAL_LO} inside a document"]
    assert {r["check"]: r["expected"] for r in rows}[cds.SPECIAL_ROW] == "0 (of its 347 special ids)"


def test_a_dictionary_shard_passes_against_its_dictionary_folder(tmp_path, dictionary):
    folder, pin = dictionary
    write_dictionary_shard(tmp_path, pin=pin)
    rows = cds.run_checks(tmp_path, SID, expect_dataset_version="test", dictionary=cds.dictionary_from(folder))
    assert set(by_status(rows, cs.FAIL)) <= {OUTSIDE} and by_status(rows, cs.NOT_CHECKED) == []
    assert set(DICT_ROWS) | {cds.PIN_GIVEN} <= set(by_status(rows, cs.PASS))
    assert {r["check"]: r["expected"] for r in rows}[cds.SPECIAL_ROW] == "0 (of its 356 special ids)"  # p1536's, from the file


def test_the_header_must_hold_the_dictionary_sha256(tmp_path):
    write_dictionary_shard(tmp_path)
    fx.set_header_slots(tmp_path, bytes.fromhex(cs.P1536_SHA256))  # the tokenizer's pin, as a p1536 shard's header holds it
    row = {r["check"]: r for r in cds.run_checks(tmp_path, SID)}[cds.PIN_ROW]
    assert row["status"] == cs.FAIL and row["observed"].endswith("(the manifest's tokenizer_sha256)")
    fx.set_header_slots(tmp_path, bytes(32))  # zeros: the writer stamps every dictionary shard
    for allow in (False, True):
        assert statuses(cds.run_checks(tmp_path, SID, allow_no_header_sha=allow))[cds.PIN_ROW] == cs.FAIL


@pytest.mark.parametrize("docs,check", [
    ([[11, VOCAB, EOS]], cds.ID_ROW),  # past the dictionary's last row
    ([[11, EOS, 12, EOS]], cds.SPECIAL_ROW),  # the EOS inside a document
    ([[11, 130_900, EOS]], cds.SPECIAL_ROW),  # a reserved id of the block
    ([[36, 131_072, EOS]], cds.SPECIAL_ROW),  # a special id below the block (--specials-from)
    ([[11, 131_072]], "every document ends with EOS")])
def test_the_dictionarys_vocab_eos_and_special_ids_are_checked(tmp_path, docs, check):
    write_dictionary_shard(tmp_path, docs=docs)
    failed = set(by_status(cds.run_checks(tmp_path, SID, special_ids=LOW_SPECIALS), cs.FAIL))
    assert failed - {OUTSIDE} == {check}


@pytest.mark.parametrize("chunk", [1, 2, 3, 5, 1 << 22])
def test_results_do_not_depend_on_the_chunk_size(tmp_path, monkeypatch, chunk):
    write_dictionary_shard(tmp_path, docs=[[36, 131_072, EOS], [130_900, VOCAB - 1, EOS], [5, 6, 7, 99], [VOCAB + 5, EOS]])
    monkeypatch.setattr(cds, "CHUNK", chunk)
    monkeypatch.setattr(cs, "CHUNK", chunk)
    rows = {r["check"]: (r["status"], r["observed"]) for r in cds.run_checks(tmp_path, SID, special_ids=LOW_SPECIALS)}
    assert rows["every document ends with EOS"] == (cs.FAIL, "3")
    assert rows[cds.SPECIAL_ROW] == (cs.FAIL, "2")
    assert rows[cds.ID_ROW] == (cs.FAIL, str(VOCAB + 5))


def test_another_dictionary_fails_and_its_ids_are_not_checked(tmp_path):
    write_dictionary_shard(tmp_path, pin="c" * 64)
    rows = statuses(cds.run_checks(tmp_path, SID, special_ids=LOW_SPECIALS, expect_dataset_version="test"))
    assert rows[cds.PIN_FROZEN] == cs.FAIL
    assert rows[cds.PIN_ROW] == rows["every document ends with EOS"] == cs.PASS  # the manifest's pin and EOS
    assert [k for k, v in rows.items() if v == cs.NOT_CHECKED] == [cds.TOKENIZER_ROW, cds.EOS_ROW, cds.ID_ROW, cds.SPECIAL_ROW]


def test_the_dictionary_given_must_be_the_shards(tmp_path, dictionary):
    folder, pin = dictionary
    write_dictionary_shard(tmp_path)  # an indic3 shard: checked against the frozen entry, and the pin row fails
    rows = statuses(cds.run_checks(tmp_path, SID, special_ids=LOW_SPECIALS, dictionary=cds.dictionary_from(folder)))
    assert rows[cds.PIN_GIVEN] == cs.FAIL and cds.PIN_FROZEN not in rows
    assert all(rows[k] == cs.PASS for k in DICT_ROWS)


@pytest.mark.parametrize("change", ["manifest", "tokenizer", "vocab"])
def test_a_dictionary_folder_that_is_not_its_own_pin_is_refused(tmp_path, dictionary, change):
    d = write_dictionary(tmp_path / "dict")
    man = json.loads((d / "MANIFEST.json").read_text())
    if change == "manifest":  # a value changed after the manifest was sealed
        man["vocab_size"] += 1
    elif change == "vocab":  # sealed, but its EOS is outside its vocab
        man["vocab_size"] = EOS
        man["dictionary_sha256"] = tokenize_stage.manifest_digest(man)
    else:  # a tokenizer_p1536.json that is not the file MANIFEST.json lists
        (d / "tokenizer_p1536.json").write_bytes((d / "tokenizer_p1536.json").read_bytes() + b" ")
    (d / "MANIFEST.json").write_text(json.dumps(man))
    with pytest.raises(ValueError):
        cds.dictionary_from(d)
    write_dictionary_shard(tmp_path / "shard")
    with pytest.raises(SystemExit) as e:
        cds.main([str(tmp_path / "shard"), SID, "--dictionary", str(d)])
    assert e.value.code == 2


@pytest.mark.parametrize("single", [True, False])
def test_the_command_line(tmp_path, dictionary, single):
    folder, pin = dictionary
    write_dictionary_shard(tmp_path / "shards", pin=pin)
    report = tmp_path / "audit.json"
    code = cds.main([str(tmp_path / "shards"), *([SID] if single else []), "--dictionary", str(folder),
                     "--expect-dataset-version", "test", "--json", str(report)])
    result = json.loads(report.read_text())
    rows = result["checks"] if single else result["shards"][SID]["checks"]
    assert set(DICT_ROWS) | {cds.PIN_GIVEN} <= set(by_status(rows, cs.PASS)) and by_status(rows, cs.NOT_CHECKED) == []
    assert code == (1 if by_status(rows, cs.FAIL) else 0) and set(by_status(rows, cs.FAIL)) <= {OUTSIDE}


def test_if_check_shard_stops_the_dictionary_rows_still_run(tmp_path, monkeypatch):
    def stops(*a, **kw):
        raise RuntimeError("stopped")

    write_dictionary_shard(tmp_path / "dict", docs=[[11, 131_072, EOS], [130_900, EOS]])
    monkeypatch.setattr(cs, "run_checks", stops)
    rows = cds.run_checks(tmp_path / "dict", SID, special_ids=LOW_SPECIALS)
    assert rows[0] == {"check": cds.STOPPED_ROW, "status": cs.FAIL, "expected": "no error", "observed": "RuntimeError: stopped"}
    assert by_status(rows, cs.FAIL) == [cds.STOPPED_ROW, cds.SPECIAL_ROW]  # 130,900 inside a document
    assert set(statuses(rows)) == {cds.STOPPED_ROW, cds.PIN_FROZEN, *DICT_ROWS}
    fx.write_shard(tmp_path)  # a tokenizer shard: raised, as check_shard.py raises it
    with pytest.raises(RuntimeError):
        cds.run_checks(tmp_path, SID)


def test_a_streamed_dictionary_shards_record_does_not_stop_the_dictionary_rows(tmp_path):
    """A streamed part's cleaning_pipeline.json gives dedup.overlap as a string (provenance.streaming_record)."""
    write_dictionary_shard(tmp_path)
    record = json.loads((tmp_path / "cleaning_pipeline.json").read_text())
    state = "deferred to the global drop list"  # provenance.streaming_record(): "mode": "streaming", dedup deferred
    record.update({"mode": "streaming", "dedup": {"overlap": state, "dedup": state, "apply": state, "drop_list_sha256": ""}})
    (tmp_path / "cleaning_pipeline.json").write_text(json.dumps(record))
    man = json.loads((tmp_path / f"{SID}.json").read_text())
    man["cleaning_pipeline_sha256"] = _sha(tmp_path / "cleaning_pipeline.json")
    (tmp_path / f"{SID}.json").write_text(json.dumps(man))
    rows = cds.run_checks(tmp_path, SID, special_ids=LOW_SPECIALS)
    assert set(by_status(rows, cs.FAIL)) <= {OUTSIDE, cds.STOPPED_ROW}
    assert set(DICT_ROWS) | {cds.PIN_FROZEN} <= set(by_status(rows, cs.PASS))
