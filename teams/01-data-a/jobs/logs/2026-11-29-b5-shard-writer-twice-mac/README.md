# B5: the shard writer run twice on the same input (29 Nov 2026)

Narasimha Teja · GitHub: narasimhatejav · Team 1 (Data A)

Brief task B5 (Admin, 28 Nov): "Run the shard writer twice on the same input. Show byte-identical files (sha256). Report
tokens per second per core."

Machine: Apple M3 Pro, 12 cores (6 performance + 6 efficiency), 18 GB RAM, macOS. Code: main `d3fb672b`, unchanged.
Input: one train part of each of the 38 sample-v0 packs, through the pipeline: 738,139 documents, **568,766,305 p1536 tokens**.

## Old config against new config

The shard writer's default (1 writer, as on 19 Nov) against `--workers 12`, on the same input, machine and code. The runs were interleaved (old, new, old, new), and the output is byte-identical between the two configurations:

| | Old: 1 writer | New: 12 writers | Gain |
|---|---:|---:|---:|
| Wall time (mean of 2) | 602.7 s | 131.3 s | **4.59× faster (−78%)** |

The A/B ran on battery. On mains, the old config took 462.0 s and the new one 116.7 s (3.96×), from runs that weren't interleaved. Details are in [`38packs_ab_old_vs_new/`](38packs_ab_old_vs_new/).

## The B5 runs: new config, run 1 and run 2

`run_shards.py --workers 12` on the same `final/` folder, twice, on mains power ([`38packs_pair/`](38packs_pair/)):

| | **Run 1** | **Run 2** |
|---|---:|---:|
| Documents | 738,139 | 738,139 |
| Tokens | 568,766,305 | 568,766,305 |
| Wall time | 114.4 s | 119.0 s |
| **Tokens per second** | **4,970,864** | **4,779,147** |
| **Tokens per second per core** (÷ 12) | **414,239** | **398,262** |
| Busy cores (CPU s ÷ wall) | 10.53 of 12 | 10.18 of 12 |
| CPU seconds (user + sys) | 1,205 | 1,211 |
| Text throughput | 18.9 MB/s | 18.2 MB/s |
| Peak RAM (all 15 processes) | 6.41 GiB | 5.75 GiB |
| Swap growth during the run | 0 | +12 MB |

**Mean: 406K p1536 tokens per second per core, 4.87M tokens per second.**
- "Per core" divides by the 12 cores of the machine, averaged over performance and efficiency cores.
- The wall time includes start-up: imports, about 4 s for each part, since each gets a fresh process.
- `run_shards.py` verifies the folder inside the timed run.

**Byte-identical (sha256).** Run 1 against run 2 ([`38packs_pair/compare_fields.txt`](38packs_pair/compare_fields.txt)):

| Files | Byte-identical |
|---|---:|
| `.bin` (token ids) | 38 / 38 |
| `.idx.npy` (document offsets) | 38 / 38 |
| `.docs.parquet` (per-document ids and counts) | 38 / 38 |
| `.json` (shard manifests) | 38 / 38 |
| `.quality_report.json` | 38 / 38 |
| `.dump.md` | 38 / 38 |
| `cleaning_pipeline.json` | identical |
| `shards_summary.json` | differs only in each part's `seconds` and `peak_rss_mb`, which `run_shards.py` records and says vary from run to run |

- **The sha256 of every file:** `38packs_pair/run1/shards.sha256` and `run2/shards.sha256`.
- **Every write matches:** 11 writes of this input give the same 229 files, digest `48f0f34e…` ([`cross_check_38packs.txt`](cross_check_38packs.txt)). They cover the pair, the A/B, the writer sweep, and the pipeline's own shard stage.

### All 38 packs, run 1 and run 2 side by side

Each pack's own seconds and tokens/s come from `shards_summary.json`: one writer's rate. 12 packs run at the same time, so these seconds add up to more than the wall time.
- **`.bin` sha256:** the first 12 hex digits.
- **"All 6 files identical":** the `.bin`, `.idx.npy`, `.docs.parquet`, manifest, quality report and dump of the pack have the same sha256 in both runs.

The full hashes are in `38packs_pair/run1/shards.sha256` and `run2/shards.sha256`.

