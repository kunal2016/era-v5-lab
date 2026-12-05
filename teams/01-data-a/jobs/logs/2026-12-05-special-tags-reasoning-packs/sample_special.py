r"""Special-token text in a SAMPLE of packs that are not downloaded yet (TSAI, 5 Dec, after Team 3's #1470 finding).

For each pack it takes files from Team 2's file lists (source_list_v1_files*.csv: the pinned Hub revision and path),
spread evenly over the pack's list, and reads only the first documents of each, streamed from the Hub, never the whole
file: Parquet row groups until --docs documents, or JSON lines until --docs lines. Every string field of a JSON line is
read; in Parquet, the `text` column (or every string column when there is none).

Two different measurements, kept apart in the output:
  * literal count (every document read): documents whose fields hold the literal text of any special added token of
    the release tokenizer, per token and per field (`docs_with_special`, `per_tag`, `fields`);
  * encoding check (the first --encode-max affected documents a file only): each field that holds a tag is encoded as
    the shard writer does (add_special_tokens=False, special tokens split) and the special ids it gives are recorded
    (`encoding_checked`, `encoding_confirmed`, `encoded`).
Per field, documents are also counted as nonempty, empty (whitespace only), null or missing, so a converter's field
mapping can be checked; `--field PACK=FIELD` names the field the converter takes (default `text`), and the summary
gives that field's own counts. IDs, counts and field names only: no text is written.

    python teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/sample_special.py --out <out dir> --plan
    python teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/sample_special.py --out <out dir> \
        --evidence teams/01-data-a/jobs/logs/2026-12-05-special-tags-reasoning-packs/special_tags_reasoning_packs.json

Rule (TSAI, 5 Dec): whoever opens the PR that adds a pack runs this count and posts the numbers in that PR; Team 1
reviews them. The three NVIDIA packs (GATED) are not in the default list until TSAI says they can be counted.

Run from the repository root, logged in to the Hub (`hf auth login`); a file the account cannot read is reported as
"no access", not guessed. --plan prints the files and their full sizes and reads nothing. One JSON per file
in <out dir>. A rerun reuses a file's result only if it was read and was made with the same revision, tokenizer sha256,
--docs and --encode-max; a failure (no access, network error) is always tried again. summary.json gathers the files of
this run's plan only; --evidence writes the complete evidence JSON (summary plus every file's record, no timings).
"""
import argparse, csv, hashlib, io, json, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path

PACKS = ["code-opc-annealing", "code-swallow-code-v2", "math-swallow-math-v2"]
# Not in the count list (TSAI, 5 Dec): gated; access is held by TSAI, who will say when they can be counted.
GATED = ["code-nemotron-code-v2", "code-nemotron-cc-code", "math-nemotron-cc-math"]
SUPPLY = Path("teams/02-data-b/supply")
TOKENIZER = Path("teams/03-tokenizer/release/tokenizer.json")
FORMAT = 3          # per-file result format; older results are read again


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


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, (int, float)):      # numbers and booleans are values, not empty
        yield str(v)
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def docs_of_parquet(fh, limit):
    """Yields {field: str or None} a document (None: null)."""
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(fh)
    names = [f.name for f in pf.schema_arrow if str(f.type) in ("string", "large_string")]
    cols = ["text"] if "text" in names else names
    n = 0
    for g in range(pf.num_row_groups):
        t = pf.read_row_group(g, columns=cols)
        for row in zip(*(t.column(c).to_pylist() for c in cols)):
            yield dict(zip(cols, row))
            n += 1
            if n >= limit:
                return


def docs_of_jsonl(fh, limit):
    """Yields {field: str or None} a JSON line (None: null; nested values joined; a field absent from the line is
    absent from the dict)."""
    n = 0
    for line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict):
            rec = {"": rec}
        yield {k: (None if v is None else "\n".join(strings(v))) for k, v in rec.items()}
        n += 1
        if n >= limit:
            return


