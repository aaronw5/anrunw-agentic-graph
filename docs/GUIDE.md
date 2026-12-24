# Guide: from an empty folder to a running project

This guide sets up an invented project about bread: how long should dough rest? It goes through the commands in the order you need them. Output is shortened, `...` marks what was left out, and long paths are written with `~`.

**What has been tried.** The commands were run on macOS with `--program files`, where agents say themselves what they do, and the agents' commands were typed by hand. No AI agent took part. For this guide only the setup was run for Claude Code and Codex CLI, so the steps that need a running session of either were not followed here. README, section "State", says what has been tried with real sessions and what has not.

## Who does what
| Who | What it does | Who starts it | How long it stays | Where to see it |
|---|---|---|---|---|
| You | decide claims, scope and what is submitted | | | |
| Main session | talks with you, directs the directors, starts the Restarter, operations, the directors and the agents for all papers | you | the whole project; it is replaced when its context is full | your program; first box of the agents page |
| Restarter (all) | starts the next agent of a row when one has handed over or ended, or when the jobs it waited for have ended; gets stopped agents going after an interruption or a usage limit | main session | the whole project | agents page, left |
| Operations | keeps agents, jobs and notes going, solves alerts; starts no successors | main session | the whole project | agents page, left |
| Director of a paper | judges the results, decides the claim and what is run and written | main session | as long as the paper | agents page, first box of the paper |
| Writer of a paper | plans the draft, writes it with helpers, checks it, hands it to the director | the director of the paper | one draft or several; between two drafts its box stays and says what it waits for | agents page, "Writer of" and the title |
| Science agents | one experiment each: plan, jobs, result, description | the director of the paper | until the result is described | agents page, under the director; page of experiments |
| Page agent | uploads the pages when they have changed | main session | the whole project | agents page, "Other agents" |
| Helpers | one task: text, figures, appendix or style of a draft, a check, a review | the agent that needs them | minutes to hours | agents page, under that agent while they work ("Helper: text"), afterwards in the list of every agent |

A new agent is started by the one it works for: the Restarter, operations, the directors and agents for all papers by the main session, science agents and the writer by the director of their paper, helpers by the agent that needs them. An agent that is full or has ended is followed by a fresh one with the same role, which reads its notes file and goes on. The Restarter starts it, for every row but its own; the successor of the Restarter comes from the main session. The successor works for the same agent as its predecessor, whoever started it. Without a Restarter the main session does all of this.

An agent that was started by another agent may be missing in the list your own program shows. The agents page (`pages/agents/index.html`) shows all of them, also those that have finished.

The text of a role: `./agraph role writer P1`; for a helper of the writer: `./agraph role writing_helper P1`. In older projects the writer is called "Lead (P1)" in the table of agents. That name goes on working, in the table and in commands.

## 1. What you need
- Python 3.11 or newer, and git with your name and address set (`git config user.name`, `user.email`).
- macOS. Linux should work and has not been tried.
- A program that runs your AI agents. It needs to run commands in a folder.
- For the pages of drafts: tectonic or latexmk, and poppler ([Drafts](DRAFTS.md)).
- For Claude Code also the commands `ps` and `lsof`.

`agraph` itself uses no AI model. It does not start Claude Code agents: your main session does that.

## 2. Install
```
cd ~
git clone <address of this repository> anrunw-agentic-graph
```
There is nothing to build. Keep the folder where it is: every project remembers its path.

To see a filled project before you make your own, run `python3 ~/anrunw-agentic-graph/example/run.py ~/bread_example`.

## 3. Set up the project
```
~/anrunw-agentic-graph/agraph init ~/bread --name bread --program files --jobs local \
  --paper "P1:Rising of dough:how long dough should rest"
cd ~/bread
```
```
bread in ~/bread
made: agraph.toml, agents/, ..., STATE.md, ..., AGENTS.md, ..., agraph, .gitignore, .git/
Next: 1. open your program in ~/bread; 2. there: ./agraph report main working; 3. ./agraph start; 4. ./agraph check; 5. ./agraph role main
```
Without the options, `init` asks for the name, the titles of the papers, the kind of jobs and the program. It never changes a file that is there, so you can run it again. If the folder already has an `AGENTS.md`, the rules go to `agents/RULES.md` and it asks you to add one line to your file.

