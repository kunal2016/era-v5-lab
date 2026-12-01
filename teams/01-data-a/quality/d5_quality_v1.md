# D5 v1: does data quality beat data volume? (quality classifiers, proxy runs)

> **Setup.** 92M dense proxy (d512, 8 layers, tied embeddings; 24.9M without the embedding), 100M tokens per run,
> seeds 1234 and 1235, Team 5's Muon/AdamW and WSD schedule, on D6's train shards (`d6-sample33-noh3`: 1,012,619
> documents, 887,558,196 tokens, 33 packs) with D6's baseline mix B0. The same setup as D6, so every arm compares with
> D6's B0 runs paired by seed (TSAI, 30 Nov: 92M and 100M tokens accepted for D5 and D6; not the brief's 49M / 500M).

**Status:** scores, tiers and weight files done; the four proxy runs are with D6's trainer. Results go in section 6.

## 1. The question

If the lowest-quality documents of each pack are removed, or seen less often, does a small model trained on the same
number of tokens do better than the baseline? Two arms against D6's B0, two seeds each:

| Arm | Bottom-tier documents | Everything else | Weight file |
|---|---|---|---|
| B0 (D6's runs) | 1 | 1 | none |
| **drop** | 0: never served | 1 | `d5_drop_b20.csv` (`e92365b1…`) |
| **down-weight** | 0.5: kept with probability 0.5 in each epoch of its pack | 1 | `d5_down_b20_w050.csv` (`9b84a558…`) |

Lane shares are B0's in every arm (english .50, code .22, code-adjacent .05, math .08, science .07, Indic .08); only
which documents fill a lane changes. The trainer reads the files with `--doc-weights` (`mix/proxy/mixture.py`,
`load_doc_weights`), and its arm names are `B0+d5_drop_b20-e92365b1` and `B0+d5_down_b20_w050-9b84a558`. The files are
in `jobs/logs/2026-12-01-d5-quality/weights/` (2.2 and 2.4 MB of doc_ids and weights, no text).

## 2. Scoring

`score_quality.py` scored every train document of the 11 packs that have an open classifier for their kind of text, on
Kaggle (2× T4, float16), 30 Nov: 633,582 documents in 6,876 s. One regression score per document; `int_score` =
round(clamp(score, 0, 5)), as the model cards do. Text past the classifier's `max_length` is cut at the head.

| Classifier (model, commit) | max_length | Packs | Documents | Seconds |
|---|---|---|---|---|
| FineWeb-Edu (`HuggingFaceFW/fineweb-edu-classifier`, `284663cb`) | 512 | en-fineweb-edu, sci-finepdfs, cadj-stackexchange | 119,340 | 797 |
| FineMath (`HuggingFaceTB/finemath-classifier`, `bd0b0e33`) | 512 | math-megamath | 17,647 | 59 |
| Stack-Edu Python (`2b36efbd`) | 1024 | code-python, cadj-notebooks | 90,506 | 1,138 |
| Stack-Edu C++ / Java / Go / Rust / JavaScript (`f94a8ede`, `697da127`, `e89e98e5`, `81156a2b`, `e332bcaa`) | 1024 | code-cpp, code-java, code-go, code-rust, code-js-ts | 406,089 | 4,703 |

**Licences.** FineWeb-Edu's model card states apache-2.0 and FineMath's states MIT. The six Stack-Edu classifier cards
state no licence (checked 1 Dec 2026), so `quality_classifiers.json` says so rather than apache-2.0, which the run's copy
of the table had (corrected after review; the models, commits and scores are unchanged). The classifiers are only run to
score documents: no model weights are copied into the corpus or the repository. Whether that use needs a licence decision
is for TSAI.

The other 22 packs of D6's shards have no matching classifier (Indic, cadj-commits) and keep weight 1 in every arm.
The scores were taken on sample v0's train parts before cleaning, dedup and the validation split, and join to the shards
by doc_id: every one of the 610,829 D6 train documents of the 11 packs has a score (22,753 scored documents are not in
D6's train shards and are left out).

## 3. Score distribution (D6 train documents, share of each pack's tokens)

| Pack | Lane | Tokens | int 0 | int 1 | int 2 | int 3 | int 4 | int 5 |
|---|---|---|---|---|---|---|---|---|
| en-fineweb-edu | english | 70.7M | 0.0% | 0.0% | 0.2% | 86.6% | 13.2% | 0.1% |
| sci-finepdfs | science | 39.3M | 2.2% | 61.7% | 29.9% | 5.5% | 0.7% | 0.0% |
| math-megamath | math | 20.8M | 4.1% | 16.4% | 34.4% | 27.3% | 15.4% | 2.4% |
| cadj-stackexchange | code-adjacent | 36.3M | 0.1% | 50.6% | 42.8% | 6.3% | 0.2% | 0.0% |
| cadj-notebooks | code-adjacent | 37.1M | 0.0% | 0.0% | 7.7% | 72.9% | 19.2% | 0.3% |
| code-cpp | code | 90.6M | 0.0% | 6.0% | 78.3% | 15.5% | 0.3% | 0.0% |
| code-go | code | 77.0M | 0.0% | 1.7% | 73.0% | 25.0% | 0.2% | 0.0% |
| code-java | code | 75.9M | 0.0% | 10.5% | 72.7% | 15.5% | 1.2% | 0.0% |
| code-js-ts | code | 78.9M | 0.0% | 6.4% | 78.0% | 15.3% | 0.2% | 0.0% |
| code-python | code | 82.1M | 0.0% | 2.4% | 60.2% | 34.9% | 2.4% | 0.1% |
| code-rust | code | 80.5M | 0.0% | 1.7% | 57.2% | 40.2% | 0.8% | 0.0% |

The same classifier puts packs in very different places: en-fineweb-edu was already selected with this classifier
(FineWeb-Edu keeps int_score ≥ 3), while PDFs and Q&A sit low on a scale trained on web pages.

## 4. The bottom tier: 20% of each scored pack's tokens

**Why not the classifiers' own cut (int_score ≥ 3).** It would remove 94% of science and 0.2% of English: a broken test
for one lane and no test for the other. It would also break the run: a drop arm cannot remove more of a lane than B0
leaves spare, or the lane repeats documents within the 100M tokens.

| Lane | Staged tokens | B0 takes | Most a drop can remove | 20% tier removes | Left |
|---|---|---|---|---|---|
| english | 70.7M | 50.0M | 29.3% | 20.0% | 56.6M |
| code | 485.0M | 22.0M | 95.5% | 20.0% | 388.0M |
| code-adjacent | 106.7M | 5.0M | 95.3% | 13.8% (commits not scored) | 92.0M |
| math | 20.8M | 8.0M | 61.5% | 20.0% | 16.6M |
| science | 39.3M | 7.0M | 82.2% | 21.0% | 31.0M |

**The rule** (`quality_tiers.py`). In each scored pack, among D6's train documents, rank by the continuous score, lowest
first (ties by doc_id); the tier takes documents while the tokens ranked before them are under 20% of the pack's tokens.
The same share in every pack keeps the six code packs' shares of the code lane as in B0 (the trainer's pack shares follow
the tokens left), so the code arm changes quality, not the code mix. In code-adjacent, cadj-commits is not scored, so its
share of the lane grows from 31% to 36%.

| Pack | Tier documents | Share of documents | Share of tokens | Score cut | Tier tokens by int_score |
|---|---|---|---|---|---|
| en-fineweb-edu | 14,606 | 20.5% | 20.0% | 2.64 | 99% at 3, 1% at 2 |
| sci-finepdfs | 1,498 | 25.7% | 21.0% | 0.87 | 89% at 1, 11% at 0 |
| math-megamath | 1,588 | 10.7% | 20.0% | 1.49 | 79% at 1, 21% at 0 |
| cadj-stackexchange | 8,336 | 20.3% | 20.0% | 1.15 | 99% at 1 |
| cadj-notebooks | 2,794 | 18.0% | 20.0% | 2.74 | 62% at 3, 38% at 2 |
| code-cpp | 6,649 | 12.2% | 20.0% | 1.78 | 70% at 2, 30% at 1 |
| code-go | 14,440 | 18.8% | 20.0% | 1.99 | 91% at 2, 9% at 1 |
| code-java | 8,925 | 10.5% | 20.0% | 1.69 | 53% at 1, 47% at 2 |
| code-js-ts | 29,595 | 25.5% | 20.0% | 1.81 | 68% at 2, 32% at 1 |
| code-python | 13,427 | 18.6% | 20.0% | 1.99 | 88% at 2, 12% at 1 |
| code-rust | 12,359 | 21.3% | 20.0% | 2.07 | 91% at 2, 9% at 1 |
| **all 11** | **114,217** | **18.7%** | **138.3M tokens** | | |

sci-finepdfs reaches 21.0% because the document that crosses 20% is a long PDF. Score cut is the highest score in the tier.

## 5. What to keep in mind when reading the results

- **English tests a narrow band.** en-fineweb-edu's tier is 99% int_score 3: documents FineWeb-Edu itself kept. A
  difference there is about the low end of an already-filtered pack, not about removing junk.
- **The tier is relative.** 20% of a pack is dropped whatever its scores; in notebooks the tier is mostly int_score 3.
- **Classifiers are not trained on everything here.** FineWeb-Edu was trained on web pages, not PDFs or Q&A; Stack-Edu
  scores notebooks with its Python model. Scores of those packs rank documents within the pack; they are not absolute.
- **float16 scores** can differ from float32 in the third decimal, which moves a few documents across the 20% line.
- **Two seeds.** D6's paired seed differences set how small an effect can be told from noise; the analysis reports
  intervals, not a single number.
- **Same evaluation as D6.** heldout_v1 bits per byte per slice and lane, and the validation shards, through D6's
  `analyze.py`, paired by seed against B0.

## 6. Results

_Pending: the four runs (drop and down-weight × seeds 1234, 1235). The table takes D6's `analyze.py` output for the two
arms against B0: delta bpb per lane (english, code, code-adjacent, math, science, Indic) and pooled, mean and half-range
over seeds, and the verdict per lane._

| Arm | english | code | code-adjacent | math | science | Indic | pooled |
|---|---|---|---|---|---|---|---|
| drop (bottom 20%) | | | | | | | |
| down-weight (bottom 20% at 0.5) | | | | | | | |

## 7. Reproduce

```bash
# 1. scores (Kaggle, GPU; the notebook quality/d5_score_kaggle.ipynb runs this)
python -I teams/01-data-a/quality/score_quality.py --packs <sample-v0 packs> --out out/d5_scores --device cuda \
    --batch-size 64 --only en-fineweb-edu sci-finepdfs cadj-stackexchange math-megamath code-python code-cpp \
    code-java code-go code-rust code-js-ts cadj-notebooks
# 2. tiers and weight files (CPU, seconds)
python -I teams/01-data-a/quality/quality_tiers.py --scores out/d5_scores/scores \
    --train-ids d6_train_doc_ids.parquet --share 0.20 --downweight 0.5 --out out/d5_tiers
# 3. proxy runs (D6's trainer, mix/proxy/README.md)
modal run --detach modal_app.py::main --arms B0 --doc-weights d5_drop_b20.csv
modal run --detach modal_app.py::main --arms B0 --doc-weights d5_down_b20_w050.csv
```

The weight files are also on the release `d5-weights-v1` of the owner's fork, where D6's trainer downloaded them.
`d6_train_doc_ids.parquet` is D6's list of train documents (`pack_id, shard_id, doc_id, n_tokens`; release `d6-v1` of
D6's branch, sha256 `327f733b…`). Evidence: `jobs/logs/2026-12-01-d5-quality/`.
