# G6 Lab 5 — Independent loader/resume evidence review

**Reviewer:** @AJJAPUSIVA  
**Status:** Source review only — independent runtime verification pending  
**Scope:** `teams/06-performance/` loader contract, resume hashes, and Muon momentum checkpoint evidence  
**Owner boundaries:** Vaibhav owns the loader (#991); Tharun owns acceptance tests (#949); Team 7 owns real Checkpointer kill-and-resume. This note changes none of their implementations.

## Reviewed sources

- [Class #991](https://github.com/theschoolofai/era-v5-lab/pull/991), loader draft at `adb14dc784f8de05f7181963b434072807d22b1d` (source reviewed 29 Nov 2026).
- [Class #949](https://github.com/theschoolofai/era-v5-lab/pull/949), test draft at `84e3680106fbe6cb9fb8c6c82416c4cafed3200f`.
- `teams/07-infrastructure/ckpt/loader_contract.py` on class main.
- `teams/06-performance/jobs/mixture_proofs.py` in the #991 loader branch.
- `teams/06-performance/models/optim.py` on class main; pending shape-based Muon changes are outside this review.

## Findings (confirmed by source inspection, not by running tests)

1. **Acceptance-test interface drift:** #949's `correctness/test_mixloader_contract.py` calls `pytest.importorskip("dataio.mixloader")` and expects `make_loader` with a 2-D `[rows, T+1]` tensor. #991 instead exposes `dataio.mixture:contract_factory`, and documents `next()` as `[rows, 5, L]`. The #949 acceptance tests therefore cannot validate #991 as written. Tharun already owns alignment of these tests; do not duplicate his edits.
2. **2→1 not yet established by the #991 proof script:** `jobs/mixture_proofs.py` exercises same-world, 4→2, and 2→4, but does not list 2→1 in its `proof_resume()` cases. The #991 PR explicitly assigns real Checkpointer kill-and-resume and 2→1 to Team 7. **Pending, not failed.** A pure-loader 2→1 hash check is also a useful independent confirmation, but is not a substitute for the Checkpointer drill.
3. **No independent Muon checkpoint result yet:** the main branch's `Muon` optimizer initializes missing `buf` state to zeros. Pending shape-based selection and the `MuonAdamW`/polar state behavior must be assessed against the final optimizer commit. Preserve existing momentum buffers; for parameters that never acquired momentum state, missing buffer ≡ zero (agreed G5/G6 policy). **Do not interpret the missing buffer as a failure without checking that history.**

## Reproducible acceptance checks to run after integration

Use a clean checkout of the **exact commit under review**; preserve the SHA in the report. These commands require the same synthetic shards/configs and optional dependencies documented in #991. They have **not** been executed by this reviewer.

```bash
cd teams/06-performance
export PYTHONPATH="$PWD"

# Production-loader tests and contract checks on the #991 implementation.
python -m pytest correctness/test_mixture_*.py -q -rs

# The existing synthetic-shard proof tool; replace paths as documented in #991.
python jobs/mixture_proofs.py \
  --synthetic /tmp/g6-review-shards \
  --out /tmp/g6-review-proofs

# Review generated evidence, including exact per-case pass flags and digests.
python -m json.tool /tmp/g6-review-proofs/proofs.json
```

**Independent cases to compare against the run output:**

| Check | Acceptance criterion | Current reviewer status |
|---|---|---|
| Team 7 contract at world 1/2/4/8 | `pass: true`; zero problems | #991 reports pass; independently unverified |
| Same-world resume | next global batch content hashes match uninterrupted reference | #991 reports pass; independently unverified |
| 4→2 and 2→4 resume | exact ordered global batch digests after save/load | #991 reports pass; independently unverified |
| 2→1 resume | same ordered global batches after re-shard; no duplication or omission | pending Team 7 real Checkpointer test |
| Mac→Linux resume | same batches for identical manifest/config; source SHA and evidence attached | #991 reports pass; independently unverified |
| Checkpointer SIGKILL/restart | restarts from last complete checkpoint, preserves loader/optimizer state | pending Team 7 |
| Muon momentum state | existing momentum buffers retained exactly; never-initialized buffers treated as zero | pending final optimizer commit and test |

## What to request from owners (no implementation handoff)

- **Vaibhav:** pinned commit SHA, proof JSON, manifest/config identity hashes, and cross-world digests after the final #890 packing changes.
- **Tharun:** updated #949 acceptance results against `dataio.mixture:contract_factory` and `[rows, 5, L]`, including production loader rather than only synthetic fixture.
- **Team 7:** 2→1 Checkpointer result, crash/restart logs, checkpoint marker/state identifiers and the next-batch hash comparison.
- **Adinath/Tharun:** finalized Muon optimizer grouping commit plus save/load tests for existing and never-initialized momentum buffers.

## Review decision

**Not yet a release/merge sign-off.** The implementation and initial proofs are promising, but the cross-repo Checkpointer integration, 2→1 run and updated production acceptance tests still need cited outputs. File a code fix only after reproducing a concrete failure on a pinned commit. Record every result as **PASS / FAIL / NOT RUN**, with command, SHA and output hash; never infer performance or restore correctness from a PR merely being opened.
