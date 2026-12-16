# T01: shard sidecars keep the repository and file of starcoderdata and commitpackft documents (16 Dec 2026)

The six `code-*` packs read `bigcode/starcoderdata` (Team 02's converter rows and stage files, `e7aa14d7`). That dataset
names a document's repository and file `max_stars_repo_name` and `max_stars_repo_path`.

`shards/shard_writer.py`'s `source_lineage` keeps only the meta fields in `ATTR_KEYS`, and neither name was in it. So:
- every starcoderdata document got `source_attrs` null and no `source_parent`;
- `verify_shards.py` had no `REQUIRED_ATTRS` row for the dataset, so `--require-lineage` still passed, and the six stage
  files run with it.

Each pack's licence in `shards/pack_table.json` says "attribution required", yet the shards kept no attribution.
`bigcode/commitpackft` (`cadj-commits`) kept `license` and `lang`, but lost `repos`, `old_file` and `new_file`.

## What changed

- **`teams/01-data-a/shards/shard_writer.py`:**
  - `ATTR_KEYS` adds `max_stars_repo_name`, `max_stars_repo_path`, `repos`, `old_file` and `new_file`. `max_stars_count`
    (a star count) is not kept.
  - For starcoderdata, `source_parent` is `repo_name:<max_stars_repo_name>`. `repo_id`, then `repo_name`, still come
    first, with main's rule (the key is present).
- **`teams/01-data-a/shards/verify_shards.py`:** two `REQUIRED_ATTRS` rows for the release profile (`--require-lineage`):
  - `bigcode/starcoderdata`: `max_stars_repo_name`, `max_stars_repo_path` and `source_parent`;
  - `bigcode/commitpackft`: `license`, `repos` and `new_file`.

  The existing test `test_v3_pa001_required_attributes_are_columns_of_the_converter_evidence` checks both rows against the
  converter evidence.
- **`teams/01-data-a/shards/tests/test_streaming_provenance.py`:** 5 new tests. They run the real `general_to_part_v1` on
  rows shaped like the converter evidence, then the real `run_shards.py --require-lineage`:
  - starcoderdata keeps the repository, the file and `source_parent`;
  - a starcoderdata shard without either field is refused (2 cases);
  - commitpackft keeps `repos`, `old_file`, `new_file`, `license` and `lang`;
  - the release profile lists both datasets.

No `source_parent` is made from commitpackft's `repos`: the converter evidence gives only its type (`str`), not what a
value looks like. It is kept as the source gives it.

The runs were on one laptop, CPU, Python 3.12.10 (pytest 9.1.1, pyarrow 23.0.1, tokenizers 0.23.1, numpy 2.4.3), on
main at `33f1b039` and on main with this change. The copies have no `.git`.

| Run | main | this branch |
|---|---|---|
| the 5 new tests ([`tests.txt`](tests.txt), sections 1 and 2) | 5 failed | 5 passed |
| suites that load the writer or the verifier ([`tests.txt`](tests.txt), section 3) | 11 groups: 2,557 passed, 30 skipped | 2,562 passed (the 5 new), 30 skipped; nothing else changes |
| end to end: 20,000 starcoderdata documents ([`e2e_main.log`](e2e_main.log), [`e2e_branch.log`](e2e_branch.log)) | exit 0; none of the 20,000 carries a repository or file, all 20,000 have null `source_attrs` | exit 0; all 20,000 carry both and `source_parent` |
| the same documents without `max_stars_repo_path` | exit 0 | exit 1: "source_attrs of bigcode/starcoderdata lacks max_stars_repo_path" |
| 2,000 commitpackft commits | exit 0; none carries `repos`, `old_file` and `new_file` | exit 0; all 2,000 do |

## Speed

`source_lineage` runs once per document in the writer, as on main. This change adds 5 names to its key list and one
conditional expression.

| Stage | main | this branch |
|---|---:|---:|
| `source_lineage`, 1,000,000 documents, best of 3, two alternating runs ([`timing.txt`](timing.txt)): starcoderdata | 5.17 s, 5.17 s (keeps nothing) | 8.56 s, 8.42 s (keeps the attribution) |
| the same, stack-v3-train | 11.96 s, 11.89 s | 12.38 s, 12.27 s |
| the same, swallow-code-v2 | 10.35 s, 10.54 s | 10.97 s, 10.71 s |
| `run_shards.py --require-lineage` on the 20,000 starcoderdata documents, end to end, one run each | 1.21 s | 1.37 s |

- **No Python loops over rows, documents, tokens or pairs:** yes. The writer's per-document call is unchanged in shape.
- **Static audit** ([`grep_audit.txt`](grep_audit.txt)): no hits.
- **CUDA sync check:** TODO on CUDA (nothing here runs on a GPU).

## Commands

From the repository root:

    python3 -m pytest -q -p no:cacheprovider --tb=line teams/01-data-a/shards/tests/test_streaming_provenance.py -k 'starcoderdata or commitpackft'
    python3 -m pytest -q -p no:cacheprovider teams/01-data-a/shards/tests
    python3 -I -B teams/01-data-a/jobs/logs/2026-12-16-starcoder-lineage/e2e_starcoder_lineage.py
    python3 -I -B teams/01-data-a/jobs/logs/2026-12-16-starcoder-lineage/timing_source_lineage.py

## Not covered

- **No real starcoderdata or commitpackft file:** TSAI's hold of 8 Dec stops downloads and shard runs. The rows are
  shaped like the converter evidence, which names the columns.
- **Shards written before this change:** a starcoderdata or commitpackft shard written before it lacks these attributes,
  so `verify_shards.py --require-lineage` now refuses it. Such a shard has to be written again.
