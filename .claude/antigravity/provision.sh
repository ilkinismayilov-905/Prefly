#!/usr/bin/env bash
# Run only as an operator-provided setup command in a trusted Linux environment.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
if ! command -v agy >/dev/null; then
  [[ ${1:-} == --install ]] || { echo "Missing agy. Use --install to install from Google."; exit 1; }
  installer=$(mktemp)
  trap 'rm -f "$installer"' EXIT
  curl --proto '=https' --proto-redir '=https' --max-time 90 -fsSL \
    https://antigravity.google/cli/install.sh -o "$installer"
  bash "$installer" </dev/null
fi
agy --version
if ! agy login --status >/dev/null 2>&1; then
  echo "CLI installed. Account not connected in this environment."
  echo "Use an operator-controlled private terminal for agy login --no-browser."
  echo "If unavailable, run the Mac launcher with --remote instead."
  exit 0
fi
echo "Account detected. Run the router doctor in the checkout to confirm model discovery."
