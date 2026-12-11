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

[text: waiting for Data B]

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

The checks in this section have limits. Data B records each one below, with the file that shows it.

**Readers for the new languages.** No Data B member reads Punjabi, Assamese, Nepali, Maithili, Konkani, Dogri, Bodo
or Manipuri. Data B's plan asks the class for one native reader per new language, who reads 50 random documents of
each pack (`supply/new_langs_v1.md`, section 4). TSAI's go for the Punjabi and Assamese packs keeps this check open
([#1223](https://github.com/theschoolofai/era-v5-lab/pull/1223#issuecomment-7454073523)). Until it is done, a pack is
"not reader-checked". Data B's language-ID check does not map Maithili, Dogri, Bodo or Manipuri. For these languages,
a reader is the only language check.

**Packs with no gold set.** Data B tests a cleaning rule for harm on a gold set, and a gold set needs two readers. The
Malayalam, Odia and translated Tamil packs have one reader each, so they have no gold set (`gold/gold_coverage.csv`).
TSAI ruled that these packs pass into corpus v1 with the universal rules only, marked "not testable"
(`audit/no_shard_check_v1.md`, #1037). In cleaner v1.5, which the data run uses, only the shared cards run on them.
Before corpus v2, each pack needs a pack rule or a written reason why it needs none. The stop-word lists of that check
still wait for a native reader. Readers have since reviewed the Tamil and Malayalam marker words for the language-label
check (`audit/lang_label_check.md`). Odia has no marker words.

**Rules that wait for readers.** Data B wrote two rules for invisible spaces in Indian-language text (#1529). The first
removes stray zero width spaces. The second removes the narrow no-break space before the Nepali danda, the full stop
of Devanagari. TSAI decided that the first rule goes into the cleaner only for packs whose second-reader check has
passed. The Nepali rule waits for a Nepali reader. Both rules move in together, in one later pin move. As of 10 Dec
2026, packs in Punjabi, Bodo, Dogri, Nepali, Konkani and Maithili still have no reader for these rules. Until the
rules move in, the data run uses cleaner v1.5, which has neither rule.

**A quality score that is only a proposal.** Data B proposed a quality score for Indian-language text. It combines
language identification, script purity, perplexity under a small model and the share of boilerplate lines. Data B
scored it on the sample only. It is not a pipeline stage, and nothing in the pipeline calls it
(`quality/indic_quality_v1.md`). No Bengali reader has read the documents that it removes in Bengali. The score also
cannot catch fluent machine-translated text.

**Checks on samples.** Data B ran these checks on samples, not on the parts of the data run. The samples are sample
v0, the diagnosis packs and samples of the new sources from the dataset hosts.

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
