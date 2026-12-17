---
name: verification-before-completion
description: Require reproducible evidence before marking a Prefly step done.
---

# Prefly · verification before completion

1. Review the exact acceptance cases and run fresh focused tests plus track gates. Read exit codes and failure counts. Use Superpowers verification once if enabled.
2. Check changed files, branch, latest SHA, migrations, preview, remaining flags, dependent clients and rollback. Distinguish mocked providers from live verification.
3. Record what passed, what was skipped and why, PR link, merged state and next checkpoint. Never equate an open PR or queued check with completion.
