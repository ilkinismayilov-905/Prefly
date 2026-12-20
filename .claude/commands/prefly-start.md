---
description: Start or resume the Prefly implementation plan with Sonnet and Opus 5.5, small commits, verified GitHub PRs and CI.
---

Start or resume the Prefly plan now. Work only in ilkinismayilov-905/Prefly. Read the root instructions, .claude/cloud/routing.md, .claude/cloud/github.md and docs/prompts/Prefly-Claude-Master-Plan.md. For the new UI use docs/product/prototype/Prefly.html with its sibling prefly/ assets as the visual reference. Use the older PayProof prototype only for legacy behavior. Never copy the mock logic or fake records into production. Do not implement 1C or other ERP integrations.

Apply “Avtonom qərarlar” in docs/prompts/Prefly-Claude-Master-Plan.md on launch, resume and after context compaction. Decide in-scope product, UX and engineering choices yourself without AskUserQuestion or a confirmation pause. Test and record the choice, then continue through Stage 16. Preserve mandatory approvals and safety gates.

Do not use one model for all tasks. Keep routine work and orchestration on Sonnet. Delegate critical tasks to prefly-critical (claude-opus-5-5) with bounded context. If necessary delegate secondary tasks to prefly-routine (sonnet). Use Superpowers where useful without duplicating work. Verify availability, disclose overrides and never claim an unobserved model ran.

Run bash .claude/cloud/bootstrap.sh --check. If cloud setup is incomplete, run bash .claude/cloud/bootstrap.sh --install and resolve recoverable failures, then run bash .claude/cloud/bootstrap.sh --services when database-backed tests are needed. Never use production services. Read the current step and existing PR history before making changes.

Proceed from Stage 00 or the first unfinished checkpoint through Stage 16. Each functional slice gets an immediate tested commit, 50–150 lines targeted, 200 maximum. Use the plan's single Claude co-author trailer, no generator tagline. For this run I authorize only this plan's feature branches, pushes, PR creation, CI fixes and normal verified merges after checks and required reviews. Follow the cloud REST protocol instead of the old manual handoff. Do not bypass protections. Preserve history and branch names. Continue without routine pauses until done or concretely blocked. Report progress and blockers in Azerbaijani.