The settings are in `agraph.toml`. Only what differs from [the defaults](../lib/agraph/defaults.toml) needs to be there.

| Setting | Meaning |
|---|---|
| `programs.use` | `claude_code`, `codex` or `files` (any other program). The first is the program of the main session. |
| `jobs.kind` | `none`, `local` (this machine) or `kubernetes` |
| `jobs.at_once` | jobs that run at the same time |
| `context.share` | per cent of its context at which an agent is asked to hand over (60) |
| `context.remind_minutes` | the request to hand over and the reminder about notes are repeated after this time (10) |
| `context.notes_percent`, `notes_minutes`, `notes_least` | when an agent is told that its notes file is behind (10, 30, 3): section 9 |
| `reserved.files` | test data that is kept back: a job on this machine opens it once, with a plan written beforehand ([Page of experiments](EXPERIMENTS.md), last section) |
| `programs.claude_code.deepest` | level below the main session on which an agent can start no other (3): section 6 |
| `backup.kind`, `backup.place` | a second place for the history, e.g. `"folder"` and a folder on another disk |
| `[[paper]]` | one block for each paper |

Files you will use:

| File | Holds |
|---|---|
| `AGENTS.md` | rules for every agent |
| `agents/main_session.md`, `agents/<name>.md` | notes: enough for a fresh agent to go on |
| `agents/<name>_details.md` | beside it, what matters less now: opened when its subject comes up |
| `agents/AGENT_TABLE.md` | the agents at work; change it with `agraph agent` |
| `agents/DECISIONS.md` | what you have decided |
| `STATE.md` | one entry for each result, failures included |
| `queue/` | jobs, logs, alerts, messages. Not in git, so not in the backup |

### With Claude Code or Codex
The setup commands were run for this guide, not a session of either program.

Use `--program claude_code` or `--program codex`. `init` then shows the hooks it would add to `.claude/settings.json` (or `.codex/hooks.json`) in the project folder and asks `Add this? [y/N]`. Without hooks things still happen, only later: [Automation](AUTOMATION.md). You can add them afterwards:
```
./agraph hooks --install
```
Start the program in the project folder. In the steps below, `./agraph main this` then takes the place of `./agraph report main working`.

`init` also puts six skills into `.claude/skills/` (Claude Code) or `.agents/skills/` (Codex) of the folder the program is started in. If that folder is not the project folder, it writes nothing there and names the command. `./agraph skills` shows whether they are up to date, `./agraph skills --install` renews them. A file you have changed by hand stays as it is. `./agraph skill` lists them, `./agraph skill <name>` prints one, also for programs without skills. A file `agents/skills/<name>.md` in the project takes the place of ours, or adds a new one. In Claude Code a personal skill of the same name in `~/.claude/skills` goes before the one of the project.

## 4. The main session
The main session is the agent you talk to. It directs the others. Open your agent program in `~/bread` and say something like:

> This folder is an agraph project. Make yourself its main session, start the loop, then read `./agraph role main` and do what it says. My question is how long dough should rest before baking.

It then runs (you can also type these yourself):
```
$ ./agraph report main working
noted; no messages
$ ./agraph start
the loop is running
$ ./agraph check
bread: everything is there
note    no operations agent in the table: all alerts go to the main session
note    no Restarter in the table: the main session starts every successor itself (agraph agent add "Restarter (all)" --role restarter)
note    no backup (backup.kind): the project exists only on this disk
```
The loop is one process on your machine. About every 90 seconds it submits jobs, looks at the agents and draws the page. Every 15 minutes it runs the checks and raises alerts. Every hour it commits in the project folder. It pushes nowhere, except to the Overleaf project of a paper that you have entered and joined ([Drafts](DRAFTS.md)).

The main session waits for alerts with:
```
./agraph wait main
```
The command ends when there is something for the main session, and is then started again. Claude Code runs it in the background. A program without that runs it in the foreground; if it cuts long commands off, add `--minutes 9`.