def short_error(e):
    """The error's type and first line, without the Hub's per-request ids, so reruns give the same record."""
    msg = re.sub(r"\s*\(Request ID:[^)]*\)", "", str(e)).strip().splitlines()
    return f"{type(e).__name__}: {msg[0][:200] if msg else ''}"


def measure(fh, reader, docs, pattern, special, tok, encode_max):
    """One file's record: literal counts over every document read, field presence, and the encoding check of the
    first encode_max affected documents."""
    ids_of = set(special.values())
    n, per_tag, state, with_special = 0, Counter(), defaultdict(Counter), Counter()
    affected, encoded = [], []
    for fields in reader(fh, docs):
        n += 1
        for k, v in fields.items():
            state[k]["null" if v is None else "empty" if not v.strip() else "nonempty"] += 1
        hits = {k: sorted(c for c in special if c in v) for k, v in fields.items() if v and pattern.search(v)}
        if not hits:
            continue
        with_special.update(hits.keys())
        per_tag.update(set().union(*map(set, hits.values())))
        affected.append(n)
        if len(encoded) < encode_max:
            encoded.append({"doc": n, "tags": hits,
                            "special_ids": {k: sorted({i for i in tok.encode(fields[k], add_special_tokens=False).ids
                                                       if i in ids_of}) for k in hits}})
    fields = {k: {"nonempty": c["nonempty"], "empty": c["empty"], "null": c["null"],
                  "missing": n - sum(c.values()), "docs_with_special": with_special[k]} for k, c in sorted(state.items())}
    return {"status": "read", "docs": n, "docs_with_special": len(affected), "per_tag": dict(sorted(per_tag.items())),
            "fields": fields, "affected_docs": affected, "encoding_checked": len(encoded),
            "encoding_confirmed": sum(1 for e in encoded if any(e["special_ids"].values())), "encoded": encoded}


def read_file(fs, hub, rev, path, args):
    """Opens and measures one file, one retry after a network error; access refusals are not retried in the run."""
    for attempt in (1, 2):
        try:
            with fs.open(f"datasets/{hub}@{rev}/{path}", "rb", block_size=4 << 20) as fh:
                reader = docs_of_parquet if path.endswith(".parquet") else docs_of_jsonl
                return measure(fh, reader, *args)
        except Exception as e:      # gated without access, missing file, network: reported, not guessed
            denied = any(s in str(e) for s in ("401", "403", "gated", "Gated", "Unauthorized"))
            if denied or attempt == 2:
                return {"status": "no access" if denied else "error", "error": short_error(e)}
            time.sleep(5)


def pack_summary(rs, field):
    read = [r for r in rs if r["status"] == "read"]
    tags, fields = Counter(), defaultdict(Counter)
    for r in read:
        tags.update(r["per_tag"])
        for k, c in r["fields"].items():
            fields[k].update(c)
    docs = sum(r["docs"] for r in read)
    for k in list(fields):          # a field some files have and others lack: missing in the others' documents
        fields[k]["missing"] += sum(r["docs"] for r in read if k not in r["fields"])
    s = {"files": len(rs), "files_read": len(read), "not_read": {r["path"]: r["status"] for r in rs if r["status"] != "read"},
         "docs": docs, "docs_with_special": sum(r["docs_with_special"] for r in read), "per_tag": dict(sorted(tags.items())),
         "encoding_checked": sum(r["encoding_checked"] for r in read),
         "encoding_confirmed": sum(r["encoding_confirmed"] for r in read),
         "fields": {k: dict(c) for k, c in sorted(fields.items())}, "converter_field": field}
    if read:
        c = fields[field] if field in fields else Counter()
        s["converter_field_counts"] = {"docs": docs, "nonempty": c["nonempty"],
                                       "empty_null_or_missing": docs - c["nonempty"],
                                       "docs_with_special": c["docs_with_special"]}
    return s


