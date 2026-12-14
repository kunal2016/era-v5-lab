# T01: check_shard.py audits streamed shards (14 Dec 2026)

A streamed part's `cleaning_pipeline.json` is `provenance.streaming_record()`'s record: `"mode": "streaming"`, and a
`dedup` of `overlap`, `dedup` and `apply`, all "deferred to the global drop list" (or all "minhash_disabled" when the
cleaner config has `"minhash": false`), with an empty `drop_list_sha256`. On main, `check_shard.py` read every `dedup` as
the batch record (#56):
- line 153, `(d.get("overlap") or {}).get("code_sha256")`, raised `AttributeError: 'str' object has no attribute 'get'`, so
  no streamed shard could be audited;
- line 152 would then FAIL "dedup record has remove list, overlap and settings" on every streamed shard, because the
  record has no `remove_list_sha256`, `remove_list_rows` or `settings`.

## What changed, against main `83af1b61`

- `teams/01-data-a/audit/check_shard.py`:
  - two constants, `STREAMED_DEDUP` (the streamed record's four keys) and `STREAMED_STATES` (provenance.py's `DEFERRED`
    and `MINHASH_DISABLED`);
  - a `dedup` in a record with `"mode": "streaming"` gets one row, "streamed dedup record: all deferred, or all MinHash
    off, no drop list". It PASSes when `overlap`, `dedup` and `apply` are all one of the two states and
    `drop_list_sha256` is `""`. The batch record's two rows are not given for it;
  - a batch record keeps its two rows. An `overlap` that is not a record now counts as missing, so "dedup record has
    remove list, overlap and settings" FAILs where main raised.
- `teams/01-data-a/tests/audit/test_check_shard.py`: 8 new tests in the dedup section, with a `write_streamed` helper. Both
  states pass. Five other shapes FAIL the streamed row only: two states, an unknown state, a drop list named, no
  `apply`, an `overlap` record. A batch record with a string `overlap` FAILs without stopping. The other tests are
  unchanged.

## Runs

One laptop, CPU. Python 3.12.10, numpy 2.4.3, pyarrow 23.0.1, pytest 9.1.1.

| Run | Result | Time |
|---|---|---:|
| the 8 new tests on main's `check_shard.py`: an export of `83af1b61` with the new test file ([`before.txt`](before.txt)) | 8 failed: 7 raise the AttributeError, 1 gets the batch rows | 0.94 s |
| `test_check_shard.py` ([`run.txt`](run.txt)) | 58 passed, 1 failed (the rollover test, below) | 12.15 s |
| main's audit tests, on a checkout of `83af1b61`'s `check_shard.py` and tests ([`tests_main.txt`](tests_main.txt)) | 201 passed, 2 failed | 14.36 s |
| every audit test ([`tests.txt`](tests.txt)) | 209 passed, 2 failed (the same two) | 14.96 s |
| #2008's tests (`3693a56f`) with this `check_shard.py` ([`tests_2008.txt`](tests_2008.txt)) | 39 passed | 7.40 s |
| main's and this `check_shard.py`, alternating, twice each ([`compare_main.txt`](compare_main.txt)) | p1536 shards: the same JSON and stdout on all 85 (corpus-v1 `en-fineweb-edu-train`, 5; the 1% sample, 80). The v13 streamed part: main stops with the AttributeError; this one runs to the end | corpus-v1 4.77 to 5.00 s, both; 1% sample 0.45 to 0.51 s, both; v13 part 0.21 s (main, stopped), 0.64 to 0.65 s |
| this `check_shard.py` on the v13 streamed part ([`e2e_run.log`](e2e_run.log)) | 63 PASS, 3 FAIL, 1 NOT CHECKED; the streamed dedup row PASSes (`--verbose` prints every row) | 0.81 s |

The two tests that fail on main, with or without this change:
- `test_check_shard.py::test_a_real_rollover_run_passes`: the writer's manifests have `programming_language` and
  `translation_provenance` (PA-005), which main's template does not have. #2002 adds them.
- `test_medicine_replacement_check.py::test_the_real_report_and_the_real_sheet`: 2 changed blocks in the sheet, the test
  expects 3.

The v13 part's 3 FAILs are not the dedup record, and this change leaves them:
- "no empty or placeholder values" and "decontam_set_sha256 is F2 v2": the part is from a no-F2 run (TSAI's decision of
  4 Dec), so its `decontam_set_sha256` is `""`.
- "cleaning_pipeline clean.py is a clean.py in this checkout": the part was cleaned with `5136c82d` (cleaner v1.3), which
  is no longer a `clean.py` in this checkout.

#2002 also changes `check_shard.py` and `test_check_shard.py`. This change applies to #2002's head (`71b69c12`) without a
conflict, and `test_check_shard.py` there gives 77 passed, 1 failed. The failure is the rollover test, and only on the
two rows an export that is not a git checkout fails (`created_by`, empty values).

## Speed

- The change adds one row per shard, from the record already read. No pass over the ids changes, and the times above are
  the same within noise.
- **No Python loops over rows, documents, tokens or pairs:** yes. The new loops are over the four keys of a `dedup`
  record, and in a test over a shard's check rows.
- **Static audit** ([`grep_audit.txt`](grep_audit.txt), [`scripts/grep_audit.sh`](scripts/grep_audit.sh)), on the 44
  non-blank added lines: no host-device sync calls, no torch, no loops over tokens or experts. Every `for` is one of the loops
  above.
- **CUDA sync check:** TODO on CUDA (nothing here runs on a GPU).

## Commands

From the repository root:

    python3 -m pytest teams/01-data-a/tests/audit/test_check_shard.py -q -rfs -p no:cacheprovider
    python3 -m pytest teams/01-data-a/tests/audit -q -rfs -p no:cacheprovider
    teams/01-data-a/jobs/logs/2026-12-14-check-shard-streamed/scripts/grep_audit.sh
    teams/01-data-a/jobs/logs/2026-12-14-check-shard-streamed/scripts/compare_main.sh <main checkout> <out folder> corpus_v1=<shard folder> sample_1pct=<shard folder> v13_store=<part folder>
    python3 -I teams/01-data-a/audit/check_shard.py <v13 streamed part folder> --expect-tokenizer p1536 --specials-from teams/03-tokenizer/release/tokenizer.json --allow-no-header-sha --verbose --json <out folder>/v13.json

## Not covered

- A streamed shard from a no-F2 run still FAILs the two rows on its empty `decontam_set_sha256`. Those checks sit next to
  #2002's change, so this PR leaves them.
- The only real streamed part on disk has `dedup` deferred. "minhash_disabled" is tested on made-up records only.
- The CUDA sync check (TODO on CUDA).
