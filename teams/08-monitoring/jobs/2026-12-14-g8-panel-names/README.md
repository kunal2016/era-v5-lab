# G8 file: the names private panels 37 and 44 to 46 read, and the public step-0 filter (14 Dec 2026)

Main `83af1b61`. One laptop, CPU, Python 3.12.10, ClickHouse 26.12.1 on 127.0.0.1:8123. Input: Team 05's dry run 2
record `teams/05-architecture/results/dryrun2-1234/metrics.jsonl` (1,222 rows, 26 with an evaluation; sha256
`2b764501…`, the record `docs/composition_w5.md` uses).

## What changed

1. `metrics_logger/metrics_writer.py` writes `train/ce_loss`, `train/utf8_bytes`, `val/groups/english_bpb`,
   `val/groups/code_bpb`, `val/groups/indic_mean_bpb`, `val/three_group_bpb` and each slice's
   `val/slices/<slice>/{bpb,nll_nats,utf8_bytes,scored_tokens}` (`VAL_SLICE`, like `ACT_LAYER`).
   `metrics_logger/g5_adapter.py` no longer drops `train/ce_loss` and `train/utf8_bytes`; `G5_ONLY` is
   `loss_total` and `val/perplexity`. Private panels 44 (training bits per byte), 45 (validation BPB by slice),
   46 (three groups) and the bits-per-byte line of 37 read these names, so on main they had no data for a run
   logged with `--logger-factory g5_adapter:make_writer`.
2. `public-page/exporter.py` `without_initial_training()` also treats `validation_loss` and `validation_bpb` as the
   step-0 evaluation. The G8 file's step-0 row has those names, not G5's `val/...`, so on main the trainer's
   `loss_ntp: 0.0` placeholder in that row was kept and drawn as the first point of the public loss chart.

## Runs

| | main `83af1b61` | this branch |
|---|---|---|
| The 5 new tests (`before.txt`) | 4 failed, 1 passed | 5 passed |
| G8 file, metrics_raw rows from the dry run 2 replay | 16,849 | 20,955 |
| Panel 37 and 44 inputs (`train/ce_loss`, `train/scored_tokens`, `train/utf8_bytes`), of 3,663 values | 1,221 | 3,663 |
| Panel 37 (bits-per-byte line), points equal to the trainer's own file | 0 of 1,221 | 1,221 of 1,221 |
| Panel 44, points equal to the trainer's own file | 0 of 1,221 | 1,221 of 1,221 |
| Panel 45, points equal to the trainer's own file | 0 of 390 | 390 of 390 |
| Panel 46, points equal to the trainer's own file | 0 of 104 | 104 of 104 |
| Public training loss | 308 points, the first (step 0, 0.0) | 307 points, the first (step 1, 10.2705), the same points as the trainer's own file |

"The trainer's own file" is the same record loaded directly as run `dryrun2-1234`, which panels 37 and 44 to 46 and
the public chart already read correctly on main.

The passing test on main checks that other `val/slices` and `val/groups` names are still skipped.

## Tests (`tests.txt`)

- `teams/08-monitoring`, with the ClickHouse server and `CLICKHOUSE_URL` set: 945 passed (main: 940 passed; the 5
  are new).
- `teams/08-monitoring` with no server: 917 passed, 28 skipped (main: 913 passed, 27 skipped). The new public-page
  test skips like the other live tests.
- Team 05's 8 tests that use the adapter: 37 passed, 2 skipped (CUDA unavailable), the same as on main.

## Speed

| Stage (dry run 2, 1,222 rows) | Wall time |
|---|---|
| Adapter replay into `g8/metrics.jsonl` | 0.09 s |
| Parse with `clickhouse/load_jsonl.py` | 0.03 s |
| Whole replay script, cold start | 0.18 s |
| Load into ClickHouse (0.38 s), then panels 37 and 44 to 46 and the public chart, twice each (0.10 s) | 0.56 s |

- No Python loops over tokens, rows or documents were added. Per logged row, `MetricsWriter.write()` makes one regex
  match per metric name, as it already did for `ACT_LAYER`.
- No device syncs: the trainer passes plain Python numbers; `grep_audit.txt` has no hit on a changed line.
- The CUDA sync check: TODO on CUDA (nothing here runs on a GPU).

## Commands

From the repo root, with a ClickHouse server on 127.0.0.1:8123:

```bash
python3 -I teams/08-monitoring/clickhouse/load_jsonl.py --run-id dryrun2-1234 teams/05-architecture/results/dryrun2-1234/metrics.jsonl
python3 -I teams/08-monitoring/jobs/2026-12-14-g8-panel-names/replay_dryrun2_g8.py . out/t08-g8-replay
python3 -I teams/08-monitoring/jobs/2026-12-14-g8-panel-names/panels_on_clickhouse.py . out/t08-g8-replay/g8/metrics.jsonl dryrun2-1234-g8 dryrun2-1234
cd teams/08-monitoring && CLICKHOUSE_URL=http://127.0.0.1:8123 python3 -m pytest -q -p no:cacheprovider alarms cost data_run grafana metrics metrics_logger public-page clickhouse/tests
```

Logs: `e2e_run.log` (this branch), `e2e_before.log` (main), `tests.txt`, `before.txt`, `grep_audit.txt`.

## Not covered

- No real training run was logged through the adapter; the input is dry run 2's record, replayed row by row as the
  trainer's `log()` passes it.
- Grafana itself was not opened; the panel SQL from `grafana/private_v1.json` was run on ClickHouse directly.
- The live tail `clickhouse/watch_jsonl.py` was not run. It parses lines with the same `load_jsonl` parser used here.
- `val/encoded_utf8_bytes` is still skipped with a warning: no panel reads it.
