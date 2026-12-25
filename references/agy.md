# Antigravity Second Opinion

AGY is an optional external opinion within a shared stage. It cannot substitute for
mandatory roles. Keep the same reservation across a capacity retry.

## Contents

- When It Runs
- Running agy
- Failures
- Triage
- Red Flags — Stop

## When It Runs

- `AGY=off` or unset (the default): nothing here applies.
- `AGY=review` adds one parallel opinion to routed code discovery.
- `AGY=plan+review` also adds one to routed plans. No opinion on skipped stages.
- Reserve the opinion role and append `# Cycle-Review: <token>` to the shell command.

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

Every brief asks for findings ranked Critical, Required, Optional, Nit or FYI, each with `file:line`
and a concrete failure scenario, and opens its report with `Production-critical:` (that standing check
in `prepush-prompt.md`). Run the skill's script from the repo root (or the worktree), with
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
- reinforces the read-only boundary in the common brief;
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
consume another slot. Record a skipped opinion with a reason in its report event.
A changed candidate stops work. Recover the incident before dispatch.

## Triage

Consolidate with the other reports before any fix. Apply the review freeze and
blocker rules in `references/findings.md`. AGY never verifies its own findings.
Use the shared independent delta for all authorized fixes. No extra review.

## Red Flags — Stop

- An `agy` run in a repo whose config doesn't set `AGY`
- A brief or report written inside the repo
- `AGY=tree-changed`
- An `agy` finding believed without reading the code
- An `agy` run counted as the Phase 5 review, or a second script run in the same phase (the
  capacity retry inside one run doesn't count)
