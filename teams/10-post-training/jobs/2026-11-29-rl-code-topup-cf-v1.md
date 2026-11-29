# Job request: proposed RL code top-up, rebuild and store

**Not for training.** Send this only after the lead approves using these tasks. The job rebuilds 1,000 tasks from pinned
bytes so that TSAI holds the files Team 9 checks. Report: `../results/rl_code_topup_cf_v1.md`.

The word "codeforces" here names rows of a training source (`deepmind/code_contests`, `source` 2). The job reads no
benchmark file, so a hit of the firewall search on this request comes from that name.

```
Team:            10-post-training
Owner:           RaviNaik
Lead approval:   pending
Question:        Does a rebuild from the pinned parquets and the id list give the task and pool sha256 recorded in teams/10-post-training/rl-data/manifests/rl_code_topup_cf_v1.json, so TSAI can store both files for Team 9's check?
Script:          teams/10-post-training/rl-data/build_code_topup.py (in this PR; subcommand build)
Command:         python teams/10-post-training/rl-data/build_code_topup.py build --code-contests ROOT/code_contests/data --ids ROOT/rl_code_topup_cf_v1_ids.txt --manifest teams/10-post-training/rl-data/manifests/rl_code_topup_cf_v1.json --out-dir out/run
Config:          teams/10-post-training/rl-data/manifests/rl_code_topup_cf_v1.json (id list and output sha256); teams/10-post-training/rl-data/rebuild_v1/pins_v1.json (the 39 parquets by name and sha256)
Inputs:          deepmind/code_contests @ 802411c3010cb00d1b05bad57ca77365a3c699d6, the 39 train parquets (7.5 GB), the same files as the RL data v1 request;
                 ROOT/rl_code_topup_cf_v1_ids.txt (1,000 task ids in pool order, file sha256 cffc0da40c9578af1cde2279e47c67f3f2b7ab26943149ed6ac1c52ecc5a2e12; the manifest's ids_sha256 5f0b9aa2c4f8ddd17113dd42d6e8a6791966f6ff52df0bdb40c8f83289402faf is over the sorted ids), private, attached to this request.
                 The script refuses a parquet that differs from its pin or a list with other ids; a changed order fails the output check. No network or key is needed once ROOT is staged.
Hardware:        CPU, 2 cores, 4 GB RAM (peak measured about 1 GB), 8 GB disk (7.5 GB inputs, 7 MB outputs)
Max time:        10 minutes
Precision:       not used
Measures:        sha256 of the two output files
Expected result: the last line ends with "ok": true and shows rl-code-topup-cf-v1.tasks.jsonl 8d88dc6d090cca1e... and rl-code-topup-cf-v1.pool.jsonl 1adfdbc860bf68f3...
Outputs:         To TSAI storage only: the files in out/run (they hold problem text and tests, so they do not come back to the repo). Back to the repo: the last log line.
Test log:        teams/10-post-training/jobs/2026-11-29-rl-code-topup-cf-v1.log (same script, 29 Nov; build took 15 s wall)
```
