# R2b at 21x6, and the first-1T sizing without the duplicated part (TSAI, 5 Dec)

TSAI on G1 (5 Dec): "use 21x6 for R2b ... Open the one PR (R2b configs to 21x6, and the sizing files resized from the
run without the copy)." TSAI's review of #1487 named the constants: `IN_PAIRS`, `BAND_PAIRS`, the 3.4% and "about 14 GB"
at the first 1T.

## Why

The Linux full-sample run (#1487) found that #1339's full-sample set holds `train/ind-gu-fw2/part-00000_part1.parquet`,
a byte copy of `part-00000.parquet` (22,773 documents). Counted twice, it put 45,546 documents in exact pairs, so #1339's
3.4% of documents in a qualifying pair (47,984 of 1,432,487) was mostly the copy. Without it: 2,420 of 1,409,779
(0.17%). On the same set, 32x4 and 21x6 give the same drop list with 14x fewer candidates at 21x6, and band pairs per
document measure 0.68 at 32x4 and 0.06 at 21x6.

## What changes

| Constant (`dedup/first_1t_sizing.py`) | Before | Now |
|---|---|---|
| `IN_PAIRS`, share of documents in a qualifying pair | 0.034 (#1339, with the copy) | 0.0017 (2,420 of 1,409,779, #1487) |
| `BAND_PAIRS`, band pairs per document, upper end | 2.9 (32x4, the 5-pack code-heavy subset) | 0.31 (the same / 9.4, at 21x6; all 38 packs measure 0.06) |
| `CANDIDATES`, candidate pairs per document | 0.49 to 2.2 (32x4) | 0.035 (measured, 21x6) to 0.23 (the code-heavy subset / 9.4) |

9.4 is the smaller of the two measured 32x4-to-21x6 ratios (9.4 and 14), so the upper ends keep headroom; the code-heavy
subset was not run at 21x6.

R2b at the first 1T, all lanes (`first_1t_sizing.txt`; estimates, not measured at scale):

| | Before (#1456) | Now |
|---|---:|---:|
| Scratch disk | 45 GB | 27 GB (18.5 GB of it step 1's sha records) |
| Largest job's memory | 2.0 GB | 2.0 GB |
| dedup step's memory | 14.3 GB | 0.7 GB |
| Hours, 1 worker / 16 workers | 19 to 25 / 1.2 to 1.6 | 18 to 22 / 1.2 to 1.4 |

A larger corpus usually holds more copies than the sample, so these stay estimates; 10x the sample's share of documents
in pairs would still be about 7 GB for the dedup step.

The R2b job configs (`jobs/2026-12-05-r2b-global-dedup-sharded/`) set `bands` 21 and `rows_per_band` 6.
`r2_scale_plan.md` (measured table, stage 6, the scratch table, section 5) and `README_global_dedup.md` carry the same
figures; the earlier sizing log (`jobs/logs/2026-12-05-r2-first-1t-sizing/`) is kept as the record of #1456's numbers.

## Files

- `first_1t_sizing.txt`: the script's output on main's inputs (the input sha256 are its first lines; the same inputs
  and the same first table as #1456's log, so only the R2b table changes).
- `tests.txt`: `test_first_1t_sizing.py` (4, one new: the constants are 21x6 and without the copy) and
  `test_global_dedup_sharded.py` (9, unchanged: 21x6 equivalence included). CPU only, x86, Linux, Python 3.12.
