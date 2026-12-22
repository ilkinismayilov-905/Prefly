#!/usr/bin/env bash
# Interactive, user-invoked launcher. Never run a login from a Claude tool call.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
export PATH="$HOME/.local/bin:$PATH"
die() { printf 'Prefly: %s\n' "$*" >&2; exit 1; }
[[ ${CLAUDE_CODE_REMOTE:-} != true && -t 0 ]] || die "Run this command in your own local terminal."
case "${1:-}" in
  --remote) args=(--remote-control "Prefly") ;;
  --local|"") args=() ;;
  *) die "Expected --local or --remote" ;;
esac
for x in git gh python3 claude agy; do
  command -v "$x" >/dev/null || die "Missing $x"
done
case "$(git remote get-url origin)" in
  https://github.com/ilkinismayilov-905/Prefly|https://github.com/ilkinismayilov-905/Prefly.git) ;;
  *) die "Use a dedicated HTTPS clone of ilkinismayilov-905/Prefly" ;;
esac
[[ -z "$(git status --porcelain)" ]] || die "Keep existing work. Use a clean checkout."
if ! agy login --status >/dev/null 2>&1; then agy login; fi
python3 -B .claude/antigravity/route.py doctor
if ! gh auth status -h github.com >/dev/null 2>&1; then
  gh auth login --hostname github.com --git-protocol https --web
fi
[[ "$(gh api repos/ilkinismayilov-905/Prefly --jq '.permissions.push')" == true ]] ||
  die "The active GitHub account needs push access."
# No metered API credentials in this subscription-oriented launcher.
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL CLAUDE_CODE_USE_BEDROCK
unset CLAUDE_CODE_USE_VERTEX CLAUDE_CODE_USE_FOUNDRY
if ! claude auth status >/dev/null 2>&1; then claude auth login --claudeai; fi
# Use only this launcher's GitHub credential helper. Preserve global configuration.
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0='credential.https://github.com.helper'
export GIT_CONFIG_VALUE_0=''
export GIT_CONFIG_KEY_1='credential.https://github.com.helper'
export GIT_CONFIG_VALUE_1='!gh auth git-credential'
git fetch origin main
if [[ "$(git branch --show-current)" == main ]]; then
  git merge --ff-only origin/main
fi
if ! bash .claude/cloud/bootstrap.sh --check >/dev/null 2>&1; then
  hooks=$(git config --get core.hooksPath || true)
  [[ -z "$hooks" || "$hooks" == .githooks ]] || die "Preserving an existing hooks path."
  git config --local core.hooksPath .githooks
  pnpm install --frozen-lockfile
  (cd apps/api && uv sync --locked --python 3.12)
  bash .claude/cloud/bootstrap.sh --check
fi
# One session goal covers all slices. Preserve the existing permission mode.
goal='/goal Follow .claude/commands/prefly-agy.md in this session, Haiku coordinating only. Delegate every edit including tests and fixes to Antigravity first. Haiku never writes code. Finish the Prefly master plan through Stage 16. Use the earliest unmet acceptance criterion, including gaps in closed stages. Complete one small tested slice at a time, decide in-scope choices autonomously and continue after merges. Size or stage boundaries alone never block work. Show merged PRs, required CI results, verified acceptance evidence and updated progress through I-46c. Respect stop requests, permissions and all plan safeguards. If no eligible work remains due to a concrete external blocker, report evidence and the resume point without claiming completion.'
if [[ ${#args[@]} -gt 0 ]]; then
  exec claude --model haiku --settings "$PWD/.claude/antigravity/coordination.json" "${args[@]}" "$goal"
fi
exec claude --model haiku --settings "$PWD/.claude/antigravity/coordination.json" "$goal"