## 5. The first job
A job is one line in a file `queue/<priority>_<agent>.txt`, priority 1 first. The loop runs it in the project folder. No agent is needed. Write a small script:
```
mkdir -p code
cat > code/bake.py <<'EOF'
import json, os, random, sys
seed = int(sys.argv[1]); random.seed(seed)
heights = [round(6 + 5*h/(1+h) - 0.25*max(0, h-4) + random.gauss(0, .15), 2) for h in range(9)]
os.makedirs('experiments/results/rest', exist_ok=True)
json.dump(heights, open(f'experiments/results/rest/heights_{seed}.json', 'w'))
print('highest after', heights.index(max(heights)), 'hours')
EOF
printf 'job rest-1 cpu=1 mem=1 : python3 code/bake.py 1\n# after rest-1\njob rest-2 : python3 code/bake.py 2\n' > queue/2_resting.txt
```
`# after rest-1` makes the next job wait. The loop looks every 90 seconds, once to start a job and once to see that it has ended, so give these two about four minutes. Then:
```
$ ./agraph queue
ok         rest-1
ok         rest-2 after rest-1
$ cat queue/logs/rest-1.log
[...] start; command: python3 code/bake.py 1
highest after ... hours
[...] exit 0; wall 0s
```
Every job name is submitted once. To run something again, give it a new name.

For `kubernetes`, fill in `namespace`, `prefix` and `label` under `[jobs.kubernetes]` and look at the files in `cluster/`. Without the three the loop does not start. This has only been tried with a replacement for `kubectl`.

## 6. The first agent
The main session starts the Restarter (starts successors) and the operations agent (keeps agents and jobs going), then one director for each paper (judges results, decides what is run). The director starts the science agents and the writer of its paper.

The Restarter is an agent and not a script for three reasons: a script cannot start an agent in every program, an agent can start others only down to a certain level below the main session, and a main session that is talking with you would delay every start.
```
$ ./agraph agent add "Restarter (all)" --plain "Starts the next agent when one ends" --does "successors" --role restarter
Restarter (all) is in the table with the id restarter-1; notes file agents/restarter_all.md. Bring its section Next up to date, then: agraph launch "Restarter (all)"
$ ./agraph agent add "Operations (all)" --plain "Keeps agents, jobs and notes going" --does "alerts, successors, jobs" --role operations
Operations (all) is in the table with the id operations-1; notes file agents/operations_all.md. Bring its section Next up to date, then: agraph launch "Operations (all)"
```
Add `"Director (P1)"` with `--role director` and `"Resting time (P1)"` with `--role science` in the same way. `(P1)` says which paper the agent works on. `--plain` is what you read on the page.

Then the main session writes into each notes file what the agent is to do, under `## Next` (and what it may not open, under `## Closed`). What is not in that file, the agent does not know.
```
$ ./agraph launch "Operations (all)"
Nothing has been started yet. Start it with the means of its program and give it the prompt that `agraph prompt "<name>"` prints. Its id operations-1 stands in the table already.
--- prompt ---
You are "Operations (all)" in the research project bread (folder ~/bread). Read agents/README.md, AGENTS.md and your notes file agents/operations_all.md, and go on from its section Next. ...
```
Give the prompt to a new agent in your program.

- **Claude Code** (not followed in a session for this guide): whoever starts the agent does it with the Agent tool, then enters the id it got: `./agraph agent replace "Operations (all)" <new id>`. An agent does not know its own id.
- **A program with a command line**: name the command in `agraph.toml`, and `launch` starts it: [Adapters](ADAPTERS.md).

Agents can start agents only down to a depth that is a setting of their program. In Claude Code it is the environment variable `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`, 3 by default. A director started by the Restarter stands on level 2 and its new science agents on level 3, so these can start no helpers. That is a reason to raise the setting. Whoever changes it sets `deepest` under `[programs.claude_code]` in `agraph.toml` to the same number.

