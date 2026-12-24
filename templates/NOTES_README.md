# Notes files
One per agent, rewritten in place. Somebody without any other knowledge must be able to go on from it. Under the title stands one line, then five sections with exactly these headings:

`Now: <one short plain sentence>` what you are doing at the moment; the user reads it on the page of the agents
`## Task` the goal, your role, files to read, rules that differ from {{files.rules}}, the user's wishes in order
`## State` time (UTC), what is done, running jobs with their exact names, queued jobs
`## Next` the steps in order, each with its command, and which part of which file it needs, so that nobody reads long files whole
`## Closed` what may not be opened or scored yet, and what has to be stored before it
`## Results` one line each with its file, failures first; then the traps

No limit to the length: everything the next steps need stays, what is finished goes to {{folders.archive}}/.

**Two files, by relevance.** This one holds only what is needed now to go on. <name>_details.md beside it holds background, longer reasons and later steps, under headings; it is opened by section when its subject comes up, not read at the start. An entry moves when its relevance changes; what is finished or overruled leaves both.

**While you work.** Bring the file up to date after every step and before every wait: a usage limit can stop you without warning. If the file falls behind your work, a note says so ({{notes_percent}} % of your context or {{notes_minutes}} minutes of work since the last change): write it after the step you are in and go on working. That is no handover.

**Your program.** What agraph sees of it by itself, and how agents are started, written to and stopped there: `./agraph programs`. If it sees nothing, say what you do: `./agraph report "<your name>" working`, `waiting` or `done`.

**Reading.** Long files fill your context faster than anything else. `./agraph show <file>` prints the headings with their sizes, `./agraph show <file> <word>` only that section.

**Waiting.** `./agraph wait jobs <name> ... --agent "<your name>"` or `./agraph wait files <path> ... --agent "<your name>"` ends when all have ended or are there. It also ends when somebody writes to you or a handover is due; hand-made wait loops do not hear that.

**Jobs** go into {{folders.queue}}/<priority>_<agent>.txt, priority 1 first, one per line:
`job fit-a cpu=2 mem=4 : python3 code/fit.py --seed 1`; a line `# after fit-a` before the next job makes it wait for fit-a. They are submitted without any agent. Long scripts print their progress; results go to files, not only to the log.

**Messages.** `./agraph tell "<name>" "<text>" --from "<your name>"`; yours: `./agraph inbox "<your name>"`. Names and ids stand in {{files.table}}; ids change.

**Handing over.** Above {{share}} % of the context a request appears beside a tool result, ends your wait or comes with your report. You choose the moment: a scoring, a plan being stored or a file being changed is finished first; nothing new is begun. Then:
1. bring this file up to date; 2. `./agraph handover ready "<your name>"`; 3. stop your own waits; 4. end with a final report: first line HANDOVER, then what the others have to know.
The first command checks this file and names what is missing. Jobs and queue lines go on. If it has to wait: `./agraph handover later "<your name>" "<reason>"`; otherwise the request comes again every {{remind_minutes}} minutes. You do not start your successor yourself: the Restarter does. If a message reaches you after your final report: change nothing, answer the sender with the id that now stands in your row, and end the turn. The final report of a helper you had started cannot be sent again: pass it on once, to that id.

**Only waiting for jobs of hours?** Do not wait with a full context: write into Next what is to be done with the result, run `./agraph agent later "<your name>" jobs <name> ...` (or `files <path> ...`) and end. The next agent of your row starts when they have ended.

**Whom you work for** stays the same, whoever started you: a science agent and the writer work for the director of their paper, a helper for the agent that started it, all others for the main session. Tell it in one line that you have begun; send it results and questions. Your final report goes to the one that started you, so tell it before you end what it has to know.

**After a usage limit or an interruption** you get a message. Your waits are gone or have ended: read your file, look with `./agraph queue` at what has ended meanwhile, start the wait again, go on.
