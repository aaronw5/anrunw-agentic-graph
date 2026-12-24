---
name: cluster-job
description: Take a computation of a project run with agraph from a short trial through the queue to a checked result, on this machine or on a cluster, or find out why a job failed, waits or was stopped. Use before writing a line into the queue folder, when a job has ended, and at an alert FAILED, NEVER, IDLE, QUIET or WAITS.
---
# A job from trial to result
Jobs are lines in {{folders.queue}}/<priority>_<agent>.txt; the loop starts them. `agraph status` says whether the loop is running; if it is not, `agraph start` (not while the project is paused). Machine, namespace and number of jobs at the same time stand under `[jobs]` in `agraph.toml`.

## 1. Before the queue
1. **Which data does it read, and for what?** Follow the script to the files it opens, and from there to the scripts that made those files: a copy or a table of values can come from closed data without saying so. Fits and choices use development data only. Closed: section Closed of your notes file, and `[reserved]` in `agraph.toml`.
2. It writes its results to files, skips what is finished, and ends with an exit code other than 0 when a part failed. Look for `except` in the script: one that prints an error and goes on ends with 0.
3. Try it on a small case, into a folder of its own: on this machine directly, on a cluster with `agraph shell start <agent>` and `agraph shell run <agent> <command>`. Note how long it took and how much memory it used: `cpu`, `mem` and `hours` of the line in the queue follow from that. The numbers of a trial are no result.
4. If the job scores a prediction, use the skill test-plan first.

## 2. Into the queue
- One line for each job: `job <name> cpu=2 mem=4 gpu=0 hours=12 : <command>`. The command runs in the folder of the project. `# after <name> ...` directly before it lets it wait for jobs that end without an error. `# dropped <name>` in the file takes back a job that has not started.
- A name consists of small letters, digits and `-`, without `_`. Every name is used once. A failed job is never started again by itself: repair it, then give it a new name, and point the jobs that waited for the old name to the new one.
- `agraph queue` shows the line as `waiting`. `NOT UNDERSTOOD` means that it would never start: look at the name and the form of the line.
- Write into your notes file which files the job makes and what is to be done with them. Then `agraph wait jobs <name> ... --agent "<your name>"`. It says for each job whether it is ok or failed; its own exit code is 0 also when a job failed. For hours of waiting: `agraph agent later "<your name>" jobs <name> ...`, and end.

## 3. When it has ended
The last line of the log says how: {{folders.queue}}/logs/<job>.log on this machine; on a cluster `jobs.kubernetes.log_folder`, or the log of the cluster.

| What you see | What it means | What to do |
|---|---|---|
| exit 0 | the program ended | search the log for errors that were passed over; check that every file it should make is there and complete |
| exit 13, "reserved data" | it opened test data without a plan, or a second time | take development data, or see test-plan; never loosen the check |
| another code | the script failed, or the code has a meaning of its own | read the log from the first error on; look for `exit` in the script |
| KILLED, no last line | stopped from outside | on a cluster ask why the pod ended: moved from its machine = the same command under a new name; out of memory = ask for more. If the cause cannot be found, write "cause not known" and try once more |
| WAITS | no machine is free yet, or the image is loading | read the reason `agraph jobs` prints before you change anything |
| IDLE or QUIET | uses no processor, or its log has been silent for long | compare with the time of the trial; the agent of the job decides |

After a failure has been dealt with: `agraph settled <job>`.

Then compare the numbers you report with the result file, write the entry in {{files.state}}, failures first. For a SUMMARY.md or a *_judged.md, also run `agraph entered <file>`; other files are only named in the entry.

## Not allowed
- Deleting or stopping jobs to make room; touching jobs of other people.
- Starting a job past the queue because the queue is full.

## Done when
The result files are complete, and {{files.state}} or your notes file names them. For a failure: the cause is written down, and the new name is in the queue or the job is given up.
