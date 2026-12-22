"""Run from the repository root with python3 .claude/antigravity/route.py."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from client import Blocked, Exhausted, ROUTES, catalog, request, select
from workspace import execute, git


def emit(**data):
    print(json.dumps(data, ensure_ascii=True))


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("doctor", "probe", "dispatch", "reset"))
    p.add_argument("kind", nargs="?", choices=ROUTES)
    p.add_argument("--read", action="append", default=[])
    p.add_argument("--write", action="append", default=[])
    p.add_argument("--revise", action="store_true", help="rework exact unstaged worker output")
    p.add_argument("--task", help="brief, no secrets")
    args = p.parse_args()
    if git("rev-parse", "--show-prefix") != "":
        raise Blocked("run from repo root")
    # Each checkout has a separate, untracked cooldown. A new session may explicitly
    # clear it after the operator verifies the account has quota again.
    state = Path(git("rev-parse", "--git-path", "prefly-agy-exhausted"))
    if args.action == "reset":
        state.unlink(missing_ok=True)
        emit(status="local cooldown cleared, provider quota unchanged")
        return 0
    cooling = state.exists() and time.time() - state.stat().st_mtime < 21600
    if args.action == "doctor":
        models = catalog()
        routes = {}
        for kind in ROUTES:
            try:
                routes[kind] = select(kind, models)
            except Blocked:
                routes[kind] = None
        emit(status="configured", routes=routes, cooldown=cooling,
             distinct_models=len(set(routes.values()) - {None}), extra_credits=False)
        return 0
    kind = args.kind or "small"
    if args.action == "dispatch" and not (args.kind and args.task):
        p.error("dispatch requires a kind and --task")
    target = "prefly-critical" if kind == "critical" else "prefly-routine"
    model = None
    try:
        if cooling:
            raise Exhausted
        model = select(kind, catalog())
        if args.action == "probe":
            with tempfile.TemporaryDirectory() as tmp:
                answer = request(model, "Reply with just PREFLY_OK. Do not use tools.", tmp)
                if answer != "PREFLY_OK":
                    raise Blocked("unexpected probe response")
            emit(status="probe_ok", requested_model=model)
        else:
            emit(requested_model=model, **execute(model, args.task, args.read, args.write, args.revise))
        return 0
    except Exhausted:
        if not cooling:
            state.touch()
        emit(status="quota", requested_model=model, fallback=target, cooldown_hours=6)
        return 20


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Blocked as exc:
        emit(status="blocked", reason=str(exc))
        sys.exit(21)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        emit(status="blocked", reason="check file permissions, LF UTF-8 and local tools")
        sys.exit(21)
