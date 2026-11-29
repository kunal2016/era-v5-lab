#!/usr/bin/env bash
# B5: copy the 14 parts named in b5_pipeline.json from Cap1-packs into inputs/b5/, by sha256 against the tracked
# sample v0 manifest (Cap1-packs uses <pack>/Part_1|Part_2|Heldout names, so files are matched by hash, not by name).
# Also copies the manifest (as sample_manifest.json) and the p1536 tokenizer. Run from the era-v5-lab repository root.
#
#   CAP1=~/era5/capstone/audit/Cap1-packs TOKENIZER=~/era5/capstone/tokenizer.json \
#   [CONFIG=<lab5-b5-b6>/b5_pipeline_38.json] bash ~/era5/capstone/lab5-b5-b6/b5_inputs.sh
# CONFIG (default b5_pipeline.json) names the parts (stages.clean.only) and the folder (stages.clean.input).
set -euo pipefail
: "${CAP1:?set CAP1 to the Cap1-packs folder}"
: "${TOKENIZER:?set TOKENIZER to the p1536 tokenizer.json}"
HERE=$(cd "$(dirname "$0")" && pwd)
CONFIG=${CONFIG:-$HERE/b5_pipeline.json}
DEST=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['stages']['clean']['input'])" "$CONFIG")
MAN=teams/01-data-a/jobs/2026-11-02-tokenizer-sample-v0-clean/tokenizer_sample_v0_manifest.json

[ "$(shasum -a 256 "$MAN" | cut -d' ' -f1)" = 7fd647c8d4662d17e2310efbcc20981d70656fdad2fabb7663c266a2153a1b7e ] \
  || { echo "$MAN is not the sample v0 manifest 7fd647c8…"; exit 1; }
[ "$(shasum -a 256 "$TOKENIZER" | cut -d' ' -f1)" = e6b93a93a60520d7b1af2e9242485f443b5596a1e116b8f8798d83bbad25a64b ] \
  || { echo "$TOKENIZER is not p1536 e6b93a93…"; exit 1; }
[ ! -e "$DEST" ] || { echo "$DEST already exists"; exit 1; }

python3 -I - "$CAP1" "$MAN" "$CONFIG" "$DEST" <<'PY'
import hashlib, json, shutil, sys
from pathlib import Path
cap1, man, cfg, dest = Path(sys.argv[1]), json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), Path(sys.argv[4])
want = set(cfg["stages"]["clean"]["only"])
by_sha = {s["sha256"]: s["path"] for s in man["shards"]}
done = set()
for f in sorted(cap1.rglob("*.parquet")):
    p = by_sha.get(hashlib.sha256(f.read_bytes()).hexdigest())
    if p in want and p not in done:
        dst = dest / p
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
        done.add(p)
        print(f"{p}  <-  {f}")
missing = sorted(want - done)
if missing:
    sys.exit(f"not found in {cap1} (by sha256): {missing}")
print(f"{len(done)} of {len(want)} parts copied, each matching the manifest's sha256")
PY
cp "$MAN" "$DEST/sample_manifest.json"
cp "$TOKENIZER" "$DEST/tokenizer.json"
mkdir -p out/b5
echo "$DEST ready"
