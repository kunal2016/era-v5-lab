# Run report: Training Data: Indian-language and Code-adjacent Text (first draft)

**Date:** 9 Dec 2026

**Owner of this section:** Data B, with Evaluation

**Status:** empty. Data B members write each part below. Each part lists the files on `main` that its text can cite.

How to write this section (`report/report_outline.md` and `style/style_guide.md`):

- Write only about work that is done.
- Write `[number: waiting for TSAI]` in place of a number that TSAI has not approved.
- Name teams only. Do not name any person.
- Add a row to the claim table of `report/report_outline.md` for each claim, with its evidence file.
- Run `python teams/11-release/style/check_style.py <this file>` until it gives 0 errors.

The three Data B model card texts are reviewed and merged. Each one has a table that says where each statement comes
from: `teams/02-data-b/model_card/training_data.md`, `data_cleaning.md` and `licence_attribution.md`.

## Training Data: Indian-language and Code-adjacent Text

### Sources and language checks

Data B (the team for Indian-language and code-adjacent data) listed the public sources of its lanes. The
Indian-language lane draws on FineWeb-2, Sangraha, IndicCorp v2 and HPLT. The Hindi HPLT pack is not in corpus v1.
The code-adjacent lane draws on CommitPackFT, a public set of Kaggle notebooks, and Stack Exchange posts.

**The source list.** The source list has one row per pack. Each row gives the dataset, a pinned revision, the files,
the size, the licence and whether the dataset is gated. Its file lists name every file with its size. They also give
its sha256 where the source publishes one. A downloader works from these lists, and anyone can check a downloaded file
against them. Data B made the list from the dataset hosts' records and downloaded nothing to make it.

