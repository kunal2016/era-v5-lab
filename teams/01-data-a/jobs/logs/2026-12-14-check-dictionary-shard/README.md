# T01: check_dictionary_shard.py audits dictionary shards (14 Dec 2026)

`teams/01-data-a/audit/check_shard.py` checks every shard against p1536: header slots 3-10 hold the manifest's
`tokenizer_sha256`, every id is below 131,072, no id from 130,725 up occurs inside a document, and the EOS is 130,822. A
dictionary shard (`shard_writer.py --dictionary`, #1540) holds its `dictionary_sha256` in header slots 3-10 (#1897 names
this pin "dictionary"), and its ids run to the dictionary's vocab_size (indic3: 1,287,967; ids 131,072 and up are its
units and forced rows). So `check_shard.py` fails a good indic3 shard on its header, vocab and special-id checks
([`e2e_run.log`](e2e_run.log): 4 FAIL, 3 of them these).

What is added (new files only; `check_shard.py` and its tests are unchanged):
- `teams/01-data-a/audit/check_dictionary_shard.py`. It runs `check_shard.py`'s checks unchanged. On a dictionary shard
  (one whose manifest has `dictionary_sha256`) it replaces `check_shard.py`'s p1536 rows (`eos_token_id`, header slots
  3-10, every id < 131072, EOS at the end, special ids inside a document) with the same checks against the dictionary:
  - the dictionary: the one given with `--dictionary <folder>` (its `MANIFEST.json` must reproduce its own
    `dictionary_sha256` and list the sha256 of its `tokenizer_p1536.json`), else the frozen entry the manifest names.
    The one frozen entry is indic3 (`12940dda…`, `teams/02-data-b/pipeline/pins_v1.json`), with vocab 1,287,967, EOS
    130,822 and reserved block 130,725 to 131,071, as the corpus-v1 run of record gives them
    (`jobs/2026-12-07-corpus-v1-stream-v14/run_of_record/pipeline_manifest.json`). Another dictionary FAILs, and its
    vocab and special-id checks are NOT CHECKED.
  - header slots 3-10 = the manifest's `dictionary_sha256`. Zeros FAIL even with `--allow-no-header-sha`.
  - the manifest's `tokenizer_sha256` = the dictionary's `tokenizer_p1536.json` (p1536), and its `eos_token_id` = the
    dictionary's EOS.
  - every id < the dictionary's vocab_size, every document ends with its EOS, and none of its special ids occurs inside
    a document. The special ids are the special added tokens of its `tokenizer_p1536.json` and its EOS. For the frozen
    entry, they are the reserved block, the EOS and, with `--specials-from`, the special ids below 130,725.
- On a tokenizer shard (no `dictionary_sha256`) it gives `check_shard.py`'s rows unchanged. With `--dictionary` it also
  FAILs "dictionary_sha256 is the dictionary given (--dictionary)".
