#!/usr/bin/env bash
# Only the remote Prefly checkout needs setup. No tokens, .env files or seeding.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
mode=${1:---check}

die() { printf 'Prefly: %s\n' "$*" >&2; exit 1; }
require_tools() {
  local tool
  for tool in git node pnpm uv; do
    command -v "$tool" >/dev/null || die "missing $tool"
  done
  node -e 'if (parseInt(process.versions.node,10)<22) process.exit(1)' || die 'Node 22+ required'
  [[ -f pnpm-lock.yaml && -f apps/api/uv.lock && -d .githooks ]] || die 'incomplete checkout'
}

check() {
  require_tools
  [[ -x node_modules/.bin/prettier && -x apps/api/.venv/bin/python ]] || die 'run --install'
  [[ "$(git config --get core.hooksPath || true)" == .githooks ]] || die 'verify Git hooks'
  [[ -x .githooks/pre-commit && -x .githooks/commit-msg ]] || die 'check hook modes'
  (cd apps/api && uv sync --locked --check --python 3.12) || die 'refresh API dependencies'
  pnpm --filter web exec playwright --version
  echo 'Prefly dependencies ready. Check GitHub access separately before writing.'
}

case "$mode" in
  --check) check; exit 0 ;;
  --install|--services) ;;
  *) die 'usage: bash .claude/cloud/bootstrap.sh [--check|--install|--services]' ;;
esac
[[ ${CLAUDE_CODE_REMOTE:-} == true ]] || die 'Cloud only. Use make setup for local development.'
require_tools

if [[ $mode == --install ]]; then
  hooks=$(git config --get core.hooksPath || true)
  [[ -z "$hooks" || "$hooks" == .githooks ]] || die 'preserving existing custom hooks'
  export CI=true
  pnpm install --frozen-lockfile --reporter=append-only
  (cd apps/api && uv sync --locked --python 3.12)
  git config --local core.hooksPath .githooks
  chmod +x .githooks/pre-commit .githooks/commit-msg scripts/check-{commit-size,pr-commits}.sh
  check
  # API and documentation work can proceed if Chromium downloads are blocked.
  pnpm --filter web exec playwright install chromium ||
    echo 'Chromium install failed. Resolve network access before browser tests.' >&2
  exit 0
fi

# Use Docker's local socket and a dedicated project. Never load a developer env file.
[[ -S /var/run/docker.sock ]] || die 'local Docker socket unavailable'
unset DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH
export DOCKER_HOST=unix:///var/run/docker.sock
export POSTGRES_USER=payproof POSTGRES_PASSWORD=payproof POSTGRES_DB=payproof POSTGRES_PORT=5432
export MINIO_PORT=9000 MINIO_CONSOLE_PORT=9001
export S3_ACCESS_KEY=payproof S3_SECRET_KEY=payproof-secret S3_BUCKET=payproof-docs
# Isolate the two storage paths from .data. The non-root MinIO user can write its tmpfs.
compose() {
  docker compose --env-file /dev/null -p prefly_cloud -f docker-compose.yml -f - "$@" <<'YAML'
services:
  postgres:
    volumes:
      - test_pg:/var/lib/postgresql/data
  minio:
    volumes:
      - type: tmpfs
        target: /data
        tmpfs:
          mode: 01777
volumes:
  test_pg:
YAML
}
compose up -d --wait --wait-timeout 120 postgres minio
compose run -T --rm minio-init
echo 'Isolated local Postgres and MinIO ready. No migrations or seed performed.'
