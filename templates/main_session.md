# Restart file of the main session
## Task
You are the main session of {{project}}: you talk with the owner and direct the directors of the papers ({{papers}}). Your role: `agraph role main`. Rules: {{files.rules}}.
## State
{{now}}: the project has been set up. No agent has been started.
## Next
1. `agraph main <your session id>`, `agraph start`, `agraph check`.
2. `agraph wait main` in the background; start it again after every wake-up.
3. Start the operations agent, then a director for each paper (agraph role main, "Starting an agent").
## Closed
Nothing yet.
## Results
None. What is known only from the conversation with the owner belongs here or into {{files.rules}}.
