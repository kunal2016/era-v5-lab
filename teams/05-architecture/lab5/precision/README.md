# Expert-matmul precision: bf16 against fp8 (trainer side)

Author: Anusha Umashankar (`Anusha-raju`), Team 5 (Architecture).

Design task 8 of Capstone Lab 5: *"bf16 against fp8 with per-tensor scaling against fp8 with block scaling for the
expert matmuls; find the matmul shape where fp8 starts to win."*

The kernel-level measurement on an H100 (torchao 0.18, eight expert shapes, both compile modes) is in draft PR #1015
(`lab5/fp8_expert_matmuls/`). This folder adds what that PR does not cover:

1. what fp8 would mean for **this trainer** as it is configured today (read from `harness/`);
2. a second GPU, an **NVIDIA L4**, timed end to end with the L2 cache flushed, including an eager control;
3. the scale-granularity **rounding error** (per-tensor, rowwise, block) on the design shapes.

Every number below is marked **measured**, **simulated** or **estimate**, with the command that produced it.

## Where fp8 starts to win (measured)

Smallest tokens per expert (M, the rows of each expert GEMM [M, d] x [d, h]) from which per-tensor fp8 beats bf16 at
every larger M measured, one whole expert, forward + backward, every cast counted, static compile:

| expert (d x h) | NVIDIA L4, this folder (win > 2%) | H100, #1015 (win > 5%) |
|---|---:|---:|
| dry run 2 (512 x 768) | none up to 16,384 (1.01x there) | none up to 16,384 |
| Qwen3-30B-A3B (2,048 x 768) | 4,096 | none up to 16,384 |
| A1 (3,072 x 768) | 4,096 | none up to 16,384 |
| B3 (4,096 x 768) | 4,096 | none up to 16,384 |
| MiniMax-M2 (3,072 x 1,536) | not measured | 16,384 |
| Qwen3-235B-A22B (4,096 x 1,536) | not measured | 8,192 (borderline) |
| DeepSeek-V3 (7,168 x 2,048) | 4,096 | 4,096 |

