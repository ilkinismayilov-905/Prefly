"""Account-backed agy client. No user setting changes or external API keys."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

# Preference order, never guess an unlisted model or a paid third-party route.
ROUTES = {
    "critical": ("4-neon-high", "4-carbon-high", "helium-high", "4-hydrogen-high"),
    "backend": ("4-carbon-medium", "4-neon-medium", "helium-medium", "4-hydrogen-medium"),
    "web": ("4-hydrogen-medium", "helium-medium", "4-carbon-medium", "4-neon-medium"),
    "test": ("helium-low", "4-hydrogen-low", "4-argon-medium", "4-carbon-low"),
    "small": ("3.8-flash-medium", "3.7-flash-medium", "3.6-flash-medium",
              "4-argon-medium", "4-hydrogen-low", "helium-low", "4-carbon-low"),
}
QUOTA = re.compile(
    r"\b(?:quota|usage limit|usage cap|plan limit|model limit|daily limit|weekly limit)"
    r"\b.{0,45}\b(?:exhausted|exceeded|reached|depleted|used up)\b|"
    r"\b(?:exhausted|exceeded|reached|depleted|out of)\b.{0,45}\b(?:quota|usage limit|plan limit)\b|"
    r"\bquota[_ -](?:exhausted|exceeded)\b|\b(?:no (?:remaining )?quota|quota (?:is )?used up)\b|"
    r"\bquota (?:has )?(?:run out|resets? (?:in|at))\b", re.I)
SAFE_ENV = ("PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "SHELL",
            "SSL_CERT_FILE", "SSL_CERT_DIR", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY",
            "https_proxy", "http_proxy", "no_proxy", "DBUS_SESSION_BUS_ADDRESS",
            "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_DATA_HOME")


class Blocked(Exception):
    """A configuration or execution error is never permission to spend on Claude."""


class Exhausted(Exception):
    """Only explicit plan exhaustion activates fallback."""


def call(args, cwd, timeout=40, settings=None):
    binary = shutil.which("agy") or str(Path.home() / ".local/bin/agy")
    env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ}
    env["NO_COLOR"] = "1"
    flags = {"modelProvider": "", "useG1Credits": False, **(settings or {})}
    try:
        return subprocess.run([binary, "--settings", json.dumps(flags), *args],
                              cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Blocked("agy timeout, no changes imported") from None
    except OSError:
        raise Blocked("install agy or put it on PATH") from None


def select(kind, models):
    for suffix in ROUTES[kind]:
        slug = "gemini-" + suffix
        if slug in models:
            return slug
    # New Flash releases can handle light work. Keep critical work on high effort.
    if kind in ("test", "small"):
        flash = sorted(m for m in models if re.fullmatch(r"gemini-[0-9.]+-flash-medium", m))
        if flash:
            return flash[-1]
    for family in ("4-carbon", "4-neon", "helium", "4-hydrogen"):
        for level in (("high", "xhigh") if kind == "critical" else ("medium", "low", "high")):
            if (slug := "gemini-" + family + "-" + level) in models:
                return slug
    raise Blocked("no suitable listed Gemini model for " + kind)


def catalog():
    with tempfile.TemporaryDirectory() as tmp:
        if call(["login", "--status"], tmp).returncode:
            raise Blocked("check agy login --status in this execution environment")
        result = call(["models"], tmp)
        if result.returncode:
            raise Blocked("agy models failed, check login and connectivity")
        slugs = set(re.findall(r"(?<![\w-])gemini-[a-z0-9.-]+", result.stdout))
        if not slugs:
            raise Blocked("no Gemini slugs in agy models")
        return slugs


def request(model, prompt, cwd):
    policy = {"deny": ["command(*)", "mcp(*)", "read_url(*)", "execute_url(*)"]}
    # Work only on the provided, disposable source copies. No terminal or network tools.
    result = call(["--no-server", "--sandbox", "--mode", "accept-edits",
                   "--disable-slash-commands", "--model", model,
                   "--output-format", "json", "--print-timeout", "8m",
                   "-p", prompt], cwd, timeout=510, settings={"permissions": policy})
    try:
        data = json.loads(result.stdout)
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        raise Blocked("invalid agy envelope")
    status = data.get("status")
    if result.returncode or status != "SUCCESS":
        error = str(data.get("error") or result.stderr[:1500])
        if (status == "ERROR" or (not status and result.returncode)) and QUOTA.search(error):
            raise Exhausted
        if re.search(r"429|rate.limit|resource.exhausted", error, re.I):
            raise Blocked("temporary limit, check agy usage before retrying")
        raise Blocked("agy failed, check account, permissions, model or network")
    if not isinstance(data.get("response"), str) or not data["response"].strip():
        raise Blocked("empty agy response")
    return data["response"].strip()
