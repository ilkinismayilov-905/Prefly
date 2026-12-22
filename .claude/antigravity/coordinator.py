"""Prefly PreToolUse role check. Never grants tool permissions or logs input."""
import json
import re
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROUTE = ["python3", "-B", ".claude/antigravity/route.py"]
READ = {"pwd", "ls", "cat", "head", "tail", "wc", "grep", "rg", "sleep", "which"}
GIT = {"status", "diff", "log", "show", "rev-parse", "ls-files", "grep", "fetch",
       "switch", "add", "commit", "push", "merge-base", "ls-remote", "diff-tree"}
CHECKS = {"test", "test:unit", "test:e2e", "lint", "typecheck", "format:check",
          "fixtures:check", "contracts:lint", "build"}


def return_to_root(words, cwd):
    """Only a standalone return to this checkout. Never allow a second command."""
    if len(words) != 2:
        return False
    if words[1] == str(ROOT):
        return True
    if not cwd or not Path(cwd).is_absolute() or not re.fullmatch(r"\.\.(?:/\.\.)*", words[1]):
        return False
    here = Path(cwd)
    return here.resolve() == here and (here / words[1]).resolve() == ROOT


def command_ok(command, cwd=None):
    # Use one simple command. Never try to parse arbitrary shell programs.
    if not command or any(c in command for c in "$`\r\n\\"):
        return False
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    words = list(lexer)
    if words[:1] == ["cd"] and len(words) == 2:
        return return_to_root(words, cwd)
    if words[:3] in (["cd", "apps/api", "&&"], ["cd", "apps/web", "&&"]):
        words = words[3:]
    if not words or any(re.fullmatch(r"[();<>|&]+", w) for w in words):
        return False
    if words[:3] == ROUTE:
        return words[3:4] in (["dispatch"], ["doctor"], ["probe"])
    if any(w.split("=")[0] in {"--output", "--write", "--fix", "--fix-only", "--unsafe-fixes",
                               "--update", "--update-snapshots", "--updateSnapshot",
                               "--pre", "--exec", "--ext-diff", "--config-env", "--no-verify",
                               "--upload-pack", "--receive-pack"}
           for w in words):
        return False
    if words[0] in READ or words in (["agy", "usage"], ["./scripts/check-commit-size.sh", "--staged"]):
        return True
    if words[0] == "git":
        if words[1:2] == ["branch"] and words[2:] in ([], ["-a"], ["-r"]):
            return True
        if any(w.startswith(("--output", "--exec", "--config", "--upload-pack", "--receive-pack")) for w in words):
            return False
        return (len(words) > 1 and words[1] in GIT
                or words == ["git", "branch", "--show-current"]
                or words == ["git", "merge", "--ff-only", "origin/main"])
    if words[0] == "gh":
        if any(w.startswith(("--admin", "--delete-branch", "--output")) or w == "-d" for w in words[2:]):
            return False
        if words[1:3] == ["pr", "merge"]:
            if "--merge" not in words or "--match-head-commit" not in words:
                return False
            index = words.index("--match-head-commit") + 1
            return index < len(words) and bool(re.fullmatch(r"[0-9a-f]{40}", words[index]))
        if words[1:2] == ["api"]:
            return not any(w.startswith(("-X", "-f", "-F", "--method", "--field", "--raw-field",
                                         "--input", "--output")) for w in words[2:])
        return (words[1:2] == ["pr"] and words[2:3] in (["view"], ["list"], ["checks"],
                                                         ["create"], ["diff"])
                or words[1:2] == ["run"] and words[2:3] in (["view"], ["list"], ["watch"]))
    if words[:2] == ["uv", "run"]:
        args = words[2:]
        # uv changes only its child process's directory, so the next dispatch
        # can still use the root-relative router. Never pass arbitrary paths.
        if args[:2] == ["--directory", "apps/api"]:
            args = args[2:]
        while args and args[0] in ("--locked", "--frozen", "--offline", "--no-sync"):
            args = args[1:]
        return (args[:1] in (["pytest"], ["mypy"]) or args[:2] == ["ruff", "check"]
                or args[:2] == ["ruff", "format"] and "--check" in args)
    if words[0] == "pnpm":
        if "-u" in words:
            return False
        args = words[3:] if words[1:2] == ["--filter"] else words[1:]
        if args[:1] == ["run"]:
            args = args[1:]
        return (bool(args) and args[0] in CHECKS
                or args[:3] in (["exec", "prettier", "--check"], ["exec", "vitest", "run"],
                                ["exec", "playwright", "test"])
                or words == ["pnpm", "--filter", "@payproof/api-client", "generate"])
    return False


def blocked(event):
    # New clients identify the actual caller, even inside a nested agent.
    model = (event.get("model") or "").lower()
    if "haiku" not in model and ("sonnet" in model or "opus" in model):
        return False
    tool = event.get("tool_name")
    if tool == "Bash":
        return not command_ok(event["tool_input"]["command"], event.get("cwd"))
    return tool not in {"Read", "Grep", "Glob", "Agent", "Task", "TaskCreate", "TaskUpdate",
                        "TaskGet", "TaskList", "TaskOutput", "TaskStop", "TodoWrite",
                        "ToolSearch", "Skill", "EnterPlanMode", "ExitPlanMode", "Sleep"}


if __name__ == "__main__":
    try:
        if not blocked(json.load(sys.stdin)):
            sys.exit(0)
    except (KeyError, AttributeError, ValueError, TypeError):
        pass
    print("Prefly: coordination only. Delegate all edits to Antigravity. "
          "Use pwd, then a standalone cd to the absolute repository root if needed. "
          "From root use uv run --directory apps/api --no-sync pytest or "
          "python3 -B .claude/antigravity/route.py dispatch. One command per call. "
          "Only confirmed quota exhaustion permits Sonnet or Opus workers.", file=sys.stderr)
    sys.exit(2)