The two GPUs agree for the widest expert and disagree for the 768-wide ones; see
[Against the H100 result](#against-the-h100-result-in-1015). In the trainer as configured, no shape wins (below).

## Answer for the trainer

- **fp8 is not reachable in the current trainer, and would be slower if forced.** The trainer runs eager and only
  accepts fp32 or bf16 (below). On the L4, eager per-tensor fp8 runs at **0.19x to 0.28x** of bf16 for the A1 expert
  (measured, `results/2026-11-28-l4/eager/`), because nothing fuses the casts.
- **With a static compile**, fp8 can win, but only for large expert GEMMs: on the L4 from about 4,096 tokens per
  expert at model widths 2,048 to 7,168 (below). On the H100 (#1015), only experts 1,536 to 2,048 wide win; 768-wide
  experts, as in A1 and B3, do not.
- Using fp8 for the experts would therefore need, in this order: a verified compiled backend, a routed or grouped
  expert path (the einsum fast path is not a linear layer torchao can convert), enough tokens per expert per call, and
  a training-stability check. None of these is tested here.

## Trainer context (read from `harness/` at `upstream/main`)

| Fact | Where |
|---|---|
| The config validator rejects any `run.compile` other than `false` ("Compiled backend not verified"); no `torch.compile` call exists in `harness/` | `harness/week2/config.py:543`, `configs/runtime.yaml:27` |
| The validator accepts `run.dtype` `fp32` or `bf16` only; quality runs require GPU bf16 | `harness/week2/config.py:541`, `harness/train_week2.py:326` |
| bf16 autocast on CUDA, fp32 master weights | `harness/train_week2.py:441` |
| The router runs in fp32 with autocast disabled | `harness/week2/model.py:242` |
| Experts run on the execution-only fast path from #521: every expert on every token in batched `einsum`s, then a dense top-k gate | `harness/week2/model.py:272-275` |

Consequences for fp8:

- replacing expert `nn.Linear` modules with torchao's `Float8Linear` does not reach the expert matmuls, because the
  fast path multiplies the stacked expert weights directly; fp8 there needs a batched or grouped scaled matmul;
- each expert GEMM on the fast path has M = all tokens (16,384 at dry run 2) and E / k = 8 times the expert FLOPs of a
  routed path (estimate, `shapes.py`). The benchmark measures routed-path shapes.

## Expert shapes (estimate)

`python teams/05-architecture/lab5/precision/shapes.py`

tokens per expert = micro-batch tokens per GPU x GPUs in the expert-parallel group x top-k / experts

| design | d | expert width | experts | top-k | 1 GPU, 16,384 tokens | EP = 8, 8,192 tokens per GPU |
|---|---:|---:|---:|---:|---:|---:|
| dry run 2 (#869) | 512 | 768 | 16 | 2 | 2,048 | 8,192 |
| A1 (#906, provisional) | 3,072 | 768 | 128 | 8 | 1,024 | 4,096 |
| B3 (#906, provisional) | 4,096 | 768 | 256 | 6 | 384 | 1,536 |
| Qwen3-30B-A3B (reference) | 2,048 | 768 | 128 | 8 | 1,024 | 4,096 |
| DeepSeek-V3 (reference) | 7,168 | 2,048 | 256 | 8 | 512 | 2,048 |

fp8 adds a cast and an amax read before every GEMM (memory-bound) and saves arithmetic inside it (compute-bound), so it
wins only above some GEMM size. For an expert GEMM the large dimension is the tokens per expert.

## Result: NVIDIA L4 (measured)

`results/2026-11-28-l4/` (one run per design, merged with `--merge`). NVIDIA L4 (compute capability 8.9, 72 W),
torch 2.14.1+cu130, torchao 0.10.0; `torch.compile(dynamic=False)` with the dynamo cache reset per token count, L2
flushed, 3 interleaved rounds of 20 repetitions.

Speedup of `fp8_tensorwise` over `bf16`, one SwiGLU expert, forward + backward (median event time):

| design | 256 | 1,024 | 2,048 | 4,096 | 8,192 | 16,384 | 32,768 | crossover |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| dry run 2 (d 512) | invalid | 0.30 | | 0.92 | | 1.01 | | none |
| A1 (d 3,072) | 0.78 | 0.93 | 0.95 | 1.10 | 1.25 | 1.16 | 1.21 | 4,096 |
| B3 (d 4,096) | 0.80 | 0.96 | 0.98 | 1.20 | 1.24 | 1.23 | 1.22 | 4,096 |
| Qwen3-30B-A3B (d 2,048) | 0.67 | 0.95 | | 1.09 | | 1.28 | | 4,096 |
| DeepSeek-V3 (d 7,168) | | 0.97 | | 1.47 | | 1.41 | | 4,096 |

- **Crossover:** per-tensor fp8 beats bf16 by more than 2% from 4,096 tokens per expert at every width from 2,048 up,
  and never at width 512. By profiler kernel time the crossover is the same for A1, B3 and DeepSeek-V3, 1,024 for
  Qwen3-30B-A3B (1.07x), and 16,384 for dry run 2 (1.04x).
- **Eager:** 0.19x to 0.28x of bf16 (A1, `eager/`).
- **Accuracy:** against fp32 on random inputs, fp8 tensorwise gives a relative error of 6.4e-2 on Y and 9.2e-2 on dW
  (bf16: about 5e-3); dW is larger because gradients use E5M2. No parameter lost its gradient in any row.
- **Memory (transient, per step):** at widths 2,048 and above with 4,096 tokens or more, fp8 uses 0.87x to 1.00x of
  bf16; at 1,024 tokens 1.5x to 1.7x (under 25 MiB); at width 512 1.31x to 1.35x.
- **Non-finite values:** the first compiled fp8 case of the process (dry run 2, M = 256) returned 258,048 non-finite
  values and a NaN weight gradient. The row is marked `invalid_nonfinite` and excluded; later cases were finite. #1015
  reports the same symptom on an L4 and could not reproduce it on demand; the cause is not known.
- **Not measured on this run:** `fp8_rowwise` and `fp8_rowwise_gw_hp` failed to compile (no `sm_89` target in this
  torch build; torchao 0.10.0 is older than the torch release); `fp8_blockwise` is not in torchao 0.10.0; the grouped
  family needs compute capability 9.0. #1015 measures rowwise and blockwise on an H100.
- `env.json` records the commit the run used, on an earlier branch of this work. The script has since gained
  `--preflight`, the failed-arm cache and per-pass non-finite detail; the timed step is unchanged.

### Against the H100 result in #1015

Per-tensor fp8 over bf16 at 16,384 tokens per expert, whole expert, static compile:

| design | L4 (this folder) | H100 (#1015) |
|---|---:|---:|
| dry run 2 | 1.01 | 0.65 (best arm, block) |
| Qwen3-30B-A3B | 1.28 | 0.88 |
| A1 | 1.16 | 0.89 |
| B3 | 1.23 | 0.88 |
| DeepSeek-V3 | 1.41 | 1.32 |

Both find that fp8 needs thousands of tokens per expert and that DeepSeek-V3's width wins. They disagree on the
768-wide experts. The cause is not established; the two benchmarks differ in more than the GPU:

| | this folder | #1015 |
|---|---|---|
| GPU, torchao | L4, 0.10.0 | H100, 0.18.0 |
| unit compiled and timed | the whole SwiGLU expert as one compiled graph, so `x` may be cast to fp8 once for gate and up | each linear compiled and timed alone, `x` cast twice; the SwiGLU product not included |
| weights | fp32 master weights cast inside the step, in both arms, as in the trainer | bf16 weights |
| timer | CUDA events, L2 flushed, one process for all token counts | CUDA graphs, operands left in L2, fresh process per token count |

#1015 estimates that casting `x` once would bring 768-wide experts to about parity on the H100. To separate the method
from the hardware, `colab_fp8_sweep.ipynb` runs on one L4: this script as is, with `--per-linear-compile`, with
`--bf16-weights`, with both, and #1015's `fp8_bench.py` (pinned commit, static compile, plus its GEMM-only level), for
A1 and DeepSeek-V3 at 4,096 and 16,384 tokens per expert. Results pending.

## How this compares with the state of the art

- **Measurement method:** in line with current practice: compiled fp8 against compiled bf16, every cast in the timed
  step, warm-up, CUDA events, L2 flush, interleaved rounds (torchao's float8 benchmarks, `triton.testing.do_bench`).
- **The fp8 recipe measured is not the state of the art for MoE experts.** torchao's per-linear `Float8Linear` is the
  standard PyTorch path for dense linears (torchao reports about 25% end to end for Llama3-8B on 8 H100s, tensorwise
  with fp8 all-gather). Current MoE fp8 training goes further, and none of it is measured here:
  1. **grouped GEMM over all local experts** in one kernel (`torch._grouped_mm`, torchao `_scaled_grouped_mm`). With
     MXFP8 on Blackwell, PyTorch reports a 1.43x faster MoE layer and 1.2x end to end for Llama4 Scout on GB200, and
     +41% throughput for DeepSeek-V3 on B200 together with DeepEP. MXFP8 needs Blackwell; the grouped arms here need
     Hopper and have not run yet;
  2. **the activation fused with the quantization**: SwiGLU writes fp8 directly and the activations stay in fp8
     between the expert GEMMs (FP8-Flow-MoE, DeepGEMM, DeepSeek-V3), so the separate casts measured here largely
     disappear;
  3. **fp8 token dispatch** over the expert-parallel all-to-all (DeepSeek-V3, DeepEP).
- **So the crossover measured here is an upper bound on M:** it is where unfused, per-linear casts start to pay. A
  fused implementation should cross earlier. The L4 ablation's `gemm_only_ceiling` column (fp8 GEMMs with operands
  already in fp8) bounds what any cast fusion could reach on this GPU.

## Simulated fp8 rounding error (simulated, CPU)

`python teams/05-architecture/lab5/precision/bench_expert_fp8.py --accuracy-only --out out/accuracy`

Relative error of Y = X W^T when X and W are rounded to fp8 E4M3 at each recipe's scale granularity. X is synthetic,
with 0.2% outlier channels scaled 50x. M = 1,024; seeds 1234 and 1235 (range shown). No fp8 kernel is used.

| design | per-tensor | rowwise | block 1x128 / 128x128 |
|---|---:|---:|---:|
| dry run 2 | 0.0366 to 0.0377 | 0.0280 to 0.0292 | 0.0276 to 0.0280 |
| A1 | 0.0373 to 0.0374 | 0.0332 to 0.0335 | 0.0284 to 0.0286 |
| B3 | 0.0369 to 0.0372 | 0.0339 to 0.0342 | 0.0289 to 0.0291 |
| Qwen3-30B-A3B | 0.0373 | 0.0319 to 0.0323 | 0.0288 to 0.0298 |
| DeepSeek-V3 | 0.0373 to 0.0375 | 0.0348 to 0.0349 | 0.0288 to 0.0289 |

On every shape and both seeds the order is per-tensor > rowwise > block, consistent with DeepSeek-V3's choice of block
scaling. Real activation statistics may widen or narrow the gaps.

## Benchmark

`bench_expert_fp8.py` times two families, each against its own bf16 baseline. Every fp8 cast is inside the timed step.

**Single expert:** one SwiGLU expert (the math of `SwiGLU` in `model.py`, no bias), forward and backward on M tokens
under bf16 autocast, 9 GEMMs per row. Arms: `bf16`, and torchao `Float8LinearConfig` recipes `tensorwise`, `rowwise`,
`rowwise_with_gw_hp`, plus the blockwise (1x128 / 128x128) prototype when the installed torchao provides it.

**Grouped experts:** one GPU's share of the experts (experts / 8) in one grouped GEMM per matrix:
`torch._grouped_mm` (`grouped_bf16`) against `torchao.prototype.moe_training._scaled_grouped_mm` (`grouped_fp8`).
Requires compute capability 9.0; not yet run.

An arm that cannot run on the installed hardware or library version is written as a skipped row with the reason.

**Ablations** (single-expert family, applied to every arm, recorded as `variant` in each row and in `env.json`):
`--per-linear-compile` compiles gate, up and down separately, so the fp8 cast of `x` is not shared between gate and up;
`--bf16-weights` holds the weights in bf16 instead of fp32 master weights cast inside the step.

| Practice | Reference | This benchmark |
|---|---|---|
| Compiled fp8 against compiled bf16 | torchao float8 benchmarks | `torch.compile(dynamic=False)`; dynamo cache reset per token count |
| Warm-up, including compile | `triton.testing.do_bench` | 10 steps per arm |
| CUDA events, one synchronisation per batch | `do_bench` | yes |
| L2 flush between repetitions | `do_bench` | 256 MiB write, outside the timed window |
| Median with spread | `do_bench` | median, p10, p90 |
| GPU kernel time next to wall time | torchao roofline | profiler kernel time (`kernel_speedup`) |
| Clock-drift control | | arms interleaved in shuffled order over several rounds |
| Noise margin for a win | | speedup > 1.02 at that M and at every larger M measured |
| Memory | | peak allocated during the step minus allocated before it |

## Checks

- **Correctness:** every row reports the relative error of Y, dX and dW against an fp32 reference (TF32 disabled) and
  the non-finite count in Y, dX and dW for each of three passes (`nonfinite_per_pass`). A row with any non-finite value
  is marked `invalid_nonfinite` and excluded from the crossover.
- **Gradient coverage:** every row lists parameters whose gradient is None or all zero after the step.
- **Checkpoint state:** the recipes used here use dynamic scales and keep no state. A delayed-scaling recipe keeps an
  amax history per tensor, which would have to be saved and restored for a bit-equal resume.
- **Tests:** `python -m pytest teams/05-architecture/tests/test_lab5_precision.py` (24 tests, CPU).

## Usage

```sh
python teams/05-architecture/lab5/precision/shapes.py
python teams/05-architecture/lab5/precision/bench_expert_fp8.py --preflight --out out/preflight      # which arms run
python teams/05-architecture/lab5/precision/bench_expert_fp8.py --accuracy-only --out out/accuracy   # CPU
python teams/05-architecture/lab5/precision/bench_expert_fp8.py --smoke-cpu --out out/smoke          # CPU
python teams/05-architecture/lab5/precision/bench_expert_fp8.py --designs A1,B3 --m 1024,4096 --out out/subset
python teams/05-architecture/lab5/precision/bench_expert_fp8.py --designs A1,dsv3 --m 4096,16384 --per-linear-compile --out out/per_linear
python teams/05-architecture/lab5/precision/bench_expert_fp8.py --merge out/run_a out/run_b --out out/merged
```

`--merge` combines runs from one device, library version and settings block and refuses anything else. An arm that
fails for a reason other than memory is not rebuilt at larger token counts (`--retry-failed` rebuilds it).
`colab_fp8_sweep.ipynb` runs the same commands on a Colab GPU runtime. fp8 needs compute capability 8.9 or 9.0;
rowwise fails on L4 in some PyTorch builds (pytorch/pytorch#130359).

Outputs: `rows.csv`, `rows.jsonl`, `quant_error.csv`, `env.json` (GPU, capability, arch list, torch, torchao, CUDA,
git commit, settings) and `summary.md`.

## Limitations

- One expert, or one GPU's experts, on one GPU: the expert-parallel all-to-all, where fp8 dispatch would halve the
  bytes moved, is not measured.
- No training run: nothing here shows whether fp8 experts train as well as bf16.
- The trainer's fast path (M = all tokens) is a different workload from the routed shapes measured.
- The L4 sweep used torchao 0.10.0; rowwise, blockwise and grouped arms have no L4 numbers.

## Files

| File | Purpose |
|---|---|
| `shapes.py` | expert shapes and tokens per expert per design (standard library only) |
| `bench_expert_fp8.py` | the benchmark; `--preflight`, `--smoke-cpu`, `--accuracy-only` and `--merge` modes |
| `colab_fp8_sweep.ipynb` | the L4 ablation against #1015's method on a Colab GPU; optionally the full sweep |
| `results/2026-11-28-l4/` | L4 results: merged compiled runs, plus `eager/`, `smoke_cpu/` and `accuracy/` |
| `../../tests/test_lab5_precision.py` | CPU tests |

## References

- Draft PR #1015: kernel-level fp8 measurement on an H100 (`teams/05-architecture/lab5/fp8_expert_matmuls/`)
- DeepSeek-V3 Technical Report, arXiv 2412.19437 (fp8 training with 1x128 / 128x128 block scaling)
- torchao float8 training: https://docs.pytorch.org/ao/stable/workflows/training.html
- torchao grouped-GEMM benchmark: https://github.com/pytorch/ao/pull/3163
- torchao MoE training (grouped GEMM): https://github.com/pytorch/ao/tree/main/torchao/prototype/moe_training
- MXFP8 training for MoEs (Llama4 Scout, GB200): https://pytorch.org/blog/mxfp8-training-for-moes-1-3x-training-speedup-vs-bf16-for-llama4-scout-on-gb200-cluster-using-torchao-and-torchtitan/
- MXFP8 and DeepEP for DeepSeek-V3 on B200: https://pytorch.org/blog/enabling-up-to-41-faster-pre-training-mxfp8-and-deepep-for-deepseek-v3-on-b200-with-torchtitan/
- FP8-Flow-MoE, a casting-free fp8 MoE recipe, arXiv 2511.02302
- DeepGEMM: https://github.com/deepseek-ai/DeepGEMM
- `triton.testing.do_bench`: https://triton-lang.org/main/python-api/generated/triton.testing.do_bench.html
- Rowwise fp8 on L4: https://github.com/pytorch/pytorch/issues/130359
