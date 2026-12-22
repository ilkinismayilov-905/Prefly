"""Offline integration tests. Real Git and subprocesses, no live provider calls."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from client import ROUTES, select, Blocked

ROUTER = Path(__file__).resolve().with_name("route.py")
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
a = sys.argv[1:]
settings = json.loads(a[1])
assert settings["useG1Credits"] is False and settings["modelProvider"] == ""
assert not any(k in os.environ for k in ("GEMINI_API_KEY","GH_TOKEN","ANTHROPIC_API_KEY"))
root = Path(__file__).resolve().parent
with (root / "calls").open("a") as f:
    print(a[2],file=f)
mode = (root / "mode").read_text()
if "login" in a:
    sys.exit(int(mode == "auth"))
if "models" in a:
    print("gemini-4-neon-high Gemini Neon (High)\ngemini-4-carbon-medium Carbon")
    print("gemini-helium-low Helium\ngemini-4-hydrogen-medium Web\ngemini-3.8-flash-medium Flash")
    sys.exit(0)
assert "--sandbox" in a and "--dangerously-skip-permissions" not in a
assert "command(*)" in settings["permissions"]["deny"]
assert not Path(".git").exists() and not Path(".env").exists()
assert "--model" in a and "--disable-slash-commands" in a
if mode == "probe":
    print(json.dumps({"status":"SUCCESS","response":"PREFLY_OK"}))
    sys.exit(0)
path = Path("apps/web/src/login.ts")
if mode != "read":
    path.write_text("fixed\n" if mode == "fix" else "new\n" * (201 if mode == "big" else 1))
if mode == "extra":
    Path("unassigned.ts").write_text("x\n")
if mode == "symlink":
    path.unlink()
    path.symlink_to(root / "mode")
if mode in ("quota","network","limit","empty"):
    err = {"quota":"You have reached your model quota", "network":"connection refused",
           "limit":"429 RESOURCE_EXHAUSTED", "empty":"permission denied"}[mode]
    print(json.dumps({"status":"ERROR","error":err}))
    sys.exit(1)
print(json.dumps({"status":"SUCCESS","response":"Quota exceeded is sample text"}))
'''


class RouterTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.repo = self.root / "repo"
        self.file = self.repo / "apps/web/src/login.ts"
        self.file.parent.mkdir(parents=True)
        self.file.write_text("old\n")
        self.git("init", "-q", "-b", "feat/W-00-example")
        self.git("add", "apps")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "-qm", "fixture")
        (self.repo / ".env").write_text("local-only\n")
        (self.root / "agy").write_text(FAKE)
        (self.root / "agy").chmod(0o700)

    def git(self, *args):
        subprocess.run(["git", *args], check=True, cwd=self.repo, capture_output=True)

    def invoke(self, mode, *args, code=0):
        (self.root / "mode").write_text(mode)
        env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"],
                   GH_TOKEN="fake", ANTHROPIC_API_KEY="fake", GEMINI_API_KEY="fake")
        r = subprocess.run([sys.executable, "-B", str(ROUTER), *args], env=env,
                           cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def dispatch(self, mode, code=0, path="apps/web/src/login.ts", flag="--write"):
        return self.invoke(mode, "dispatch", "web", flag, path, "--task", "demo", code=code)

    def test_routes(self):
        r = self.invoke("ok", "doctor")
        self.assertEqual(r["distinct_models"], len(ROUTES))
        self.assertEqual(r["routes"]["critical"], "gemini-4-neon-high")
        self.assertEqual(r["routes"]["backend"], "gemini-4-carbon-medium")
        self.assertEqual(select("critical", {"gemini-4-carbon-high"}), "gemini-4-carbon-high")
        with self.assertRaises(Blocked):
            select("critical", {"gemini-3.8-flash-medium", "gemini-pro-orchestrator"})
        self.assertEqual(self.invoke("probe", "probe")["status"], "probe_ok")

    def test_apply(self):
        self.assertEqual(self.dispatch("ok")["lines"], 2)
        self.assertEqual(self.file.read_text(), "new\n")
        self.assertEqual(self.dispatch("ok", 21)["status"], "blocked")

    def revise(self, code=0):
        return self.invoke("fix", "dispatch", "web", "--write", "apps/web/src/login.ts",
                           "--revise", "--task", "repair failing case", code=code)

    def test_worker_revision(self):
        self.dispatch("ok")
        self.assertEqual(self.revise()["status"], "applied")
        self.assertEqual(self.file.read_text(), "fixed\n")

    def test_worker_revision_new_file(self):
        self.file.unlink()
        self.git("add", "-u")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "remove fixture")
        self.dispatch("ok")
        self.assertEqual(self.revise()["status"], "applied")
        self.assertEqual(self.file.read_text(), "fixed\n")

    def test_revision_preserves_other_work(self):
        self.dispatch("ok")
        self.git("switch", "-c", "feat/other")
        self.revise(21)
        self.git("switch", "-")
        self.file.write_text("user edit\n")
        self.revise(21)
        self.assertEqual(self.file.read_text(), "user edit\n")
        self.file.write_text("new\n")
        self.git("add", "apps")
        self.revise(21)
        self.assertEqual(self.file.read_text(), "new\n")

    def test_create(self):
        self.file.unlink()
        self.git("add", "-u")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "-qm", "remove fixture")
        self.assertEqual(self.dispatch("ok")["lines"], 1)
        self.assertEqual(self.file.read_text(), "new\n")

    def test_research(self):
        self.assertEqual(self.dispatch("read", flag="--read")["status"], "research")
        self.dispatch("ok", 21, flag="--read")
        self.assertEqual(self.file.read_text(), "old\n")

    def test_quota_rollback_and_cooldown(self):
        self.assertEqual(self.dispatch("quota", 20)["fallback"], "prefly-routine")
        log = self.root / "calls"
        before = log.read_text()
        r = self.invoke("ok", "dispatch", "critical", "--task", "x", "--write",
                        "apps/web/src/login.ts", code=20)
        self.assertEqual(r["fallback"], "prefly-critical")
        self.assertEqual(before, log.read_text())
        self.assertEqual(self.file.read_text(), "old\n")
        self.invoke("ok", "reset")
        self.dispatch("ok")

    def test_non_quota_failure(self):
        for mode in ("auth", "network", "limit", "empty", "extra", "big", "symlink"):
            with self.subTest(mode=mode):
                self.assertEqual(self.dispatch(mode, 21)["status"], "blocked")
                self.assertEqual(self.file.read_text(), "old\n")

    def test_reject_paths(self):
        for path in (".env", "apps/web/../secret.ts", "apps/web/.env.js",
                     "apps/web/credentials.json", ".github/workflows/ci.yml", "/tmp/x.ts"):
            self.dispatch("ok", 21, path=path)
        self.git("switch", "-q", "-c", "main")
        self.dispatch("ok", 21)


if __name__ == "__main__":
    unittest.main()
