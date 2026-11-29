"""B5: are these real, trainable shards? For every shard in a folder:
  1. G6's training loader opens the .bin (teams/06-performance/dataio/loader.py open_shard: header and size checked);
  2. its token count equals the manifest's token_count, and every id is below the vocab size (131,072);
  3. the EOS (130822) positions are exactly the ends of the documents in .docs.parquet (cumulative n_tokens);
  4. N sampled documents (fixed seed) decode, with the frozen tokenizer, back to their source text in the pipeline's final/
     part (after the tokenizer's normalizer), looked up by input_part and input_row.
Prints counts only, never text.

  python -I b5_shard_check.py <shard folder> <run dir with final/> <tokenizer.json> [N]     (run from the repository root)
"""
import json
import random
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from tokenizers import Tokenizer

sys.path.insert(0, "teams/06-performance")
from dataio.loader import open_shard  # noqa: E402

folder, run, tok_path = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
n_sample = int(sys.argv[4]) if len(sys.argv) > 4 else 20
EOS, VOCAB = 130822, 131072
tok = Tokenizer.from_file(tok_path)
norm = tok.normalizer.normalize_str if tok.normalizer is not None else (lambda t: t)
rng = random.Random(20261129)
totals = {"shards": 0, "tokens": 0, "docs": 0, "sampled": 0, "decoded_equal": 0, "problems": 0}
for m in sorted(folder.glob("*.json")):  # every shard manifest, train and validation
    if m.name.endswith(".quality_report.json") or not ("-train-" in m.name or "-validation-" in m.name):
        continue
    man = json.loads(m.read_text())
    sid = m.name[:-5]
    ids = open_shard(folder / f"{sid}.bin")
    docs = pq.read_table(folder / f"{sid}.docs.parquet", columns=["input_part", "input_row", "n_tokens"]).to_pylist()
    ends = np.cumsum([d["n_tokens"] for d in docs]) - 1
    eos_at = np.flatnonzero(np.asarray(ids) == EOS)
    problems = []
    if len(ids) != man["token_count"]:
        problems.append(f"{len(ids)} tokens, manifest says {man['token_count']}")
    if int(ids.max()) >= VOCAB:
        problems.append(f"id {int(ids.max())} >= {VOCAB}")
    if len(docs) != man["doc_count"]:
        problems.append(f"{len(docs)} docs, manifest says {man['doc_count']}")
    if not np.array_equal(eos_at, ends):
        problems.append("EOS positions are not the document ends")
    starts = np.concatenate([[0], ends[:-1] + 1])
    pick = rng.sample(range(len(docs)), min(n_sample, len(docs)))
    by_part = {}
    for k in pick:
        by_part.setdefault(docs[k]["input_part"], []).append(k)
    equal = 0
    for part, ks in by_part.items():
        text = pq.read_table(run / "final" / part, columns=["text"]).column(0)
        for k in ks:
            got = tok.decode(ids[starts[k]:ends[k]].tolist(), skip_special_tokens=False)
            equal += got == norm(text[docs[k]["input_row"]].as_py())
    if equal != len(pick):
        problems.append(f"{len(pick) - equal} of {len(pick)} sampled docs do not decode to their source text")
    totals["shards"] += 1; totals["tokens"] += len(ids); totals["docs"] += len(docs)
    totals["sampled"] += len(pick); totals["decoded_equal"] += equal; totals["problems"] += len(problems)
    print(f"{sid:<36} tokens {len(ids):>11,}  docs {len(docs):>7,}  EOS at doc ends: {'yes' if np.array_equal(eos_at, ends) else 'NO'}"
          f"  decoded = source: {equal}/{len(pick)}" + (f"  PROBLEMS: {problems}" if problems else ""))
print(f"\n{totals['shards']} shards opened by G6's loader, {totals['tokens']:,} tokens, {totals['docs']:,} docs; "
      f"sampled docs decoding to their source text: {totals['decoded_equal']} of {totals['sampled']}; problems: {totals['problems']}")
