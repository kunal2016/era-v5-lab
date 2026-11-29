#!/usr/bin/env bash
# B5 sweep: one timed run_shards.py run per worker count, to find the setting with the highest tokens/s/core that fits in
# RAM without swapping. Not the B5 result: b5_run.sh then runs the chosen WORKERS twice. Run from the era-v5-lab
# repository root with the venv active.
#
#   RUN_DIR=out/pipeline/b5-lanes TOKENIZER=inputs/b5/tokenizer.json WS="1 4 6" caffeinate -i bash ../b5_sweep.sh
#
# OUT defaults to lab5-b5-b6/b5_sweep (kept apart from the B5 runs in lab5-b5-b6/b5_out).
#   OUT/env.txt  OUT/w1/  OUT/w4/  OUT/w6/  OUT/compare.txt (each against w1)  OUT/compare_fields.txt  OUT/rate.txt
# Each wN tokenizes with RAYON_NUM_THREADS = cores / N, so N writers together use every core once.
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/b5_lib.sh"
OUT=${OUT:-$B5_HERE/b5_sweep}
WS=${WS:-1 4 6}
for w in $WS; do [ ! -e "$OUT/w$w" ] || { echo "$OUT/w$w already exists: use a new OUT (nothing written)"; exit 1; }; done
mkdir -p "$OUT"
write_env "$OUT/env.txt"
echo "B5 sweep: workers $WS, $CORES cores, results in $OUT"

names=()
for w in $WS; do
  timed_run "w$w" "$w"
  names+=("w$w")
  sleep 20  # let the machine cool down and memory settle between runs
done

: > "$OUT/compare.txt"
: > "$OUT/compare_fields.txt"
for n in "${names[@]:1}"; do
  sha_diff "${names[0]}" "$n" "$OUT/compare.txt"
  python -I "$B5_HERE/b5_tools.py" compare "$OUT/${names[0]}" "$OUT/$n" | tee -a "$OUT/compare_fields.txt"
done
python -I "$B5_HERE/b5_tools.py" report "$CORES" "${names[@]/#/$OUT/}" | tee "$OUT/rate.txt"
echo
echo "Pick the WORKERS with the highest tok/s/core whose rss_tot stays under about 14 GiB and whose swap+ is 0,"
echo "then run the B5 pair: WORKERS=<it> bash ../b5_run.sh"
