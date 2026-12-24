---
name: paper-writing-loop
description: Write, rewrite, review or polish a LaTeX paper in rounds with several agents in a project run with agraph - writing, style, check of numbers, outside and internal reviews, proposals, corrections. Use when asked for a new draft or a round of reviews, to go on with one, or to improve a paper with this procedure.
---
# Writing a paper in rounds
One round: plan, writing, numbers and style, reviews, corrections, report. The writer of the paper leads it (`agraph role writer <key>`), the director fixes the claim, the user decides about claim, scope and submission. Without a writer in {{files.table}} the director starts one (skill start-agent).

`agraph role <role> <key>` prints the order of each helper, with its paths. Give it to the helper together with what is new in this round.

## Before the first round
1. From the user, or from {{files.decisions}}: venue, page limit, what may not be claimed, which folders and scripts nobody edits.
2. `agraph draft <key>`: the paper compiles.
3. The plan of the paper in {{folders.notes}}/, one current text: each claim, the figure or table that carries it, the result file behind it, main part or appendix. A claim without evidence and a figure without a claim are seen here.
4. A list of places that are not final (number, why, which job replaces it) in the notes file of the writer. In the draft they are written as final, and the list is empty before submission.

## One round
1. **Copy** of the draft with its figures and PDF to {{folders.archive}}/<paper>_<round>/. Reviews name this copy.
2. **Writing**: `writing_helper` for the text, others for figures and appendix. Each gets the plan, the user's new decisions, new results with their files, and the points of the last reviews with what was decided about each. Two helpers never work in the same file.
3. **Style**: `style_editor`, when the content stands. Compare the numbers before and after.
4. **It compiles** without undefined references and within the page limit. Copy it again: this version is reviewed.
5. **Reviews**, all started at the same time, so that none knows the others:
   - `reviewer`: a fresh agent that gets the PDF and the venue, and nothing else;
   - `internal_reviewer`: knows the project; compares every number with its file, and looks at each figure as a picture in printed size;
   - `proposals`: which analysis or figure would help, results that contradict the paper first.
6. **What becomes of each point**: corrected, needs an analysis of existing data, needs an experiment (to the director), is a decision of the user, or rejected with the reason. Write it at the end of the review, so that the next round does not begin again. Check a reviewer's statement of fact before you act on it.
7. **Corrections**, then the report to the director: scores with subscores, the main objections, what an experiment could answer, what the user must decide.

The next round begins when there are new results, decisions or corrections. Another round without any of them moves words around.

## Passing on what the user says
- A decision goes into {{files.decisions}} with the date, in the user's words, and to the helper at work. A later decision replaces the earlier line, so that two lines never contradict each other.
- Pass on the complaint and its reason, not a sentence of your own to be copied.
- "In the paper" does not mean "in the main part": the writer chooses the place unless the user names it.

## Not allowed
- A number without its file, or a claim beyond its evidence. A result that contradicts the claim goes to the director and is not smoothed over.
- Showing the outside reviewer earlier drafts, reviews or notes, or telling it which score is hoped for.
- Changing the paper on Overleaf beside a joined copy here: `docs/DRAFTS.md` in AGRAPH says how both stay the same.

## Done when
The draft compiles within the limit, every number has been compared with its file, each point of the reviews has an answer, and the director has the report.
