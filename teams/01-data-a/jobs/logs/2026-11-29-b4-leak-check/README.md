# B4: leak check of train shards against validation shards (29 Nov 2026)

Evidence for `shards/leak_check.py` and the pipeline's `stages.leak`: a `split: all` pipeline run of the smoke corpus that
ends with the leak check, and a planted leak that the check must find. IDs, counts and hashes only, never text.

## Input

The `smoke-corpus-v1` run's clean, overlap and dedup outputs (local, not in the repository; sample v0's 38 packs, about
100 docs per part, 6,989 cleaned docs), adopted by a new run, `smoke-corpus-v1-split-all`, which runs apply, F2, survivor
loss, the ledger, the shards with `split: all`, reconcile and the leak check. Tokenizer: G3's frozen p1536, sha256
`e6b93a93a60520d7…`; `dataset_version` `corpus-v1`. A small input for checking the stage, not for rates.

## Commands (from the repository root)

```bash
# out/b4-leak/run_split_all.json
{ "run_id": "smoke-corpus-v1-split-all", "out": "out/pipeline", "intermediates": "keep",
  "stages": { "clean":   { "mode": "adopt", "output": "out/pipeline/smoke-corpus-v1/clean" },
              "overlap": { "mode": "adopt", "output": "out/pipeline/smoke-corpus-v1/overlap" },
              "dedup":   { "mode": "adopt", "output": "out/pipeline/smoke-corpus-v1/dedup" },
              "f2": { "pool": true, "workers": 4 },
              "shards": { "tokenizer": "<p1536>/tokenizer.json", "dataset_version": "corpus-v1",
                          "pack_table": "out/smoke-corpus-v1-inputs/pack_metadata.json", "split": "all", "workers": 4 },
              "reconcile": {}, "leak": { "workers": 4 } } }

RAYON_NUM_THREADS=1 python -I teams/01-data-a/pipeline/run_pipeline.py --config out/b4-leak/run_split_all.json
R=out/pipeline/smoke-corpus-v1-split-all; T=<p1536>/tokenizer.json
# the same check by hand, 1 worker
python -I teams/01-data-a/shards/leak_check.py --train $R/shards --validation $R/shards --tokenizer $T --out <scratch>/cli-w1 --workers 1
# planted leak: <scratch>/planted-train = the run's 38 train shards plus a copy of en-dclm-validation-000000 as
# en-dclm-train-900000 (the same .bin, .idx.npy and docs.parquet; its manifest's shard_id, split and file names changed);
# <scratch>/validation = the run's 38 validation shards
python -I teams/01-data-a/shards/leak_check.py --train <scratch>/planted-train --validation <scratch>/validation --tokenizer $T --out <scratch>/planted --workers 4
```

Commit `7d154f5a` (run as `4b5f5455`, the same code before the branch was rebased onto main; `leak_stage_record.json` records that hash). AMD Ryzen 7 6800H (16 threads), Python 3.12.15, PyArrow 26.0.0, NumPy 2.5.2, tokenizers 0.23.3.

## Results

| Check | Result |
|---|---|
| The pipeline run | every stage passed, 55 of 55 checks; 76 shards (38 train, 38 validation), 1 min 29 s in all |
| `leak` stage | **0 leaks** at every level (`doc_id`, `tokens`, `h1`): 38 train shards (3,688 docs, 3,824,661 tokens) against 38 validation shards (3,266 docs, 2,974,658 tokens); it read every shard `shards_summary.json` lists; no empty H1 key, no validation doc shared by two validation shards, no hash collision; 2.8 s with 4 workers |
| `split: all` in one job | the two shard-list hashes (`train` `e38ac6e3d0566f78…`, `validation` `755d252a57e1118a…`) are those of the separate `--split train` and `--split validation` runs of the B4 validation-shard evidence (`2026-11-28-b4-validation-shards/`): the same shards, byte for byte |
| The same check by hand, 1 worker | `leaks.csv` and `leak_summary.json` byte-identical to the stage's (4 workers) |
| Planted leak (one validation shard copied in as a train shard) | **found**: 95 pairs, every one of the copied shard's 95 docs, each at `doc_id+tokens+h1`; exit code 1; `planted/leaks.csv` |
| What dedup did first | rule 0 removed 1 train doc for a held-out copy (`ind-hi-sangraha-s`, train row 82 against held-out row 19, H2, Jaccard 0.91); it is in no shard, and the held-out doc is in its validation shard. The two texts have different H1 keys, so it is a near duplicate: the check's exact levels would not have matched it, which is why near duplicates stay dedup's |
| Refusals | a folder of train shards given as `--validation` only is refused (exit code 2) before anything is read: what happened when the planted run was first given the run's own shard folder as `--validation` |

Reconcile on the same run: 6,979 kept docs, 6,954 in shards, 25 left out as `secret`.

## Files

- `leak_summary.json`: the `leak` stage's output (settings, the shard-list hash, docs and tokens of each set, per shard
  its payload sha256, the counts per level)
- `leak_stage_record.json`: the stage's record in the run's `pipeline_manifest.json` (command, counts, checks, digest),
  with the run's git commit and the list of stages run
- `planted/leak_summary.json`, `planted/leaks.csv`: the planted leak (95 rows, IDs only)

## Not in this run

- A real run: the corpus-v1 job writes `split: all` since #973; adding `"leak": {}` to its pipeline config runs the check.
- Rates: the shards here are small; the cost measured on them is decode 0.17 s and H1 key 0.43 s per million tokens on
  one core (`shards/leak_check_design.md`).
