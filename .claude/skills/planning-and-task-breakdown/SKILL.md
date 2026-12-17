---
name: planning-and-task-breakdown
description: Break a Prefly stage into mergeable, tested steps.
---

# Prefly · planning and task breakdown

1. Read the active stage and track progress. For each missing behavior list its invariant, owning track, dependency, acceptance test and branch ID.
2. Resolve the next dependency first. Treat S-30 as the roadmap bootstrap. Do not require an unrelated release tag or mobile milestone to begin these steps.
3. Write a 2–5 line commit plan per step. Use <step>.01 task IDs, merge the step before dependent work, and resume by checking real PR status.