An agent of the `files` kind then says what it does, sends messages and waits:
```
$ ./agraph report "Resting time (P1)" working --context 30
$ ./agraph tell "Resting time (P1)" "Please measure whether a loaf falls after a long rest." --from "Director (P1)"
in its mailbox: it reads it at the end of its next wait, with its next agraph report or inbox
$ ./agraph wait jobs rest-1 rest-2 --agent "Resting time (P1)"
waits for all of: rest-1 (submitted), rest-2 (waiting)
Message from Director (P1) (...): Please measure whether a loaf falls after a long rest.
$ ./agraph wait jobs rest-1 rest-2 --agent "Resting time (P1)"
waits for all of: rest-1 (submitted), rest-2 (waiting)
All ended: rest-1 ok, rest-2 ok
```
A wait also ends when a message arrives. Start it again to go on waiting.
The operations agent runs `./agraph wait ops` again and again, the Restarter `./agraph wait restart`.
```
$ ./agraph status
bread: on; loop running
... 4 agents, 0 above 60 %, 0 to look at, 0 left-over loops
WAITS    Restarter (all)        restarter-1 context unknown, silent 0h00, wait loops: 31386 for 0h00
WAITS    Operations (all)       operations-1 context unknown, silent 0h00, wait loops: 31388 for 0h00
WORKS    Director (P1)          director-1 context 20 %, silent 0h00, wait loops: none
WORKS    Resting time (P1)      resting-time-1 context 30 %, silent 0h00, wait loops: none
MAIN     main session: context unknown
0 open alerts
```
`unknown` means that the program does not say it and the agent has not reported it.

When a result is scored, the agent writes it to `experiments/results/<study>/SUMMARY.md`, then an entry in `STATE.md` that names the file, then:
```
$ ./agraph entered experiments/results/rest/SUMMARY.md
marked experiments/results/rest/SUMMARY.md
```
For the page of experiments the agent also writes `SUMMARY.study.md` beside the result, in words for a reader who does not know the project:
```
title: Rest of the dough
paper: P1
question: Does a loaf fall after a long rest?
result: ...
```
Until it is there, the checks report `STUDY ... is missing`. All keys: [Page of experiments](EXPERIMENTS.md).

## 7. What the pages show
Open `~/bread/pages/agents/index.html` in a browser. The loop rewrites it; reload to see the new state. It shows:

- Each agent under its paper: what it does, its state, how full its context is, its jobs.
- You, the main session, the loop's own tasks and who notifies whom. A click opens the details, such as the latest alerts.
- "The round of a paper": where each paper stands between director, writer, checks and reviews. "All agents" always has a box for the writer of each paper; while no draft is being written it says what the writer waits for.
- The handovers so far, and every agent from start to finish.

`~/bread/pages/experiments-p1/index.html` is the page of experiments of paper P1, one page for each paper. It shows each result and each plan that has no result yet, with the words of its `.study.md` file: [Page of experiments](EXPERIMENTS.md).

### The page of a draft
Put the LaTeX source of P1 where its `[[paper]]` block expects it: `draft = "p1/main.pdf"` means that `p1/main.tex` is the main file. The loop then draws `pages/draft-p1/index.html`, with the source on the left and the PDF on the right, joined line by line. To change the source on the page and save it into the paper, run `./agraph serve` and open the address it prints. The paper can also be kept the same as an Overleaf project; you join it yourself. All of this: [Drafts](DRAFTS.md).

Nothing is uploaded, apart from what goes to Overleaf. If you want a copy on the web, a page agent does that (`./agraph role page`); this has not been tried with a real agent. Before a page is written, home folders, user name and e-mail addresses are taken out; add your own words under `[private]`.

## 8. Pause, stop, end
| Command | Effect |
|---|---|
| `./agraph pause` | no new jobs, no alerts. The main session asks every agent to finish its step and end. |
| `./agraph stop` | the same for jobs and alerts. The main session stops every agent at once. |
| `./agraph resume` | on again. The main session writes to the agents. |
| `./agraph end` | ends the loop. Nothing else runs by itself after this. |

`pause` and `stop` do not touch agents or running jobs themselves. The waiting main session is told:
```
The user's switch: was 'running', is now 'pause 2026-12-24T00:45:09Z'. What to do: agraph role main, section "Pause and stop".
```
You can also just tell the main session "pause", "stop" or "resume".

