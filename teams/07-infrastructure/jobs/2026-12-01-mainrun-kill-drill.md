# Job request: main run planned failure (kill and restart) and pins

Lab 5, Team 07. This is the dry run 2 kill drill (#738, #756) and pins (#743), re-pointed to the main run. Dry run 2
(`dryrun2-1234`) ran without the kill, so the drill is still pending (evidence list, "Main-run readiness"). Owner
handed over from pratik-2025 (G7, 30 Nov).

**No new run.** This adds one kill, one restart and the pin steps to the main run, near its start. The main run is
launched with `slurm/mainrun.sbatch` exactly as TSAI launches it; nothing in its command changes. After the kill,
Slurm requeues the job and `mainrun.sbatch` resumes from the last committed checkpoint by itself. Only kill (a),
between two saves, is asked; kill (b), during a save, is not part of this request.

**Waiting on:** the main run ID (open question 2 to TSAI). Every `<RUN_ID>` below is that ID. `<JOBID>` is the Slurm
job id of the main run, `<r>` is its restart count at the kill (0 if it has not restarted before), and `<K>` is the
step the restart restored from. `<EVENTS_DIR>` is the main run's `V5_EVENTS_DIR` (`/var/log/v5/events` under
`mainrun.sbatch`).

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
Measures:        the time of the kill; latest.json and commits.jsonl right after it; a listing of the checkpoint folder right after it; commits.jsonl again after the restart's first commit; the step the restart restored from (restore.done event, from the events after the kill); the trainer's metrics.jsonl for the killed attempt and the restarted attempt; the output of the pin steps and pins.json
Expected result: exit 75 from the wrapper after the kill (cause "crash"), one Slurm requeue, start mode "resume"; the restart restores the step latest.json pointed to at the kill (K); commits.jsonl after the restart has a step above K with a higher epoch than K's; the redone steps give bit-equal losses to the first pass (any difference is a FAIL and is reported with the largest difference); pins.json = [0, K], and the retention --dry-run lists both step 0's and step K's folders under "protected"
Outputs:         text and JSON files only, listed under "What to return". No checkpoints.
Test log:        the steps below were rehearsed on a short train_week2.py run (one 16 GB cloud GPU on Colab, smoke mode, restart by hand) on 1 Dec: all checks pass (jobs/mainrun_drill_rehearsal/test-log.md). Not yet tested on the main-run launch path (Slurm or queue_runner.sh, the node's PID check, 8 GPUs, bf16). A similar restart (SIGKILL and hang, with the small test trainer under ckpt/supervisor.py) passed on 1 GPU in #1020 (GPU PASS on Colab, 30 Nov) and #1080 (GPU PASS).
```

## Before the drill

1. **Pin step 0 at the start of the main run**, right after its first commit (C15 in #819), so step 0 is kept
   even if the drill does not happen. See "Pin steps", part 1.
2. **Test the process selection, without the kill.** While the trainer is running, on the node:

   ```
   ps -eo pid=,comm=,args= | awk -v r="--run-id <RUN_ID> " '$2 ~ /^python/ && /train_week2\.py/ && index($0" ", r) {print $1}'
   ```

   It must print exactly one PID: the trainer's python process for this run. If it prints none or more than one
   (for example worker processes), do not run the drill; report the output in G7.
3. **No recent crash.** Start the drill only if the main run has had no crash or restart in the previous 30 minutes.
   Three crashes within 30 minutes hold the run (exit 78), and this kill counts as one.

## When and how to kill

1. Wait for the **second** `checkpoint.committed` event after step 0. With the 600 s interval and evaluations,
   commits come about 11 minutes apart (#900), so this is about 25 minutes into the run.
2. About **5 minutes** after that commit, midway to the next one, run this on the node, from the folder the files
   are returned in (`mainrun-drill/`). It kills only if exactly one PID matches, and copies `latest.json` and
   `commits.jsonl` in the same step, before the restart rewrites them:

   ```
   PIDS=$(ps -eo pid=,comm=,args= | awk -v r="--run-id <RUN_ID> " '$2 ~ /^python/ && /train_week2\.py/ && index($0" ", r) {print $1}')
   echo "$PIDS"
   [ "$(echo "$PIDS" | grep -c .)" = 1 ] && kill -9 $PIDS && date -u +%FT%TZ > kill_time.txt \
     && cp /shared/ckpt/<RUN_ID>/latest.json latest_a.json && cp /shared/ckpt/<RUN_ID>/commits.jsonl commits_a.jsonl
   ```

   Not `scancel`: that sends SIGTERM, which saves cleanly and tests a different path.
3. Then take the listing in "What to return", item 2.
4. Watch for the restart: a `restore.done` event for `<RUN_ID>` after the kill time. See "Stop plan" if it does not come.
5. After the restart's **first new** `checkpoint.committed`, copy `commits.jsonl` again (item 4) and run
   "Pin steps", part 2.
6. Once the restarted attempt has passed the step it was killed at, take items 5 and 6.

## Stop plan

The kill is on the main run, so these apply from step 2 of "When and how to kill" until the restart's first new commit.

- **Who watches:** TSAI, on the node, for the whole drill (about 30 minutes from the kill). Smita follows on G7 and
  checks the returned files.
- **The PID check prints none or more than one PID:** nothing is killed. Do not retry with another command; report in G7.
- **The run is held (exit 78):** the drill is a FAIL. TSAI checks the cause, then resumes the run from `latest.json`
  as for any held job, and reports in G7.
- **No `restore.done` within 15 minutes of the kill:** the drill is a FAIL. TSAI restarts the run by hand from
  `latest.json` (`--resume-committed`) and reports in G7.
- **The restart restores a different step from `latest_a.json`:** the drill is a FAIL. Stop the run, do not kill
  again, and report in G7; Team 7 checks the checkpoint store before the run resumes.

## Pin steps (from #743, re-pointed)

`<RUN>` = `/shared/ckpt/<RUN_ID>` (the full path: `--run` takes `<store>/<run id>`, not the run id alone).
From `teams/07-infrastructure`:

Part 1, at the start of the main run, right after step 0 is committed:

```
python ckpt/ckpt.py pin --run <RUN> --step 0
python ckpt/ckpt.py verify --run <RUN> --step 0
```

Part 2, after the restart's first new commit (so `latest.json` no longer points to K):

```
python ckpt/ckpt.py list --run <RUN>
python ckpt/ckpt.py pin --run <RUN> --step <K>
python ckpt/ckpt.py verify --run <RUN> --step <K>
python ckpt/ckpt.py retention --run <RUN> --keep 9 --protect-every 10 --dry-run
```

The last step is `--dry-run`: it only prints what it would delete. Its `"protected"` list must contain both
step 0's and step K's folders.

## What to return

Into one folder, e.g. `mainrun-drill/`:

1. `kill_time.txt`, `latest_a.json`, `commits_a.jsonl`: written by the kill command, plus a short note of the step
   the trainer was on at the kill
2. `ckpt_ls_after_kill_a.txt`: `ls -la /shared/ckpt/<RUN_ID>/ /shared/ckpt/<RUN_ID>/main/*/ > ckpt_ls_after_kill_a.txt`
3. The PID check output from "Before the drill", step 2
4. `commits_after.jsonl`: a copy of `/shared/ckpt/<RUN_ID>/commits.jsonl` after the restart's first new commit
5. `events/<RUN_ID>.jsonl`: this run's events **after the kill only**, from the events folder:

   ```
   mkdir -p events && python3 -c 'import json,sys; t=open("kill_time.txt").read().strip(); [print(l, end="") for f in sys.argv[1:] for l in open(f) if (r := json.loads(l)).get("run_id") == "<RUN_ID>" and r.get("time", "") > t]' <EVENTS_DIR>/*.jsonl > events/<RUN_ID>.jsonl
   ```

6. `attempt0/metrics.jsonl`, `attempt0/manifest.json` from `/var/log/v5/out/<RUN_ID>/<JOBID>.<r>/train/` (the killed
   attempt), and `attempt1/metrics.jsonl`, `attempt1/manifest.json` from `<JOBID>.<r+1>/train/` (the restart)
7. The text output of the pin steps (parts 1 and 2), and `pins.json`
8. Every line of both attempts' trainer logs that says `out of memory` (or a note that there is none). The
   rehearsal's restart logged one CUDA out-of-memory warning during a save; it was harmless there, but on the main
   run it must be reported.

Results go to `results/restore_mainrun.md`. `check_drill.py` was written for dry run 2, so its paste block starts
with `--- paste into results/restore_dryrun2.md ---`: paste that table under a heading that names the main run and
`<RUN_ID>`, not into `restore_dryrun2.md`. When returned `manifest.json` files are committed, replace the GPU model
they name with a generic class.
