---
description: Resume Prefly with parallel Sonnet and Opus workers on independent parts of the current step.
disable-model-invocation: true
---

Run the Prefly plan now in swarm mode. This command is the user request to run the same scoped plan as /prefly-start with parallel workers. Read .claude/commands/prefly-start.md as instructions once. Apply its setup, security boundaries, model routing, attribution, PR rules and completion criteria throughout. Do not recursively invoke commands or launch another coordinator.

Apply “Avtonom qərarlar” in docs/prompts/Prefly-Claude-Master-Plan.md on launch, resume and after context compaction. Decide in-scope product, UX and engineering choices yourself without AskUserQuestion or a confirmation pause. Test and record the choice, then continue through Stage 16. Preserve mandatory approvals and safety gates.

## Establish one owner

1. As the Sonnet coordinator, fetch origin/main and reconcile docs/progress/prefly.md, docs/roadmap/steps/prefly.md, local work, open PRs and merged SHAs. Confirm ancestry and CI before recording a merge. When a merged step still looks active, reconcile it in the next relevant progress commit. Preserve outstanding acceptance gaps. Never restart a finished step.
2. Resume the earliest eligible unfinished item. If a different live session owns it, avoid its branch, worktree and files. Inspect adjacent tasks read-only until ownership is clear. Never assume an open PR is abandoned. Keep the plan's stage gates, left-to-right task order, one branch per step and one tested commit per functional slice.
3. Before dispatch, give a compact allocation in Azerbaijani with task ID, base SHA, owner, allowed files, acceptance case, test target and line budget. Reserve shared files, progress, lockfiles, generated code, schema, migrations and Git operations for the coordinator. For critical schema decisions, request Opus analysis before applying them.

## Dispatch real parallel work

- Use the Agent tool to send independent assignments together in one turn. Limit concurrency to two workers plus the coordinator, with at most one Opus worker. Respect the agents' configured models. Avoid passing a model override. Send only relevant paths and a short task brief. No nested workers, automatic review agents or polling loops.
- Use prefly-routine (Sonnet) for isolated low-risk implementation, tests or fixtures. Use prefly-critical (Opus 5.5) for high-impact invariants, money, authorization or concurrency. Use prefly-scout (read-only Sonnet) to locate existing behavior, test coverage or dependencies while another agent works. Do useful independent work in the parent while they run. Follow .claude/cloud/routing.md if a model is unavailable.
- For example, for a login layout slice the UI worker owns the login component, a second worker owns a dedicated login spec against agreed accessible labels, and the parent handles shared translations. For a critical approval slice, Opus owns the service and invariant tests while the scout maps affected callers and existing fixtures. Pick current paths from the checkout. Exclude files claimed by other PRs.
- Run two writers only on independent parts of the same ready task with a stable interface, unique paths and isolated test resources. Keep separate tracks in separate worktrees, sessions and branches per docs/engineering/parallel-work.md. Never run two builds against the same output, port, test database or bucket. The parent runs shared suites after workers stop. If work overlaps, permit one writer and a read-only scout. If no independent work exists, continue serially. If Agent is unavailable, disclose that and proceed with eligible work under the model rules.

## Integrate and resume

1. Wait for all writers on this slice. Compare changed and untracked paths with assignments and the starting state. Stop on unowned edits and preserve them. Resolve interface mismatches, run focused tests and the relevant combined suite, then inspect the staged diff. No agent commits or opens a PR. The coordinator commits this slice immediately, targeting 50–150 changed lines, 200 maximum including tests. Split before dispatch if needed.
2. Use .claude/cloud/github.md for verified REST PR operations. After posting and again before merge, read the actual PR body. If GitHub added a Claude generator footer, remove only that footer from the current run's own PR via REST PATCH, preserving other edits. Re-read to verify. Keep exactly one Claude co-author trailer per work commit. Never modify another PR, skip checks, force push or bypass approvals.
3. Preserve the checkpoint with actual test evidence, requested and observed models if available, active PR, residual risk and next task. Recheck origin/main after a merge, invalidate stale worker assumptions and repeat from the next eligible slice through Stage 16. Do not start speculative writes in later steps.
