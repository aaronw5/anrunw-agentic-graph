---
name: publish-repository
description: Check a git repository that is public or will be, and prepare it for a push, so that nothing private and nothing untested gets out. Use before code, data or a tool of a project goes to a public place for the first time, and before every later push to it.
---
# Checking and publishing a repository
What was public once stays public: copies are made within minutes, and deleting does not bring it back. So everything is checked before the push, and the push needs the user's word.

## 1. A folder of its own
The public repository is a separate clone, not the project folder, whose history is full of notes. Only what is meant for others is copied into it. For a first publication begin with an empty history.

In every new clone, before the first commit: `git config --local user.name` and `user.email`, the name and address the user wants to be seen with (GitHub offers an address without a name, `...@users.noreply.github.com`). A clone takes over no such setting, and git then uses the name of the person and of the machine. The same holds for hooks: if the repository checks itself before a commit, set `core.hooksPath` again.

## 2. The list of private words
`private.words` in `agraph.toml`, or better a file outside the project, one word per line, named in `private.words_file` (both stand under `[private]`; add the section if `agraph.toml` has none): names of people, user names, machines, clusters, namespaces, project names, terms of unpublished work. Ask the user what else must not be seen. A test finds only what stands in the list.

## 3. The check, after the last commit
Do all of it again if anything was changed afterwards.
1. **Tests in a fresh copy.** `git clone <folder> scratch/<your name>/fresh`, then run all tests there. This finds files that were never committed and paths that exist only here. Follow the instructions of the README there as a newcomer would, up to the first result. "Ran 0 tests" is no pass: report that there are no tests.
2. **Private things.** `agraph leaks <folder>` looks through all files, their older versions, the messages of all commits and the authors. It has to end with exit code 0 and "nothing found". If it also says that `private.words` is empty, no names were looked for, and this step is not passed: do section 2 first.
3. **By eye**, what no list knows: `git diff <what is public now>...HEAD` (before a first publication every file, and `git log -p`), pictures and PDFs, example data, comments, names of authors. An example uses invented data.
4. **What it says about itself.** The README says what was tried and what was not. Its number of tests and its date are those of step 1. Licence and licences of copied parts are there. A README or a licence that is missing is reported as missing; which licence it gets is decided by the user. Numbers from a paper agree with the paper.
5. For a repository that belongs to an anonymous submission: no names in licence, history and addresses of links; the account that hosts it is no hint either.

If something private stands in an older commit, a new commit does not take it out. Before the first push: make the commits anew. After a push: tell the user at once; keys are changed first, then the history.

## 4. Hand over, then push
1. Report to the user or the main session: what is new, result of each step, what was not tried, the last commit.
2. Push only after the user has asked for it, and only the commit that was checked: `git push <remote> <commit>:<branch>`, never with force. In a project with `forbidden.push` the command is refused for agents; then the user does it, or allows it.
3. Look at the public page afterwards: the last commit is the checked one, the README reads well, pictures and links work.

## Not allowed
- Pushing because the check was clean. That is no word of the user.
- Taking a word off the list, or switching a check off, to get through.
- Private words in the report, in a commit message or in a public issue.

## Done when
The commit that is public is the one that was checked, or the report says that it is ready and waits for the user's word.
