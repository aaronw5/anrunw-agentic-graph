# Adapters
agraph itself knows no agent program. An adapter tells it which agents exist and how to start and notify them. There are three:

| Adapter | Program | Sees by itself | A script can | Tried |
|---|---|---|---|---|
| `claude_code` | Claude Code | context, parents, usage limit, messages, background commands | nothing: agents are started and notified by the session they belong to | with invented conversations; its hooks also in short real sessions of version 2.1.357 (README, State) |
| `codex` | Codex CLI | context, parents, usage limit | start and notify threads | with invented conversations and an invented command, written from the documentation and source of version 0.154.0 |
| `files` | any program that can run a command | nothing: agents report themselves | start and notify, if `agraph.toml` names a command for it | in the tests |

`programs.use` in `agraph.toml` lists the ones a project uses. The first is the program of the main session. `files` is always there as well, so one agent of another program can join any project. An agent belongs to `files` once it has reported itself, otherwise to the adapter whose ids look like its own.

## An agent of any program
It needs to run commands in the project folder. Nothing else.

```
./agraph agent add "Baker (P1)" --plain "Cooks jam with different amounts of sugar"
./agraph launch "Baker (P1)"
```
The second command prints the prompt. Start the agent with it in its own program. The agent then says what it does:
```
./agraph report "Baker (P1)" working --context 30
./agraph wait files jam.txt --agent "Baker (P1)" --minutes 9
./agraph report "Baker (P1)" done
```
What it does not say is shown as unknown. If it reports nothing for `checks.report_minutes`, operations gets an alert that says so.

If the program can be started from a command line, name the command, and `agraph launch` starts it:
```
[programs.files]
start = "myagent --folder {root} --prompt-file {prompt}"
notify = "myagent --resume {id} --prompt-file {prompt}"
```
With `notify` the loop also notifies the agent at the end of a wait it has given to the loop (`--then-notify`), for a message, and after a usage limit.

## Write an adapter
Worth it when a program keeps files from which agraph can see what its agents do. An adapter is one file with a class `Adapter(Base)`, either `lib/agraph/adapters/<name>.py` or a `.py` file of the project, named by its path in `programs.use`. All methods are optional; what the program does not say stays `None`.

The interface is described at the top of `lib/agraph/adapters/__init__.py`. `files.py` is the smallest complete example, `codex.py` one that reads conversations.

1. Read the documentation of the program: where conversations are kept, their form, how to continue one from a script, which hooks exist.
2. `agents()` and `main()` return `fact(...)` for each agent. Read only what is new in a file, and keep your place in the queue folder. Do not keep texts beyond the first order and the last messages.
3. `start` and `notify` only if a script can do it. Say so with `can_start` and `can_notify`.
4. The adapter's `words` tells agents in the words of the program how to start, message and stop another agent, how to wait, and what to do after the conversation was shortened. The role texts take them from there. A `fact` also has a key `words`, which is something else: the last messages of the user to the main session, each with `time` and `text`, or `None` if the program does not show them. They go into the snapshot of the main session and the reminder about its notes. Only `claude_code` fills it in.
5. `env` names the environment variables by which a command knows that it runs inside this program.
6. Hooks: if the program keeps them in a JSON settings file, a subclass of `JsonHooks` with a list `EVENTS` is enough. The kinds are described in [Automation](AUTOMATION.md): `session`, `snapshot`, `compact`, `tool`, `written`, `prompt`, `spawn`, `command`, `started`, `stopped`, `limit`. Claude Code has all of them; Codex CLI has no `compact`, `written` or `limit`. `snapshot` is a second entry at the start of a session, because a program shows only about 10,000 characters of one hook.
7. If the program lets agents start agents only down to a certain depth, set `deepest` to the level on which an agent can start no other, and give `level` in `fact`. `claude_code` takes it from `programs.claude_code.deepest` (3).
8. If the program reads skills (`<name>/SKILL.md`) from a folder of the project, name that folder in `skills`. `agraph skills --install` then writes them there.
9. Test it with invented files, as `tests/test_programs.py` does for Codex. Say in the table above what has been tried with the real program.
