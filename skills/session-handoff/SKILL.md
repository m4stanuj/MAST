---
name: session-handoff
description: Summarize work so it can be resumed in a later session.
---

# Session handoff

Use the conversation and verified workspace state to produce a short handoff. Preserve the user's objective, constraints, and the difference between finished and pending work. Include test outcomes only when they were observed. Keep credentials and private environment values out of the summary.

Give the handoff in the response by default. Save it to a workspace path only when the user requests a file.

## Handoff template

- **Objective** — what the user wants and any current priorities.
- **Completed** — concrete changes and where they landed.
- **Verification** — checks run and their results.
- **Pending** — remaining work, failures, or decisions.
- **Resume with** — the next action that would advance the task.
