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
5. `./agraph role main`, and do what it says.

## Go on with a project
1. `./agraph reload` (your notes file and what is open), then `./agraph status` and `./agraph check`.
2. `./agraph main this` if you are a new session. `./agraph start` if the loop is not running.
3. `./agraph role main`. Read `STATE.md`, `AGENTS.md` and `agents/DECISIONS.md` as far as needed.
4. `./agraph notify` lists agents that need a message. For an agent that is gone: `./agraph launch "<full name>"`.

## Every time
1. Keep a wait running: `./agraph wait main` as a background command. Start it again each time it ends.
2. A new agent: `./agraph agent add`, then fill `## Next` and `## Closed` in its notes file, then `./agraph launch`. Start it with the Agent tool and the printed prompt, then `./agraph agent replace "<name>" <id>` with the id from its result.
3. Always give an agent's full name with the key of its paper. A short name that fits several agents is refused, and the names that fit are listed.
4. Jobs are lines in `queue/<priority>_<agent>.txt` (guide, section 5). Every job name is used once.
5. The user's lasting decisions go into `agents/DECISIONS.md` with the date, before you act.
6. When you are asked to hand over: bring `agents/main_session.md` up to date, then `./agraph handover ready main`.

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
