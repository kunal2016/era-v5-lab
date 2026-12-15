# T01 for T05: the held-out set as validation shards with the dictionary's encoder (15 Dec 2026)

#2047: on a dictionary run the trainer encodes the held-out text with `tokenizer.json`, not with the encoder that writes the
training shards. Team 5 (part 2) asked Team 1 for `heldout_v1` written as shards with the final dictionary's unit encoder.
`shards/shard_writer.py` cannot take that file: it writes one part of a pipeline run and checks it back through the run's
`pipeline_manifest.json` (`provenance.load` refuses any other input). This adds a writer for a fixed held-out set that reuses
the writer's dictionary mode.

## What changed, against main `e4eb028a`

- `teams/01-data-a/shards/heldout_shards.py` (new):
  - reads a `.jsonl` of `{"id", "text"}` in one pyarrow pass. The file's sha256 must be `--input-sha256`. Each line must have
    exactly those two fields, both strings, and an id may not be empty or repeated;
  - encodes with `shard_writer.py`'s dictionary mode: `UnitTokenizer` over the dictionary's tables (with its golden-id check at
    start), the p1536 normalizer inside the dictionary, and the pinned byte table to decode;
  - writes every document, in file order, or nothing. A document that `shard_writer.py` would leave out (key-like string, empty,
    over `--max-doc-bytes` or `--tokens`, a special id inside, ids that are not the normalized text) stops the run. The message
    names each such document by id and reason. A held-out set is fixed, so it is never changed quietly;
  - output: `<set>-validation-<n>.{bin,idx.npy,docs.parquet,json}` in `shard_writer.py`'s layout, and `heldout_manifests.json`,
    the manifest list in the format of Team 9's shard contract (`val_bpb/shard_contract.py`, `--manifest-list`).
- `teams/01-data-a/shards/tests/test_heldout_shards.py` (new): 25 tests on the stand-in dictionary, byte table and encoder of
  `shards/tests/dictionary_stand_in.py`. The main test runs with and without `--rt-check`.
- No existing file changes.

## What the shards hold (Team 5's list on #2047)

| Asked | In the shards |
|---|---|
| `heldout_v1.jsonl` with the dictionary's unit encoder | `UnitTokenizer` (KE2's `supertok_enc serve unit`) over `--dictionary`; manifest `dictionary_sha256`, `encoder_sha256`, `tokenizer_sha256` (the p1536 file inside the dictionary, as the writer records it) |
| each document's `id` as `doc_id` in `sample_metadata` | `docs.parquet`: `doc_id` (the input's `id`) and `input_row` (its line, from 0), in file order |
| the manifest records the input file's sha256 | `heldout_input` (file name), `heldout_input_sha256`, `heldout_docs` (documents in the whole set) |
| `n_bytes`, `n_raw_bytes` | per document: `n_bytes` (UTF-8 bytes of the normalized text, which its ids decode to) and `n_raw_bytes` (the text as stored); also `n_tokens` (EOS included) and `n_chars` |
| EOS at the end of each document | `--eos-id` after each document; no other special or reserved id inside one |
| header slots 3-10 hold `dictionary_sha256` | yes, written before `payload_sha256` is taken |

## Runs

| What | Result | Time |
|---|---|---|
| the new tests ([`run.txt`](run.txt)) | 25 passed | 6.34 s |
| the new tests with the writer's dictionary-mode, encoder-client, byte-table and writer tests ([`tests.txt`](tests.txt)) | 197 passed | 103.85 s |
| 12 deliberate breaks of the script, one at a time ([`mutations.txt`](mutations.txt), [`scripts/mutations.py`](scripts/mutations.py)) | the tests fail on each of the 12 | 5.5 to 6.6 s each |
| `heldout_shards.py` on the real `heldout_v1.jsonl`, stand-in dictionary and encoder, `--rt-check`, twice from a cold start ([`e2e_run.log`](e2e_run.log), [`scripts/e2e.sh`](scripts/e2e.sh), [`scripts/stand_in.py`](scripts/stand_in.py)) | exit 0; 1,059 docs in 1 shard, 3,776,610 tokens; the same 5 files both runs | 4.58 s and 3.83 s |

- The 12 breaks: no key-like check; no special-id check; no byte-for-byte compare; the encoder's byte count or its flag
  ignored; a document that would be left out dropped rather than stopping the run; no input sha256 check; no repeated-id
  check; the EOS left off; input rows out of order; no `heldout_input_sha256`; no `dictionary_sha256` in the header.
