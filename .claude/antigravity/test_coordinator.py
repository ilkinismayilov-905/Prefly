"""Offline tests of the coordinator boundary. Never execute a candidate command."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from coordinator import ROOT, blocked

HAIKU = "claude-haiku-5-5"


class RoleTest(unittest.TestCase):
    def test_model_scope(self):
        for tool in ("Edit", "MultiEdit", "Write", "NotebookEdit", "mcp__fs__write_file",
                     "PowerShell", "UnknownTool"):
            for model in (HAIKU, "haiku", "provider/HAIKU-v1", None):
                self.assertTrue(blocked({"model": model, "tool_name": tool}), (model, tool))
            for model in ("claude-opus-5-5", "sonnet"):
                self.assertFalse(blocked({"model": model, "tool_name": tool, "agent_id": "worker"}))
        for tool in ("Read", "Grep", "Agent", "TaskOutput"):
            self.assertFalse(blocked({"model": HAIKU, "tool_name": tool}))

    def check(self, commands, expected, cwd=ROOT):
        for command in commands:
            event = {"model": HAIKU, "tool_name": "Bash", "cwd": str(cwd),
                     "tool_input": {"command": command}}
            self.assertEqual(blocked(event), expected, command)

    def test_recover_after_api_and_web_checks(self):
        for subdir in ("apps/api", "apps/web"):
            self.check(["pwd", f'cd "{ROOT}"', "cd ../.."], False, ROOT / subdir)
            self.check(["cd ..", "cd ../../..", "cd /tmp", "cd -", "cd ../.. && git status",
                        f"cd {ROOT}; touch x", f"cd {ROOT} > file"], True, ROOT / subdir)
        self.check(["cd ../.."], True, ROOT)
        self.check(["cd .."], True, ROOT.parent)

    def test_checks_without_mutating_shell_cwd(self):
        prefix = "uv run --directory apps/api --no-sync "
        self.check([prefix + "pytest --noconftest -p no:cacheprovider -q tests/domain/test_receivables.py",
                    prefix + "ruff format --check src", prefix + "ruff check tests",
                    prefix + "mypy src", "grep -E 'balance|overdue' file",
                    "python3 -B .claude/antigravity/route.py dispatch critical --revise --write apps/api/test.py --task fix"], False)
        self.check([prefix + "ruff format src", prefix + "ruff check --fix",
                    prefix + "python -c pass", prefix + "pytest | tee file",
                    "uv run --directory /tmp pytest", "uv run --directory apps/api/.. pytest",
                    "grep balance file | tee output", "cd /tmp && uv run pytest"], True)

    def test_no_manual_patches(self):
        self.check(["cat > code.py", "echo x>>test.ts", "sed -i x src", "tee test.py",
                    "git status; touch t", "git log --output=code.py", "git apply fix.patch",
                    "git diff | tee file", "git status\ncat > x", "git add $(touch f)",
                    "python3 -c 'print(1)'", "bash -c 'echo x > y'", "node -e 'code'",
                    "cd apps/api && uv run ruff check --fix", "uv run ruff format src",
                    "pnpm test -u", "pnpm exec prettier --write .", "gh api -X PUT contents",
                    "gh pr merge 5 --merge", "agy -p write", "pnpm exec node script.js"], True)

    def test_coordinator(self):
        self.check(["git diff --cached --check", "git push -u origin feat/W-45",
                    "git commit -m 'fix(W-45): change UI' -m 'Co-Authored-By: Example'",
                    "git merge --ff-only origin/main", "gh pr checks 100",
                    "gh pr merge 100 --merge --match-head-commit " + "a"*40,
                    "gh api repos/ilkinismayilov-905/Prefly/pulls/5 --jq '.head.sha'",
                    "python3 -B .claude/antigravity/route.py doctor",
                    ("python3 -B .claude/antigravity/route.py dispatch test --write apps/api/t.py "
                    "--task 'Test positive values > 0 and avoid duplicate payments.'"),
                    "cd apps/api && uv run --locked pytest -q", "uv run ruff format --check .",
                    "pnpm --filter web test", "pnpm --filter @payproof/api-client generate",
                    "pnpm --filter web exec playwright test"], False)

    def test_hook_protocol(self):
        path = Path(__file__).with_name("coordinator.py")
        for name, rc in (("Write", 2), ("Read", 0), ("Bash", 2)):
            request = json.dumps({"model": HAIKU, "tool_name": name, "tool_input": {"body":"private"}})
            result = subprocess.run([sys.executable, "-B", str(path)], check=False, input=request,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, rc)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("private", result.stderr)


if __name__ == "__main__":
    unittest.main()
