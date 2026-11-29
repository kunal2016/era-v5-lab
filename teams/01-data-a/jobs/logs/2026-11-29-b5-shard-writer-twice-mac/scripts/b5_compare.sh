#!/usr/bin/env bash
# B5 A/B: the 19 Nov shard configuration against the proposed one, twice each, on the same input, machine and code.
# Only the shard step's settings differ:
#   A (19 Nov): run_shards.py with no --workers (1 writer), RAYON_NUM_THREADS unset (the tokenizer uses every core), --no-verify
#   B (proposed): the same plus --workers $B_WORKERS; RAYON_NUM_THREADS still unset, so run_shards.py sets it to cores / workers
#                 (run_shards.py line 429), which is what the pipeline does with "shards": {"workers": N}
# verify_shards.py runs after each timed run, untimed, as the 19 Nov pipeline did. Runs interleave (a1 b1 a2 b2) so a change
# in the machine's state during the session hits both configurations. Run from the era-v5-lab root with the venv active.
#
#   RUN_DIR=out/pipeline/b5-lanes TOKENIZER=inputs/b5/tokenizer.json B_WORKERS=6 caffeinate -i bash ../b5_compare.sh
#
# OUT defaults to lab5-b5-b6/b5_compare: OUT/a1 a2 b1 b2, compare.txt, compare_fields.txt, rate.txt
set -euo pipefail
source "$(cd "$(dirname "$0")" && pwd)/b5_lib.sh"
OUT=${OUT:-$B5_HERE/b5_compare}
B_WORKERS=${B_WORKERS:-6}
for n in a1 b1 a2 b2; do [ ! -e "$OUT/$n" ] || { echo "$OUT/$n already exists: use a new OUT (nothing written)"; exit 1; }; done
mkdir -p "$OUT"
write_env "$OUT/env.txt"
echo "B5 A/B: A = 19 Nov (1 writer), B = --workers $B_WORKERS; $CORES cores; results in $OUT"

config_run a1 ""
sleep 15
config_run b1 "$B_WORKERS"
sleep 15
config_run a2 ""
sleep 15
config_run b2 "$B_WORKERS"

: > "$OUT/compare.txt"
: > "$OUT/compare_fields.txt"
for pair in "a1 a2" "b1 b2" "a1 b1"; do
  set -- $pair
  sha_diff "$1" "$2" "$OUT/compare.txt"
  python -I "$B5_HERE/b5_tools.py" compare "$OUT/$1" "$OUT/$2" | tee -a "$OUT/compare_fields.txt"
done
python -I "$B5_HERE/b5_tools.py" report "$CORES" "$OUT/a1" "$OUT/a2" "$OUT/b1" "$OUT/b2" | tee "$OUT/rate.txt"
for n in a1 a2 b1 b2; do
  awk -v n=$n '/ real/{w=$1;u=$3;s=$5} /involuntary/{i=$1} END{printf "%s: busy cores %.2f of '"$CORES"' (user+sys / wall), involuntary switches %d\n", n, (u+s)/w, i}' "$OUT/$n/time.txt"
done | tee -a "$OUT/rate.txt"
