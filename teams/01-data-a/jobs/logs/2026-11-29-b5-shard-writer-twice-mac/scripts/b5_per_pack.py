"""B5: one row per pack, the runs side by side: docs, tokens, each run's seconds, one writer's tokens/s and peak memory,
and whether every file of the pack (.bin, .idx.npy, .docs.parquet, .json, .quality_report.json, .dump.md) has the same
sha256 in every run. Reads only shards_summary.json and shards.sha256 of each run folder: IDs, counts and hashes.

  python3 -I b5_per_pack.py <out.md> <title> <label>=<run folder> [<label>=<run folder> ...]
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

out, title, pairs = Path(sys.argv[1]), sys.argv[2], [a.split("=", 1) for a in sys.argv[3:]]
LANE = {"cadj": "code-adjacent", "code": "code", "en": "english", "ind": "indic", "math": "math", "sci": "science"}

runs = []
for label, folder in pairs:
    f = Path(folder)
    sj = f / "shards_summary.json" if (f / "shards_summary.json").exists() else f / "shards" / "shards_summary.json"
    summary = json.loads(sj.read_text())["parts"]
    parts = {v["pack_id"]: v for v in summary.values() if v.get("status") == "written"}
    hashes = defaultdict(dict)  # pack -> file -> sha256
    for line in (f / "shards.sha256").read_text().splitlines():
        sha, name = line.split(maxsplit=1)
        name = name.removeprefix("./")
        for pack in parts:
            if name.startswith(pack + "-train-"):
                hashes[pack][name] = sha
    runs.append((label, parts, hashes))

packs = sorted(runs[0][1])
lines = [f"# {title}", "",
         "One row per pack. **s** = that pack's own seconds (from `shards_summary.json`); **tok/s** = tokens ÷ s, one writer's "
         "rate (with several writers, packs run at the same time, so these don't add up to the run's wall time); **MB** = peak "
         "memory of the process that wrote it. **sha256** = the pack's `.bin` (first 12 hex digits) and whether **all 6 files** "
         "of the pack match in every run.", ""]
head = "| Pack | Lane | Docs | Tokens |" + "".join(f" {l} s | {l} tok/s | {l} MB |" for l, _, _ in runs) + " `.bin` sha256 | All 6 files identical in every run |"
lines += [head, "|" + "---|" * (4 + 3 * len(runs) + 2)]
all_ok = 0
tot = defaultdict(float)
for p in packs:
    first = runs[0][1][p]
    row = f"| {p} | {LANE[p.split('-')[0]]} | {first['docs']:,} | {first['tokens']:,} |"
    for label, parts, _ in runs:
        e = parts[p]
        row += f" {e['seconds']:.1f} | {e['tokens'] / e['seconds']:,.0f} | {e['peak_rss_mb']:,.0f} |"
        tot[label] += e["seconds"]
    files = [r[2][p] for r in runs]
    same = all(h == files[0] for h in files) and len(files[0]) == 6
    all_ok += same
    binsha = next(v for k, v in files[0].items() if k.endswith(".bin"))
    for label, parts, _ in runs:
        assert parts[p]["docs"] == first["docs"] and parts[p]["tokens"] == first["tokens"], (p, label)
    lines.append(row + f" `{binsha[:12]}` | {'✅ yes' if same else '❌ NO'} |")
lines += ["", f"**{all_ok} of {len(packs)} packs**: all 6 files have the same sha256 in every run "
          f"({', '.join(l for l, _, _ in runs)}). Docs and tokens per pack are equal in every run.", "",
          "Sum of the packs' own seconds (writer-seconds): " + ", ".join(f"{l} {tot[l]:,.0f} s" for l, _, _ in runs) + "."]
out.write_text("\n".join(lines) + "\n")
print("\n".join(lines[-3:]))
