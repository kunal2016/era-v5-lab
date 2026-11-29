# RL code pool top-up (proposed): 1,000 verified Codeforces tasks

29 November 2026. Team 10. Laptop CPU and Docker.

**Status: proposed (TSAI `#985` proposal-only approval, 29 Nov). Not for training yet.** RL data v1 leaves out the Codeforces rows of code_contests
(`../rl-data/rebuild_v1/build_v1.py`: "hard limit: Team 9 pool confirmation open"). Using these tasks requires all four TSAI
conditions (`#985`): (1) Team 9's fingerprint check on the stored pool file reports 0 flagged; (2) Team 9 lists every code
benchmark in our eval plan built from Codeforces or `code_contests` and every problem in those sets is excluded by problem
id (`--exclude-problem-ids`); (3) broken-exponent statements (`10^5` shown as `105`) are removed by a written filter rule
(`BROKEN_EXPONENT` -> `broken_exponent`, added in `../rl-data/build_code_topup.py`, awaiting parquet rebuild to record the
exact removed count); and (4) TSAI approves the storage job request (`../jobs/2026-11-29-rl-code-topup-cf-v1.md`). No v1
file, pin or job changes here.

**Note on current manifest (`5f0b9aa2...`):** The counts and SHA-256 hashes below were generated before `BROKEN_EXPONENT` and
`--exclude-problem-ids` were added to `build_code_topup.py`; rebuild from the 39 parquets after Team 9 supplies the
benchmark problem-ID exclusion list so the manifest records the final `broken_exponent` and `excluded_benchmark_id` counts.

## Why