## 9. Usage limit and handover
Tried with typed reports only, never with a real limit or a full agent.

**Usage limit.** It stops all agents at once. Jobs go on. Claude Code and Codex conversations are read for it; other agents report it:
```
./agraph report "Director (P1)" limit --until 2026-12-24T05:00
```
When the time has passed, the next check writes to the Restarter (without one, or if it was stopped too, to the main session):
```
LIMIT the usage limit is over and 2 agents are still stopped by it: whom to notify, and with what words, says: agraph notify
```
`./agraph notify` lists the stopped agents with a message for each. The loop notifies those a script can reach; the Restarter writes to the rest. If the Restarter was stopped itself, the main session notifies it first. A main session that is stopped may need a word from you. An agent that is cut off before it can report only looks silent; operations hears of it after two hours.

**Handover.** When an agent is above 60 % of its context, it is asked to hand over, and it chooses the moment:
```
$ ./agraph report "Resting time (P1)" working --context 70
Note of this project from agraph: your context is 70 % full; agents of this project hand over to a fresh one above 60 % ... At a good point: bring agents/resting_time_p1.md up to date ..., run `~/bread/agraph handover ready "Resting time (P1)"`, stop your own waits, and end with a final report whose first line is HANDOVER. ...
```
Until the agent has said that it is ready, the request comes again every 10 minutes (`context.remind_minutes`), with its number, beside a tool result or with `agraph report`. An agent in the middle of something that cannot be interrupted says so with `./agraph handover later "<name>" "<reason>"`.

The agent brings its notes file up to date and says that it is ready. `ready` checks the file and refuses one without all five sections (Task, State, Next, Closed, Results), with nothing under State, without a first step under Next, or not changed since the request:
```
$ ./agraph handover ready "Resting time (P1)"
not ready, agents/resting_time_p1.md has no first step under Next (what to do, with which command or file)
```
With the step written:
```
$ ./agraph handover ready "Resting time (P1)"
Resting time (P1): ready. A successor will be started from agents/resting_time_p1.md
$ ./agraph report "Resting time (P1)" done
```
The wait of the Restarter then ends:
```
... SUCCESSOR Resting time (P1) resting-time-1 is ready to hand over, its notes file has been checked: agraph launch "Resting time (P1)" starts it or prints the prompt
```
`launch` prints the prompt for `resting-time-2`, or starts it where a script can. `agraph wait restart` remembers how far it has read, so nothing that comes between two waits is lost. Its alerts:

| Alert | Meaning |
|---|---|
| PREPARE | an agent has been asked and has not seen the request yet |
| LATE | asked more than 30 minutes ago, and its notes file has not been changed since |
| SUCCESSOR | ready: start the next agent |
| ENDED | it has sent its final report and its row is still in the table |
| NO_SUCCESSOR | the same for more than 15 minutes; the main session is told too |
| START | what the row waited for is there: start its next agent |
| STOPPED | interrupted, and no script can reach it |
| LIMIT | a usage limit is over and agents are still stopped |

Alerts about the Restarter itself, and about its own successor, go to the main session.

**Waiting for long jobs.** An agent that would only wait for hours does not keep its context for that. It writes under Next what is to be done with the result, says what it waits for, and ends:
```
$ ./agraph agent later "Resting time (P1)" jobs rest-3 rest-4
Resting time (P1): its next agent starts after rest-3 (waiting), rest-4 (waiting). Write into agents/resting_time_p1.md, Next, what is to be done then; the present agent can end.
```
`files <path> ...` in place of `jobs` waits for files. When all are there, the alert START comes.

**Notes that are behind.** An agent is also told when its notes file is behind its work: after 10 % of its context since the file was written, or after 30 minutes if it has used at least 3 % meanwhile. The main session is also told when you have written something since and the file is 30 minutes old. This is no handover: the agent writes the file and goes on. What is needed now stands in `<name>.md`, the rest in `<name>_details.md`.

**Changed rules.** When lines of `AGENTS.md` (or the rules file you use) change, a script gives the new lines to every running agent once.

Reminders and changed rules come beside a tool result (hooks), with `agraph report` or at the end of `agraph wait`.

