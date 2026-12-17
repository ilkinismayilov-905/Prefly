---
name: token-efficiency
description: Limit Prefly context usage and model cost.
---

# Prefly · token efficiency

1. Read the plan once; after that select only the active stage and dependencies. Search targeted paths and line ranges before opening large files. Keep concise failure excerpts.
2. Follow .claude/cloud/routing.md. Use Sonnet for ordinary work. Reserve Opus 5.5 for one consequential slice at a time. Never load duplicate skill copies or fan out identical investigations.
3. Persist a short checkpoint with test evidence and next task. Avoid repeated repository dumps, full generated-client reads, test reruns without change and repeated explanations.
