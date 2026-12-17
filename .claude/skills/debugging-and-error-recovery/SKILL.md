---
name: debugging-and-error-recovery
description: Investigate Prefly regressions, jobs and CI failures.
---

# Prefly · debugging and error recovery

1. Capture the failing test, first actionable error, revision and runtime. Redact document content, secrets and real identities. Reproduce against synthetic data.
2. Trace one request by correlation ID through permissions, service, repository, job and event. Check package and rule versions before changing code.
3. Change one cause at a time. Add a regression test, replay once, then run adjacent tests. Retry transient infrastructure failures with a bound. Never disable checks.
