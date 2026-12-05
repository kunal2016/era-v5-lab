r"""Special-token text in a SAMPLE of packs that are not downloaded yet (TSAI, 5 Dec, after Team 3's #1470 finding).

For each pack it takes files from Team 2's file lists (source_list_v1_files*.csv: the pinned Hub revision and path),
spread evenly over the pack's list, and reads only the first documents of each, streamed from the Hub, never the whole file:
Parquet row groups until --docs documents, or JSON lines until --docs lines. Every string field of a JSON line is
scanned (the converter's text field is not fixed yet), and the fields that hold a tag are counted
(`fields_with_special`); in Parquet, the `text` column (or every string column when there is none). It counts the documents that hold the literal text of any special added token of the release tokenizer, per
token, and encodes the affected ones (up to 20 a file) as the shard writer does, to record the special ids they give.
IDs and counts only: no text is written.

    python teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/sample_special.py --out <out dir> --plan
    python teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/sample_special.py --out <out dir>

Run from the repository root, logged in to the Hub (`hf auth login`) for gated packs; a pack the account cannot read is
reported as "no access", not guessed. --plan prints the files and their full sizes and reads nothing. One JSON per file
in <out dir> (a stopped run resumes); summary.json gathers them.
"""
import argparse, csv, io, json, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path

PACKS = ["code-opc-annealing", "code-swallow-code-v2", "math-swallow-math-v2", "code-nemotron-code-v2",
         "code-nemotron-cc-code", "math-nemotron-cc-math"]
SUPPLY = Path("teams/02-data-b/supply")
TOKENIZER = Path("teams/03-tokenizer/release/tokenizer.json")


def plan(packs, per_pack):
    """{pack: [(hub_id, revision, path, bytes)]}: per pack, per_pack files spread evenly over its file list (sorted by
    path, so over its subsets in proportion), first and last included."""
    files = defaultdict(set)
    for f in sorted(SUPPLY.glob("source_list_v1_files*.csv")):
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["pack_id"] in packs:
                    files[r["pack_id"]].add((r["hub_id"], r["revision"], r["path"], int(r["bytes"] or 0)))
    out = {}
    for p in packs:
        fl = sorted(files[p], key=lambda x: x[2])
        k = min(per_pack, len(fl))
        out[p] = [fl[i] for i in dict.fromkeys(round(j * (len(fl) - 1) / max(k - 1, 1)) for j in range(k))]
    return out


def texts_of_parquet(fh, limit):
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(fh)
    names = [f.name for f in pf.schema_arrow if str(f.type) in ("string", "large_string")]
    cols = ["text"] if "text" in names else names
    n = 0
    for g in range(pf.num_row_groups):
        t = pf.read_row_group(g, columns=cols)
        for row in zip(*(t.column(c).to_pylist() for c in cols)):
            yield {c: x for c, x in zip(cols, row) if x}
            n += 1
            if n >= limit:
                return


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def texts_of_jsonl(fh, limit):
    n = 0
    for line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        yield ({k: "\n".join(strings(v)) for k, v in rec.items()} if isinstance(rec, dict) else
               {"": "\n".join(strings(rec))})
        n += 1
        if n >= limit:
            return


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--packs", nargs="+", default=PACKS)
    ap.add_argument("--files-per-pack", type=int, default=4)
    ap.add_argument("--docs", type=int, default=2000, help="documents read from the start of each file")
    ap.add_argument("--plan", action="store_true", help="print the files and read nothing")
    a = ap.parse_args(argv)
    files = plan(a.packs, a.files_per_pack)
    for p in a.packs:
        print(f"{p}: {len(files[p])} files")
        for hub, rev, path, size in files[p]:
            print(f"  {hub}@{rev[:12]}/{path} ({size / 1e9:.2f} GB in full; only the first {a.docs} documents are read)")
    if a.plan:
        return 0
    from huggingface_hub import HfFileSystem
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(TOKENIZER))
    special = {t.content: i for i, t in tok.get_added_tokens_decoder().items() if t.special}
    pattern = re.compile("|".join(re.escape(c) for c in sorted(special, key=len, reverse=True)))
    fs, out = HfFileSystem(), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for p in a.packs:
        for hub, rev, path, size in files[p]:
            res = out / f"{p}__{path.replace('/', '__')}.json"
            if res.exists():
                continue
            t0, rec = time.time(), {"pack": p, "hub_id": hub, "revision": rev, "path": path, "file_bytes": size}
            try:
                with fs.open(f"datasets/{hub}@{rev}/{path}", "rb", block_size=4 << 20) as fh:
                    reader = texts_of_parquet if path.endswith(".parquet") else texts_of_jsonl
                    n, per_tag, per_field, seen, affected = 0, Counter(), Counter(), Counter(), []
                    for fields in reader(fh, a.docs):
                        n += 1
                        seen.update(k for k, v in fields.items() if v)
                        text = "\n".join(fields.values())
                        if not pattern.search(text):
                            continue
                        per_field.update(k for k, v in fields.items() if pattern.search(v))
                        tags = sorted(c for c in special if c in text)
                        per_tag.update(tags)
                        ids = (sorted({i for i in tok.encode(text, add_special_tokens=False).ids if i in special.values()})
                               if len(affected) < 20 else None)
                        affected.append({"doc": n, "tags": tags, "special_ids_in_encoding": ids})
                rec.update(status="read", docs=n, docs_with_special=len(affected), per_tag=dict(per_tag),
                           fields_with_special=dict(per_field), fields_seen=dict(seen),
                           affected=affected[:50], seconds=round(time.time() - t0, 1))
            except Exception as e:      # gated without access, missing file, network: reported, not guessed
                rec.update(status="no access" if any(s in str(e) for s in ("401", "403", "gated", "Unauthorized"))
                           else "error", error=f"{type(e).__name__}: {str(e)[:200]}")
            res.write_text(json.dumps(rec), encoding="utf-8")
            print(p, path, rec.get("status"), rec.get("docs"), rec.get("docs_with_special"), rec.get("per_tag"), flush=True)
    rows = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(out.glob("*.json")) if f.name != "summary.json"]
    summary = {"tokenizer_special_added_tokens": len(special), "docs_per_file": a.docs, "packs": {}}
    for p in a.packs:
        rs = [r for r in rows if r["pack"] == p]
        read = [r for r in rs if r["status"] == "read"]
        tags = Counter()
        for r in read:
            tags.update(r["per_tag"])
        summary["packs"][p] = {"files": len(rs), "files_read": len(read),
                               "not_read": {r["path"]: r["status"] for r in rs if r["status"] != "read"},
                               "docs": sum(r["docs"] for r in read),
                               "docs_with_special": sum(r["docs_with_special"] for r in read), "per_tag": dict(tags)}
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    for p, s in summary["packs"].items():
        share = f"{100 * s['docs_with_special'] / s['docs']:.2f}%" if s["docs"] else "-"
        print(f"{p}: {s['docs_with_special']} of {s['docs']} documents ({share}) in {s['files_read']} of {s['files']} files; "
              f"{s['per_tag']}" + (f"; not read: {s['not_read']}" if s["not_read"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
