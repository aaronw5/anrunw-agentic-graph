---
name: change-page
description: Change how a web page of a project run with agraph looks or what it contains (agents, experiments, draft, or a page of the project's own), check it and put it in place. Use before editing a template or a script that draws a page. Not for new results or notes; those reach the pages by themselves.
---
# Changing a web page
No page is edited by hand: it is drawn again within minutes, and the change is gone.

## 1. Which files
| Page | Script | Template | What it is drawn from |
|---|---|---|---|
| Agents | AGRAPH/lib/agraph/graph.py | AGRAPH/pages/agents.html | the agents, {{files.table}}, notes files, {{folders.queue}}/ |
| Experiments of a paper | AGRAPH/lib/agraph/studies.py | AGRAPH/pages/experiments.html | `*.study.md`, results, plans, `background_<paper>.md` in {{folders.notes}}/, {{files.terms}} |
| Draft of a paper | AGRAPH/lib/agraph/draft.py | AGRAPH/pages/draft.html | the LaTeX source and the PDF |

For another text, a term or a figure change the file it is drawn from; nothing else is needed. A change of a template or a script changes the pages of every project that uses this clone of agraph.

## 2. Steps
1. Work in a copy: `cp -R AGRAPH scratch/<your name>/agraph`. `scratch/` has to stand in the `.gitignore` of the project (new projects have it), or the loop commits the copy. The loop loads changed files of AGRAPH by itself, so a half change there is drawn at once.
2. Draw the real project with the copy into a folder of its own, and once with the unchanged AGRAPH for comparison:
   `python3 scratch/<your name>/agraph/agraph --project . draw --to scratch/<your name>/new`
   `agraph draw --to scratch/<your name>/old`
3. Look at pictures: `python3 AGRAPH/tools/page_picture.py <folder>/<page>/index.html#<address> <picture.png> --width 1240`, then `--width 380` and `--dark`. The address is what stands after `#` in a link of the page; without one you see the first view. Look at the first view, one entry, every new part, a case with long text, one without data, and every place where a changed part is used again. The program prints errors of the page.
4. Nothing lost: compare the old and the new folder with `diff -r -x .state`. The pages of experiments and drafts have their data in `data/`; the page of agents has them in its index.html, in `<script id="d">`. Compare also the texts in the pictures. Every difference must be one you wanted.
5. Run the tests of the copy that concern the page, in its folder `tests`: `python3 -m unittest test_all.Pages` for agents and experiments, `test_drafts.Page` for drafts, about half a minute each. All tests (`python3 -m unittest discover -s tests` in the copy) take several minutes: run them in the background, before you put a changed script in place.
6. Put in place: old files to {{folders.archive}}/, then the template first and the script second, each under a name of its own beside the old one and then `mv`. If the new script leaves out something that the old template reads, the page fails. The loop tries a new version before it takes it over; look into {{folders.queue}}/errors.txt.
7. `agraph draw` ends without a line, or says what was refused. A page that contains personal data is not written (REFUSED).
8. The web copy, if there is one, is uploaded by the page agent. Look at it when `agraph uploaded` has been noted.

## Has gone wrong before
- What a database returns may not be changed: a page that sorts it or writes into it stops there, and works on this machine. Work on a copy of the data.
- A canvas keeps its old picture when the data come later: draw again when they arrive.
- A page that waits for a font or for data from the network stays empty without it. Try it without data and without network.
- Browsers differ. Try the engine of the browser the user reads with, not only yours.

## Not allowed
Names, addresses or other private details on a page; uploading a page past a refusal; a new address for a page that has one ({{files.pages}}).

## Done when
The page in {{folders.pages}}/ shows the change, `agraph status` has no new alert, and the user has heard in one line what is new and what is not right yet. Say so if nobody has seen it on the device the user reads with.
