---
name: test-plan
description: Write, store and score a test with predictions in a project run with agraph, or correct a plan that has not been scored yet. Use before any job reads test data for a judgement, and when a plan that is already stored turns out to be wrong.
---
# A test: plan, storing, one scoring
The rule of the project: develop, fit and choose on development data; the test data are opened once, by one job, with a plan written before ({{files.rules}}, Honesty).

## Before anything else
Are the test data still unopened? `ls {{folders.queue}}/opened/` shows which file kept back by `[reserved]` was opened by which job, also for another paper. An opened file cannot be used a second time: ask the director for other data. Never print such a file by hand, not even its first lines. The check stops jobs only; a file you have looked at is no longer unseen, and the plan has to say so.

## 1. The plan: {{folders.plans}}/PLAN_<study>.md
It has to say, so that somebody else could score it:
1. the question, and which claim of the paper depends on it;
2. the data: which items were used to fit, to choose and to check, and which are measured now;
3. what is fixed before the scoring (formulas, thresholds, code), by file;
4. each prediction with the number that decides it, the reason for that threshold, and what counts as failed. A pure measurement without a prediction says so, and says which statement of the paper would change at which result;
5. what has already been seen of these data or this effect. If something has, the test is a confirmation and no discovery;
6. a control that has to fail and one that has to succeed, or why there is none;
7. for test data that is kept back (`[reserved]` in `agraph.toml`), a line of its own from its first character: `Opens reserved data: <file>`.

## 2. Before storing
1. **Count the common items, with a script and not by reading.** Compare the row numbers or names of every pair of sets in the plan, and of each with the data the models were trained on. For data that are kept back use a list of names made without their values; if there is none, the job of the scoring counts first and stops when it finds common items. Put the table into the plan. Two sets that the plan calls independent have none in common; otherwise change the sets, or say in the plan what is shared. Follow the scripts to the files; a text about them can be wrong.
2. No open place is left. What cannot be filled is taken out.
3. Run the whole scoring on development data, up to the final table. A test that cannot fail there, or cannot succeed, is changed now.
4. Somebody who did not write the plan reads it, with the development values and narrow questions: which data are read, what would refute it, what is chosen afterwards, can the script do what the plan says? That is the director of the paper, or for a plan of the director a fresh agent. Send it with `agraph tell "<name>" "<text>"` and queue nothing before the answer. Name and time stand in the plan.
5. Ask the main session first if the plan opens data the user has closed ({{files.decisions}}; data under `[reserved]` need the plan, not a question), changes a claim of the paper, or if the user wants to see it.
6. Write PLAN_<study>.study.md beside it (title, question, why, `predicts`; keys: `docs/EXPERIMENTS.md` in AGRAPH) and the next step in {{files.pipeline}}.

## 3. Storing
Plan, scripts of the scoring and lists of the data go into the history before the test: `agraph save`, then write the commit into your notes file (`git log -1 --format=%h -- {{folders.plans}}/PLAN_<study>.md`). It leaves out files written in the last seconds and says so: then run it again. Look with `git status` that none of these files is missing. From now on they stay as they are.

## 4. One scoring
One line in the queue (skill cluster-job): `job <study>-test : AGRAPH_PLAN={{folders.plans}}/PLAN_<study>.md python3 <script>`, the name of the study with `-` in place of `_`. It scores once. If it breaks off before any result was seen, it may run again: write that down, and the user decides whether its record in {{folders.queue}}/opened/ is moved away. If a result was seen, it stands.

If the job is refused (exit 13), nothing was scored: write that into {{files.state}}, run `agraph settled <job>`, take the next step of this test out of {{files.pipeline}} or change it, and tell the director.

## 5. Report
{{folders.results}}/<study>/SUMMARY.md: the answer, then every prediction with its number and whether it failed or held, failures first and in the same size. What was noticed only afterwards is called that. Then SUMMARY.study.md, the entry in {{files.state}}, `agraph entered <file>`, and the report to the director.

## A plan that is wrong after it was stored
Never change it silently, and never after its result was seen. Before the scoring write PLAN_<study>_addendum1.md with the date: what was wrong, how it was found, what changes, and what had been seen by then. Store it the same way. A job of the old version that has not started is taken back with `# dropped <name>` until then.

## Done when
The plan has a commit older than the scoring, there is one scored result, and {{files.state}} names it.
