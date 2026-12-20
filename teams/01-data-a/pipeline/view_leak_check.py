#!/usr/bin/env python3
"""view_leak_check.py - the leak summary the trainer needs (--leak-check), for the train shards of a frozen store view.

WHY. With --mixture-config, train_week2.py refuses to start without --leak-check, and mainrun.sbatch holds such a job (#1866): a
leak_summary.json that covers the loader's own shards against the held-out file the run scores (heldout_v1), read with the
dictionary's byte table (mixture_source.check_leak_summary). Team 5's lab5/heldout_guard/heldout_leak_check.py writes it, but it takes
the shard folders on the command line and reads each folder's manifests only (not its subfolders). A frozen view
(frozen_store_view.py) holds one committed attempt folder per part, so a full run's list can pass the shell's limit on the length of a
command line. This first checks the view as frozen_store_view.py check does (its done markers are the ones the freeze recorded, every listed
object is present at its size and sha256, the store catalog is the frozen one), so a live store or a view changed after its freeze is
refused. It then lists the view's shard folders the way the loader does (store_layout.committed_manifests: only the shard manifests the
done markers list) and refuses a folder that holds any other shard manifest, because heldout_leak_check reads every manifest of the
folders it is given. Only then does it run heldout_leak_check in this process with that list. It writes nothing of its own:
leak_summary.json and leaks.csv in --out are heldout_leak_check's. Any earlier leak_summary.json and leaks.csv in --out are removed
before anything is checked, so a refused or failed run never leaves a summary from an earlier run for the trainer to read.

It is a step after the finish, on the training side (RUNBOOK_streamed_run.md): it checks and reports; it removes nothing and does not
change the finish. What a leak means for the corpus is #1990's question.

Usage (from the repository root, on the machine that has the view):
    python3 -I teams/01-data-a/pipeline/view_leak_check.py --view <frozen view> \
        --heldout teams/05-architecture/heldout_v1/data/heldout_v1.jsonl --tokenizer <the manifests' p1536 tokenizer.json> \
        --byte-table <the dictionary's plain byte table folder> --out <new folder>
Exit code: heldout_leak_check's (0 no leak, 1 a leak, 2 refused), or 2 when the view does not check (not a frozen view, changed
since its freeze, or a shard folder holding a manifest no done marker lists).
"""
import argparse
import importlib.util
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frozen_store_view as fsv  # noqa: E402
import store_layout as sl  # noqa: E402

HELDOUT_LEAK_CHECK = HERE.parents[1] / "05-architecture" / "lab5" / "heldout_guard" / "heldout_leak_check.py"
OUTPUTS = ("leak_summary.json", "leaks.csv")    # heldout_leak_check's files in --out


def shard_folders(view):
    """The folders of the view's committed shard manifests, sorted: the loader's shard set (train and validation; the check keeps the
    train ones). Raises store_layout.StoreLayoutError when a done marker or a listed object does not check, or when a folder holds a
    shard manifest that no done marker lists (heldout_leak_check would read it)."""
    listed = {Path(p).resolve() for p in sl.committed_manifests(view, sl.is_shard_manifest)}
    folders = sorted({p.parent for p in listed})
    unlisted = sorted(str(q) for f in folders for q in f.iterdir() if q.is_file() and sl.is_shard_manifest(q.name)
                      and q.resolve() not in listed)
    if unlisted:
        raise sl.StoreLayoutError(f"{len(unlisted)} shard manifest(s) in the view's folders are not listed by a done marker, "
                                  f"for example {unlisted[0]}")
    return [str(f) for f in folders]


def remove_old_outputs(out):
    """Removes leak_summary.json and leaks.csv left in --out by an earlier run; returns the names removed."""
    gone = []
    for name in OUTPUTS:
        f = Path(out) / name
        if f.is_file():
            f.unlink()
            gone.append(name)
    return gone


def load_heldout_leak_check():
    spec = importlib.util.spec_from_file_location("heldout_leak_check", HELDOUT_LEAK_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--view", required=True, help="the frozen store view (frozen_store_view.py freeze), as the loader reads it")
    ap.add_argument("--heldout", required=True, help="the held-out JSONL file the run scores (train_week2.py --heldout-data)")
    ap.add_argument("--tokenizer", required=True, help="the manifests' tokenizer file (for dictionary shards: its p1536 tokenizer.json)")
    ap.add_argument("--byte-table", help="dictionary shards: the folder of the dictionary's plain byte table")
    ap.add_argument("--out", required=True, help="new folder for leak_summary.json and leaks.csv")
    a = ap.parse_args(argv)
    gone = remove_old_outputs(a.out)       # first: a refused or failed run must leave no earlier summary for the trainer
    if gone:
        print(f"removed {', '.join(gone)} of an earlier run from {a.out}")
    if not sl.is_store(a.view):
        print(f"refused: {a.view} is not a store or a frozen view (no done/ folder)")
        return 2
    if not (Path(a.view) / "FROZEN.json").is_file():
        print(f"refused: {a.view} is not a frozen view (no FROZEN.json): run frozen_store_view.py freeze and check the view, "
              "never the live store")
        return 2
    notes = []
    problems = fsv.check(a.view, notes)
    if problems:
        print("refused: the view does not check: " + "; ".join(problems))
        return 2
    for note in notes:
        print(f"note: {note}")
    try:
        folders = shard_folders(a.view)
    except sl.StoreLayoutError as e:
        print(f"refused: the view does not check: {e}")
        return 2
    if not folders:
        print(f"refused: the view {a.view} lists no shard manifest")
        return 2
    print(f"{len(folders)} shard folders in the view {a.view}")
    args = ["--train", *folders, "--heldout", a.heldout, "--tokenizer", a.tokenizer, "--out", a.out]
    if a.byte_table:
        args += ["--byte-table", a.byte_table]
    started = time.perf_counter()
    code = load_heldout_leak_check().main(args)
    print(f"heldout_leak_check: exit {code}, {len(folders)} shard folders, {time.perf_counter() - started:.1f} s "
          "(record this for the full-scale rehearsal in RUNBOOK_streamed_run.md)")
    return code


if __name__ == "__main__":
    sys.exit(main())
