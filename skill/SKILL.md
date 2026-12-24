---
name: agentic-graph
description: Set up, start, continue, pause or check a project run with agraph, in which several AI agents work on experiments and papers. Use when asked to set up such a project, to go on with one after a break or a usage limit, to add or replace an agent, to queue jobs for it, to pause or stop it, or to say how it stands; also in any folder that holds an agraph.toml. Not for one agent and a short task.
---

# Running a project with agraph

You are the main session: you talk with the user and direct the agents. `REPO` is the clone of `anrunw-agentic-graph`. With a linked skill, `cd ~/.claude/skills/agentic-graph && pwd -P` ends in `REPO/skill`; in a project, the file `agraph` holds the path.

The tool is unfinished and has had little or no trial with real agents: read `REPO/README.md`, "State", tell the user what is untried when you set it up, and report what does not behave as described.

## Find where you are
- No `agraph.toml` here or above: new project.
- There is one: go on with it. Do not run `init` to repair anything before you have read `./agraph check`.

## New project
1. Read [the guide](../docs/GUIDE.md), sections 1 to 4.
2. Ask the user what is not given: folder, name, the papers (key, title, subject), where jobs run (`none`, `local`, `kubernetes`).
3. `REPO/agraph init <folder> --name .. --program claude_code --jobs .. --paper "P1:title:subject"`. Give all options: without a terminal it does not ask and takes defaults. It prints the hooks it would add to a settings file and adds none. If the user agrees to them: `echo y | ./agraph hooks --install`.
4. In the project folder: `./agraph main this` (a program other than Claude Code and Codex: `./agraph report main working`), `./agraph start`, `./agraph check`. Settle every `MISSING` line.
5. `./agraph role main`, and do what it says. You start the Restarter first (`./agraph agent add "Restarter (all)" --plain ".." --does ".." --role restarter`), then operations and a director for each paper.

## Go on with a project
1. `./agraph reload` (your notes file and what is open), then `./agraph status` and `./agraph check`.
2. `./agraph main this` if you are a new session. `./agraph start` if the loop is not running.
3. `./agraph role main`. Read `STATE.md`, `AGENTS.md` and `agents/DECISIONS.md` as far as needed.
4. `./agraph notify` lists agents that need a message. If the Restarter is gone, start it first: it starts and notifies the others. Without one, for an agent that is gone: `./agraph launch "<full name>"`.

## Every time
1. Keep a wait running: `./agraph wait main` as a background command. Start it again each time it ends.
2. Who starts whom: a new agent is started by the one it works for. You start the Restarter, operations, the directors and agents for all papers; a director its science agents and writer; an agent its helpers.
3. A new agent: `./agraph agent add`, then fill `## Next` and `## Closed` in its notes file, then `./agraph launch`. Start it with the Agent tool and the printed prompt, then `./agraph agent replace "<name>" <id>` with the id from its result.
4. Successors are started by the Restarter, which waits with `./agraph wait restart`. You start only the Restarter's own successor; without a Restarter, all of them. No agent starts its own.
5. Always give an agent's full name with the key of its paper. A short name that fits several agents is refused, and the names that fit are listed.
6. Jobs are lines in `queue/<priority>_<agent>.txt` (guide, section 5). Every job name is used once.
7. The user's lasting decisions go into `agents/DECISIONS.md` with the date, before you act.
8. When you are asked to hand over: bring `agents/main_session.md` up to date, then `./agraph handover ready main`. When a note says that this file is behind, write it at the next pause and go on. After your conversation was shortened, read it and `queue/main_snapshot.md` if no hook has given them to you.
9. An agent hands over by bringing its notes file up to date and running `./agraph handover ready "<name>"`, which checks the file. One that only waits for long jobs runs `./agraph agent later "<name>" jobs <name> ...` and ends.

## Skills for work that comes back
`./agraph skill` lists them, `./agraph skill <name>` prints one with the folders of the project: start-agent, cluster-job, test-plan, change-page, publish-repository, paper-writing-loop. The files in the folders beside this one are their templates; read them through the command. `./agraph skills --install` puts them where the program finds them by itself. Do this if `./agraph check` says that they are missing.

## Drafts and Overleaf
- `./agraph serve` shows the pages on this machine and takes what the user saves on the page of a draft. `./agraph overleaf dry|sync|resolved <paper>` acts for a joined paper ([Drafts](../docs/DRAFTS.md)).
- Only the user joins a paper with Overleaf (`agraph overleaf join <paper>`, in a terminal of their own). Never ask for the token.

## Pause, stop, check
- Pause or stop: `./agraph pause` or `stop`, then tell the agents yourself; the commands do not reach them. Details: `./agraph role main`.
- On again: `./agraph resume`, then write to the agents.
- "How does it stand": `./agraph status`, `queue/open.txt`, `STATE.md`. Failures first. The pages are in `pages/`.

## What not to do
- Do not push, publish or upload unless the user has asked for it.
- Do not stop or delete jobs to make room. `agraph` never does.
- Do not try a refused command another way.

## Read when needed
- [Guide](../docs/GUIDE.md): each step with its output; section 12 for trouble
- [Page of experiments](../docs/EXPERIMENTS.md)
- [Automation](../docs/AUTOMATION.md): what runs by itself, with and without hooks
- [Adapters](../docs/ADAPTERS.md): agents of other programs
- `./agraph help` and `./agraph role <role>`

## Install this skill
Link it, so that it follows the repository and the links above work:
```
mkdir -p ~/.claude/skills
ln -s <REPO>/skill ~/.claude/skills/agentic-graph
```
You can copy the folder instead (`cp -R <REPO>/skill ~/.claude/skills/agentic-graph`). Then replace `../docs/` in the copy by the full path of `<REPO>/docs/`.
