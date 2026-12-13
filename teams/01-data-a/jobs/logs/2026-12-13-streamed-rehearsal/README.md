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
| A: one large part | `run_second_pack.sh`, `PACK=ind-hi-fw2`, `data/hin_Deva/train/000_00000.parquet` (4,841,503,429 bytes, 2,910,000 rows), whole | **Fail**, `rc 3` after 4,236 s: the clean stage stopped at a repeated doc_id after 63 minutes (finding 5). Fixed by #1963 |
| D: encoder threads | the shards stage alone (`run_shards.py`, the production arguments) on one cleaned `en-fineweb-edu` part, 110,789,244 tokens, at 1, 2, 4, 8 and 16 threads | **Done**: see "Encoder threads" below |
| F and G: cost per lane | `bench_sign_cost.py` (#1803) on one converted part per lane, 1 encoder thread, MinHash off and on; six packs in parallel (CPU seconds, not wall) | **Done**, with a local copy of the benchmark (finding 6): see "Cost per lane" below |
| E: workers per node | 1, 4, 8, 16 workers on `math-finemath` split at 128 MB | running |
| B, C, A again | one medium part; many small parts; A with #1963 | pending |

The finish's other steps are skipped by design in these runs: R2b and the reconcile steps with MinHash off, the S3
read-back with `"s3": null`. `verify_shards.py --final` passed on every sampled part (one per pack).

## Run A by stage

From `pidstat` every 5 s (`evidence/A/stages_from_pidstat.csv`, run A's own processes only; the part conversions for F
and G overlapped its last 8 minutes on other cores):

| Process | Wall | CPU | Peak memory |
|---|---|---|---|
| worker (`stream_v1 run`): download 4.84 GB at up to 129 MB/s, then waits | 69 min (download about 1.4 min) | 14 s | 34 MB |
| part stage (`hub_to_part_v1`) | 260 s | 268 s | 1.2 GB |
| clean stage (`clean_job`), stopped at row 2,080,179 of 2,910,000 | 3,805 s | 3,815 s | 0.7 GB |

One part keeps one core busy through download, convert and clean; the other 15 are idle until the shards stage. A
node is filled by running more workers, not by one worker (run E).

## Encoder threads (run D)

| Threads | Wall | CPU (user + sys) | Cores used | Tokens/s | Speed-up |
|---|---|---|---|---|---|
| 1 | 327 s | 231 s | 0.71 | 338,000 | 1.00x |
| 2 | 277 s | 230 s | 0.83 | 400,000 | 1.18x |
| 4 | 252 s | 230 s | 0.91 | 440,000 | 1.30x |
| 8 | 240 s | 229 s | 0.95 | 461,000 | 1.36x |
| 16 | 238 s | 229 s | 0.96 | 466,000 | 1.38x |

The stage costs about 230 CPU seconds (about 483,000 tokens per CPU-second) whatever the thread count, never uses more
than one core, and peaks at 1.7 GB. Threads buy at most 1.4x, as `teams/02-data-b/pipeline/RATES.md` measured on
another machine (1.5x at 8): plan one core per worker for this stage. `evidence/D/` holds the five `time -v` reports.

## Cost per lane (runs F and G)

One converted part per lane, cleaned with MinHash off and on and then sharded at one encoder thread
(`evidence/FG/lanes.csv`; each pack's `results.json`). Core-hours per 1T tokens = (clean + shards CPU seconds) / tokens
x 10^12 / 3600; the part stage is not included (run A: about 268 CPU seconds for 2.9M rows).

| Lane | Pack | Rows in / kept | Tokens | Clean CPU s, off / on | Slowdown | Shards CPU s | Core-h per 1T, off | on | Class table |
|---|---|---|---|---|---|---|---|---|---|
| English | en-fineweb-edu | 194,748 / 193,790 | 110,789,244 | 257 / 589 | 2.3x | 232 | 1,226 | 2,058 | 2,987 |
| Indic | ind-hi-fw2 | 247,985 / 241,380 | 98,692,988 | 413 / 740 | 1.8x | 225 | 1,795 | 2,714 | 3,314 |
| math | math-finemath | 104,679 / 95,782 | 66,562,747 | 308 / 473 | 1.5x | 110 | 1,745 | 2,432 | 3,430 |
| science | sci-pes2o (validation file) | 109,624 / 109,624 | 20,460,491 | 7 / 64 | 8.9x | 56 | 852 | 1,626 | 2,876 |
| code-adjacent | cadj-commits (small part) | 20,182 / 20,182 | 4,352,426 | 3 / 11 | 3.3x | 16 | 1,220 | 1,713 | 2,092 |
| code | code-stack-v3 | 231,643 / 231,643 | 155,763,438 | 29 / 2,033 | **69.6x** | 210 | 426 | **3,999** | 1,766 |

With MinHash off (the run of record) every lane is below the class table. With MinHash on, code is the most expensive
lane, at more than twice its class-table figure: signing code (the code tokens and their MinHash) costs 70 times its
cleaning (finding 7). The six benchmarks ran side by side on separate cores; the "peak MB" in `results.json` is the
benchmark's largest child so far, not a per-stage peak (use run A's `pidstat` for memory).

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
5. **A repeated text loses a whole FineWeb-2 part.** `hub_to_part_v1.py` writes every row and sets `doc_id` from the
   text, and `clean_job.py` stops on a doc_id it has seen. In run A's file, row 2,080,179 repeats row 579,105 (one
   2,867-byte text), so the clean stage stopped after 63 minutes and the part was lost. The other three part
   converters already keep only the first copy. **Fix: #1963**; its evidence is in `../2026-12-13-hub-to-part-repeats/`.
6. **`bench_sign_cost.py` (#1803) cannot run its shards stage on main.** It rewrites the run of record's
   `cfg/clean.json` with `"workers": 1`, and `provenance.py` refuses a clean job whose config sha256 is not the run of
   record's ("the clean job ran with config 63693f3f…, not … (9694cc62…)"); the benchmark then exits with no
   `results.json`. F and G used a local copy whose MinHash-off config is the run of record's file byte for byte (with
   one part the clean job runs one process whatever `workers` says). Not fixed in the repository.
7. **Code with MinHash on costs about 70 times its cleaning** (`code-stack-v3`: 29 CPU seconds off, 2,033 on, for
   155.8M tokens); #1803 measured 8 to 12x on other code packs. If MinHash comes back, the code lane needs the faster
   signer #1803 proposes, or its own budget.

## Files

| File | What |
|---|---|
| `evidence/e2e1/stream_console.log`, `RESULT.json` | E2E-1's console output and `run_second_pack.sh`'s result (counts, wall time, the store's files) |
| `evidence/e2e2/e2e-w1.log`, `e2e-w2.log` | E2E-2's two worker logs (parts done, seconds) |
| `evidence/A/` | run A: `RESULT.json`, the worker log, the part and clean stage logs, and `stages_from_pidstat.csv` (wall, CPU and peak memory per process, from the 5-second monitor) |
| `evidence/D/D-t<threads>.time.txt` | run D: `time -v` of the shards stage at each thread count |
| `evidence/FG/lanes.csv`, `evidence/FG/<pack>/results.json` | runs F and G: the table above, and the benchmark's results per pack |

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