| Pack | Lane | Docs | Tokens | Run 1 s | Run 2 s | Run 1 tok/s | Run 2 tok/s | `.bin` sha256 | All 6 files identical |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| cadj-commits | code-adjacent | 73,550 | 33,271,497 | 67.9 | 70.2 | 490,007 | 473,953 | `8412538031b2` | ✅ yes |
| cadj-notebooks | code-adjacent | 15,482 | 37,130,664 | 67.0 | 70.2 | 554,189 | 528,927 | `26370436dca2` | ✅ yes |
| cadj-stackexchange | code-adjacent | 41,091 | 36,295,685 | 68.6 | 71.1 | 529,092 | 510,488 | `1f7564e1d16e` | ✅ yes |
| code-cpp | code | 14,147 | 23,638,895 | 42.0 | 44.5 | 562,831 | 531,211 | `a38d8a492cd6` | ✅ yes |
| code-go | code | 20,217 | 20,266,739 | 36.5 | 37.8 | 555,253 | 536,157 | `2529fbb5bb4a` | ✅ yes |
| code-java | code | 22,230 | 19,878,388 | 39.6 | 42.6 | 501,979 | 466,629 | `e4f7c02d567a` | ✅ yes |
| code-js-ts | code | 30,447 | 20,656,633 | 40.5 | 43.1 | 510,040 | 479,272 | `193025f8c678` | ✅ yes |
| code-python | code | 19,123 | 21,521,729 | 41.8 | 44.0 | 514,874 | 489,130 | `7863ddbe06e0` | ✅ yes |
| code-rust | code | 15,014 | 21,030,788 | 38.1 | 40.3 | 551,989 | 521,856 | `cb8f07870faf` | ✅ yes |
| en-dclm | english | 14,737 | 17,783,550 | 39.8 | 39.8 | 446,823 | 446,823 | `4b37580f0659` | ✅ yes |
| en-fineweb-edu | english | 17,738 | 17,675,975 | 40.4 | 40.8 | 437,524 | 433,235 | `e683e6773586` | ✅ yes |
| en-nemotroncc | english | 21,909 | 16,780,640 | 38.9 | 39.6 | 431,379 | 423,754 | `7718972f8ac2` | ✅ yes |
| en-nemotroncc-synth | english | 49,006 | 16,961,110 | 41.4 | 42.6 | 409,689 | 398,148 | `1329a10ddbb2` | ✅ yes |
| ind-bn-fw2 | indic | 10,704 | 7,127,920 | 20.8 | 22.0 | 342,688 | 323,996 | `ecf0822aca75` | ✅ yes |
| ind-bn-sangraha-v | indic | 10,111 | 8,014,527 | 22.6 | 23.4 | 354,625 | 342,501 | `9791c09805a3` | ✅ yes |
| ind-gu-fw2 | indic | 22,689 | 16,066,252 | 43.0 | 43.2 | 373,634 | 371,904 | `d10b573a08bc` | ✅ yes |
| ind-hi-fw2 | indic | 13,773 | 8,988,818 | 25.2 | 27.1 | 356,699 | 331,691 | `e64b18601f2f` | ✅ yes |
| ind-hi-hplt | indic | 8,386 | 8,090,716 | 22.7 | 23.7 | 356,419 | 341,380 | `e7e357d21bec` | ✅ yes |
| ind-hi-indiccorp | indic | 109,664 | 9,342,997 | 33.1 | 35.8 | 282,266 | 260,978 | `b7b8588cca25` | ✅ yes |
| ind-hi-sangraha-s | indic | 7,432 | 5,985,300 | 16.5 | 17.0 | 362,745 | 352,076 | `18214899338b` | ✅ yes |
| ind-hi-sangraha-v | indic | 14,463 | 9,238,621 | 26.2 | 26.7 | 352,619 | 346,016 | `879c11b1ab71` | ✅ yes |
| ind-kn-fw2 | indic | 7,735 | 4,737,714 | 15.7 | 16.7 | 301,765 | 283,695 | `7224b1014358` | ✅ yes |
| ind-kn-sangraha-s | indic | 5,185 | 5,217,346 | 14.0 | 15.1 | 372,668 | 345,520 | `41fe68ef433f` | ✅ yes |
| ind-kn-sangraha-v | indic | 8,351 | 4,760,323 | 14.9 | 15.8 | 319,485 | 301,286 | `707cb567a3cf` | ✅ yes |
| ind-ml-fw2 | indic | 18,822 | 13,560,007 | 42.3 | 43.2 | 320,568 | 313,889 | `5a13c2ebe8c5` | ✅ yes |
| ind-mr-fw2 | indic | 11,250 | 7,146,419 | 22.1 | 23.4 | 323,367 | 305,403 | `c6aa0cf3adb8` | ✅ yes |
| ind-mr-sangraha-v | indic | 12,159 | 7,255,524 | 23.1 | 24.1 | 314,092 | 301,059 | `17d9d4e7ff5d` | ✅ yes |
| ind-or-fw2 | indic | 33,683 | 15,326,730 | 43.3 | 44.2 | 353,966 | 346,759 | `0aaa8143f2ef` | ✅ yes |
| ind-sa-fw2 | indic | 5,655 | 13,938,416 | 28.7 | 30.8 | 485,659 | 452,546 | `46c7e92af641` | ✅ yes |
| ind-ta-fw2 | indic | 6,760 | 4,369,657 | 13.2 | 13.7 | 331,035 | 318,953 | `a977b1a184c7` | ✅ yes |
| ind-ta-sangraha-s | indic | 4,334 | 4,658,285 | 11.9 | 12.3 | 391,453 | 378,722 | `110d364adf3f` | ✅ yes |
| ind-ta-sangraha-v | indic | 6,795 | 4,497,005 | 12.3 | 13.1 | 365,610 | 343,283 | `418b46986e79` | ✅ yes |
| ind-te-fw2 | indic | 5,670 | 4,758,086 | 13.6 | 14.3 | 349,859 | 332,733 | `5a70a65df7d0` | ✅ yes |
| ind-te-sangraha-s | indic | 4,419 | 4,781,160 | 10.8 | 11.0 | 442,700 | 434,651 | `fbc93236d638` | ✅ yes |
| ind-te-sangraha-v | indic | 8,591 | 5,312,512 | 16.4 | 17.1 | 323,934 | 310,673 | `974bb3e4a7e3` | ✅ yes |
| math-finemath | math | 26,160 | 32,581,508 | 60.1 | 61.9 | 542,122 | 526,357 | `72ca89fa7ebf` | ✅ yes |
| math-megamath | math | 14,828 | 20,787,841 | 41.4 | 44.7 | 502,122 | 465,052 | `d5d15bc408c8` | ✅ yes |
| sci-finepdfs | science | 5,829 | 39,330,328 | 81.1 | 84.3 | 484,961 | 466,552 | `7ec07da726f7` | ✅ yes |

