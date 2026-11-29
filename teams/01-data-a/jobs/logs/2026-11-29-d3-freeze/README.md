# D3 evidence: freeze before tokenizing (29 Nov 2026)

Evidence for `pipeline/freeze_before_tokenize_v1.md` and `pipeline/freeze_check.py`. Reports hold hashes, counts and
pinned values only, never document text.

## The gate on the corpus-v1-shaped job config

```bash
python -I teams/01-data-a/pipeline/freeze_check.py --tokenizer teams/03-tokenizer/release/tokenizer.json \
    --pack-table teams/01-data-a/jobs/logs/2026-11-29-d3-freeze/job/pack_metadata.json \
    --run-config teams/01-data-a/jobs/logs/2026-11-29-d3-freeze/job/run.json --out out/freeze/job.json
```

| File | What | Result |
|---|---|---|
| `job/run.json`, `job/pack_metadata.json` | a corpus-v1-shaped job config (shard stage: p1536, `dataset_version` corpus-v1, `split` all, fraction 1.0, seed 20261101) and the job's pack table, built from `approved_inputs.json` as `prepare_run.py` builds it | inputs |
| `job_freeze_report_1.json`, `job_run2.json`, `job_run3.json` | three runs of the gate (Linux) | PASS, byte-identical reports, `freeze_sha256` `2f1831ba…` |
| `job_main_f7a893b1.json` | the same gate on main `f7a893b1` (29 Nov, 20:50 IST) | PASS, same `freeze_sha256`, no pin changed |
| `repo_default.json` | the gate with the repository's default pack table (`shards/pack_table.json`) | FAIL item 4: its `license_source` cites the licence table at another commit (`1ee65d5c`) than `approved_inputs.json` (`ecb9a27d`); licence values equal |
| `clean_fix_1pct.json` | the gate on the 1% trial config (`jobs/2026-11-28-clean-fix-1pct/run.json`) | FAIL item 5, as it should: `any_tokenizer`, no `dataset_version` |
| `proof_committed_sample.json` | `--manifests teams/01-data-a/shards/sample` (the committed example shard) | FAIL: tokenizer C3 `15468e66…`, no licence |
| `g3_verify_release_linux.log` | G3's `release/verify_release.py` on p1536 (Linux) | PASS (its transformers check skipped there; it passes in `proof/`) |

## The sample proof (`proof/`)

Run from the repository root on Windows 11 in the project `.venv` (it needs torch), 29 Nov 11:00 IST, on the
`g1-ke2-r3` tree (`17c271fb`: main `aaa711b9` plus KE2's R3 files, which the run does not read). `proof.sh`, `run.json` and the pack table are kept exactly as they ran, from a draft folder
(`out/d3_draft/`): to rerun from the repository, put the three files in `out/d3_draft/proof/`, or replace
`out/d3_draft/pipeline/freeze_check.py` with `teams/01-data-a/pipeline/freeze_check.py` and `out/d3_draft/proof/`
with this folder in `proof.sh` and `run.json`. The input is the 1% slice of sample v0 (`pipeline/local_trial/slice_sample.py`,
seed 20261128, slice manifest `3701eeb5…`). On a Windows checkout `spec_v1_1/clean.py` has to be in LF for
`clean_job.py`'s pin check (its blob is the committed one); see the note's findings.

| File | What | Result |
|---|---|---|
| `freeze_before.json` | the gate before tokenizing | PASS, `freeze_sha256` `1b8128ff…` (differs from the job's only in `dataset_version` "sample") |
| `g3_verify_release_windows.log` | G3's check | sums match in LF form; structure, roles, 13 round trips, transformers: ok |
| `proof.log` | the whole run | pipeline 14,450 → 14,092 docs, 86 shards (48 train, 38 validation), reconcile passes (14,057 in shards, 35 `secret`); a second shard run: 517 of 517 files byte-identical; `verify_shards.py`: 0 problems |
| `freeze_manifests.json`, `freeze_manifests_again.json` | `--manifests` on both shard folders | PASS: all 86 manifests carry the frozen values, same `freeze_sha256` |
| `freeze_manifests_main_f7a893b1.json` | the same manifest check on main `f7a893b1` | PASS |
| `minhash_overlap_4w.json` | `dedup/minhash_overlap.json` with `workers` 4 (a laptop), nothing else changed | input |
