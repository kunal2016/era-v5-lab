# R2: global dedup sizing for the first 1T tokens

Ask (G1, Capstone Lab 6 priorities, 5 Dec): confirm global dedup production sizing.

## Result

Dedup sees each unique document once, so its size is the unique supply the run reads: the one-read caps of G1's
first-1T supply-gap analysis (#1433), 509.4 B tokens, which is **about 422 M documents** (885 M if all 1,000 B of
demand were unique). The table per lane and language is in `first_1t_sizing.txt`; `dedup/r2_scale_plan.md` section 4
sums it up.

- One global job over 422 M documents: 2.5 to 3.0 TB of signature files, about 530 GB of memory at 21x6, 16 to 20 h to
  read the signature files at the measured 43 MB/s. One worker holds 20 M documents (about 40 M after the Linux
  full-sample check).
- Fit one worker: each Indic language (largest hi, 11 M), science (9 M), code-adjacent (1.5 M).
- Do not fit, even as groups of their own: real web text (214 M, all en-fineweb-edu), real code (76 M), math (57 M).
- **So the first 1T needs the sharded global job (R2b, scale plan section 3) whatever the dedup scope.** The scope
  (all packs, per lane, per language) decides how many independent jobs there are, not whether R2b is needed.

## How the numbers are made

- Unique tokens per lane: `one_read_cap_b` in `mix/first_1t_supply_gap/lanes.csv`; Indic per language (its total
  row is not counted twice).
- Tokens per document: token-weighted over the lane's inventory packs (`sources.csv` `inventory_b`) that have a
  `tokens_per_doc` in `supply/dataset_list.csv`. Lanes without one use the supply list's packs of the matching part:
  real code (its packs are restricted rows), code-adjacent (TSAI's 1.4 B has no pack breakdown) and the synthetic lanes
  (no supply admitted, 0 documents).
- Costs per document: `r2_scale_plan.md` sections 1 and 2 (5.9 to 7.2 KB of signature files, 1.26 KB of memory at
  21x6, 43 MB/s reading).
- Estimates are raw p1536 counts before cleaning; cleaning and the first run's actual size lower them.
- Code-adjacent supply is open: #1433 uses TSAI's 1.4 B, the three packs' B1 counts give 10.96 B (the #1406
  reconciliation in G1 asks TSAI which). At 10.96 B code-adjacent is 11.6 M documents (one worker) and the total
  about 431 M (real code at 84.30 B without the 0.9 B OPC part: 75.5 M). The conclusion does not change.

## Commands

    python3 -B teams/01-data-a/dedup/first_1t_sizing.py
    python3 -B -m pytest teams/01-data-a/dedup/tests -q

Inputs and their sha256 are the first lines of `first_1t_sizing.txt`. Tests: `test_first_1t_sizing.py` (2 tests on
made-up tables). Run on a Linux VM, CPU, Python 3.10.12; `tests.txt` has the result.
