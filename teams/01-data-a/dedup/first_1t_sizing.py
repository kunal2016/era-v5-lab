r"""Global dedup sizing for the first 1T tokens: unique documents per lane, and what one global job would need.

Dedup sees each unique document once, however many times training reads it, so the count that sets its size is the unique
supply the run reads: each lane's one-read cap in the G1 first-1T supply-gap analysis (#1433). Tokens become documents
with tokens per document from the supply list. The measured costs per document come from r2_scale_plan.md.

    python3 -B teams/01-data-a/dedup/first_1t_sizing.py
        [--lanes teams/01-data-a/mix/first_1t_supply_gap/lanes.csv]
        [--sources teams/01-data-a/mix/first_1t_supply_gap/sources.csv]
        [--supply teams/01-data-a/supply/dataset_list.csv]

Tokens per document of a lane: the token-weighted mean over the lane's inventory packs (sources.csv inventory_b) that have
a tokens_per_doc in the supply list; a lane with none (real code: restricted packs; code-adjacent: TSAI's 1.4B has no
pack breakdown; the synthetic lanes) uses the supply list's packs of the matching part. Estimates are raw p1536, before
cleaning.
"""
import sys
sys.dont_write_bytecode = True

import argparse, csv, hashlib  # noqa: E402
from collections import defaultdict  # noqa: E402
from pathlib import Path  # noqa: E402

TEAM = Path(__file__).resolve().parents[1]
LANES = TEAM / "mix/first_1t_supply_gap/lanes.csv"
SOURCES = TEAM / "mix/first_1t_supply_gap/sources.csv"
SUPPLY = TEAM / "supply/dataset_list.csv"

# measured in r2_scale_plan.md (sections 1 and 2)
SIG_KB = (5.9, 7.2)        # signature files, KB per document
RSS_KB = 1.26              # peak memory per document at 21x6 (full sample)
READ_MB_S = 43             # reading the signature files, cold
ONE_WORKER = (20e6, 40e6)  # documents: now, and after the Linux full-sample check
# a lane without priced inventory packs takes the supply list's packs of this part
FALLBACK_PART = {"real code": "code", "synthetic code": "code", "code-adjacent": "code-adjacent",
                 "synthetic text": "English real", "real web text": "English real", "math": "math",
                 "science": "science", "Indic": "Indic"}


def _num(s):
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return None


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def tokens_per_doc(sources, supply):
    """{(lane, language): (tokens per document, basis)} and {part: (tokens per document, basis)}."""
    tpd = {r["pack_id"]: _num(r["tokens_per_doc"]) for r in supply if _num(r["tokens_per_doc"])}
    tok, docs, packs = defaultdict(float), defaultdict(float), defaultdict(list)
    for r in sources:
        b = _num(r.get("inventory_b", ""))
        if not b or r["pack_id"] not in tpd:
            continue
        key = (r["lane"], r["language"] if r["lane"] == "Indic" else "")
        tok[key] += b
        docs[key] += b / tpd[r["pack_id"]]
        packs[key].append(r["pack_id"])
    by_lane = {k: (tok[k] / docs[k], "inventory packs: " + ", ".join(sorted(packs[k]))) for k in tok}
    ptok, pdocs = defaultdict(float), defaultdict(float)
    for r in supply:
        t, d = _num(r["tokens_p1536"] or ""), tpd.get(r["pack_id"])
        if t and d:
            ptok[r["part"]] += t
            pdocs[r["part"]] += t / d
    by_part = {p: (ptok[p] / pdocs[p], f"supply list part '{p}'") for p in ptok}
    return by_lane, by_part


def sizing(lanes, sources, supply):
    by_lane, by_part = tokens_per_doc(sources, supply)
    rows = []
    for r in lanes:
        lane, lang = r["lane"], r["language"]
        if lane == "Indic" and not lang:
            continue  # the Indic total row: its languages are rows of their own
        unique_b, demand_b = _num(r["one_read_cap_b"]) or 0.0, _num(r["demand_b"]) or 0.0
        t, basis = by_lane.get((lane, lang)) or by_part[FALLBACK_PART[lane]]
        rows.append({"lane": lane, "language": lang, "unique_tokens_b": unique_b, "demand_b": demand_b,
                     "tokens_per_doc": t, "basis": basis, "docs": unique_b * 1e9 / t,
                     "docs_if_all_unique": demand_b * 1e9 / t})
    return rows


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def report(rows, inputs):
    out = [f"input {p}  sha256 {sha(p)}" for p in inputs] + [""]
    out.append(f"{'lane':16s} {'lang':4s} {'unique B':>9s} {'tok/doc':>8s} {'docs M':>8s} {'fits 1 worker':>14s}  basis")
    total = all_unique = 0.0
    for r in rows:
        d = r["docs"]
        total += d
        all_unique += r["docs_if_all_unique"]
        fits = "yes" if d <= ONE_WORKER[0] else "after Linux" if d <= ONE_WORKER[1] else "no"
        out.append(f"{r['lane']:16s} {r['language']:4s} {r['unique_tokens_b']:9.2f} {r['tokens_per_doc']:8.0f} "
                   f"{d / 1e6:8.1f} {fits:>14s}  {r['basis']}")
    unique_b = sum(r["unique_tokens_b"] for r in rows)
    out += ["", f"unique tokens {unique_b:.1f} B -> documents {total / 1e6:.0f} M "
                f"(if all {sum(r['demand_b'] for r in rows):.0f} B of demand were unique: {all_unique / 1e6:.0f} M)"]
    for label, n in (("one global job, one-read supply", total), ("one global job, all demand unique", all_unique)):
        lo, hi = (n * kb * 1e3 / 1e12 for kb in SIG_KB)
        out.append(f"{label}: signature files {lo:.1f} to {hi:.1f} TB; memory {n * RSS_KB * 1e3 / 1e9:.0f} GB "
                   f"(21x6); reading {n * SIG_KB[0] * 1e3 / (READ_MB_S * 1e6) / 3600:.0f} to "
                   f"{n * SIG_KB[1] * 1e3 / (READ_MB_S * 1e6) / 3600:.0f} h at {READ_MB_S} MB/s; "
                   f"one worker holds {ONE_WORKER[0] / 1e6:.0f} M ({ONE_WORKER[1] / 1e6:.0f} M after the Linux check)")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--lanes", default=str(LANES))
    ap.add_argument("--sources", default=str(SOURCES))
    ap.add_argument("--supply", default=str(SUPPLY))
    a = ap.parse_args(argv)
    rows = sizing(read_csv(a.lanes), read_csv(a.sources), read_csv(a.supply))
    print(report(rows, [a.lanes, a.sources, a.supply]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