**Licences.** Data B checked each candidate Indian-language source against the lab's licence rule. The rule allows
permissive licences, CC-BY-SA with attribution, and text from gpt-oss. It leaves out non-commercial, no-derivatives
and unlicensed sources. It also leaves out text from closed models and from Llama models. Data B marked each source In
or Out, with the reason. For example, it marked XL-Sum and Samanantar Out because their licences are non-commercial.
Post-training (the team that keeps the lab's licence table) has the final say on each licence.

**Languages that corpus v1 lacked.** Corpus v1 had little or no text in some scheduled languages whose scripts the
tokenizer covers. At TSAI's request of 2 Dec 2026, Data B listed sources for these languages. Punjabi and Assamese
came first, then Nepali, Maithili, Konkani, Dogri, Bodo and Manipuri. Data B estimated their tokens from the hosts'
records and a small sample, without a download. It then asked TSAI to approve the packs in groups, by name and size.
TSAI approved the first group, the Punjabi and Assamese packs, on 6 Dec 2026 (#1223). Data B held back the
small-language packs with many Latin letters until a reader checks them. It also held back the unverified part of
Sangraha, which its makers did not check.

**Supply and caps.** Data B gave the unique tokens of each Indian language, before any repeats, from Data A's
estimates (#959). The Indian-language supply staged for corpus v1 is [number: waiting for TSAI] tokens. At the read limit
that TSAI set, this is short of the Indian-language share of a Stage 1 of [number: waiting for TSAI] tokens. Data B then set a cap for each source for the first
[number: waiting for TSAI] tokens of training. Each lane gets the share that TSAI set. Inside a lane, every source is
read the same number of times, up to the read limit. A cap does not move a shortfall to another source: the file
reports it. A source that TSAI has not approved for download gets no tokens.

**Language labels.** Some Indian languages share a script. Hindi, Marathi and Sanskrit share Devanagari, and Bengali
and Assamese share the Bengali script. A pack can then hold text in another language of its script, and a script
check cannot see it. Data B built a check with two signals that do not depend on each other. The first signal is a
language-identification model for Indian scripts. The second is a list of marker words for the languages that share a
script. A second model joined the check later. The check covers every Indian-language pack of the tokenizer sample
and the held-out documents.

Native readers then read random and flagged documents of each language. Their sheets did not show the tools' output.
Some readers used a machine to help and then checked its answers, and Data B marks their sheets so. Readers put all, or all but one, of the random documents of each language in the pack's language. The packs were as
pure as the tools said, or purer. Data B then set a rule. The check relabels a document only when both models name
the same other language. It keeps a document that is mostly Latin letters, with a tag. It never drops a document on
language alone. The training and held-out parts show the same picture. Readers also chose the marker words for
Kannada, Tamil and Malayalam. Bengali, Marathi and Gujarati had no reader in time, so the tools alone report them.

**Translated text.** The synthetic part of Sangraha is text that a model translated from English. Native readers rated
samples of it for Kannada, Tamil and Telugu on TSAI's rubric. A second reader rated some of the same documents,
to check that the readers agree. No language reached both the quality bar that Data B proposed (#216) and TSAI's
agreement bar, as of 15 Nov 2026. Hindi had no ratings. On 28 Nov 2026, TSAI ruled that the translated Sangraha packs
count inside the Indian-language share (`mix/indic_share_v2.md`, `supply/supply_v1.md`).

Evidence on `main`:

- `teams/02-data-b/supply/source_list_v1.md`: the source list of the Indic and code-adjacent lanes, with pinned
  revisions, files, sizes and licences.
- `teams/02-data-b/supply/new_langs_v1.md`: sources for the scheduled languages that corpus v1 lacked (#1223).
- `teams/02-data-b/supply/supply_v1.md`: unique tokens per Indian language.
- `teams/02-data-b/supply/caps_1t_v1.md`: the per-source caps for the first trillion tokens (#1406).
- `teams/02-data-b/indic_sources_v1.md`: new Indic sources and the licence decision for each.
- `teams/02-data-b/audit/lang_label_check.md`: the language labels of packs that share a script, with reader checks.
- `teams/02-data-b/translation/quality_v1.md` and `agreement_v1.md`: native readers rate the translated text.

### Cleaning rules and reader checks

[text: waiting for Data B]

Evidence on `main`:

- `teams/02-data-b/indic_rules/README.md` and `rules_status.md`: the Indic rules handed to Data A for cleaning spec v1,
  and the status of each medicine.
- `teams/02-data-b/filters/README.md`, `filters/medicine.md` and `filters/harm_*.md`: the Indic-aware filters, with a
  harm result for each pack on its own gold set.
- `teams/02-data-b/gold/` and `teams/02-data-b/readers.md`: the gold sets per pack and language, and the readers.
- `teams/02-data-b/audit/gate3_indic.md`: the Data B summary of the Indic shards at Gate 3.
- `teams/02-data-b/audit/day_D4_*.md`, `day_D5_*.md` and `day_D6_*.md`: the daily reader audits of the sample shards
  (#568).
- `teams/02-data-b/audit/rotation_*.md`: the rotation members' checks.
- #1590: cleaner v1.5 switched off the Data B rule `DB-C5-007`, which deleted a valid Bengali bullet list.

### Script safety

[text: waiting for Data B]

Evidence on `main`:

- `teams/02-data-b/filters/README.md`: the tests check that no filter adds or removes a ZWJ or ZWNJ, and that the
  code uses NFC only, never NFKC.
- `teams/02-data-b/indic_rules/README.md`: the kinds of harm each rule is checked for, among them a text that is no
  longer NFC.
- `teams/02-data-b/audit/rotation_ANkumar-ai.md`: a code-point check of script damage, with a reader check.
- #1409: restores the ZWJ and ZWNJ that a query service dropped from the KE2 name lists.

### Indian-language share and the romanised cap

[text: waiting for Data B]

Evidence on `main`:

- Claim table, already approved at Gate 3: "Indian-language text in its own script is 8% of every training batch."
- `teams/02-data-b/mix/indic_share_v1.md`: TSAI's decision of 16 Nov 2026 applied to the mix.
- `teams/02-data-b/mix/indic_share_v2.md` and `indic_share_v2.csv`: the split of that share across languages on
  corpus v1.
- `teams/02-data-b/romanised/romanised_policy_v1.md`: how romanised Indian-language text is measured, and TSAI's cap.
- `teams/02-data-b/romanised/eval_v2.md`: the romanised detector tested against reader labels.
- `teams/02-data-b/romanised/romanised_cap_v3.md` and `romanised_cap_corpus_v1.md`: the cap and code-mixing on the
  corpus v1 Indic shards.

### Code-adjacent text

[text: waiting for Data B]

Evidence on `main`:

- `teams/02-data-b/model_card/training_data.md`: the problems Data B found in the code-adjacent text.
- `teams/02-data-b/model_card/data_cleaning.md`: how Data B cleaned the code-adjacent text.
- `teams/02-data-b/supply/source_list_v1.md`: the code-adjacent sources.
- `teams/02-data-b/supply/non_parquet_v1.md`: the source rows that are not Parquet, with their largest file.
- `teams/02-data-b/gold/cadj-commits_gold.csv`: the gold set of the commits pack.

### Limitations

[text: waiting for Data B]

Evidence on `main`:

- `teams/02-data-b/supply/new_langs_v1.md`, section 4: the native-reader plan for the new languages.
- `teams/02-data-b/audit/no_shard_check_v1.md`: the function-word lists still need a native reader's check.
- `teams/02-data-b/quality/indic_quality_v1.md`: a proposed quality score, not a pipeline stage.

## Review record (remove before publishing)

| Part | Owner team | Source | Lead OK |
|---|---|---|---|
| Sources and language checks | Data B | `teams/02-data-b/supply/` | Data B: pending |
| Cleaning rules and reader checks | Data B | `teams/02-data-b/indic_rules/`, `filters/`, `audit/` | Data B: pending |
| Script safety | Data B | `teams/02-data-b/filters/README.md` | Data B: pending |
| Indian-language share and the romanised cap | Data B, Evaluation | `teams/02-data-b/mix/`, `romanised/` | Data B and Evaluation: pending |
| Code-adjacent text | Data B | `teams/02-data-b/model_card/` | Data B: pending |
| Limitations | Data B | `teams/02-data-b/supply/new_langs_v1.md` | Data B: pending |

- [ ] Team leads reviewed the draft text.
- [ ] Release checked the text and evidence.
- [ ] TSAI approved the text and any reported numbers.
