# Automation
Every automatic step is a plain command of `agraph`. The loop (`agraph start`) runs it by the clock, for agents of every program. A program with hooks calls the same command sooner, at the event itself. So a project works without hooks; what is lost then is time, and in two cases the agent has to do something itself.

`agraph programs` shows what agraph sees of each program of a project. `agraph hooks` shows whether the hooks are installed, `agraph hooks --install` adds them after a question.

| What | With hooks | Without hooks | Lost without hooks |
|---|---|---|---|
| Request to hand over, repeated until the agent is ready | appears beside the next tool result of the full agent | ends its `agraph wait`, comes with its `agraph report`, or the loop notifies it where a script can | an agent that works for long without waiting hears it later; the Restarter gets the alert PREPARE |
| Reminder that a notes file is behind, changed lines of the rules file | beside the next tool result | with `agraph report` or at the end of `agraph wait` | an agent that does neither for long hears it later |
| Notes file after the conversation was shortened | the main session gets the file and the snapshot at once, other agents a note | the agent reads its file, or runs `agraph reload` | nobody reminds the agent |
| Usage limit | seen at once | seen at the next turn of the loop, from the conversation or from `agraph report "<name>" limit` | up to a turn of the loop |
| Message to the agents after a limit | without a Restarter at work, the main session gets the list when the user writes | alert LIMIT, `agraph notify`; the loop notifies agents of programs a script can reach | nothing, as long as the Restarter waits with `agraph wait restart` (without one, the main session with `agraph wait main`) |
| Snapshot of the main session (`queue/main_snapshot.md`) | written right before the conversation is shortened (Claude Code) and given back afterwards; Codex has no hook before, the file is written again after | written at every check; read it or run `agraph reload` for the notes file | without the hook before, up to a quarter of an hour of the latest events |
| Start and end of an agent | agents are checked and the pages drawn at once | at the next turn of the loop | up to a turn of the loop |
| Advice before an agent is started | shown before every start | agents/WHEN_TO_START_AN_AGENT.md, named in the rules | the reminder |
| Forbidden commands | the command is refused before it runs | a rule; `agraph allowed "<command>"` answers beforehand; a push is found afterwards (alert PUSH) | the refusal. A deletion in a cluster is not found afterwards |
| Writing style | findings appear after the file was written with the editing tool of the program | checked with the other checks (alert STYLE); `agraph style <file>` at any time | up to a quarter of an hour |
| Messages between agents | beside the next tool result | end the wait, come with the next report, or notify the agent where a script can | an agent at work reads them later |
| Skills ([README](../README.md#skills)) | no hook: `init` and `agraph skills --install` write them, `agraph check` says when they are missing or old; the program opens one when it fits | the agent runs `agraph skill <name>` | nobody points to the skill but the rules |
| Pages, commits, copies, jobs, notes, next steps | no hook: always the loop | the same | nothing |
| Page of a draft, changes saved on it ([Drafts](DRAFTS.md)) | no hook: always the loop | the same | nothing |
| Rounds with Overleaf, for joined papers | no hook: always the loop | the same | nothing |

## The loop
One process on this machine, without a model. It reads files and the list of processes, and writes into the queue folder and the pages folder. Apart from these it writes commits, the copy, and in the folder of a paper the PDF and the changes that come from the page of the draft or from Overleaf.

- Every turn (`checks.turn_seconds`, 90 seconds): commit if one is due, look at the agents, notify those that can be reached and have something waiting, submit jobs, take over saved changes, do the rounds with Overleaf that are due (every `overleaf.every_minutes`, 10 minutes), draw the pages. While the project is paused or stopped, no change is taken over and nothing goes to or comes from Overleaf.
- Every `checks.every_minutes` (15 minutes): agents, notes, next steps, jobs, style, remote branches, web copies. Each problem becomes an alert.
- An alert is written to `queue/alerts.txt` for operations, `queue/alerts_restart.txt` for the Restarter or `queue/alerts_main.txt` for the main session. It is repeated every hour while the problem lasts. After two hours the main session hears of it too, except for alerts about handovers. When the problem is gone, `queue/log.txt` says SOLVED.
- When its own files or `agraph.toml` change, it tries the new version in a dry turn and loads it only if that works.
- Without the loop nothing in this table happens. `agraph check` and `agraph status` say so, and every `agraph wait ops` and `agraph wait main` ends with that message.

### Files in queue/
| File | Holds |
|---|---|
| `open.txt`, `log.txt`, `errors.txt` | open alerts, what the loop did, its errors |
| `alerts.txt`, `alerts_restart.txt`, `alerts_main.txt` | alerts for operations, the Restarter and the main session |
| `alerts_restart.seen` | how far the Restarter has read |
| `main_snapshot.md` | the user's last messages, last messages to agents, agents, jobs, latest alerts |
| `handover/`, `due/` | requests to hand over; rows whose next agent waits for jobs or files |
| `remind/`, `mail/` | reminders and messages that have not been delivered yet |
| `opened/` | which job has opened which test data that is kept back, and with which plan; alert PLAN if the plan was changed afterwards |
| `logs/` | output of local jobs and of agents a script has started |

### Alerts about drafts
| Alert | Meaning |
|---|---|
| DRAFT | the newest form of a draft is not shown, for instance because the source does not compile. For a paper with a page of your own (`page`): the PDF is newer than that page. Said when two checks in a row see it |
| PRIVATE | a file of a paper is not shown on the page of the draft, because it contains personal data (`private.allowed`) |
| EDIT | a change saved on the page is in conflict with the text of the paper. The user decides on the page |
| UNREAD | the web copy of a draft has not been read for more than three times `draft.web_edits_minutes`: changes saved there wait |
| OVERLEAF | a round did not succeed: a conflict, a change that does not compile, personal data, or a failure of git. A failure to reach Overleaf is said after an hour |

## Hooks
A hook calls `lib/agraph/hook.sh`, which ends at once when there is nothing to do and for sessions that do not belong to the project. An error inside a hook is written to `queue/errors.txt` and does not disturb the session.

| Kind | Called when | What it does |
|---|---|---|
| session | a session starts, is opened again or was shortened | notes file for the main session, a note for an agent |
| snapshot | the same moment as session | gives the main session `queue/main_snapshot.md`, as a second text |
| compact | the conversation of the main session is about to be shortened | writes `queue/main_snapshot.md` |
| tool | an agent has used a tool | messages, request to hand over, reminders about notes and changed rules |
| written | an agent has written a file the user reads | findings of the style check |
| prompt | the user has written to the main session | agents to notify, if no Restarter is at work |
| spawn | an agent is about to be started | the short rule on starting agents |
| command | a shell command is about to run | refuses forbidden ones |
| started, stopped, limit | an agent starts, ends or meets a limit | checks the agents and draws the pages |

Which of them a program has stands in its adapter (docs/ADAPTERS.md).
