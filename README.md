# anrunw-agentic-graph
A command, `agraph`, that keeps a research project running in which several AI agents work together on experiments and papers. A process on your machine submits jobs, checks the agents and their notes, raises alerts, commits every hour, and draws web pages: one shows what each agent is doing, one for each paper shows its experiments, and one for each draft shows its LaTeX source beside the PDF. This process uses no AI model.

Each agent keeps a file from which a fresh agent can go on. When an agent has used most of its context, `agraph` asks it to hand over at a moment it chooses.

It is meant for people who run agents for days on one project and want to see what they do. For a single agent and a short task it is too much.

## Who does what
Agents are roles, not separate programs. A small project needs only some of them.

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

## State
As of 24 December 2026. All parts described here exist, but no real research project has been run with this version from beginning to end. Expect faults.

**Not tried:**
- several real agents working together on a project, for hours or days
- a real agent that hands over to a successor when it is asked to
- a real usage limit
- the hooks before a conversation is shortened and for the second text after it, in a real session of Claude Code or Codex CLI
- anything with the real Codex CLI
- jobs on a real Kubernetes cluster with the present version
- uploading the pages, and a page agent
- a real Overleaf project
- latexmk and TeX Live
- saving a change on a web copy of the page of a draft (claude.ai)
- Linux, also `bwrap`
- the skill for the paper loop with any agent, and any skill with Codex. The other five were corrected after a trial and have not been tried again since

**Tried:**

| Part | With what |
|---|---|
| Loop, queue, alerts, requests to hand over, commits, copies | an invented project with small jobs on one machine, and invented conversations of agents |
| Pages of the agents and of the experiments | the same project. The pages were looked at in Chrome, and a page served from this machine took over a changed experiment. [How experiments are described](docs/EXPERIMENTS.md) |
| Hooks of Claude Code | two short real sessions of version 2.1.357 with a small model, each with one background agent; one of them was opened again and compacted |
| Codex CLI | invented conversations and a replacement for its command, written from the documentation and source of version 0.154.0 |
| Any other program | typed reports, and tests in which commands play the agent |
| Kubernetes | a replacement for `kubectl` |
| Skills | one agent worked by five of them on the bread example (not the paper loop); 20 places were unclear or wrong. It stopped the change of a page before putting it in place, and its test was refused because the data had been opened before. One short real session of Claude Code 2.1.358 with a small model found all of them and opened `cluster-job` by itself for a question about a new job |
| Pages of drafts, saved changes, Overleaf | tests with a local bare repository in the place of Overleaf, real tectonic, and the bread example by hand in Chrome on macOS. [Drafts](docs/DRAFTS.md) |

What was seen in the real Claude Code sessions:
- The main session got its notes file at the start, when it was opened again and after it was compacted.
- The agent got the rules at its start, a message from the main session and, in the other session, a request to hand over beside a tool result. For this trial the limit was set to 1 % of the context. The agent had been told not to follow the request.
- `git push` was refused. In the first session it was not, because the loop had never run in that project; this is repaired.
- The style check answered after a description had been written, and the rule on starting agents appeared before an agent was started.
- Claude Code also loaded `AGENTS.md` by itself, so the agent had the rules twice. That costs some context and does no other harm.
- Two hooks had nothing to do and are untried: the one at a usage limit, and the one that lists stopped agents when you write again.

**The private project this tool comes from** uses its own scripts and Claude Code, not the code in this repository. There, in daily use:
- A Restarter started successors many times.
- After a usage limit of several hours it notified the stopped agents.
- The main session got two texts back after its conversation was shortened, twice. Before the second text existed, one long text was cut off by the program three times.
- Two faults showed, which the text of the role now covers: a new agent does not know its own id and entered a wrong one, and a row had meanwhile been set to wait for a job.

What this repository has for the Restarter, the reminders, the changed rules, the snapshot of the main session and the test data that is kept back has only run in its tests, with invented conversations.

**Kubernetes:** use nothing older than commit 61c9457. Before it, a project without a label for its jobs ran read-only commands in pods that were not its own.

**Tests:** on 24 December 2026 all 184 passed on macOS in a fresh copy, with commit ba674f2. In an earlier complete run, one failed and showed a real fault: jobs could still start just after a pause. It is repaired and has a test of its own.

## Install
You need Python 3.11 or newer and git. There are no other packages. The pages of drafts also need tectonic or latexmk, and poppler. It has been run on macOS only; Linux should work and has not been tried.
```
git clone <address of this page> anrunw-agentic-graph
cd anrunw-agentic-graph
```

## Example
An invented project about bread with two papers. It runs two short jobs and draws the pages:
```
python3 example/run.py bread
```
The folder `bread` must be empty or not exist. Then open `bread/pages/agents/index.html`; it has links to the pages of experiments. The page of the draft of paper P1 is `bread/pages/draft-p1/index.html`. To edit on it, run `python3 example/run.py bread --keep` instead, then `bread/agraph serve`.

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
- It makes a git repository in the project folder and commits there every hour. It pushes nowhere, except to the Overleaf project of a paper that you have entered and joined.
- It runs only the jobs that are written into the queue folder.
- It writes the pages to the project folder and uploads nothing.
- It writes into the folder of a paper the PDF and the changes that come from the page of its draft or from Overleaf.

## Skills
A skill is a page of instructions for a piece of work that comes back. Six come with this repository, each in its own folder under `skill/`:

| Skill | What it is for |
|---|---|
| [start-agent](skill/start-agent/SKILL.md) | decide whether a new agent is needed and who starts it, write its order, start it |
| [cluster-job](skill/cluster-job/SKILL.md) | take a job from a short trial through the queue to a checked result, on this machine or a cluster; find out why one failed |
| [test-plan](skill/test-plan/SKILL.md) | write down predictions before the test data are opened, store the plan, score it once |
| [change-page](skill/change-page/SKILL.md) | change how a web page looks or what it holds, and check it before it is put in place |
| [publish-repository](skill/publish-repository/SKILL.md) | check a public repository for private things and in a fresh copy before a push |
| [paper-writing-loop](skill/paper-writing-loop/SKILL.md) | write and improve a LaTeX paper in rounds with writers and reviewers |

`agraph init` puts them where Claude Code and Codex look for skills, filled in with the folders of the project. `./agraph skills --install` renews them. An agent of any other program reads one with `./agraph skill <name>`. For a version of your own, write `agents/skills/<name>.md` in the project. The skill for setting up and running a project is [skill/SKILL.md](skill/SKILL.md).

## Tests
```
python3 -m unittest discover -s tests
```
They take several minutes and use replacements for `kubectl`, `codex` and `claude`; if one of the real programs would be reached, they do not start.

## More
- [Guide](docs/GUIDE.md): from an empty folder to a running project
- [Drafts](docs/DRAFTS.md): the page of a draft, editing on it, Overleaf
- [Skill for Claude Code](skill/SKILL.md), with how to install it
- [Automation](docs/AUTOMATION.md): what runs by itself, with and without hooks
- [Adapters](docs/ADAPTERS.md): agents of other programs, and how to write an adapter
- [Settings](lib/agraph/defaults.toml): each with its default

MIT License.