def main(argv=None, fs=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--packs", nargs="+", default=PACKS)
    ap.add_argument("--files-per-pack", type=int, default=4)
    ap.add_argument("--docs", type=int, default=2000, help="documents read from the start of each file")
    ap.add_argument("--encode-max", type=int, default=20, help="affected documents a file that are encoded")
    ap.add_argument("--field", action="append", default=[], metavar="PACK=FIELD",
                    help="the field the pack's converter takes (default text)")
    ap.add_argument("--evidence", help="also write the complete evidence JSON here")
    ap.add_argument("--plan", action="store_true", help="print the files and read nothing")
    a = ap.parse_args(argv)
    conv = {p: "text" for p in a.packs}
    conv.update(dict(f.split("=", 1) for f in a.field))
    files = plan(a.packs, a.files_per_pack)
    for p in a.packs:
        print(f"{p}: {len(files[p])} files")
        for hub, rev, path, size in files[p]:
            print(f"  {hub}@{rev[:12]}/{path} ({size / 1e9:.2f} GB in full; only the first {a.docs} documents are read)")
    if a.plan:
        return 0
    from tokenizers import Tokenizer
    if fs is None:
        from huggingface_hub import HfFileSystem
        fs = HfFileSystem()
    tok_sha = hashlib.sha256(TOKENIZER.read_bytes()).hexdigest()
    tok = Tokenizer.from_file(str(TOKENIZER))
    special = {t.content: i for i, t in tok.get_added_tokens_decoder().items() if t.special}
    pattern = re.compile("|".join(re.escape(c) for c in sorted(special, key=len, reverse=True)))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = {p: [] for p in a.packs}
    for p in a.packs:
        for hub, rev, path, size in files[p]:
            key = {"format": FORMAT, "revision": rev, "tokenizer_sha256": tok_sha, "docs": a.docs, "encode_max": a.encode_max}
            res = out / f"{p}__{path.replace('/', '__')}.json"
            old = json.loads(res.read_text(encoding="utf-8")) if res.exists() else None
            if old and old.get("status") == "read" and old.get("key") == key:
                rows[p].append(old)
                continue
            t0 = time.time()
            rec = {"pack": p, "hub_id": hub, "revision": rev, "path": path, "file_bytes": size, "key": key}
            rec.update(read_file(fs, hub, rev, path, (a.docs, pattern, special, tok, a.encode_max)))
            rec["seconds"] = round(time.time() - t0, 1)
            res.write_text(json.dumps(rec), encoding="utf-8")
            rows[p].append(rec)
            print(p, path, rec["status"], rec.get("docs"), rec.get("docs_with_special"), rec.get("per_tag"), flush=True)
    summary = {"tokenizer": TOKENIZER.as_posix(), "tokenizer_sha256": tok_sha, "special_added_tokens": len(special),
               "files_per_pack": a.files_per_pack, "docs_per_file": a.docs, "encode_max": a.encode_max,
               "packs": {p: pack_summary(rows[p], conv[p]) for p in a.packs}}
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    if a.evidence:
        recs = [{k: v for k, v in r.items() if k != "seconds"} for p in a.packs for r in rows[p]]
        evidence = dict(summary, files=sorted(recs, key=lambda r: (r["pack"], r["path"])))
        Path(a.evidence).write_text(json.dumps(evidence, indent=1) + "\n", encoding="utf-8")
    for p, s in summary["packs"].items():
        share = f"{100 * s['docs_with_special'] / s['docs']:.2f}%" if s["docs"] else "-"
        line = (f"{p}: {s['docs_with_special']} of {s['docs']} documents ({share}) hold a special text, in "
                f"{s['files_read']} of {s['files']} files; {s['per_tag']}; encoding checked {s['encoding_checked']}, "
                f"confirmed {s['encoding_confirmed']}")
        if "converter_field_counts" in s:
            c = s["converter_field_counts"]
            line += (f"; field {s['converter_field']}: nonempty {c['nonempty']}, empty/null/missing "
                     f"{c['empty_null_or_missing']}, with a special text {c['docs_with_special']}")
        print(line + (f"; not read: {s['not_read']}" if s["not_read"] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
