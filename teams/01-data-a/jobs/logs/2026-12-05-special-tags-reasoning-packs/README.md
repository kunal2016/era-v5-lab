# Special-token text in a sample of the reasoning-trace packs (TSAI, 5 Dec)

TSAI on #1472: "Sample v0 has no reasoning-trace packs, so run count_special.py on a sample of OPC annealing, Swallow and
the NVIDIA code and math packs before they are downloaded, and post the numbers." (Team 3's #1470: the literal text
`<think>`, `</think>` and `<tool_call>` encodes to special ids, which `verify_shards` refuses inside a document.)

## Result

Four files a pack, spread over Team 2's file list at the pinned revision; the first 2,000 documents of each, streamed
from the Hub (no file downloaded whole); every one of the release tokenizer's 356 special added tokens checked.

| Pack | Documents read | With a special tag | Where the tags are |
|---|---:|---:|---|
| `code-opc-annealing` (algorithmic, code snippets, QA) | 8,000 | 0 | - |
| `math-swallow-math-v2` (stage3 QA and textbook, written by a Thinking model) | 8,000 | 0 | - |
| `code-swallow-code-v2` (stage5 auto-format, Python) | 8,000 | 8,000 | **not in the code**: `Qwen3-14B_evaluation` (all 8,000: `<think>`, and `</think>` in 7,983) and `old_text` (1: `<\|endoftext\|>`) |
| `code-nemotron-code-v2`, `code-nemotron-cc-code`, `math-nemotron-cc-math` | 0 | not measured | gated: the account gets 403 on all 12 files |

**In the document text, the sampled reasoning sources hold no `<think>` or `<tool_call>`.** Swallow code's records have
26 fields: the code is in `text`, `improved_code` and `improved_text` (0 tags in each), and the tags are in
`Qwen3-14B_evaluation`, a grader model's review with its thinking, which is metadata. **So the Swallow code converter
must take the code field (`text`) and never `Qwen3-14B_evaluation`**: taken as text, every document would be refused.
Swallow math's files hold one field, `text`, with no tag.

The NVIDIA packs need an account with access to measure (run the same command with `--packs` and the three pack ids).

## How

`sample_special.py` (this folder): the files come from `teams/02-data-b/supply/source_list_v1_files*.csv` (hub id,
pinned revision, path), four a pack, evenly spread over its list. JSON lines: the first 2,000 lines, every string field
scanned, the fields that hold a tag counted (`fields_with_special`) and every field present listed (`fields_seen`).
Parquet: row groups until 2,000 documents, the `text` column. An affected document is encoded as the shard writer
encodes (`add_special_tokens=False`, special tokens split) and its special ids recorded (128512 and 128601 for the
Swallow code evaluations). Counts, field names and ids only: no text.

    python teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/sample_special.py --out <dir> --plan
    python teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/sample_special.py --out <dir>

`special_tags_reasoning_packs.json`: per pack and per file (path, revision, documents, tags, fields, special ids, or why
not read). `run.log`: the run's output. Run on a Windows laptop, CPU, logged in to the Hub; about 2 minutes. Tokenizer:
`teams/03-tokenizer/release/tokenizer.json`, sha256 `e6b93a93a60520d7b1af2e9242485f443b5596a1e116b8f8798d83bbad25a64b`.
Sample v0's count (10 documents, end-of-text and pad tags only) is in `jobs/logs/2026-12-05-special-tags-sample-v0/` (#1472).
