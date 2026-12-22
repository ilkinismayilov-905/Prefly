---
description: Resume Prefly with Haiku dispatch, Google Antigravity workers and Claude fallback on confirmed quota exhaustion.
model: haiku
disable-model-invocation: true
hooks:
  PreToolUse:
    - matcher: ".*"
      hooks:
        - type: command
          command: 'python3 -I -B "$CLAUDE_PROJECT_DIR/.claude/antigravity/coordinator.py"'
          onFailure: block
          timeout: 10
---

Resume the Prefly master plan now using the Antigravity-first policy below. Keep the active coordinator on Haiku. This command overrides the older model preferences in prefly-start, prefly-swarm, the roadmap and the plan only for this run. It preserves their acceptance, commit, PR, CI and safety requirements. Never start a second coordinator.

Haiku only coordinates. Never write or patch code, tests, docs, configuration or fixes, even after failed dispatches. Use the worker and revision protocol in policy.md. Pass requirements and failed checks in prose without authoring a patch. Reapply this rule on every resume and compaction.

Apply “Avtonom qərarlar” in docs/prompts/Prefly-Claude-Master-Plan.md on launch, resume and after context compaction. Decide in-scope product, UX and engineering choices yourself without AskUserQuestion or a confirmation pause. Test and record the choice, then continue through Stage 16. Preserve mandatory approvals and safety gates.

A stage summary is a checkpoint. Before ending, compare merged evidence with the plan, including unresolved acceptance gaps in rows marked complete. If any work is eligible, take the smallest testable next action now. A large remaining workload, context compaction or the end of a stage is never sufficient reason to stop. Keep verified progress concise. If blocked, identify the failed prerequisite, attempted recovery and exact resume point. Never launch a second session to continue.

1. Read .claude/antigravity/policy.md and .claude/cloud/github.md. Check the actual model when possible. Use the Haiku dispatcher rules in policy.md. Run python3 -B .claude/antigravity/route.py doctor in the repo root. Confirm usable routes. A blocked login or missing CLI requires setup. Do not silently spend Claude tokens implementing code instead. Do not request any secret in chat.
2. Read CLAUDE.md, the master plan at docs/prompts/Prefly-Claude-Master-Plan.md once, docs/progress/prefly.md, docs/roadmap/steps/prefly.md and the subproject rules relevant to the step. Reconcile the latest origin/main, open PRs and recorded checkpoint before edits. Preserve outstanding gaps. Continue the earliest eligible unfinished task without duplicating a live session or another PR. In a hosted checkout use .claude/cloud/bootstrap.sh for setup. Locally use the locked installs described in .claude/antigravity/README.md.
3. Run the current step through the policy. Send real, bounded implementation tasks to agy first. Use existing Superpowers and project guidance selectively. Keep the coordinator's output and context small. No reviews by extra agents. Limit simultaneous workers to two with disjoint file and resource ownership, only one expensive worker. Default to one. Parallelize only where that saves work.
4. I authorize this plan's own step branches, small commits, pushes, PRs, CI fixes and normal merges when checks and required approvals pass. The parent alone handles Git writes. Apply the plan's normal merge protocol over old manual handoffs. Never force push, change permissions, bypass checks, delete branches, deploy, implement ERP/1C, process real payments or read production data. Use docs/product/prototype/Prefly.html for visual reference.
5. Test each slice before committing immediately. Target 50–150 changed lines, cap at 200 including tests. Keep the prescribed Claude co-author trailer exactly once and remove generator footers from your own PR. Verify GitHub results. Maintain docs/progress/prefly.md with actual verification, requested routes, any confirmed fallback and next task. Resume until Stage 16 is complete or genuinely blocked. Respect any newer stop request. Report in Azerbaijani.
