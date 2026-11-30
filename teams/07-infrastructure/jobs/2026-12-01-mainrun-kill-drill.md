# Job request: main run planned failure (kill and restart) and pins

Lab 5, Team 07. This is the dry run 2 kill drill (#738, #756) and pins (#743), re-pointed to the main run. Dry run 2
(`dryrun2-1234`) ran without the kill, so the drill is still pending (evidence list, "Main-run readiness"). Owner
handed over from pratik-2025 (G7, 30 Nov).

**No new run.** This adds one kill, one restart and the pin steps to the main run, near its start. The main run is
launched with `slurm/mainrun.sbatch` exactly as TSAI launches it; nothing in its command changes. After the kill,
Slurm requeues the job and `mainrun.sbatch` resumes from the last committed checkpoint by itself. Only kill (a),
between two saves, is asked; kill (b), during a save, is not part of this request.

**Waiting on:** the main run ID (open question 2 to TSAI). Every `<RUN_ID>` below is that ID. `<JOBID>` is the Slurm
job id of the main run, and `<K>` is the step the restart restored from.

```
Team:            07-infrastructure
Owner:           Smita Sasindran (smitasasindran)
Lead approval:   sureshmantha (pending)
Question:        When the main run's trainer is killed with SIGKILL between two committed checkpoints, does the job requeue itself, restore the step latest.json pointed to at the kill, and continue with the same loss and no lost or repeated steps? Are step 0 and the restored step then pinned so that retention keeps them?
Script:          teams/05-architecture/harness/train_week2.py, launched by teams/07-infrastructure/slurm/mainrun.sbatch, on lab main; teams/07-infrastructure/ckpt/ckpt.py for the pin steps
Command:         the main run's own sbatch command, unchanged; then the kill, copies and pin steps listed below
Config:          the main run's own (Team 05's V5_TRAIN_ARGS_FILE), unchanged
Inputs:          the main run's own, unchanged; checkpoint store /shared/ckpt/<RUN_ID>
Hardware:        the main-run node, as mainrun.sbatch allocates it
Max time:        no extra run; the kill costs the steps since the last commit (at most one interval, about 11 min) plus one restart
Precision:       the main run's own
Measures:        the time of the kill; latest.json and commits.jsonl right after it; a listing of the checkpoint folder right after it; the step the restart restored from (restore.done event); the trainer's metrics.jsonl for the killed attempt and the restarted attempt; the output of the 6 pin steps and pins.json
Expected result: exit 75 from the wrapper after the kill (cause "crash"), one Slurm requeue, start mode "resume"; the restart restores the step latest.json pointed to at the kill; the redone steps give the same loss as the first pass (or the largest difference is reported); pins.json = [0, K]; retention --dry-run lists 0 and K as kept, not deleted
Outputs:         text and JSON files only, listed under "What to return". No checkpoints.
Test log:        the same restart path is tested on 1 GPU by #1020 (SIGKILL, GPU PASS on a Colab T4, 30 Nov) and #1080 (hang and watchdog, GPU PASS)
```

## When and how to kill

1. Wait for the **second** `checkpoint.committed` event after step 0 (step 0 is committed at the start). With the
   600 s interval and evaluations, commits come about 11 minutes apart (#900), so this is about 25 minutes into the run.
2. About **5 minutes** after that commit, midway to the next one, kill **the trainer process only**, on the node:

   ```
   kill -9 $(pgrep -f train_week2.py)
   ```

   Not `scancel`: that sends SIGTERM, which saves cleanly and tests a different path.
3. Right after the kill, before the requeued job starts, take the copies in "What to return", items 1 to 3.
4. Let the requeued job run until it has passed the step it was killed at, then take items 4 and 5.
5. Then run the pin steps.

## Pin steps (from #743, re-pointed)

`<RUN>` = `/shared/ckpt/<RUN_ID>` (the full path: `--run` takes `<store>/<run id>`, not the run id alone).
From `teams/07-infrastructure`:

```
python ckpt/ckpt.py list --run <RUN>
python ckpt/ckpt.py pin --run <RUN> --step 0
python ckpt/ckpt.py pin --run <RUN> --step <K>
python ckpt/ckpt.py verify --run <RUN> --step 0
python ckpt/ckpt.py verify --run <RUN> --step <K>
python ckpt/ckpt.py retention --run <RUN> --keep 9 --protect-every 10 --dry-run
```

The last step is `--dry-run`: it only prints what it would delete.

## What to return

Into one folder, e.g. `mainrun-drill/`:

1. `latest_a.json`, `commits_a.jsonl`: copies of `/shared/ckpt/<RUN_ID>/latest.json` and `commits.jsonl` right after the kill
2. `ckpt_ls_after_kill_a.txt`: `ls -la /shared/ckpt/<RUN_ID>/ /shared/ckpt/<RUN_ID>/main/*/ > ckpt_ls_after_kill_a.txt`
3. The kill time (UTC) and the step the trainer was on, in a short note
4. `events/<RUN_ID>.jsonl`: this run's events only, from the shared events folder:
   `grep -h '"run_id": "<RUN_ID>"' /var/log/v5/events/*.jsonl > events/<RUN_ID>.jsonl`
5. `attempt0/metrics.jsonl`, `attempt0/manifest.json` from `/var/log/v5/out/<RUN_ID>/<JOBID>.0/train/`, and
   `attempt1/metrics.jsonl`, `attempt1/manifest.json` from `<JOBID>.1/train/`
6. The text output of the 6 pin steps, and `pins.json`

Results go to `results/restore_mainrun.md`.
