# Antigravity Second Opinion

Read at Phase 3 and Phase 5 when config sets `AGY` to `review` or `plan+review`. The Antigravity
CLI (`agy`) runs Gemini, a third model family. It adds one read-only review on top of the usual
ones and replaces none of them: `n2i-prepush-reviewer` (or Codex, with `CODEX` set) still runs
every round, and the review-gate hook doesn't count an `agy` run.

## Contents

- When It Runs
- Running agy
- Failures
- Triage
- Red Flags — Stop

## When It Runs

- `AGY=off` or unset (the default): nothing here applies.
- `AGY=review`: one run on the full diff in Phase 5, once the review rounds are clean.
  - `CODEX` off: after the last `n2i-prepush-reviewer` round, before Phase 6.
  - `CODEX` on: after the Codex rounds and before the final `n2i-prepush-reviewer` gate, so the
    gate still sees the full diff last. The Independent Read (`codex.md`) comes after the gate.
  - Phase 5 written as `review skipped`: `agy` is skipped too, as `Phase 5: agy skipped (review skipped)`.
- `AGY=plan+review`: also one run on the Phase 3 plan, after the plan review (`doubt.md` or
  Codex) and before the plan goes to the user.

`agy` sends the spec, the code and the diff to Google. On the free tier Google may use them to
train its models. Set the key only in a repo whose owner approved that, and record who approved it
in the project's own notes. The free tier has a small weekly quota, so the skill runs `agy` at most
once per phase, never per fix round.

## Running agy

Write a brief to a new folder in the session scratchpad, `/abs/scratchpad/agy-<n>/`, never inside
the repo. The script gives `agy` that folder and nothing else from the scratchpad, so earlier Codex
reports stay out of its reach.

- **Plan brief:** the plan and its contract, extracted as `doubt.md` says, without your reasoning.
  Ask for gaps, wrong assumptions and missing edge cases.
- **Diff brief:** build it from `references/prepush-prompt.md` with `{round}` = `agy, full diff`.
  Don't paste the diff: the script adds it. Give it never the ledger or earlier findings.

Every brief asks for findings ranked Critical, Required, Optional or Nit, each with `file:line`
and a concrete failure scenario. Run the skill's script from the repo root (or the worktree), with
the Bash tool's `timeout` set to 600000:

```bash
sh ~/.claude/skills/n2i-dev-cycle/scripts/agy-review.sh /abs/scratchpad/agy-<n>/brief.md /abs/scratchpad/agy-<n> \
  --diff <base-branch> --model <AGY_MODEL>
```

Use `.claude/skills/n2i-dev-cycle/scripts/agy-review.sh` where the skill is installed per project.
Leave out `--diff` for the plan. The script:
- returns `AGY=skipped (agy not installed)` when the CLI is missing;
- adds everything since the merge base with the base branch to the prompt: committed, uncommitted
  and untracked work, the same scope as the pre-push review, from the repo root wherever it runs.
  Untracked files whose names look like secrets (`.env*`, `*secret*`, `*creds*`, `*token*`,
  `*.pem`, `*.key`, `id_rsa`) are never sent, and files over 100 KB are named, not pasted;
- adds a read-only override, because the standing checks ask a reviewer to run, break and
  re-measure, and a headless `agy` that tries a command prints nothing;
- runs `agy` read-only (`--sandbox`, never `--dangerously-skip-permissions` or `--mode plan`,
  which waits for an approval print mode can't give), with at most two runs of 240 s each;
- fingerprints the working tree (status, tracked and untracked content) before and after.

It prints one line: `AGY=ok <folder>/review.md`, `AGY=skipped (<reason>)` (exit 0, including an
unknown base branch), or `AGY=tree-changed` (exit 3). On `tree-changed`, stop and show the user the
change before anything else. Exit 2 with a `usage:` or `agy-review.sh:` line means the command
itself was wrong (no brief, not a repo): fix it and run again. That rerun isn't a second run, since
`agy` never started.

## Failures

The script reports `skipped` when the CLI is missing, a run exits non-zero, prints nothing, prints
`AGY_ERROR` or `no output produced`, or times out. After `No capacity available` (HTTP 503) it
retries once on `gemini-4-hydrogen-low`; that retry is part of the same run. When `agy` is skipped,
say so in one line, write `Phase <n>: agy skipped (<reason>)` to the ledger, and carry on. Never
stop to ask and never spend an Opus run in its place: the reviews it sits on top of already ran.

## Triage

Check each finding against the code, as with any review. A finding none of the earlier reviews
raised gets the most care. Fix Critical and Required items test-first. With `CODEX` off, one
`n2i-prepush-reviewer` delta round follows (Phase 5 step 3). With `CODEX` on, the final
full-diff gate that comes next covers the fixes, so no extra round runs. Neither counts toward
`REVIEW_ROUNDS_MAX`, and `agy` never reviews its own fixes. Ledger line:
`Phase 5: agy second opinion (<n> findings, <n> Critical/Required fixed)`, and for the plan
`Phase 3: agy plan review — <n> actionable, <n> trade-off, <n> noise`. The Phase 6 `Review:` line
names it.

## Red Flags — Stop

- An `agy` run in a repo whose config doesn't set `AGY`
- A brief or report written inside the repo
- `AGY=tree-changed`
- An `agy` finding believed without reading the code
- An `agy` run counted as the Phase 5 review, or a second script run in the same phase (the
  capacity retry inside one run doesn't count)
