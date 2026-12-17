# Gold harm with #1847 and #1878 together (17 Dec 2026)

Both PRs follow up [#1779](https://github.com/theschoolofai/era-v5-lab/issues/1779). #1878 moves the cleaner pin to `e74d0305`:
`DA-C7-005` keeps a short sci-finepdfs document that still has its body, and `DA-C7-004` fixes `(image-url)` links. #1847
refreshes the gold set: three sci-finepdfs documents leave it, 202 to 199 rows. Each PR's own harm run had only its own
side: #1878's ran on main's gold, and #1847's on main's cleaner or on an earlier build of #1878 (`5bd81fdd`). This folder
runs the gold harm test with both.

## Setup

| | |
|---|---|
| Code | main `f3e0b79c` + #1878 (`c09d6fb8`) + #1847 (`aead924d`). The two PRs change no file in common. #1878 is based on main `5f5e5d46`, and no Data A file has changed on main since; #1847 changes only `gold/` and its own logs folder, and neither has changed on main since its base `3d7c3f8f`. |
| Cleaner | `spec_v1_5/clean.py`, `e74d0305…` (#1878). Main's: `34b4e63e…` |
| Harm test | `harmtest/harm_test.py`, `4dcc04bf…`, unchanged |
| Gold | #1847's `sci-finepdfs_gold.csv`: 199 rows, sha256 `428b993ec1ada0d2…` (main's: 202 rows, `0aa12af6cd0a2a52…`). `math-finemath_gold.csv`: 86 rows, the same in both |
| Packs | the 500-document sample packs of the v1.5 preflight ([`input_packs.sha256`](../2026-12-07-v15-preflight/input_packs.sha256)): `sci-finepdfs.parquet` `5a3228b7…`, `math-finemath.parquet` `99aec0d9…` |

## Results

| Run | Cleaner | sci-finepdfs gold | sci-finepdfs | Log |
|---|---|---|---|---|
| **both PRs** | `e74d0305` | #1847's, 199 rows | 1 changed (`eb6ad9726f2d7ddd`, `DA-C7-004`), 0 dropped, limit 1: **PASS**. 28 of 28 rules alone pass | [`both_prs.log`](both_prs.log) |
| **both PRs**, `--rule C7` (#1878's own command) | `e74d0305` | #1847's, 199 rows | 1 changed, 0 dropped, limit 1: **PASS** | [`both_prs_rule_c7.txt`](both_prs_rule_c7.txt) |
| #1878 alone | `e74d0305` | main's, 202 rows | 4 changed (`4b958ac1f45443b5`, `920855df51f37db8`, `d0a0a41263e845f5`, `eb6ad9726f2d7ddd`), limit 2: FAIL. `DA-C7-004` alone changes 3: FAIL | [`pr1878_alone.log`](pr1878_alone.log) |
| #1847 alone | `34b4e63e` (main) | #1847's, 199 rows | 1 changed (`eb6ad9726f2d7ddd`), 1 dropped (`b6fd81dbf90b0d17`, `DA-C7-005`), limit 1: FAIL | [`pr1847_alone.log`](pr1847_alone.log) |

- **sci-finepdfs passes only with both PRs.** With #1878 alone, three of the four changed documents are the ones #1847
  takes out of the gold set. With #1847 alone, main's `DA-C7-005` drops `b6fd81dbf90b0d17`, which #1878's narrowed rule
  keeps. The one change left with both, `eb6ad9726f2d7ddd`, is a gold contradiction, recorded and not edited
  ([`specv1_3.md`](../../../spec_v1_3/sheets/specv1_3.md), Gold contradictions).
- **math-finemath is the same in all three runs, and as on main:** `clean()` changes `2d328b828fa97706` (`DA-A8-001`) and
  drops `0f119a596e8b7f63` (`DA-C9-003`), limit 1: FAIL; no rule alone fails. Both are gold contradictions in the same `specv1_3.md` row,
  and the two documents #1763 recorded when the hold on the pack was lifted.
- **Merge order:** #1847, then #1878, back to back. With only one of them on main, the sci-finepdfs gold harm fails.

## Commands

From the repository root of main with both PRs merged in, on one laptop, CPU only. `PACKS` is the folder with the two
sample packs. `gold_refresh_harm.py` is #1847's: the per-pack loop of
[`harm_v1_4_v1_5.py`](../2026-12-07-v15-preflight/harm_v1_4_v1_5.py) with the unchanged `harm_test.py`.

```bash
python3 -I -B teams/01-data-a/jobs/logs/2026-12-12-gold-refresh-1779/gold_refresh_harm.py --repo . --cleaner teams/01-data-a/spec_v1_5/clean.py --gold-dir teams/01-data-a/gold --pack math-finemath="$PACKS/math-finemath.parquet" --pack sci-finepdfs="$PACKS/sci-finepdfs.parquet" --out out/both_prs.json
python3 -I -B teams/01-data-a/harmtest/harm_test.py --pack "$PACKS/sci-finepdfs.parquet" --gold teams/01-data-a/gold/sci-finepdfs_gold.csv --rules teams/01-data-a/spec_v1_5/clean.py --rule C7 --show 5
```

The single-PR runs use the first command with main's `gold/` folder (#1878 alone) or main's `clean.py` (#1847 alone). Each
run takes about 2 s (`real`, the last lines of each log).

## Files

| File | What it is |
|---|---|
| [`both_prs.log`](both_prs.log), [`pr1878_alone.log`](pr1878_alone.log), [`pr1847_alone.log`](pr1847_alone.log) | the per-pack runs; IDs and counts only. The first line names the run |
| [`both_prs_rule_c7.txt`](both_prs_rule_c7.txt) | #1878's own harm command on both PRs |
