"""B5 helpers, used by b5_run.sh and b5_sweep.sh. IDs, counts, hashes and timings only: never document text.

  python3 b5_tools.py memwatch <pid> <out.txt>          peak total RSS of <pid> and all its descendants (sampled every 0.5 s)
  python3 b5_tools.py compare <runA> <runB>              field-level comparison of two run folders (<run>/shards)
  python3 b5_tools.py report <cores> <run> [<run> ...]   rate table, memory, swap, and tokens/s per lane

A run folder holds: shards/ (the --out of run_shards.py), run.log (its stdout), time.txt (its stderr, ending with
/usr/bin/time's report), mem.txt (memwatch), swap_before.txt / swap_after.txt, settings.txt, shards.sha256, verify.txt.
"""
import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

DATA = (".bin", ".idx.npy", ".docs.parquet")
TIMING = {"seconds", "peak_rss_mb"}  # per-part fields of shards_summary.json that run_shards.py says vary from run to run


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def flat(d, prefix=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from flat(v, f"{prefix}{k}.")
    elif isinstance(d, list):
        for i, v in enumerate(d):
            yield from flat(v, f"{prefix}[{i}].")
    else:
        yield prefix.rstrip("."), d


def memwatch(pid, out):
    pid, peak, peak_n, samples = int(pid), 0, 0, 0
    while True:
        ps = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss="], capture_output=True, text=True).stdout.split("\n")
        rows = [tuple(map(int, r.split())) for r in ps if r.strip()]
        alive = {p for p, _, _ in rows}
        if pid not in alive:
            break
        kids, tree = {}, {pid}
        for p, pp, _ in rows:
            kids.setdefault(pp, []).append(p)
        todo = [pid]
        while todo:
            for c in kids.get(todo.pop(), []):
                if c not in tree:
                    tree.add(c)
                    todo.append(c)
        total = sum(rss for p, _, rss in rows if p in tree)  # KB
        samples += 1
        if total > peak:
            peak, peak_n = total, len(tree)
        time.sleep(0.5)
    Path(out).write_text(f"peak_total_rss_kb {peak}\npeak_total_rss_gib {peak / 1048576:.2f}\n"
                         f"processes_at_peak {peak_n}\nsamples {samples}\n")


def kinds(folder):
    files = sorted(p.name for p in folder.iterdir() if p.is_file())
    pick = {
        "data files (.bin, .idx.npy, .docs.parquet)": [f for f in files if f.endswith(DATA)],
        "manifests": [f for f in files if f.endswith(".json") and not f.endswith(".quality_report.json")
                      and f not in ("cleaning_pipeline.json", "shards_summary.json")],
        "quality reports": [f for f in files if f.endswith(".quality_report.json")],
        "dumps (.dump.md)": [f for f in files if f.endswith(".dump.md")],
    }
    return files, pick


def compare(a, b):
    A, B = Path(a) / "shards", Path(b) / "shards"
    fa, pick = kinds(A)
    fb, _ = kinds(B)
    print(f"# {Path(a).name} vs {Path(b).name}")
    print(f"files: {len(fa)} and {len(fb)}; only in one: {sorted(set(fa) ^ set(fb)) or 'none'}")
    for kind, files in pick.items():
        same = [f for f in files if (B / f).exists() and sha(A / f) == sha(B / f)]
        line = f"{kind}: byte-identical {len(same)} of {len(files)}"
        if kind in ("manifests", "quality reports") and len(same) < len(files):
            diff = Counter()
            for f in files:
                if (B / f).exists():
                    x, y = dict(flat(json.loads((A / f).read_text()))), dict(flat(json.loads((B / f).read_text())))
                    diff.update(k for k in set(x) | set(y) if x.get(k) != y.get(k))
            line += f"; fields that differ (in how many files): {dict(sorted(diff.items()))}"
        print(line)
    for f in ("cleaning_pipeline.json",):
        if (A / f).exists():
            print(f"{f}: {'byte-identical' if (B / f).exists() and sha(A / f) == sha(B / f) else 'DIFFERS'}")
    f = "shards_summary.json"
    if (A / f).exists() and (B / f).exists():
        if sha(A / f) == sha(B / f):
            print(f"{f}: byte-identical")
        else:
            x, y = dict(flat(json.loads((A / f).read_text()))), dict(flat(json.loads((B / f).read_text())))
            keys = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
            timing = [k for k in keys if k.rsplit(".", 1)[-1] in TIMING]
            other = [k for k in keys if k not in timing]
            print(f"{f}: differs in {len(keys)} fields: {len(timing)} timing fields (per-part seconds / peak_rss_mb, "
                  f"which run_shards.py records and says vary between runs); other fields: {other or 'none'}")
    print()


def wall_and_rss(time_txt):
    t = time_txt.read_text(errors="replace")
    m = re.search(r"([\d.]+) real", t)
    if m:
        wall = float(m.group(1))
    else:
        m = re.search(r"Elapsed \(wall clock\) time.*?: (?:(\d+):)?(\d+):([\d.]+)", t)
        wall = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else float("nan")
    m = re.search(r"(\d+)\s+maximum resident set size", t)  # macOS: bytes
    rss = int(m.group(1)) / 2 ** 30 if m else None
    if rss is None:
        m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", t)  # Linux: KB
        rss = int(m.group(1)) / 2 ** 20 if m else float("nan")
    return wall, rss


def swap_mb(p):
    m = re.search(r"used = ([\d.]+)M", p.read_text()) if p.exists() else None
    return float(m.group(1)) if m else float("nan")


def report(cores, *runs):
    cores = int(cores)
    print(f"cores = {cores} (tok/s/core = tok/s / {cores}, whatever the workers and threads)")
    print(f"{'run':<8}{'workers':>8}{'rayon':>6}{'docs':>10}{'tokens':>14}{'wall_s':>9}{'tok/s':>11}{'tok/s/core':>12}"
          f"{'MB/s':>8}{'rss_max':>9}{'rss_tot':>9}{'swap+':>8}")
    lanes = {}
    for r in map(Path, runs):
        s = dict(l.split("=", 1) for l in (r / "settings.txt").read_text().split() if "=" in l)
        docs = tokens = chars = 0
        for m in (r / "shards").glob("*.json"):
            d = json.loads(m.read_text())
            if d.get("schema_version") == "shard-v1":
                docs += d["doc_count"]
                tokens += d["token_count"]
        for m in (r / "shards").glob("*.docs.parquet"):
            import pyarrow.parquet as pq
            chars += sum(pq.read_table(m, columns=["n_chars"]).column(0).to_pylist())
        wall, rss = wall_and_rss(r / "time.txt")
        tot = re.search(r"peak_total_rss_gib ([\d.]+)", (r / "mem.txt").read_text()) if (r / "mem.txt").exists() else None
        swap = swap_mb(r / "swap_after.txt") - swap_mb(r / "swap_before.txt")
        tps = tokens / wall
        print(f"{r.name:<8}{s.get('workers', '?'):>8}{s.get('rayon', '?'):>6}{docs:>10,}{tokens:>14,}{wall:>9.1f}{tps:>11,.0f}"
              f"{tps / cores:>12,.0f}{chars / wall / 1e6:>8.1f}{rss:>8.2f}G{(tot.group(1) + 'G') if tot else '?':>9}{swap:>7.0f}M")
        summary = json.loads((r / "shards" / "shards_summary.json").read_text())
        for part, e in summary["parts"].items():
            if e.get("status") == "written" and e.get("seconds"):
                lanes.setdefault(e["pack_id"], []).append((r.name, e["tokens"], e["seconds"], e.get("peak_rss_mb")))
    print("\nrss_max: /usr/bin/time's maximum resident set size (the largest single process, children included as a max, not a sum).")
    print("rss_tot: memwatch's peak of the SUM over run_shards.py and all its writer processes: what has to fit in RAM.")
    print("swap+: swap used after minus before. Anything above 0 means the run swapped, and its rate is not clean.")
    print("MB/s: characters of the sharded docs (n_chars) / wall_s / 1e6, to set next to #516's MB/s (approximate: chars, not bytes).")
    print("wall_s includes start-up: imports (about 4 s per part, each part a fresh process), tokenizer load, provenance, verify.")
    print("\nper pack (shards_summary.json): tokens / that part's own seconds, one writer's rate (with workers > 1 parts overlap in time)")
    print(f"{'pack':<22}" + "".join(f"{n:>22}" for n in [Path(r).name for r in runs]))
    for pack in sorted(lanes):
        cells = {name: (t, sec, mb) for name, t, sec, mb in lanes[pack]}
        row = f"{pack:<22}"
        for name in [Path(r).name for r in runs]:
            t, sec, mb = cells.get(name, (0, 0, None))
            row += f"{(f'{t / sec:,.0f} tok/s {mb:,.0f}MB') if sec else '-':>22}"
        print(row)
    print("\nreference, 19 Nov rehearsal (jobs/logs/2026-11-19-first-training-rehearsal-38packs/README.md):")
    print("  1,132,509,915 tokens in 1,725 s on 32 vCPU = about 656,527 tok/s, about 20,516 tok/s per vCPU;")
    print("  48 parts of all 38 packs, one writer process for every part in turn (code of 19 Nov), shard stage peak 18.8 GB.")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    {"memwatch": memwatch, "compare": compare, "report": report}[cmd](*args)
