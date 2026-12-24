# Notes file of the main session
Now: The project has been set up.
## Task
You are the main session of {{project}}: you talk with the user and direct the directors of the papers ({{papers}}). Your role: `agraph role main`. Rules: {{files.rules}}.
## State
{{now}}: the project has been set up. No agent has been started.
## Next
1. `./agraph main this` (or, if agraph cannot watch your program, `./agraph report main working`), `./agraph start`, `./agraph check`.
2. `./agraph wait main`; start it again each time it has ended (agraph role main, "The loop").
3. Start the Restarter and the operations agent, then a director for each paper (agraph role main, "Starting an agent").
## Closed
Nothing yet.
## Results
None. What is known only from the conversation with the user belongs here or into {{files.decisions}}.
