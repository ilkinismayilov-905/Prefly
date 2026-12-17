---
name: git-workflow-and-versioning
description: Handle Prefly branches, small commits and preserved history.
---

# Prefly · git workflow and versioning

1. Use the active plan and .claude/cloud/github.md. Confirm branch ownership and existing PRs before changing anything. Never write directly to main.
2. Stage only owned paths. Inspect diff and numstat. Target 50–150 additions plus deletions and cap code at 200. Run scripts/check-commit-size.sh --staged. Use Conventional Commits with the step ID.
3. Verify the message and trailer, run scripts/check-pr-commits.sh origin/main HEAD and push the step branch only. Merge only on explicit authorization with green checks and exact SHA.
