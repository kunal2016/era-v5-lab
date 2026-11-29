"""B5: copy the evidence of every run into the PR folder: text files only (settings, timing, memory, swap, hashes, verify,
logs, summaries), never shard data, parquet, dumps or the tokenizer. Local paths and the host name are replaced.

  python3 -I b5_collect.py <dest>     run from lab5-b5-b6; dest is the PR folder inside the clone
"""
import hashlib
import re
import shutil
import socket
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE / "era-v5-lab"
RUN = REPO / "out" / "pipeline" / "b5-lanes"
DEST = Path(sys.argv[1]).resolve()
HOST = socket.gethostname().split(".")[0]
SUBS = [(str(REPO) + "/", ""), (str(REPO), "."), (str(HERE) + "/", "<lab5-b5-b6>/"), (str(HERE), "<lab5-b5-b6>"),
        (str(Path.home()), "~"), (HOST, "<host>")]
RUN_FILES = ["settings.txt", "run.log", "time.txt", "mem.txt", "swap_before.txt", "swap_after.txt", "shards.sha256", "verify.txt"]
TOP = ["env.txt", "compare.txt", "compare_fields.txt", "rate.txt"]
BLOCKED = re.compile(r"\.(parquet|arrow|zst|gz|zip|tar|bin|pt|safetensors|npy)$|\.dump\.md$|tokenizer\.json$")


def put(src, rel):
    src, dst = Path(src), DEST / rel
    if BLOCKED.search(src.name):
        sys.exit(f"refusing {src}")
    text = src.read_text(encoding="utf-8", errors="replace")
    for a, b in SUBS:
        text = text.replace(a, b)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8")


readme = (DEST / "README.md").read_text() if (DEST / "README.md").exists() else None  # written by hand: kept
if DEST.exists():
    shutil.rmtree(DEST)
if readme is not None:
    DEST.mkdir(parents=True)
    (DEST / "README.md").write_text(readme)

for f in ["b5_inputs.sh", "b5_lib.sh", "b5_run.sh", "b5_sweep.sh", "b5_tools.py", "b5_collect.py", "b5_compare.sh", "b5_pipeline_38.json", "b5_per_pack.py", "b5_shard_check.py"]:
    put(HERE / f, f"scripts/{f}")

RUN38 = REPO / "out" / "pipeline" / "b5-38packs"
put(RUN38 / "pipeline_manifest.json", "38packs_pipeline/pipeline_manifest.json")
put(RUN38 / "cleaning_pipeline.json", "38packs_pipeline/cleaning_pipeline.json")
put(RUN38 / "shards" / "shards_summary.json", "38packs_pipeline/shards_stage_summary.json")
put(REPO / "out/b5/pipeline_38.log", "38packs_pipeline/pipeline.log")
put(REPO / "out/b5/pipeline_38.time", "38packs_pipeline/pipeline.time")

for src, name, runs in [("b5_out_38", "38packs_pair", ["run1", "run2"]),
                        ("b5_compare_38", "38packs_ab_old_vs_new", ["a1", "b1", "a2", "b2"]),
                        ("b5_sweep_38", "38packs_sweep", ["w1", "w6", "w8", "w12"]),
                        ("b5_out_38_splitall", "38packs_splitall_pair", ["run1", "run2"])]:
    for f in TOP:
        if (HERE / src / f).exists():
            put(HERE / src / f, f"{name}/{f}")
    for r in runs:
        for f in RUN_FILES:
            put(HERE / src / r / f, f"{name}/{r}/{f}")
        put(HERE / src / r / "shards" / "shards_summary.json", f"{name}/{r}/shards_summary.json")
        for extra in ("check_shard.json", "shard_check.txt"):  # the independent audits, where they were run
            if (HERE / src / r / extra).exists():
                put(HERE / src / r / extra, f"{name}/{r}/{extra}")


# the same for the 38-pack input
def digest(text):
    kept = [l for l in text.splitlines() if l.strip() and not l.endswith("shards_summary.json")]
    return len(kept), hashlib.sha256(("\n".join(kept) + "\n").encode()).hexdigest()
pipe = sorted(p for p in (RUN38 / "shards").iterdir() if p.is_file())
rows = [("pipeline shard stage", "\n".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  ./{p.name}" for p in pipe) + "\n")]
rows += [(f"sweep {w}", (HERE / f"b5_sweep_38/{w}/shards.sha256").read_text()) for w in ("w1", "w6", "w8", "w12")]
rows += [(f"pair {r}", (HERE / f"b5_out_38/{r}/shards.sha256").read_text()) for r in ("run1", "run2")]
rows += [(f"A/B {r}", (HERE / f"b5_compare_38/{r}/shards.sha256").read_text()) for r in ("a1", "b1", "a2", "b2")]
out = ["# 38-pack input: every shard write compared without shards_summary.json (same rule as cross_check.txt)", ""]
ds = set()
for label, text in rows:
    n, d = digest(text); ds.add(d); out.append(f"{label:<28} {n} files  {d}")
out += ["", f"distinct digests: {len(ds)} ({'all identical' if len(ds) == 1 else 'DIFFER'})"]
# the --split all pair writes the same train files plus validation shards: its train files against the train-only writes
def train_only(text):
    return "".join(l + "\n" for l in text.splitlines() if "-validation-" not in l)
out += ["", "# --split all pair: its files other than validation shards (cleaning_pipeline.json and the 38 train shards)"]
import json, re
MAN = re.compile(r"-train-\d{6}\.json$")  # the train shard manifests: they record created_by, the commit that ran
def no_manifests(text):
    return "".join(l + "\n" for l in text.splitlines() if not MAN.search(l))
ref = digest(no_manifests((HERE / "b5_out_38/run1/shards.sha256").read_text()))[1]
for r in ("run1", "run2"):
    t = train_only((HERE / f"b5_out_38_splitall/{r}/shards.sha256").read_text())
    n, d = digest(t)
    n2, d2 = digest(no_manifests(t))
    out.append(f"{'split-all ' + r + ' (train files)':<28} {n} files  {d}")
    out.append(f"{'  without the 38 manifests':<28} {n2} files  {d2}  {'= pair run1 without its manifests' if d2 == ref else 'DIFFERS from pair run1'}")
fields = set()
for m in (HERE / "b5_out_38/run1/shards").glob("*-train-*.json"):
    if m.name.endswith(".quality_report.json"):
        continue
    a, b = json.loads(m.read_text()), json.loads((HERE / "b5_out_38_splitall/run1/shards" / m.name).read_text())
    fields |= {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
out.append(f"train manifests, split-all run1 against pair run1: fields that differ: {sorted(fields)} "
           "(created_by is the commit that ran: d3fb672b for the pair, bcb1f39c = d3fb672b + this README for the split-all pair)")
for r in ("run1", "run2"):
    lines = [l for l in (HERE / f"b5_out_38_splitall/{r}/shards.sha256").read_text().splitlines() if "-validation-" in l]
    n, d = digest("\n".join(lines) + "\n")
    out.append(f"{'split-all ' + r + ' (validation)':<28} {n} files  {d}")
(DEST / "cross_check_38packs.txt").write_text("\n".join(out) + "\n")
print("\n".join(out))


total = sum(p.stat().st_size for p in DEST.rglob("*") if p.is_file())
print(f"{sum(1 for p in DEST.rglob('*') if p.is_file())} files, {total / 1024:.0f} KiB in {DEST}")

