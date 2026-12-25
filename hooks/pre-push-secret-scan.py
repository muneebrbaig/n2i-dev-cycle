#!/usr/bin/env python3
"""PreToolUse hook (matcher: Bash) for the n2i-dev-cycle skill.

Blocks a `git push` when the commits about to leave the machine, or the working
copy of `.n2i-dev-cycle/config` / `.n2i-dev-cycle/notes.md`, contain something
shaped like a secret. Every other command passes through untouched.

Best-effort and deliberately conservative: it greps for a short list of
high-signal patterns, not entropy. A hit is a hard block with the file and a
masked match; the fix is to scrub the secret (and rotate it) before pushing.

Wire it in after the skill's own hooks — see hooks/settings.snippet.json.
"""
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

from project_context import config_path, project_root

PATTERNS = [
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("private key block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
    ("password in URL", re.compile(r"://[^/\s:@]+:[^/\s:@]{3,}@")),
    (
        "generic secret assignment",
        re.compile(
            r"""(?ix)\b(api[_-]?key|secret|token|passwd|password|client[_-]?secret)\b\s*[:=]\s*['"][^'"\s]{8,}['"]"""
        ),
    ),
]

# Placeholders that look like the pattern but are not real secrets.
ALLOW = re.compile(r"(?i)(example|dummy|placeholder|your[_-]?|<[^>]+>|xxx+|\.\.\.|changeme|redacted)")


def mask(s: str) -> str:
    s = s.strip()
    return s if len(s) <= 12 else s[:6] + "…" + s[-3:]


def scan(text: str, source: str):
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if ALLOW.search(line):
            continue
        for label, rx in PATTERNS:
            m = rx.search(line)
            if m:
                hits.append(f"  {source}:{lineno}  {label} — {mask(m.group(0))}")
    return hits


def outgoing(root, base=None):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True, errors="replace",
                                       stderr=subprocess.DEVNULL, timeout=30).strip("\n")

    try:
        if not base:
            for ref in ("@{u}", "origin/main", "origin/master"):
                try:
                    base = git("rev-parse", "--verify", ref + "^{commit}")
                    break
                except subprocess.CalledProcessError:
                    continue
        if not base:
            raise ValueError("Cannot determine outgoing commits. Confirm the base first.")
        start = git("merge-base", base, "HEAD")
        # Inspect each outgoing change, including content removed by a later commit.
        return git("log", "--no-ext-diff", "--no-color", "--format=", "-p", "-m", start + "..HEAD")
    except (subprocess.SubprocessError, OSError) as exc:
        raise ValueError("Cannot verify outgoing commits") from exc


def check(root, base=None):
    diff = outgoing(root, base)
    added = "\n".join(line[1:] for line in diff.splitlines()
                      if line.startswith("+") and not line.startswith("+++ "))
    hits = scan(added, "outgoing commits")
    settings = config_path(root)
    for path in sorted({settings, settings.with_name("notes.md"), root / ".n2i-dev-cycle/notes.md"}):
        if path.is_file():
            hits += scan(path.read_text(errors="replace"), str(path.relative_to(root)))
    return hits


def preview(command):
    """Only a standalone grant request or a single dry run can skip publication hooks."""
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    if len(words) == 4 and Path(words[0]).name == "python3" and Path(words[1]).name == "cycle.py":
        if words[2] in ("ship", "publish") and re.fullmatch(r"""[^;&|\n$()`]+ '(?:[^']*)'\s*""", command):
            return True
    return (words[:2] == ["git", "push"] and "--dry-run" in words
            and not re.search(r"[;&|\n$()`]", command))


def main():
    if sys.argv[1:2] == ["--check"]:
        try:
            hits = check(project_root(), sys.argv[2] if len(sys.argv) == 3 else None)
        except (ValueError, OSError) as exc:
            sys.exit(str(exc))
        sys.exit("\n".join(hits) or 0)
    data = json.load(sys.stdin)
    if data.get("tool_name") != "Bash":
        return
    cmd = data.get("tool_input", {}).get("command", "")
    if not re.search(r"\bgit\b.*\bpush\b", cmd) or preview(cmd):
        return
    try:
        root = project_root(data.get("cwd") or ".")
        hits = check(root)
    except (ValueError, OSError) as exc:
        hits = [str(exc)]

    if not hits:
        sys.exit(0)

    reason = ("Publication blocked. Check the outgoing range and resolve any secret "
              "findings before trying again.\n" + "\n".join(hits))
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


if __name__ == "__main__":
    main()
