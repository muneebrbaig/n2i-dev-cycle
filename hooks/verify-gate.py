#!/usr/bin/env python3
"""Check the evidence for a green claim at Stop."""
import json
import os
import re
import sys
import subprocess
from pathlib import Path

CLAIM = re.compile(
    r"(?i)\b("
    r"all tests?\s+(pass|passing|green)"
    r"|tests?\s+(are\s+)?(now\s+)?(pass|passing|green)"
    r"|build\s+(succeed|succeeds|succeeded|passes|passed|is\s+green|clean)"
    r"|suite\s+(is\s+)?green"
    r"|everything\s+(is\s+)?green"
    r"|all\s+green"
    r")\b"
)
EVIDENCE = re.compile(
    r"(?i)\b("
    r"dotnet\s+(test|build)|npm\s+(test|run\s+build|run\s+test)|yarn\s+(test|build)"
    r"|pnpm\s+(test|build|run\s+\w+)|ng\s+(test|build)|cargo\s+(test|build)"
    r"|go\s+test|pytest|jest|vitest|gradle\s+\w*test|mvn\s+(test|verify)|make\s+\w*test"
    r")\b"
)


def main():
    data = json.load(sys.stdin)
    if data.get("stop_hook_active"):
        sys.exit(0)
    path = data.get("transcript_path")
    if not path:
        sys.exit(0)
    try:
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        sys.exit(0)

    events = []
    for ln in lines:
        try:
            events.append(json.loads(ln))
        except ValueError:
            pass

    if not any("n2i-dev-cycle" in json.dumps(e) for e in events):
        sys.exit(0)

    last = next((e for e in reversed(events) if e.get("type") == "assistant"), {})
    claim = " ".join(b.get("text", "") for b in last.get("message", {}).get("content", [])
                     if isinstance(b, dict) and b.get("type") == "text")
    if not CLAIM.search(claim):
        return
    import cycle
    root = cycle.GATE["ledger_root"](data.get("cwd") or os.getcwd())
    try:
        if root:
            kinds = []
            if re.search(r"\bbuild\b", claim, re.I):
                kinds.append("build")
            if not kinds or re.search(r"\b(tests?|suite|all green|everything)\b", claim, re.I):
                kinds.append("suite")
            cycle.transition(Path(root) / ".n2i-dev-cycle/progress.md", "evidence", dict(kinds=kinds), hook=True)
            return
        # Without a ledger require a correlated successful result after the last edit.
        valid = False
        commands = set()
        for event in events:
            blocks = event.get("message", {}).get("content", [])
            if not isinstance(blocks, list):
                valid = False
                commands.clear()
                continue
            for b in blocks:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    valid = False
                    commands.clear()
                    if b.get("name") == "Bash" and b.get("id") and EVIDENCE.search(b.get("input", {}).get("command", "")):
                        commands.add(b["id"])
                if b.get("type") == "tool_result" and b.get("tool_use_id") in commands:
                    valid = not b.get("is_error") and bool(b.get("content"))
        if valid:
            return
        error = "No successful validation result"
    except (ValueError, OSError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        error = str(exc)
    print(json.dumps({"decision": "block", "reason": error + ". Check matching evidence before claiming success."}))


if __name__ == "__main__":
    main()
