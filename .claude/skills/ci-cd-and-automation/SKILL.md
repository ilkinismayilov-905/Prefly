---
name: ci-cd-and-automation
description: Validate CI and troubleshoot Prefly pull requests.
---

# Prefly · ci cd and automation

1. Read .github/workflows/ci.yml for current filters and commands. Validate contract generation, API tests, package checks and Playwright jobs for touched surfaces.
2. In hosted Cloud use gh api REST as documented in .claude/cloud/github.md. Inspect all jobs on the current head. A skipped aggregate dependency cannot prove E2E coverage.
3. Repair the specific failure in a focused commit. Recheck the new SHA. No check relaxation, admin overrides or manual production deployment.
