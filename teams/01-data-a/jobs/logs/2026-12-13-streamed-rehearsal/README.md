# T01: streamed pipeline rehearsal on one worker machine (from 13 Dec 2026)

Team 1 runs the streamed data path end to end on small packs, on one worker machine, to check that queue, stream, store
and Data A's finish steps work together on real data, and to measure the stream's cost per stage. This log records
each run, what passed, what failed, and the PR that fixes each failure. It is updated as runs finish.

## Setup

| | |
|---|---|
| Machine | one worker: 16 vCPU (x86-64), 32 GB RAM, 300 GB SSD (250 MB/s), Linux with glibc 2.39 |
| Code | upstream main `0863fad3` |
| Python | 3.12 venv, `teams/01-data-a/pipeline/requirements_worker_top1m.txt` plus `boto3` (finding 3) |
| Dictionary, encoder, byte table | TSAI's indic3 archive of 8 Dec, unpacked by hand and checked as `worker_bootstrap_top1m.sh` checks it (finding 4): encoder sha256 `f88045b1…`, the dictionary's SHA256SUMS, `dictionary_sha256` `12940dda…`, byte table pin `5e8ba010…` and its three files, and the golden ids |
| Preflight | `registry/preflight.py --role cpu-worker`: artifacts ok; ok after `boto3` |
| Store | local folder (`"s3": null` in the finish config), MinHash off (the v1.4 run of record) |

## Runs

| Run | What | Result |
|---|---|---|
| E2E-1 stream | `run_second_pack.sh`, `PACK=ind-sa-fw2` (one Hub file of 88,005,869 bytes), 1 worker, 16 encoder threads | **Pass**, exit 0 in 187 s: 21,453 rows in, 20,808 written, 35,254,762 tokens, 1 shard, 188,528 tokens/s, store 219 MB, verify: no problems |
| E2E-1 finish | `finish_data_a.py` on that store | **Fail** on main at step 1, `store_check` (finding 1). **Complete** with #1949 |
| E2E-2 stream | `make-queue --pack ind-sa-fw2 --pack ind-or-fw2 --split-bytes 134217728` (12 parts: the same file, and 11 sub-parts of a 1,373,319,465-byte file), `start_workers.sh start 2` (8 encoder threads each) | **Pass**: 12 of 12 parts done, 0 failed, 0 stage timeouts. Worker 1: 5 parts in 1,439 s; worker 2: 7 parts in 1,537 s. 1,319,641 rows in, 1,318,996 written, 455,702,308 tokens, 12 shards: about 296,000 tokens/s for the machine |
| E2E-2 finish | `finish_data_a.py` on that store | **Fail** on main at `store_check`, 12 of 12 parts (finding 1). **Complete** with #1949 |
| Measurement runs | wall, CPU, memory and disk per stage; workers per node | pending |

The finish's other steps are skipped by design in these runs: R2b and the reconcile steps with MinHash off, the S3
read-back with `"s3": null`. `verify_shards.py --final` passed on every sampled part (one per pack).

## Findings

1. **The finish's store check fails every converted or split part.** The cleaner reads the file the part stage made
   (`hub_to_part_v1.py`), so the part manifest's `raw_input.sha256` is that file's, not the queued file's
   (`f9214443…` against the queue's `4faaa641…` for the E2E-1 part). The claim names the Hub path, revision and rows,
   not the queued file's sha256. A `--split-bytes` sub-part has the same gap. **Fix: #1949**; its before-and-after
   evidence on both stores is in `../2026-12-13-store-check-claim-link/`.
2. **`pins_v1.json` cannot be the finish's `expect_pins` as it is.** `part_invariants.py --expect-pins` accepts only its
   own pin names and refuses `dictionary_sha256` and `encoder_sha256` ("unknown pin(s)"). The runs used
   `cleaner_sha256` and `tokenizer_sha256` from `pins_v1.json`, and `script_commit`; every value matched the done
   markers. The runbook leaves `$PINS` to TSAI, so this is a note for whoever writes it, not a bug.
3. **`boto3` is not in `requirements_worker_top1m.txt`**, the file `WORKER_README_top1m.md` says to install, but
   preflight's `cpu-worker` role refuses without it (`stream_v1.py: needs boto3`); `registry/env/requirements-cpu-worker.txt`
   lists it. `stream_v1.py` imports it only for an `s3://` store, so a local run works without it.
4. **`worker_bootstrap_top1m.sh` does not fit TSAI's archive of 8 Dec.** It fetches three separate files from `s3://`
   URIs and expects the dictionary in `top1m-<version>/`; the archive holds `dictionary/`, `byte_table/` and
   `supertok_enc_v2_linux_x86_64` in one tar.gz. The same checks were run by hand.

## Files

| File | What |
|---|---|
| `evidence/e2e1/stream_console.log`, `RESULT.json` | E2E-1's console output and `run_second_pack.sh`'s result (counts, wall time, the store's files) |
| `evidence/e2e2/e2e-w1.log`, `e2e-w2.log` | E2E-2's two worker logs (parts done, seconds) |

## Reproduce

From the repository root at `0863fad3`, with `DICT_DIR`, `ENCODER`, `BYTE_TABLE_DIR`, `BYTE_TABLE_SHA256`,
`DICTIONARY_SHA256`, `SCRIPT_COMMIT` and `PY` set:

```bash
# E2E-1: one pack, the supported path
RUN_ID=rh-e2e1-sa PACK=ind-sa-fw2 SOURCE_LIST=teams/02-data-b/supply/source_list_v1_files.csv \
  bash teams/02-data-b/pipeline/upload/run_second_pack.sh

# E2E-2: two packs, sub-parts, two workers
Q=out/rh/e2e2
$PY -I teams/02-data-b/pipeline/stream_v1.py make-queue --source-list teams/02-data-b/supply/source_list_v1_files.csv \
  --registry teams/02-data-b/registry/source_registry_v1.csv --lanes teams/02-data-b/supply/source_list_v1_caps_1t.csv \
  --pack ind-sa-fw2 --pack ind-or-fw2 --split-bytes 134217728 --pilot-ledger $HOME/v5bench/queue/pilot_ledger.json --out $Q/queue.jsonl
$PY -I teams/01-data-a/pipeline/verify_sample.py plan --queue $Q/queue.jsonl --out $Q/verify_sample.json
QUEUE=$Q/queue.jsonl VERIFY_SAMPLE=$Q/verify_sample.json STORE=$Q/corpus/shared WORK_ROOT=$Q/work \
  STAGES_TEMPLATE=teams/02-data-b/pipeline/stages_top1m_v14.json DATASET_VERSION=corpus-v1 \
  PILOT_LEDGER=$HOME/v5bench/queue/pilot_ledger.json PREFIX=e2e IDLE_SHUTDOWN=60 \
  bash teams/02-data-b/pipeline/start_workers.sh start 2

# each store: finish_data_a.py --config <store>/finish.json, with the store, its queue and verify_sample,
# run_of_record teams/01-data-a/jobs/2026-12-07-corpus-v1-stream-v14/run_of_record and "s3": null
```
