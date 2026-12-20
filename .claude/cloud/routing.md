# Prefly model routing

For `/prefly-agy`, follow [Antigravity dispatch](../antigravity/policy.md) first. Haiku coordinates and Gemini handles implementation until confirmed quota exhaustion. Then keep the Haiku parent and use the native Claude workers below. The Sonnet parent defaults apply only to Claude-only runs.

## Claude-only mode

Keep the main Cloud conversation on **Sonnet**. Do not use one model throughout the entire plan. The parent owns sequencing, Git, CI and reporting. Assign each high-risk task to the project agent `prefly-critical` with its exact **Opus 5.5** model. Use the built-in agent invocation, not a pseudo-command in text. Do not create a fresh agent just to repeat a trivial step.

| Scope | Execution |
| --- | --- |
| Stage 00 discovery, roadmap, standard components and translations, ordinary tests, filters, docs, PRs and CI polling | Sonnet parent directly. Optionally use prefly-routine for a bounded independent task. |
| Stage 01 tenant/RBAC, idempotency, concurrency, worker recovery, storage boundaries and audit integrity | prefly-critical |
| Stages 04–08 rule invalidation, duplicate identity, confidence gates, partial allocation, money and approval state changes | prefly-critical for domain logic and failure cases. Sonnet for forms and wiring. |
| Stages 09–10 untrusted files, ZIP safety, parallel ingestion and retry semantics | prefly-critical for validators and concurrency. Sonnet for import UI. |
| Stages 11–15 cross-tenant metrics, authorization, email authenticity, contract activation and receivables arithmetic | prefly-critical for invariants. Sonnet for presentation, adapters without trust decisions, and fixtures. |
| Stage 16 | Sonnet runs the suite. Use Opus only for unresolved high-impact failures. |

1. Route by consequence, not just by stage. Include destructive migration planning and architecture affecting several tenants in the critical tier. Give the agent one task ID, constraints, relevant file paths, test target and line budget. Use a single writer for overlapping files. Keep Git operations in the parent.
2. If the main model is Opus, use prefly-routine for low-risk implementation and keep parent text short. Avoid full-repo repeated reads and duplicate Superpowers calls. Do not call a review agent or spawn another agent from a worker.
3. Verify the actual child model in task metadata if exposed. Record requested and observed values separately in the local checkpoint. Report unknown if hidden. If policy forces one model, say so. If 5.5 is denied, try an allowed Opus alias for critical work and disclose the substitution. If no Opus is available, continue independent low-risk work, flag the critical slice for verification and do not misstate the model or silently merge it.
4. A fresh session may need a new prompt after a platform timeout. Resume from merged PRs and the current checkpoint. Never repeat a successful merge or silently switch to the next ID.

Reference: [Claude Code subagent models](https://code.claude.com/docs/en/sub-agents).