**38 of 38 packs: all 6 files identical in both runs, with equal docs and tokens.** Summed writer-seconds were 1,277.5 s (run 1) and 1,331.2 s (run 2), which is **445,218 and 427,258 tokens per writer-second**.

## Are these real shards?

Yes. Four independent checks on run 1 (run 2 is byte-identical):

| Check | Tool | Result |
|---|---|---|
| Files against manifests (sha256 values, sizes, token counts, format, tokenizer, F2 set, first and last doc against the final part) | `shards/verify_shards.py` | **0 problems** in run 1 and run 2 ([`38packs_pair/run1/verify.txt`](38packs_pair/run1/verify.txt)) |
| Independent shard audit, with the p1536 tokenizer, `dataset_version` `sample`, specials from `tokenizer.json`, and the shard map | `audit/check_shard.py` (#60) | **2,324 PASS, 0 FAIL, 0 NOT CHECKED** across 38 shards and the map ([`check_shard.json`](38packs_pair/run1/check_shard.json)) |
| Open each `.bin` with the **training loader**, and check token count, vocab range, and EOS 130822 exactly at every document end | Team 6's `dataio/loader.py` `open_shard` ([`b5_shard_check.py`](scripts/b5_shard_check.py)) | **38 of 38 open**, 568,766,305 tokens, EOS at every document end ([`shard_check.txt`](38packs_pair/run1/shard_check.txt)) |
| Decode 20 random documents of every shard with the frozen tokenizer, and compare with their source text in the pipeline's `final/` part | the same script | **760 of 760 decode to their exact source text** (after the tokenizer's normalizer) |

Every manifest records:
- `schema_version` `shard-v1`;
- `tokenizer_sha256` `e6b93a93…a64b` (p1536);
- `eos_token_id` 130822;
- `dataset_version` `sample`;
- `created_by` `d3fb672b`;
- `license` and `license_source` from the pack table.

## Against earlier results

