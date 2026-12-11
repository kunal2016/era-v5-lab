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

Data B wrote cleaning rules for defects such as hidden characters and words cut before a vowel sign. Data A's
pipeline applies each rule to the packs where readers found the defect. Data B tested rules on each pack's gold
set, a set of valid documents used to check whether a rule changes or drops good text.

At Gate 3, native readers checked samples from the cleaned Indic shards. Data B compared the reported defects with
the raw text and found that most were already present in the source. The audit also found a rule that deleted a
valid list from a Bengali tutorial. Data A switched off that rule in the cleaner update in [#1590](https://github.com/theschoolofai/era-v5-lab/pull/1590).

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

Indian scripts carry meaning in small marks that a cleaning step can break without anyone noticing.
The zero width joiner (ZWJ) and the zero width non-joiner (ZWNJ) are invisible characters that decide how a consonant cluster looks.
A joiner after a virama gives a half form or a visible virama, so removing it changes the written word.
The visarga and the nukta are also part of the spelling.
Data B tested the Indian-language cleaning rules of the first spec against these marks, and counted the marks in the first token shards.

#### Rules on the marks

Each Indian-language rule must leave the text in Unicode normalisation form C (NFC), and must not apply the stronger NFKC form.
Rules that add a ZWJ by design stayed out of the first cleaning spec, because TSAI kept the joiner check of Gate 2 for it.
TSAI also ruled on 5 Nov 2026 that a visarga used as a colon is clean text.
So no rule converts between a visarga and a colon, in either direction.
Data B took out the rules whose only job was this change ([rules README](../../02-data-b/indic_rules/README.md)).
Neither kind of rule is in cleaner v1.5, the cleaner that the run of record pins.
In other rules, Data B took the visarga out of the signs that the rule deletes or joins to the word before.

#### Tests on every rule

Data B's tests run each Indian-language rule of the first spec on made-up text in the rule's own language.
A rule fails if a word that it keeps loses or gains a joiner, or if a text that it fixes is no longer NFC.
It also fails if the number of nukta signs changes, or if a second run changes the text again.
All [number: waiting for TSAI] rules of the first spec passed on 6 Nov 2026 ([rule tests](../../02-data-b/indic_rules/test_indic_rules.py)).
Data B also broke some rules on purpose, and the tests caught each of them.
Most rules found nothing to fix in the made-up text, so for those rules the tests show little.

#### Counts in the first token shards

For Gate 3, Data B compared the first Indian-language token shards with the raw text that they came from.
The shard text was decoded with the frozen tokenizer p1536 for this comparison.
Cleaning removed no ZWJ or ZWNJ from the text that it kept ([Gate 3 summary](../../02-data-b/audit/gate3_indic.md), [#523](https://github.com/theschoolofai/era-v5-lab/pull/523)).
The ZWJ that were missing went out with a link line at the end of a page, which a rule removes on purpose.
A second count, made with separate code, gave the same result ([#653](https://github.com/theschoolofai/era-v5-lab/pull/653)).
Cleaning also kept every visarga in the kept text ([#576](https://github.com/theschoolofai/era-v5-lab/pull/576)).
An earlier cleaning run of a sample had turned the visarga into an ASCII colon ([#566](https://github.com/theschoolofai/era-v5-lab/pull/566)).
The shards came from a later run without that step.

#### The cleaner of the main run

Data A traced each change to a joiner by the cleaner, one rule at a time ([trace](../../01-data-a/jobs/logs/2026-12-05-raw-byte-chars/README.md)).
The trace covered every sample document with a joiner in the Indian-language and code-adjacent packs.
No rule removed a joiner on its own, and no rule added one.
The Indian-language rules of cleaner v1.5 are the same code as in the traced cleaner, v1.3.
Cleaner v1.5 also switches off one Data B rule, as Cleaning rules and reader checks describes.

#### Reader checks

Rotation members checked single shards for script damage, by code point or by reading ([Gate 3 summary](../../02-data-b/audit/gate3_indic.md), section 3).
They found no damage to joiners.
In the reader audit, the only rows about missing joiners were words that the raw text already wrote without a joiner.

#### Name lists for KE2

The service that supplied the Hindi, Sanskrit and Marathi names for KE2 dropped every joiner from them.
Data B read each name again from the Wikidata API, which keeps the joiners, and put them back ([#1409](https://github.com/theschoolofai/era-v5-lab/pull/1409)).
No other character changed.

#### Limits

The shard counts cover the sample shards of Gate 3, not the shards of the main run.
Most Indian-language packs held few or no joiners in the sample, so the counts test joiners mainly in Hindi text.
A joiner that leaves with removed text is counted, not judged. Readers judged removed text only in the documents that they read.
Cleaner v1.5 has no Data B rule that removes the zero width space from Hindi text.

Evidence on `main`:

- `teams/02-data-b/filters/README.md`: the tests check that no filter adds or removes a ZWJ or ZWNJ, and that the
  code uses NFC only, never NFKC.
- `teams/02-data-b/indic_rules/README.md`: the kinds of harm each rule is checked for, among them a text that is no
  longer NFC.
- `teams/02-data-b/audit/rotation_ANkumar-ai.md`: a code-point check of script damage, with a reader check.
- #1409: restores the ZWJ and ZWNJ that a query service dropped from the KE2 name lists.

### Indian-language share and the romanised cap

**The 8% share.** TSAI decided on 16 Nov 2026 that Indian-language text in its own script is a fixed 8% of every
training batch. The lab has no data selector, so the share holds in each batch, not only on average.

**The split across languages.** Data B split the 8% across the Indian languages of corpus v1. Each language gets a
floor of [number: waiting for TSAI] points of the 8%. The rest is shared in proportion to each language's tokens in
the cleaned training shards. A split by tokens alone mostly counts packs, not languages. The floor keeps every
language with clean text in every batch, even a language with only one pack.

TSAI ruled on the split on 28 Nov 2026. The translated Sangraha packs count inside the 8%. The floor
stays, as Data B wrote it. Only the packs staged for corpus v1 count. Data B then ran the split again on the corpus v1 training shards,
on 30 Nov 2026. Every shard file matched the sha256 in its manifest. Hindi gets the largest share, and the other
languages are close to each other in size. The split counts training shards only, because it is for training
batches.

**Romanised text and its cap.** Romanised text is an Indian language written in Latin letters. TSAI capped it at 1% of
the tokens of each language. The cap is a ceiling, not a target, and no romanised text is created to reach it. TSAI
also set the rules for the cap:

- The cap applies to the training corpus, and it is measured in tokens.
- A document counts as romanised when most of its words are romanised. A native-script article with one romanised
  heading stays a native document.
- When a language is over the cap, the cap drops whole romanised documents, chosen at random with a fixed seed.
  Nothing is transliterated, and no passage is cut out of a document.

**The detector.** To find romanised passages, Data B compared a list of romanised words with IndicLID. IndicLID is a
published language-identification model for Indian languages. Data B tested both against
reader labels and against the gold sets. Both readers of every gold document marked it clean, so any flag on one is a
false alarm. The word list flagged no gold document, and IndicLID flagged some. So Data B chose the word list, as TSAI's
rule asks. Every setting of IndicLID that Data B tried flagged at least one gold document.

**The cap on corpus v1.** Data B ran the detector over every Indian-language training shard of corpus v1. It found
[number: waiting for TSAI] romanised documents. No language came near the cap, so the cap dropped no document. Few
romanised documents are expected: each pack is a one-language part of its source, chosen by language labels upstream.
The cap guards against sources that the lab adds later.

The same run labels every document. The labels are native, code-mixed with English, mostly English, other text in
Latin letters, and romanised. The labels drop nothing: they record each document's class, with ids and counts only. Text mixed with
English is [number: waiting for TSAI] of the Indian-language tokens.

**What the checks do not show.** The word list misses romanised words that are not on it, so the romanised counts are
a lower bound. No test document was mostly romanised, so the detector's recall at the cap's level is not measured. The
code-mixing count sees only English in Latin letters. It does not count English words written in an Indian script.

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
or Manipuri. Data B's plan asks the class for one native reader per language, who reads a random sample of each pack.
Until a reader has done so, the pack is marked "not reader-checked" (`supply/new_langs_v1.md`, section 4). The
language tools have no label for Maithili, Dogri, Bodo or Manipuri. For these languages, a reader is the only
language check.

**Packs with no gold set.** Data B tests a cleaning rule for harm on a gold set, and a gold set needs two readers. The
Malayalam, Odia and translated Tamil packs have one reader each, so they have no gold set (`gold/gold_coverage.csv`).
TSAI ruled that these packs pass into corpus v1 with the universal rules only, marked "not testable"
(`audit/no_shard_check_v1.md`). Before corpus v2, each pack needs a pack rule or a written reason why it needs none.
Data B's stop-word lists for these languages still wait for a native reader's check.

**Rules that wait for readers.** Data B wrote two rules for invisible spaces in Indian-language text (#1529). The first
removes stray zero width spaces. The second removes the narrow no-break space before the Nepali danda, the full stop
of Devanagari. TSAI decided that the first rule goes into the cleaner only for packs whose second-reader check has
passed. The Nepali rule waits for a Nepali reader. Packs in Punjabi, Bodo, Dogri, Nepali, Konkani and Maithili still
have no reader for these rules. Until the rules move in, the data run uses cleaner v1.5, which has neither rule.

**A quality score that is only a proposal.** Data B proposed a quality score for Indian-language text. It combines
language identification, script purity, perplexity under a small model and the share of boilerplate lines. Data B
scored it on the sample only. It is not a pipeline stage, and nothing in the pipeline calls it
(`quality/indic_quality_v1.md`). The score also cannot catch fluent machine-translated text.

**Checks on the sample.** Data B ran the checks above on sample shards, not on the shards of the main run.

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
