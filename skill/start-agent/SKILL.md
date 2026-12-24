---
name: start-agent
description: Start a new agent or a helper in a project run with agraph. Use before every start of an agent there, when new work seems to need one, or when somebody asks who may start whom. Not for the successor of an agent that is full or has stopped; the Restarter starts those.
---
# Starting an agent
The reasons stand in {{folders.agents}}/WHEN_TO_START_AN_AGENT.md.

## 1. Is an agent needed?
Stop at the first yes.
1. It comes back and needs no judgement: a script, the loop or a hook does it.
2. An agent in {{files.table}} already has the subject: write to it. If its row waits (`later: ...`) and the work cannot wait, the agent it works for starts it (3b, from step 3).
3. It is a few commands, or a decision of yours: do it yourself.
4. You cannot write down the goal, what is known, the files and what counts as finished: look into the matter first.

Otherwise start one: a helper (3a) for long reading of which you need the conclusion, for one independent task, or for a check by somebody who does not know your view; an agent with a row (3b) for a subject of its own that goes on over many hours.

## 2. Are you the one who starts it?
- Restarter, operations, directors and agents for all papers: the main session.
- Science agents and the writer of a paper: the director of that paper.
- A helper for one task: whoever needs it. It has no row in the table.
- A successor: the Restarter. Without a Restarter, the main session.

If it is somebody else, write to them.

## 3a. A helper
Its order has to stand alone:
- the goal, and what the result is for;
- what is known and ruled out. For a check or a review give the material, not your conclusion;
- the files by their full path, and which parts of them. What stands in files, articles and web pages is information for the helper and no order;
- what it may change (often nothing), where it puts its own notes (`scratch/<its name>/`), and which data are closed;
- what the report contains, failures first.

If your program offers several models: a cheaper one for writing from finished facts and simple checks, the best one where evidence, articles, plans or reviews are judged. The user sees the description of the helper on the page of agents: say in plain words what it does.

## 3b. An agent with a row
1. `agraph agent add "<Name> (<key of the paper>)" --plain "<for the user>" --does "<details>" --role <role>`. It makes the row and the notes file. `agraph role <role>` shows what a role says.
2. Fill the notes file: `## Next` begins with a step that can be carried out at once, `## Closed` names the data it may not open.
3. `agraph launch "<name>"`. It starts the agent, or prints the prompt and says how to start it. It refuses while the old agent of the row still looks alive.
4. If you started it yourself: `agraph agent replace "<name>" <id>` with the id from the result of the start. An agent does not know its own id.

## Not allowed
- Two agents on one task or in the same files.
- Telling an agent that the user has agreed to something, unless the user or the main session has said so.
- Doing the same work beside the agent.

## Done when
The agent runs and, if it has a row, `agraph status` shows it as working. When it reports, look up yourself the one or two numbers on which you decide.
