Team:            07-infrastructure
Owner:           Mallikarjun sajjan (millermuttu)
Lead approval:   sureshmantha (pending)
Question:        What bus bandwidth do the four collectives (all-reduce, reduce-scatter, all-gather, all-to-all) reach on a healthy 1 node x 8 GPU machine (the Lab 5 assumption), over 5 full health runs, so that health/thresholds.yaml baseline_busbw_gbps can be filled and the 0.9 x median floor turned on? The earlier baselines (2026-11-04, 2026-11-12) ran on 1 GPU, so no collective ran and the floor is still off
Script:          teams/07-infrastructure/jobs/health_baseline/run.sh
Command:         bash teams/07-infrastructure/jobs/health_baseline/run.sh --gpus 8
Config:          teams/07-infrastructure/jobs/health_baseline/expected_results.json
Inputs:          synthetic
Hardware:        8 GPU (1 node)
Max time:        45      (about 15 minutes for 5 runs x 4 collectives x 1 MB-1 GB on 8 GPUs; the rest is for DCGM diag level 2 x 5 if dcgmi is installed)
Precision:       fp32
Measures:        busbw in GB/s per collective and message size (1 MB to 1 GB) at world size 8, min/median/max over 5 runs and the 0.9 x median floor; max abs error of each collective (must be 0); ECC uncorrectable per GPU; temperature; PCIe width; NVLink state; Xid events; verdict and runtime of each run
Expected result: all 5 runs verdict "pass" and admit_training true (mode full, profile gpu); every collective status "pass" with max_error 0 on NCCL, world size 8; ECC 0 on all 8 GPUs; every NVLink link active; no Xid; busbw spread over the 5 runs 10% or less for messages of 64 MB and larger; Team 08's validator prints PASS for every report. Exact rules: expected_results.json
Outputs:         out/*.json, out/*.jsonl, out/*.txt, out/*.log
Test log:        teams/07-infrastructure/jobs/2026-11-28-health-baseline-8gpu.log (added after the run)

Note for the reviewer: `out/baseline_summary.json` holds the numbers. After the run, its `busbw_gbps` medians go into `health/thresholds.yaml` as `baseline_busbw_gbps: {8: {op: {bytes: median}}}`; `health_check.py` then fails any collective whose busbw falls below 0.9 x that median at the same size and world size (test `test_busbw_below_floor_fails_and_no_baseline_says_so`). If the spread is above 10%, 0.9 x median is not a safe floor yet, and we ask for a second run before filling it in.

If `out/results_check.txt` says the Xid check was not visible, the kernel log was not readable on that node; the Xid result is then "could not look", not "no errors".

Python packages: `pyyaml==6.0.2`, `torch==2.5.1` (NCCL collectives).
