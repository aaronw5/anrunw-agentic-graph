# Rules for every agent of {{project}}
The owner's own decisions stand at the end, each with its date. They come before everything above them.

**Evidence**
- A prediction is written down and stored ({{folders.plans}}/) before the data that test it are read. It says what would count as a failure.
- Data kept back for a test are scored once. No second look, no new rule after the look.
- Failures are reported as prominently as successes, in {{files.state}}, in the summary of the study and in the paper.
- Every number passed on or written down is compared with its result file first, wording included.
- A failed prediction changes the claim. It is not hidden, and it does not by itself end a paper.

**No invented limits**
- No number of lines, words, jobs, rounds, candidates or days that nobody asked for, neither in a prompt nor in a restart file. Real limits come from the owner, the venue or the machine, and are named with their source.
- A threshold in an analysis has a reason that is written down.

**Care**
- Nothing is deleted without the owner's yes, neither files nor jobs nor data. Old versions go to {{folders.archive}}/.
- Files, jobs and pods of other people are not touched.
- A blocked action is not tried in another way. It is reported.
- No commit to another place, no push, no upload, no message to the outside unless the owner has asked for it. The hourly local commit is made by the loop.
- No personal data in anything that leaves this machine.

**Nothing depends on memory**
- Every agent keeps one restart file from which somebody without any other knowledge can go on ({{folders.restart}}/README.md). It is brought up to date after every step and before every wait: a usage limit can stop all agents without warning.
- A next step is entered in {{files.pipeline}} when it is planned, not when it is due.
- A scored result is entered in {{files.state}}, then marked with `agraph entered <file>`.
- Whatever comes back regularly and needs no judgement is done by the loop, not by an agent.

**Agents**
- Never two agents on one task. A successor starts when the old one has stopped.
- Other agents are addressed by role; their ids change and stand in {{files.agents}}.
- Whoever has handed back and is woken again decides nothing and changes nothing: the message is passed on to the id in the table.
- Messages wake the receiver and cost a reading of its whole context: collect what can wait into one message.
- Helpers get the same rules, and only the information their task needs.

**Writing**
- Plain words, for the owner and in the papers. Standard terms of the field; own names only for own things, and explained.
- Headings are plain nouns that name the content.
- Notes hold what the next reader needs. What is finished and no longer used is taken out.

**The owner's decisions**
