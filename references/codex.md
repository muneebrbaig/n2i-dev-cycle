# Codex Review

The active session can be Codex, Claude, Qwen or another supported host. Choose native
readers by capability per `references/models.md`. CODEX controls an external Codex CLI
only. Do not launch a CLI inside a Codex session merely to obtain the same perspective.
Use an approved independent native context for a routed role where available.

- `off` (default) disables external Codex.
- `review` enables a code review role.
- `plan+review` enables a plan role on the same risk triggers.

Codex sends the spec, the code and the diff to a third-party model. Set the key only in a repo
whose owner approved that, and record who approved it in the project's own notes. The same risk
route and exemptions apply to all providers.

## Preflight and Failures

Before the first run in a session:

```bash
codex login status
```

Check the approved account. If unavailable, honor CODEX_FALLBACK. Default `wait`
pauses for a required unavailable capability. Legacy `opus` permits that specific
fallback only where available and approved. Never infer permission for another
provider. Use `references/review-budget.md` for one documented transport retry without a report.

## Running Codex

Write the prompt to the session scratchpad and give the literal absolute path, never a
variable, and never a path inside the repo. The review-gate hook reads that file. Run it from the
repo root (or the worktree):

```bash
codex exec -s read-only --skip-git-repo-check -o /abs/scratchpad/codex-out-<n>.md - < /abs/scratchpad/codex-prompt-<n>.md
```

Every prompt says: read-only (no edits, commits, pushes, network or database access); findings
ranked by severity with `file:line` and a concrete failure scenario; verify by reading the code.
Codex can't run anything in that sandbox. Before you believe a numerical, performance or
determinism finding, run it yourself.

## Plan and code review

Follow the review freeze and blocker rules in `references/findings.md`.
Reserve one role through the shared budget. For a routed plan challenge feasibility
and missing edge cases independently. For code use `references/prepush-prompt.md`.
Cover execution paths, tests, state, cancellation, retry, environment, boundaries and
resource costs. A sole reviewer also covers contract, domain and compatibility.
Open with `Production-critical:`. All readers inspect the same frozen inputs in
parallel without the ledger, prior findings or author conclusions.

For fixes use only the assigned delta, original failure IDs and direct regressions.
Verify every fix independently. REVIEW_ROUNDS_MAX never grants additional dispatches.
No routine final gate, separate blind read or referee. A distinct uncovered risk
requires a scoped decision. Never reset the count on resume.