- The end-to-end check ([`scripts/stand_in.py`](scripts/stand_in.py) `check`) reads the shards through Team 9's shard
  contract: the pinned manifest list, the binding to the dictionary and encoder, and the structure. It also checks that
  every line of the file is in the shards once, in file order, that each document's `n_bytes` is the bytes of its ids in the
  byte table (what Team 9's `ShardWindows` requires), and the manifest's input sha256 and document count.
- No document of `heldout_v1` stops the run: none has a key-like string, and every one round-trips, by the script's own
  compare and by the encoder's check (`--rt-check`, as in the production command).
- The stand-in gives every byte of this text its own id: 3,776,610 tokens = 3,775,551 text bytes + 1,059 EOS. So this run
  checks reading, order, layout and manifests at full size, not ids that span several bytes; the tests cover those (the
  stand-in's word rows such as ` w1`, and the `<EMAIL>` placeholder). The ids are not production ids.
- `tests.txt` runs the new tests with the tests of the code they reuse (the writer, its dictionary mode, the encoder client and
  the byte table). The other shard tests are not run: no existing file changes.

The runs were on one laptop, CPU, Python 3.12.10 (pytest 9.1.1, numpy 2.4.3, pyarrow 23.0.1, tokenizers 0.23.1). Nothing was
downloaded.

## Speed

- 1,059 documents, 3.8 MB of text: about 4 s a run with the stand-in encoder, which is a Python script. The real encoder is
  Rust.
- Every check runs once on whole arrays: the special-id check with `np.isin` on all ids, the round trip as one byte table
  decode of all ids against all normalized text, and the key-like check as one regex pass over the texts joined by newlines.
  Each finding is mapped back to its document with `np.searchsorted`.
- **No Python loops over tokens or pairs:** yes. **Over documents:** two passes, and no more. The encoder client
  (`supertok_serve`, on main) returns one reply per document, so `unpack()` reads them into arrays once, and the p1536
  normalizer (`tokenizers`) takes one string at a time. The other loops are over the five stop reasons or over shards.
- **Static audit** ([`grep_audit.txt`](grep_audit.txt), [`scripts/grep_audit.sh`](scripts/grep_audit.sh)): no torch, no
  host-device sync calls. The `.tolist()` and `nonzero` hits are numpy on the CPU: document numbers for the stop message.
- **CUDA sync check:** TODO on CUDA (nothing here runs on a GPU).

## Commands

From the repository root:

    python3 -m pytest teams/01-data-a/shards/tests/test_heldout_shards.py -q -rfs --durations=5 -p no:cacheprovider
    python3 teams/01-data-a/jobs/logs/2026-12-15-heldout-shards/scripts/mutations.py
    teams/01-data-a/jobs/logs/2026-12-15-heldout-shards/scripts/grep_audit.sh
    teams/01-data-a/jobs/logs/2026-12-15-heldout-shards/scripts/e2e.sh <work folder> teams/05-architecture/heldout_v1/data/heldout_v1.jsonl <its sha256>

The run with the final dictionary, on a host with the worker bundle's dictionary, byte table and encoder
(`pipeline/WORKER_README_top1m.md`), with the values of the shards stage in `teams/02-data-b/pipeline/stages_top1m.json`:

    python3 -I teams/01-data-a/shards/heldout_shards.py \
        --input teams/05-architecture/heldout_v1/data/heldout_v1.jsonl \
        --input-sha256 21c6e4b2df8dae9d69e254f4a00fc934d2a3c70f0675065a03724299d94312bb \
        --dictionary <DICT_DIR> --encoder <ENCODER_BINARY> --threads <THREADS> \
        --byte-table <BYTE_TABLE_DIR> --byte-table-sha256 <BYTE_TABLE_SHA256> \
        --vocab-size 1287967 --eos-id 130822 \
        --tokenizer-sha256 12940ddad79d98e00068bdf351dbc34f73f44f40104ffba75be372df45189584 \
        --special-start 130725 --special-end 131072 --rt-check --out <new folder>

## Not covered

- Not run with the final dictionary and encoder. The encoder runs on Linux x86-64 only, and its dictionary archive is fetched
  (`pipeline/worker_bootstrap_top1m.sh`), not in the repository. TSAI's hold of 8 Dec stops downloads. The stand-in's
  normalizer is NFC only; the real run applies the dictionary's own p1536 normalizer, and the round-trip check covers it.
- `audit/check_shard.py` and `shards/verify_shards.py` check a pipeline run's shards: its cleaning record, quality report and
  pack fields, which a held-out set does not have. These shards are checked against Team 9's shard contract instead.
- The trainer's reader (`--heldout-shards`) is Team 5's.
- The CUDA sync check (TODO on CUDA).
