# anrunw-agentic-graph
A command, `agraph`, that keeps a research project running in which several AI agents work together on experiments and papers. A process on your machine submits jobs, checks the agents and their notes, raises alerts, commits every hour, and draws a page that shows what each agent is doing. This process uses no AI model.

Each agent keeps a file from which a fresh agent can go on. When an agent has used most of its context, `agraph` asks it to hand over at a moment it chooses.

It is meant for people who run agents for days on one project and want to see what they do. For a single agent and a short task it is too much.

## State
**Unfinished.** As of 24 December 2026.

Missing or not working:
- The page of experiments. Only the page of the agents is drawn.
- A guide from an empty folder to a finished project, and a skill file. There are texts on automation, adapters, figures and writing.
- A trial with real agents. So far there have been only tests and an invented example:

| Part | Tried with |
|---|---|
| Loop, queue, alerts, handover, commits, copies, page of the agents | an invented project with small jobs on one machine |
| Claude Code | invented conversations in the form Claude Code writes. The hooks were called with invented events, never by a running session |
| Codex CLI | invented conversations and a replacement for its command, written from the documentation and source of version 0.154.0 |
| Any other program | tests in which commands play the agent that reports itself |
| Kubernetes | a replacement for `kubectl` |

**Kubernetes:** use nothing older than commit 61c9457. Before it, a project without a label for its jobs ran read-only commands in pods that were not its own.

**Tests:** on 24 December 2026 all 84 ran to the end on macOS in 7 minutes: 83 passed, and one is marked as an expected failure (the page of experiments). In the first whole run on the same day four others had failed; the faults were in the tests and are repaired.

**Never tried:** hooks in a running Claude Code session, anything with the real Codex, and jobs on a real Kubernetes cluster with the present version.

## Install
You need Python 3.11 or newer and git. There are no other packages. It has been run on macOS only; Linux should work and has not been tried.
```
git clone <address of this page> anrunw-agentic-graph
cd anrunw-agentic-graph
```

## Example
An invented project about bread with two papers. It runs two short jobs and draws the page:
```
python3 example/run.py bread
```
The folder `bread` must be empty or not exist. Then open `bread/pages/agents/index.html`.

## First commands
```
./agraph init ../jam --name jam --program files --paper "P1:Setting of jam:sugar and time"
cd ../jam
./agraph report main working
./agraph start
./agraph status
```
1. `init` sets up the folder. `--program` is the program your agents run in: `claude_code`, `codex`, or `files` for any other. It changes no file that is already there and asks before it adds hooks to a settings file.
2. `report main working` says that you, or your agent, are the main session. With `claude_code` or `codex`, run `./agraph main this` inside the program instead.
3. `start` starts the process, `status` shows it. `./agraph end` ends it.

After that, `./agraph role main` says what the main session does, and `./agraph help` lists all commands.

## What it does by itself
- It makes a git repository in the project folder and commits there every hour. It never pushes.
- It runs only the jobs that are written into the queue folder.
- It writes the pages to the project folder and uploads nothing.

## Tests
```
python3 -m unittest discover -s tests
```
They take several minutes and use replacements for `kubectl`, `codex` and `claude`; if one of the real programs would be reached, they do not start.

## More
- [Guide](docs/GUIDE.md): from an empty folder to a running project
- [Skill for Claude Code](skill/SKILL.md), with how to install it
- [Automation](docs/AUTOMATION.md): what runs by itself, with and without hooks
- [Adapters](docs/ADAPTERS.md): agents of other programs, and how to write an adapter
- [Settings](lib/agraph/defaults.toml): each with its default

MIT License.