**The main session.** It gets the same request about itself. It updates `agents/main_session.md` and runs `./agraph handover ready main`. A new main session starts with `./agraph main this` (or `report main working`) and reads `./agraph reload`.

A program also shortens a long conversation by itself. For that, `queue/main_snapshot.md` holds your last messages (where the program shows them), the last messages to agents, the agents, the jobs and the latest alerts. A script writes it at every check and, in Claude Code, by a hook right before the conversation is shortened; `./agraph snapshot` writes it now. After the shortening a hook gives it to the main session, separately from the notes file, because a program shows only about 10,000 characters of one hook.

## 10. Starting again after a break
The loop does not come back by itself after a restart of the machine.
```
cd ~/bread
./agraph start
./agraph check
./agraph status
```
Then open your agent program in the folder and say:

> You are the main session of this agraph project. Run `./agraph main this` (or `./agraph report main working`), then `./agraph reload`, and go on. Start fresh agents from their notes files where the old ones are gone.

`./agraph launch "<name>"` gives the successor's prompt. It refuses while the old agent still looks alive; add `--anyway` if you know that it is gone. Local jobs that were cut off are recorded as failed; queue them again under new names.

## 11. Two or more papers
Use one project. Give `--paper` once for each:
```
~/anrunw-agentic-graph/agraph init ~/loaf --name loaf --program files --jobs local \
  --paper "P1:Rising of dough:how long dough should rest" --paper "P2:Crust:oven heat and crust"
```
To add a paper later, copy a `[[paper]]` block in `agraph.toml` and change its key, title and draft. `page` is only for a page of your own.

- Put the key behind every agent's name: `"Director (P1)"`, `"Director (P2)"`. Operations is `"Operations (all)"`.
- Give the full name. A short name that fits several agents is refused, and the names that fit are listed.
- Job names are shared by all papers. Two jobs with one name run once. Put the subject in the name (`rest-1`, `oven-1`).
- `./agraph role director P2` prints the director's role for that paper.

## 12. When something goes wrong
Start with `./agraph check` and `./agraph status`. Open alerts are in `queue/open.txt`, what the loop did in `queue/log.txt`, its errors in `queue/errors.txt`.

| What you see | What to do |
|---|---|
| `no agraph.toml here or in a folder above` | go into the project folder |
| `loop NOT running` | `./agraph start` |
| `FAILED job <name>` | read `queue/logs/<name>.log`, then `./agraph settled <name>`. A new try needs a new name. |
| `NEVER <name> ... cannot start` | the job before it failed: queue it again under other names, or add a line `# dropped <name>` to the queue file |
| `LINE ... not understood` | correct the line in the queue file |
| `UNKNOWN` for an agent | it has not been started or has not reported; or its id in the table is wrong (`agraph agent replace`) |
| `STALLED` | ask the agent; if it is gone, `./agraph launch "<name>"` |
| `not ready, ...` from `handover ready` | complete what it names in the notes file, then run it again |
| `NO_SUCCESSOR` | the Restarter has not acted: look after it, or start the agent yourself |
| `LEVEL` | the agent stands too far below the main session to start helpers: the agent it works for starts them (section 6) |
| `is still there (WORKS)` from `launch` | it should hand over; if it is really gone, add `--anyway` |
| nothing is committed | `git config user.name` and `user.email`; files written in the last 20 seconds wait; then `./agraph save` |
| `STUDY ... is missing` | the agent of the experiment writes the description: [Page of experiments](EXPERIMENTS.md) |
| `NOT_WAITING main` | tell the main session to run `./agraph wait main` again |
| `REFUSED page` | the page still held something private; the message names it |
| `./agraph` cannot find its program | the clone was moved: correct the path in the file `agraph` of the project |

A command that agents may not run, such as `git push`:
```
$ ./agraph allowed "git push"
not allowed: a push (AGENTS.md). Leave it, or ask the main session, which asks the user.
```

More: [Drafts](DRAFTS.md), [Page of experiments](EXPERIMENTS.md), [Automation](AUTOMATION.md), [Adapters](ADAPTERS.md), and `./agraph help`.
