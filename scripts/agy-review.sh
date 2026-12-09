#!/bin/sh
# One read-only Antigravity CLI (agy) review for the n2i-dev-cycle skill (references/agy.md).
#
#   agy-review.sh <brief.md> <out-dir> [--diff <base-branch>] [--model NAME]
#
# Run from the repo root. Writes <out-dir>/prompt.md (the brief, a read-only override and, with
# --diff, everything since the merge base with <base-branch>: committed, uncommitted and untracked
# work), runs agy once (one retry on the low model when the model has no capacity), and prints one
# line:
#   AGY=ok <out-dir>/review.md
#   AGY=skipped (<reason>)          exit 0: agy missing, failed, timed out or out of quota
#   AGY=tree-changed                exit 3: the working tree changed during the run; stop
# agy sees only <out-dir> besides the repo. Two runs at most, each capped at 240 s, so the whole
# script fits in one 10-minute Bash call.

usage() { echo "usage: agy-review.sh <brief.md> <out-dir> [--diff <base-branch>] [--model NAME]" >&2; exit 2; }
[ $# -ge 2 ] || usage
brief=$1 out=$2
shift 2
base="" model=gemini-4-hydrogen-medium
while [ $# -gt 0 ]; do
  case $1 in
    --diff) [ $# -ge 2 ] || usage; base=$2; shift 2 ;;
    --model) [ $# -ge 2 ] || usage; model=$2; shift 2 ;;
    *) usage ;;
  esac
done
[ -f "$brief" ] || { echo "agy-review.sh: no brief at $brief" >&2; exit 2; }
brief=$(cd "$(dirname "$brief")" && pwd)/$(basename "$brief")
top=$(git rev-parse --show-toplevel 2>/dev/null) || { echo "agy-review.sh: not in a git repo" >&2; exit 2; }

command -v agy >/dev/null 2>&1 || { echo "AGY=skipped (agy not installed)"; exit 0; }

mkdir -p "$out"
out=$(cd "$out" && pwd)
# Untracked files are listed from the repo root, like the diff.
cd "$top" || exit 2

MAX_BYTES=100000
# Names never sent to agy, even untracked and not gitignored.
SECRET_NAMES='(^|/)(\.env[^/]*|[^/]*(secret|creds|credential|password|token)[^/]*|[^/]*\.(pem|key|p12|pfx|jks|keystore)|id_(rsa|dsa|ecdsa|ed25519)[^/]*)$'

git_() { git -c core.quotePath=false -c color.ui=never "$@"; }
untracked() { git_ ls-files --others --exclude-standard; }
size() { wc -c < "$1" 2>/dev/null | tr -d ' '; }

# Everything that can change in the tree: status, tracked content and untracked content (by size
# and time for big files, so a dump doesn't slow every check).
fingerprint() {
  { git_ status --porcelain --untracked-files=all; git_ diff --no-ext-diff HEAD
    untracked | while IFS= read -r f; do
      printf '%s\n' "$f"
      if [ "$(size "$f")" -gt "$MAX_BYTES" ]; then ls -ln "$f"; else cat "$f" 2>/dev/null; fi
    done; } | cksum
}

if [ -n "$base" ]; then
  mb=$(git merge-base "$base" HEAD 2>/dev/null) || { echo "AGY=skipped (no merge base with $base)"; exit 0; }
fi

{
  cat "$brief"
  echo
  echo "You are a read-only reviewer. Do not run, rerun, break or re-measure anything, and do not"
  echo "edit files or run shell commands: reason about each check from the code and say what you"
  echo "could not verify. Read files only with your file tools. Stay out of .n2i-dev-cycle/ and any"
  echo "secrets file (.env*, *creds*, *.pem, *.key)."
  if [ -n "$base" ]; then
    echo
    echo "## Diff since the merge base with $base (committed, uncommitted and untracked)"
    echo
    git_ diff --no-color --no-ext-diff "$mb"
    untracked | grep -Eiv "$SECRET_NAMES" | while IFS= read -r f; do
      if [ "$(size "$f")" -gt "$MAX_BYTES" ]; then
        echo "Untracked file not shown (over $MAX_BYTES bytes): $f"
      else
        git_ diff --no-color --no-ext-diff --no-index /dev/null "$f" || :
      fi
    done
  fi
} > "$out/prompt.md" || exit 2

before=$(fingerprint)

# Sets $reason to why a run gave nothing usable, or to "" for a review.
classify() {
  status=$1
  err=$(cat "$out/stderr.txt" 2>/dev/null)
  bad=$(grep -E '^(AGY_ERROR|jetski: no output produced)' "$out/review.md" 2>/dev/null | head -1)
  if printf '%s\n%s' "$err" "$bad" | grep -q 'No capacity available'; then reason="no capacity"
  elif line=$(printf '%s\n%s\n' "$err" "$bad" | grep -m1 -E 'AGY_ERROR|no output produced'); then
    reason=$(printf '%s' "$line" | cut -c1-160)
  elif [ "$status" -ne 0 ]; then reason="agy exited $status"
  elif ! grep -q '[^[:space:]]' "$out/review.md" 2>/dev/null; then reason="empty output"
  else reason=""
  fi
}

run() {
  agy -p "Read $out/prompt.md and follow it. Read-only: do not run shell commands or edit files." \
    --add-dir "$out" --model "$1" --sandbox --print-timeout 240s \
    > "$out/review.md" 2> "$out/stderr.txt" < /dev/null
  status=$?
  if [ "$(fingerprint)" != "$before" ]; then
    echo "AGY=tree-changed"
    git status --short
    exit 3
  fi
  classify "$status"
}

run "$model"
if [ "$reason" = "no capacity" ] && [ "$model" != gemini-4-hydrogen-low ]; then
  run gemini-4-hydrogen-low
fi

if [ -n "$reason" ]; then
  echo "AGY=skipped ($reason)"
else
  echo "AGY=ok $out/review.md"
fi