| | Tasks |
|---|---:|
| v1 code training pool file (#564) | 3,251 |
| Trained pool after the 66-id free-reward list (`../jobs/2026-11-19-g10-rl-dryrun1.md`, amendment of 23 Nov) | 3,199 |
| ...of which can score (14 have an expected output over 65,536 characters, `../jobs/2026-11-17-dt-then-rl-code.md`) | 3,185 |
| Minimum in Team 10's request (`../docs/data_request_teams1_2_v1.md`, section 3, row 1) | 3,500 |
| Trained pool with this top-up, if approved | 4,199 (4,185 can score) |

## Result

| Step (`../rl-data/build_code_topup.py`) | Tasks |
|---|---:|
| Codeforces rows in the 39 pinned code_contests train files | 7,819 |
| Accepted by the v1 record builder (stdin/stdout, with a statement, 3 tests or more) | 7,631 |
| After the screen (below) | 2,313 |
| After removing copies of non-Codeforces rows (3) | 2,310 |
| After Team 9's decontamination, full set v2 (296 flagged, 0 canary) | 2,014 |
| Checked in Docker, easiest rating first | 1,033 |
| **Kept** (19 with disagreeing references, 11 wrong answer, 2 error, 1 timeout) | **1,000** |

The other 981 clean candidates were not run.

Flagged documents by benchmark (one document can count for more than one): Codeforces 269, LiveCodeBench 153, HLE 11,
GAIA 1.

### Screen removals (first matching rule)

| Reason | Rows |
|---|---:|
| Wording that allows several right answers, or the word "any" where the output or a note is described | 1,559 |
| No Python 3 solution in the source | 1,525 |
| Picture in the problem text before the examples | 1,481 |
| Same statement or same tests as an earlier candidate | 269 |
| Interactive | 109 |
| An expected output over 65,536 characters, or all outputs empty | 91 |
| Damaged formula: `109 + 7` where the problem means 10^9 + 7 | 82 |
| Needs a numeric tolerance | 57 |
| In the 2% SFT held-out split by the pack's rule on this statement | 41 |
| Any letter case accepted (the scorer compares exactly) | 33 |
| Excluded by id after reading (`../rl-data/code_topup_read_exclusions.txt`) | 26 |
| Statement without a description | 25 |
| Free reward: one fixed output, the shown examples plus one output, or a trivial program passes | 14 |
| Fewer than 5 tests | 6 |

The scorer compares output tokens exactly, so a task with several right answers would score a right program 0. Wording
rules alone missed such tasks. Two more checks were added: every published reference must agree (below), and a reading
pass. Read: the output descriptions of 243 candidates with constructed output (an earlier pass, among its first 1,150
clean candidates), of 235 single-value tasks chosen in a later pass whose wording did not plainly ask for one value, and
each task that entered the selection after that. The 26 excluded ids have several right answers, no real statement, or
a formula broken by a lost exponent.

## The 1,000 tasks

| Codeforces rating | 800 | 900 | 1000 | 1100 | 1200 | 1300 | 1400 | 1500 | 1600 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tasks | 184 | 109 | 118 | 111 | 127 | 121 | 107 | 118 | 5 |

8 to 20 tests per task (19,915 in all). Statement characters: median 1,541, 95th percentile 2,627, maximum 4,224. Longest
expected output: 28,913 characters. Same record format and 4 s time limit as v1; `judge` is `codeforces`.
Licence: `rl-code-code-contests` (CC-BY-4.0 tag, allowed by TSAI on 6 November; the problem sites keep their own rights).
Generator: none; problems and solutions are human-written, extra tests are programmatic mutations.

## Checks

- **References and control:** one published Python 3 solution passes twice within 2 s per test (half the limit), no other
  of the task's solutions (3 for 996 tasks) gives a wrong answer, and the empty program scores 0 with "wrong answer on a
  test". Image: `python@sha256:78387bc3881b8273120a12ebe6c1ab22b018ccc2c9adf565ae1ac9b536e184ea`.
- **Repeat:** the four steps were run twice from the start (verify: 551 s and 593 s). Both runs gave the same id list,
  task file and pool file, byte for byte.
- **Rebuild:** `build` from the parquets and the id list gave the same bytes as `verify`.
- **Decontamination of the final pool file:** 1,000 rows, 0 flagged, 0 canary.
- **Free-reward audit** (`../rl-data/free_reward_ids.py`): 0. **Statement check** (`../rl-data/statement_check.py`): 0
  flagged.
- **Overlap with v1's sources**, checked by a separate script against all 5,092 non-Codeforces rows the v1 builder accepts
  (a superset of the v1 pool and its held-out set): 0 shared ids, 0 equal statements after lower-casing, 0 tasks with 20%
  or more of their 13-word runs in one row, 0 tasks sharing 4 or more tests that are half of their tests.
- **Inside the new set:** four pairs are two versions of one problem (easy and hard, or the same task set twice).
- **Contest ids** run from 2 to 1550. Team 9's `contest_id_check.py` against every id from 1993 to 2067 (the range of
  the benchmark's contests in `teams/09-evaluation/results/decontam_rl_pool.md`): 0 tasks within 3 ids.

## DeepCoder does not fill the gap

`rl-code-deepcoder` is allowed (6 Nov), so it was tried first. `build_deepcoder.py prepare` over all 3,251 rows of the
first PrimeIntellect shard gives 1,349 candidates (Python, 20 tests or fewer). `build_code_topup.py dedup` against all
13,328 code_contests train rows ties **1,330** of them to a row (1,121 to Codeforces rows only, 201 to AtCoder rows only,
8 to other judges or to two judges) and leaves 19. The other four shards were not measured.

```bash
python rl-data/build_deepcoder.py prepare --shard SHARD --scan-rows 3251 --out W/candidates.jsonl
python rl-data/build_code_topup.py dedup --candidates W/candidates.jsonl --code-contests CC --out W/deduped.jsonl \
    --report W/dedup.json     # 17 s
```

## Rebuild

From `teams/10-post-training/`, with CC the folder of the 39 train parquets of `deepmind/code_contests@802411c3` (7.5 GB,
pins in `../rl-data/rebuild_v1/pins_v1.json`) and W a folder outside Git. Python with PyArrow; Docker for `verify`.
Times are from an 18-thread laptop with 30 GB RAM.

```bash
python rl-data/build_code_topup.py screen --code-contests CC --out W/candidates.jsonl --report W/screen.json      # 23 s
python rl-data/build_code_topup.py dedup --candidates W/candidates.jsonl --code-contests CC --skip-judge codeforces \
    --out W/deduped.jsonl --report W/dedup.json                                                                  # 11 s
python sft/decontam_run.py --set rl-code-code-contests --input W/deduped.jsonl --text-field statement \
    --out-dir W/audit                                                                                            # 17 s
G10_STDIO_RUNNER=docker G10_RL_IMAGE=python@sha256:78387bc3881b8273120a12ebe6c1ab22b018ccc2c9adf565ae1ac9b536e184ea \
python rl-data/build_code_topup.py verify --record W/audit/rl-code-code-contests.record.json --target 1000 --workers 8 \
    --screen-report W/screen.json --dedup-report W/dedup.json --out-dir W/out \
    --manifest rl-data/manifests/rl_code_topup_cf_v1.json                                                        # 10 min
# Without Docker, from the id list (15 s):
python rl-data/build_code_topup.py build --code-contests CC --ids W/out/rl-code-topup-cf-v1.ids.txt \
    --manifest rl-data/manifests/rl_code_topup_cf_v1.json --out-dir W/rebuilt
```

Last lines of `verify` and `build`:

```
checked 1033, kept 1000
{"kept": 1000, "checked": 1033, "skipped": {"references disagree": 19, "wrong answer on a test": 11, "error on a test": 2, "timeout on a test": 1}, "target": 1000, "workers": 8, "image": "python@sha256:78387bc3881b8273120a12ebe6c1ab22b018ccc2c9adf565ae1ac9b536e184ea", "max_tests": 20, "reference_time_margin": 0.5, "seconds": 592.8, "outputs": {"rl-code-topup-cf-v1.tasks.jsonl": "8d88dc6d090cca1ea1101a230ed50daacfc6b7529da09f0fdc921539ecd98cef", "rl-code-topup-cf-v1.pool.jsonl": "1adfdbc860bf68f3d2e3c899f86d30b0e71c77719074467bd9b5ec670bf26f20"}}
{"tasks": 1000, "outputs": {"rl-code-topup-cf-v1.tasks.jsonl": "8d88dc6d090cca1ea1101a230ed50daacfc6b7529da09f0fdc921539ecd98cef", "rl-code-topup-cf-v1.pool.jsonl": "1adfdbc860bf68f3d2e3c899f86d30b0e71c77719074467bd9b5ec670bf26f20"}, "ok": true}
```

Task, pool and id files stay out of Git, as for v1. `../rl-data/manifests/rl_code_topup_cf_v1.json` holds the counts, tool
hashes and the sha256 of the id list, the task file and the pool file (`{id, text}`, Team 9's format). The author holds the
id list for TSAI storage once the lead approves.

## Limits

- Codeforces is also a benchmark source. The fingerprint check finds copied runs of words, not reworded problems. The v2
  fingerprint set has no entry for HumanEval or MBPP, among others (`../rl/decontam_report.md`, section 8). A newer set
  (lab PR #909) is in review and was not used.
- The SFT held-out screen finds a problem only where the statement equals the source text. The same problem in TACO or APPS
  wording is not found. Overlap with the SFT training pack was not measured.
- The several-answers, tolerance, letter-case, picture, interactive and damaged-formula screens match wording, and most
  statements were not read in full. A task they miss could score right programs 0 or be unsolvable from its text.
- The source drops exponents (`10^5` printed as `105`). `build_code_topup.py` now includes `BROKEN_EXPONENT`
  (`broken_exponent`, catching `<= 105`, `2*105`, `-109`, `1018`, `10-6`, `231 - 1`, etc.) in addition to `LOST_MODULUS`
  (`109 + 7`), plus `--exclude-problem-ids` for Team 9's benchmark problem-ID exclusion list; the manifest above predates
  those two filters and must be rebuilt on the 39 parquets before submitting `jobs/2026-11-29-rl-code-topup-cf-v1.md`.
  3 of the 5,092 non-Codeforces rows that v1 starts from show `109 + 7` (not changed here).
- 82 tasks answer only yes or no. 56 have a picture placeholder after the examples.
- The free-reward screens do not prove that every task needs the problem to be solved.
- Pass rates on a starting model, training reward and run time on a slower machine are not measured.
- Wiring into the training job (new pool pins in `capstone/rl_job_v1.py`, held-out slice) is not done.
