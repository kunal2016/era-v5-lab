# Data B, Lab 5: evidence list

TSAI's Lab 5 brief for Team 2 (G2, Sat 28 Nov 2026). Due Wed 2 Dec, 7:00 AM IST; 70% of the work by day 3 (Mon 30 Nov).
The Data B lead keeps this file and updates it as each pull request lands.

**Inputs until corpus v1.** TSAI's sample-v0 p1536 shards of 16 Nov: 18 Indic packs, tokenizer sha256
`e6b93a93a60520d7b1af2e9242485f443b5596a1e116b8f8798d83bbad25a64b`. ml, or, `ta-fw2` and `ta-sangraha-s` have no shard.
The corpus-v1 production run started on 29 Nov and stopped at dedup (#986). Every number marked *sample-v0* is rerun
on the corpus-v1 shards when TSAI posts them.

**Status:** *done* = merged on main · *in review* = PR open · *working* = no PR yet · *blocked* = waits for an input.

## Design tasks from TSAI

| # | Task | Owner | PR or file | Command, log or hash | TSAI's check | Status (29 Nov, 22:30 IST) |
|---|---|---|---|---|---|---|
| 0 | Language truth (a to e, d2) | Keshava (`keshavamurali`) (one check: IndicLID, GlotLID v4, stop words). Readers for (c): hi Ritesh (`riteshverma`), bn Sourav (`sourav-dhar`), kn Keshava, te Jeevan (`oddjoker91`) and Shankar, ta Srinivasan (`truesrini`) | bn marker words #1012; the `marker_vote` fix, asked on #872 | first numbers Mon 30 | the confusion tables, the per-pack purity table, the threshold file | working. No reader yet for mr, sa, ne, ml, or |
| 1 | How Indic text enters every batch (unit of the share, floor) | Shankar | `mix/share_unit_v1.md` (PR to come) | | `mix/indic_share_v1.md` | working |
| 2 | What a word costs | Rajiv (`rjvim`) | #923 | `python word_cost.py --docs 100000 --out out --ke2`, 1,277 s; `ke2_words_v1.csv` sha256 `10313459…5565` | TSAI approved #923 on 29 Nov | in review (the Data B approval is next) |
| 3 | Stop waste in the Indic path | Utkarsh (`ut101295`) | | | rows, seconds, tokens/s/core per stage on a 1% sample | working |
| 4 | Two unit types on bits per byte, 2 seeds | Jeevan (`oddjoker91`) | | | bits per byte as in #971 (`metric_v1`), on the same held-out bytes | working |
| 8 | Post-training data (Indic) for Team 10 | hi Riya (`riyaagrahari`), bn Sourav (`sourav-dhar`), te Shankar (`shankarpandala`) and Aj N (`ANkumar-ai`), the rest Shankar | #938, #970 (merged); #1004; RL templates #932 (hi F2, F4); the table for each language (PR to come) | | Team 10's `data_request_teams1_2_v1.md` §4 | partial |

## Tasks

| # | Task | Owner | PR or file | Command, log or hash | TSAI's check | Status |
|---|---|---|---|---|---|---|
| 1 | Dataset list and supply check (Indic, code-adjacent) | Shankar | `supply/supply_v1.md` (PR to come) | | Team 1's D1 (#959); TSAI: unique tokens per Indic language | working |
| 2 | `share_split.py` on the real Indic shards; the split file for Team 6 | Shankar | `mix/indic_share_v2.csv` (PR to come) | | TSAI, 28 Nov: translated `sangraha-s` inside the 8%, 0.3-point floor, label "from the corpus-v1 staged packs", sample-v0 numbers in a separate column | working; the final file waits for the corpus-v1 shards |
| 3 | Romanised cap on the full corpus | Shankar | `romanised/` (PR to come) | | 1% cap (`romanised_policy_v1.md`) | working |
| 4 | Clean rules, pack_table rows, parquet for new sources | Shankar | `supply/new_sources_v1.md` (PR to come) | | | working |
| 5 | ml, or, ta (no shard yet) | Shankar | `audit/no_shard_check_v1.md` (PR to come) | | | working. TSAI's ruling on packs with no gold set is open (asked 18 Nov) |

## Lead additions

| # | Item | Owner | PR or file | Status |
|---|---|---|---|---|
| 5 | Indic quality score | Sourav (`sourav-dhar`) | | working |
| 6 | Transliteration and code-mixing, per language | Shankar | `romanised/` (PR to come, with task 3) | working |
| 7 | Indic instruction and reasoning data, 11 languages | Shankar | with task 8 | working |

## Pending items named in the brief

| Item | Status |
|---|---|
| Marathi pack #795 | read: `fw2` #818, `sangraha-v` #868; `gate3_indic.md` updated in #1035 |
| Indic RL template OKs #781 | hi F1 and F6 signed off (`riteshverma`). hi F2 and F4: #932. te F1 and F6: Shankar writes the text (TSAI rule: written by people only) |

## For Team 4 (KE2)

| Request | PR | Status |
|---|---|---|
| R1, R2, R5 | #923 | TSAI approved |
| R4 names, R6 misspellings | te #978 (Aj N (`ANkumar-ai`)), bn #969 (Sourav (`sourav-dhar`)), hi, sa and mr #1013 (Rajiv (`rjvim`)), ta Srinivasan (`truesrini`) | mr has no Marathi reader yet: TSAI says not for training or scoring until one reads it |
