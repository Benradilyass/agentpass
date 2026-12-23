## What it does
Gives each AI agent its own identity (a hash of owner, model, instructions and tools), issues a
60-second signed pass listing only the actions and repositories it may use, checks the pass before
every tool call, and logs each decision. The agent never holds the GitHub token. A dashboard
shows every action live, lets the owner pick permissions, has a Revoke kill switch, and an ON/OFF
toggle that shows the real damage a fooled agent does without protection.

## Accomplishments
A working end-to-end demo on a real GitHub account: the same prompt-injection attack deletes a
repository with AgentPass OFF and is blocked with AgentPass ON.