| Earlier result | What it reported | B5 here | Matches? |
|---|---|---|---|
| **19 Nov rehearsal, two runs** (`2026-11-19-first-training-rehearsal-38packs/inventory-run/logs/compare_shards_two_runs.txt`) | 144 of 144 data files byte-identical. The 48 manifests differed in 7 fields (`license`, `license_source`, `capability_lane`, `dataset_version`, `created_by`, `cleaning_pipeline_sha256`, `quality_report_sha256`), because the two runs used different settings | Same input and arguments: 114 of 114 data files, and **all 7 of those fields now match** (38 of 38 manifests identical), as do the quality reports | ✅ yes, and the manifests now match too |
| **19 Nov rehearsal, shard rate** (README line 35; `resources.csv`) | 1,132,509,915 tokens; `run_shards.py` about 1,655 s with 1 writer on 32 vCPU, about 684K tokens/s | 4.87M tokens/s on 12 cores with 12 writers; 1 writer on this Mac: 1.23M | not like for like: another machine and 86 parts. The like-for-like gain is the A/B at the top |
| **#898 (B3/D2), 1% slice, Apple M4, 10 cores** | 48 shard `.bin` byte-identical between two runs. "Tokenizing 80,900–83,500 tokens per second per core": 11,987,677 tokens ÷ summed shard-writer seconds, 1 writer, `RAYON_NUM_THREADS=1`, a non-p1536 tokenizer | The same measure (tokens ÷ summed writer seconds, 1 thread per writer): **445,218 and 427,258** | same measure, very different sizes. A 1% part holds about 250K tokens, so each part's about 4 s of process start-up is most of #898's time; here a part holds about 15M. Their tokenizer isn't p1536 either |
| **#952 (B4, merged), validation shards** | `run_shards.py --split train\|validation\|all`; reruns 229 of 229 files identical; read with G9's `decode_shard.py`; production policy **`split: all`** (train and validation shards in one job) | **Train shards only** (`--split train`, the default): the 38 held-out parts are `not_sharded` | ⚠️ **not covered**: B5 doesn't test validation shards. Under `split: all`, the 38 held-out parts (14,075 docs) would add 38 validation shards |
| **#516 (Nisarg), encode rate** | `encode_batch_fast` alone: 64.96 MB/s on 14 cores; 81.11 MB/s with one process per core | The whole writer: 18.2–18.9 MB/s on 12 cores | the per-document checks, not the encode, set the rate |
| **#935 (B7), F2 rates** | 0.37–0.65M p1536 tokens/s per core for F2 | – | a different stage, not compared |
| **Sample shard** (`shards/sample/code-go-train-000000.json`) | `schema_version` `shard-v1`, `format` `brahmic_u32_v2+doc_index`, `token_dtype` uint32, EOS 130822, tokenizer `15468e66…` (C3) | The same fields, format, dtype and EOS, plus `license` and `license_source` (#966). Tokenizer: p1536 `e6b93a93…` | ✅ yes, except the tokenizer: the sample predates the switch to p1536 |

## Recommended configuration on the 19 Nov infrastructure

The 19 Nov rehearsal ran on a Runpod pod: 32 vCPU, 251 GB RAM, Ubuntu 24.04, Python 3.12. Its shard step was `run_shards.py` with 1 writer: 1,132,509,915 tokens in about 1,655 s (13:44:13 to 14:11:48 in its `resources.csv`). On the same machine, with main as of 26 Nov or later (#823 added `--workers`), change one line in the run config:

```json
"shards": {
  "tokenizer": "<G3's p1536 tokenizer.json>",
  "dataset_version": "<the release>",
  "workers": 32
}
```

Start the job with `RAYON_NUM_THREADS=1`.

| Setting | Value | Why |
|---|---|---|
| `workers` | **32** (one per vCPU) | Here, one writer per core was fastest (12 × 1 beat 6 × 2 and 8 × 1: [`38packs_sweep/`](38packs_sweep/)). One writer keeps only about 2.5 cores busy, because the per-document checks in `shard_writer.py` are single-threaded Python, so 1 writer leaves most of a 32-vCPU pod idle |
| `RAYON_NUM_THREADS` | **1**, set explicitly | `run_shards.py` sets CPUs ÷ workers itself (line 429), but it counts CPUs with `sched_getaffinity`, which in a container can return the host's CPUs. Check with `python3 -c "import os; print(len(os.sched_getaffinity(0)), os.cpu_count())"` |
| Memory | about 32 × 2 GB ≈ 64 GB at most, of 251 GB | 0.5–1.9 GB per writer here |
| Packs | 38 packs ≥ 32 writers | `run_shards.py` gives one pack per writer, biggest first, and refills as writers finish (lines 430–432). The largest pack (code-cpp, 90.5M tokens in 2 parts) runs on one writer, so it sets the shortest possible run |

**Expected: about 300–450 s instead of about 1,655 s, roughly 4–5× faster.** This is a prediction from this Mac's measurements, not a measurement on the pod. Hyperthreaded vCPUs and the largest pack make it smaller than the 12-core gain here.

**To confirm on that pod** (same `final/`, our scripts):

```bash
CORES=32 RUN_DIR=out/pipeline/<run> TOKENIZER=<p1536> B_WORKERS=32 bash b5_compare.sh       # 1 writer vs 32, twice each
CORES=32 RUN_DIR=out/pipeline/<run> TOKENIZER=<p1536> WS="16 24 32" bash b5_sweep.sh
```

If 16 writers is as fast as 32, use 16: it needs half the memory.

**Where it applies:** the corpus-v1 job config (#973) and the pass design (D2).

## How it was run

1. **Input:** 76 raw parts of tokenizer sample v0 from Cap1-packs.zip (the copy the 19 Nov rehearsal used). Each matched by sha256 against `jobs/2026-11-02-tokenizer-sample-v0-clean/tokenizer_sample_v0_manifest.json` (`7fd647c8…`), 76 of 76 ([`b5_inputs.sh`](scripts/b5_inputs.sh), [`b5_pipeline_38.json`](scripts/b5_pipeline_38.json)).
   - **Train:** one part per pack, the smaller one where a pack has two.
   - **Held-out:** all 38, which aren't sharded.
2. **The pipeline once, as setup** ([`38packs_pipeline/`](38packs_pipeline/), 31.7 min, `failed checks: none`). The shard writer only writes a part whose chain `provenance.py` can follow back to its raw part.
   - **clean:** 755,884 rows.
   - **dedup:** 1,021 groups, 1,231 removed, 0 held-out.
   - **F2:** 1,006 dropped, 0 errors.
   - **final:** 753,647 docs (739,572 train). The writer left out 1,433 train docs: 1,430 `secret`, 1 empty, 2 with a special id.
3. **The sweep** ([`b5_sweep.sh`](scripts/b5_sweep.sh)): writers 1, 6, 8, 12, to pick the setting.
4. **The B5 pair** ([`b5_run.sh`](scripts/b5_run.sh)), `WORKERS=12`:
   ```
   RAYON_NUM_THREADS=1 /usr/bin/time -l python -I teams/01-data-a/shards/run_shards.py \
     --input out/pipeline/b5-38packs/final --manifest out/pipeline/b5-38packs/pipeline_manifest.json \
     --tokenizer inputs/b5_38/tokenizer.json --dataset-version sample --workers 12 --out <run>/shards
   ```
   then sha256 of every file, `verify_shards.py`, and the field-level comparison ([`b5_tools.py`](scripts/b5_tools.py)).
5. **The A/B** ([`b5_compare.sh`](scripts/b5_compare.sh)): old and new twice each, interleaved, `--no-verify`, with verify afterwards.

Each run folder has:
- `settings.txt`;
- `run.log`;
- `time.txt`: `/usr/bin/time -l`;
- `mem.txt`: peak of the sum over all processes;
- `swap_before.txt` and `swap_after.txt`;
- `shards.sha256`;
- `verify.txt`;
- `shards_summary.json`.

[`b5_collect.py`](scripts/b5_collect.py) copied text files only: no shard data, parquet or tokenizer. Local paths and the host name are replaced.

## Caveats

- **scipy 1.16.3 instead of the pinned 1.15.3** (the job's other 11 pins as pinned). The 1.15.3 `scipy.sparse` won't load on this macOS. It affects the pipeline's overlap stage only, not the shard step.
- **Not the full sample:** 38 train parts, not 48. **No H3:** it needs LaBSE on a GPU. **F2 with 4 workers.**
- **One Mac.** The rate on the job machine, Linux, and full-size packs (the 256 MB code parts) aren't measured here.
- **The working copy was shared** with an unrelated B6 branch during the pipeline run. Its uncommitted edits were in `dedup/` docs and tests. The dedup stage read the committed `dedup.json` (`4ad067c0…`, recorded in `pipeline_manifest.json`), and none of those files is used by the shard step.
