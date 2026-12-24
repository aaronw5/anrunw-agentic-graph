# Page of experiments
Each paper has a page, `pages/experiments-<key>/index.html`. `agraph` draws it from the files of the project; nobody writes on the page itself.

An experiment is either
- a result file: `SUMMARY.md` or `*_judged*.md` somewhere in `experiments/results/`, or
- a plan, `experiments/plans/*.md`, that no result belongs to yet.

The words for the reader stand in a second file beside it: `SUMMARY.md` has `SUMMARY.study.md`, `PLAN_rest.md` has `PLAN_rest.study.md`. The agent of the experiment writes it together with the result or the plan. Without it, the page says that the experiment has not been described, and for a result an alert is raised.

## The description
One `key: value` on each line. The reader does not know the project and has a minute.

| Key | What stands there |
|---|---|
| `title` | what was studied, as a heading in a paper; no question, no number |
| `paper` | key of the paper, e.g. `P1`; more than one is possible. Without it the experiment stands on every page |
| `order` | a number; small ones stand first |
| `question` | one sentence |
| `why` | what would stay unknown without it |
| `experiment` | data, what was done, what was compared |
| `result` | the two or three numbers that matter, and what failed |
| `conclusion` | what follows for the paper, and what does not |
| `figure` | file beside the result (PNG, JPG or SVG), then a vertical bar and the caption |
| `table`, `row` | columns, and one line for each row, separated by vertical bars |
| `failed`, `held` | one prediction on each line, and how it ended |
| `predicts` | in the description of a plan: one prediction on each line |
| `note`, `limits` | what was seen but not predicted; what the result does not show |
| `plans`, `jobs`, `agent` | name of the plan; names of the jobs (`rest-long-*`); name in the table of agents |

`figure`, `row`, `failed`, `held`, `predicts`, `note` and `limits` may be repeated. If one experiment serves two papers for different reasons, write `why_P2` and `conclusion_P2` as well.

A plan belongs to a result when the description of the result names it under `plans`, or when the result file contains its name. The predictions of the plan then stay visible beside the result.

## Example
From the invented project about bread (`python3 example/run.py bread` shows the page):
```
title: Loaf height after short rests
paper: P1
question: How much does a loaf grow in the first three hours of rest?
result: Loaves that had rested for 3 hours were 9.7 cm high, those without rest 6.0 cm.
figure: heights.svg | Mean height of six loaves against the hours of rest.
failed: The growth does not slow down. The last hour added 0.4 cm, the first one 2.5 cm.
```

## For readers without background
- `notes/background_p1.md`: a few sentences at the top of the page of paper P1. A drawing `background_p1.svg` beside it is shown too.
- `notes/TERMS.md`: one term on each line, `term; other form | explanation`. The page shows the explanation when the reader points at the word or taps it.

## What is checked
- `STUDY`: a result has no description.
- `NUMBER`: a number of the description does not stand in the result file. Whole numbers below 100 are not checked. The check finds typing errors; it does not know whether the number is used correctly.
- `FIGURE`: a figure is missing, has another format, is closed or contains personal data.
- `PAPER`: the description names no paper of `agraph.toml`.

Files that match `files.closed` in `agraph.toml` are not opened. Personal data are taken out of the texts, and a page in which something is left is not written. Texts inside PNG and JPG pictures are not checked: look at them before you upload.

## Small updates
The page contains all its data and opens from the disk. Beside it lies the same data as one small file for each experiment, in `data/`. When one experiment changes, only its file and `data/info.json` have to be uploaded. A page that is open on a web server looks for changes every minute.

## Test data that is kept back
Whoever tries things out on the test data can no longer say how well they work on new data. So everything is developed, fitted and chosen on validation data, and the test data is opened once, for the final numbers. `agraph` can watch over this for jobs on this machine.

1. Put the test data into files of its own and name them in `agraph.toml`:
   ```toml
   [reserved]
   files = ["data/test/*"]
   ```
2. Write the plan before the test: the prediction, what would count as a failure, and the line
   `Opens reserved data: data/test/heights.json`
3. Queue one job that names the plan:
   `job oven-test cpu=1 : AGRAPH_PLAN=experiments/plans/PLAN_oven.md python3 code/score.py`

A Python program in a job that opens such a file in any other way is stopped before it has read anything (exit code 13, the log says why). That holds for a job without a plan, for a plan that does not name the file, and for a second job after the first one. `queue/opened/` holds who has opened which file, with which plan and when. If the plan is changed afterwards, the alert `PLAN` says so. If the first job broke off before it had a result, you decide whether its record is moved away.

What it does not see:
- programs that are started by hand and not through the queue;
- programs in other languages, `python -S` and `python -I`, and libraries that open files without Python (some readers of HDF5 and ROOT files);
- whether the plan was really written before the test. The hourly commits show that.

Jobs on a cluster are not watched by themselves. The file `lib/agraph/in_jobs/sitecustomize.py` stands alone and can be copied into an image or onto the volume; the job file then puts its folder into `PYTHONPATH` and sets `AGRAPH_RESERVED`, `AGRAPH_JOB` and `AGRAPH_PLAN` (its first lines say what they hold). This has not been tried with this repository.