- `teams/01-data-a/tests/audit/test_check_dictionary_shard.py` (38 tests, on made-up shards from
  `test_check_shard.py`'s fixtures) and `test_check_dictionary_shard_writer.py` (1 test: the real `shard_writer.py
  --dictionary` with the stand-in dictionary of `shards/tests/dictionary_stand_in.py`).

The runs were on one laptop, CPU, Python 3.12.10 (pytest 9.1.1, numpy 2.4.3, pyarrow 23.0.1, tokenizers 0.23.1,
torch 2.13.0), on this branch from main at `83af1b61`.

| Run | Result | Time |
|---|---|---:|
| the new tests on main, without `check_dictionary_shard.py` ([`before.txt`](before.txt)) | 2 errors at collection: the script does not exist | 5.40 s |
| the new tests ([`run.txt`](run.txt)) | 39 passed | 4.21 s |
| main's audit tests, the new ones left out ([`tests_main.txt`](tests_main.txt)) | 201 passed, 2 failed | 14.27 s |
| every audit test ([`tests.txt`](tests.txt)) | 240 passed, 2 failed (the same two) | 16.69 s |
| both scripts, twice each, on p1536 shards ([`compare_p1536.txt`](compare_p1536.txt)) | the same JSON and stdout on all 85 shards (corpus-v1 `en-fineweb-edu-train`, 5; the 1% sample, 80) | 4.85 to 5.15 s and 0.45 to 0.50 s, both scripts |
| end to end, a new process per run, on a made-up indic3 shard of 67,104,583 tokens ([`e2e_run.log`](e2e_run.log)) | `check_dictionary_shard.py`: 53 PASS, 1 FAIL. `check_shard.py`: 49 PASS, 4 FAIL | 2.22 and 2.20 s (folder mode 2.21 s); 1.52 and 1.53 s |

The two tests that fail on main, with or without this change:
- `test_check_shard.py::test_a_real_rollover_run_passes`: the writer's manifests have `programming_language` and
  `translation_provenance` (PA-005), which main's template does not have. #2002 adds them.
- `test_medicine_replacement_check.py::test_the_real_report_and_the_real_sheet`: 2 changed blocks in the sheet, the test
  expects 3.

The one FAIL of the end-to-end run is "no fields outside the template" (`dictionary_sha256`, `encoder_sha256`): main's
`check_shard.py` takes a dictionary shard's two pins for fields outside the template, and #2002 accepts them.
`check_shard.py` has that FAIL too, and also fails the header (`12940dda…`, not p1536), the vocab (top id 1,287,966) and
the special ids (46,949,012 ids of 130,725 and up inside documents). The shard's files were in the OS file cache in
every run: it had just been written.

The made-up shard ([`scripts/make_dictionary_shard.py`](scripts/make_dictionary_shard.py)) has ids and no text: 30%
p1536 ids below 130,725 and 70% dictionary ids from 131,072 to 1,287,966. No special id occurs inside a document, and
every document ends with EOS 130,822. Its header holds the indic3 pin, and the manifest gives both pins.

## Speed

| Stage, on the made-up shard, in one process: median of 5 after one untimed call ([`stage_times.txt`](stage_times.txt)) | Time |
|---|---:|
| `check_shard.py`'s checks (its own pass over the ids included) | 0.87 s (0.85 to 0.92) |
| the dictionary rows: manifest, header, and one pass over the 67,104,583 ids | 0.64 s (0.62 to 0.69) |
| `run_checks`: both, and the merge of the rows | 1.56 s (1.48 to 1.59) |

- On a dictionary shard the `.bin` is read twice: by `check_shard.py`, unchanged, whose id rows are then replaced, and
  by the dictionary pass. On a tokenizer shard it is read once, as before.
- The dictionary pass is `check_shard.py`'s method: a lookup table over the dictionary's ids (1,287,968 bytes) marks
  each id ordinary, special or outside the vocab, and `bincount` counts the marks, 4,194,304 tokens at a time. Memory
  stays flat whatever the shard size.
- **No Python loops over rows, documents, tokens or pairs:** yes. The loops are over 4,194,304-token chunks, check
  rows, shard ids and the few hundred special ids.
- **Static audit** ([`grep_audit.txt`](grep_audit.txt), [`scripts/grep_audit.sh`](scripts/grep_audit.sh)): no host-device
  sync calls, no torch. The speed rule's loop pattern has one hit, line 119: the id pass's loop over 4,194,304-token chunks.
- **CUDA sync check:** TODO on CUDA (nothing here runs on a GPU).

## Commands

From the repository root:

    python3 -m pytest teams/01-data-a/tests/audit/test_check_dictionary_shard.py teams/01-data-a/tests/audit/test_check_dictionary_shard_writer.py -q -rfs --durations=8 -p no:cacheprovider
    python3 -m pytest teams/01-data-a/tests/audit -q -rfs -p no:cacheprovider
    teams/01-data-a/jobs/logs/2026-12-14-check-dictionary-shard/scripts/grep_audit.sh
    teams/01-data-a/jobs/logs/2026-12-14-check-dictionary-shard/scripts/compare_p1536.sh <out folder> corpus_v1=<shard folder> sample_1pct=<shard folder> v13_store=<part folder>
    python3 -I teams/01-data-a/jobs/logs/2026-12-14-check-dictionary-shard/scripts/make_dictionary_shard.py . <shard folder>
    teams/01-data-a/jobs/logs/2026-12-14-check-dictionary-shard/scripts/time_e2e.sh <shard folder> <out folder>
    python3 -I teams/01-data-a/jobs/logs/2026-12-14-check-dictionary-shard/scripts/stage_times.py . <shard folder> ind-hi-test-train-000000 5

One dictionary shard, or a folder of them:

    python3 -I teams/01-data-a/audit/check_dictionary_shard.py <folder> [<shard_id>] --specials-from teams/03-tokenizer/release/tokenizer.json [--dictionary <dictionary folder>]

## Not covered

- No real dictionary shard. The indic3 archive is released only after the licence check, and TSAI's hold of 8 Dec stops
  shard runs. The timed run is on a made-up shard.
- The indic3 `MANIFEST.json` is not in the repository, so `--dictionary` is tested on a test dictionary built around
  p1536's `tokenizer.json`. The frozen indic3 entry is tested on made-up shards.
- A streamed part's `cleaning_pipeline.json` gives `dedup.overlap` as a string, and `check_shard.py` stops on it with
  an AttributeError (its line 153 reads it as a dict). The v13 streamed part in `compare_p1536.txt` stops both scripts
  that way. On a dictionary shard, `check_dictionary_shard.py` reports this as one FAIL row, "check_shard.py's checks ran
  to the end", and still runs the dictionary rows. The fix is in `check_shard.py`, which this change leaves as it is.
