# Restart files
One per agent, rewritten in place. Somebody without any other knowledge must be able to go on from it. Five sections with exactly these headings:

`## Task` the prompt for a successor: the goal, files to read, rules that differ from {{files.rules}}, the owner's wishes in order
`## State` time (UTC), what is done, running jobs with their exact names, queued jobs
`## Next` the steps in order, each with its command, and which part of which file it needs, so that nobody reads long files whole
`## Closed` what may not be opened or scored yet, and what has to be stored before it
`## Results` one line each with its file, failures first; then the traps

No limit to the length: everything the next steps need stays, what is finished goes to {{folders.archive}}/. The loop checks age and layout.

**Waiting.** Start the wait in the background and end the turn; its end wakes you:
`agraph wait jobs <name> ... --agent <your restart file>` or `agraph wait files <path> ... --agent <your restart file>`. Hand-made wait loops work too, but they do not hear a request to hand over.

**Jobs** go into {{folders.queue}}/<priority>_<agent>.txt, priority 1 first, one per line:
`job fit-a cpu=2 mem=4 : python3 code/fit.py --seed 1`; a line `# after fit-a` before the next job makes it wait for fit-a. They are submitted without any agent. Long scripts print their progress; results go to files, not only to the log.

**Handing over.** Above {{share}} % of the context a request appears beside a tool result or ends your wait. You choose the moment: a scoring, a plan being stored or a file being changed is finished first; nothing new is begun. Then:
1. bring this file up to date; 2. `agraph handover ready "<your name>"`; 3. stop your own wait loops; 4. hand back, first line HANDOVER, then what the others have to know.
Jobs and queue lines go on. If it has to wait: `agraph handover later "<your name>" "<reason>"`.

**After a usage limit or an interruption** you are woken with a message. Your wait loops are gone or have ended: read this file, look with `agraph queue` at what has ended meanwhile, start the wait again, go on.
