# Build Loop — Implement → Validate → Handover

Read only the current phase below after plan approval. Discussion and planning
stop before this file. Load `references/tdd.md` for implementation and fixes,
and `references/verification.md` for validation and completion claims.

## Contents

- Phase 4 — Implement
  - Intra-phase checkpoints (scaled by class)
- Phase 5 — Validate
  - Pre-push review
- Phase 6 — Handover
  - What Changed
  - What to Test Locally
  - Known Limitations
  - Compatibility & Docs
  - E2E Coverage
  - Memory

---

## Phase 4 — Implement

**Load `references/tdd.md`.** Business logic is test-first: failing test → run it
→ watch it fail for the right reason → minimal code → green → refactor. Code
written before its test gets deleted and redone from the test. Scaffolding (entity
props, `ModelConfiguration`, DI wire-up, migration DDL) is exempt — but the
service/controller/component tests that follow must fail if the scaffold is wrong.

Execute the approved plan following the `references/` standards loaded in Phase 3
(re-read a file if it dropped out of context). Order — each logic step is
RED→GREEN before the next:

1. **Backend entity** + `ModelConfiguration` (scaffold, exempt)
2. **Migration script** (DbUp SQL — scaffold, exempt)
3. **Wire-up** (DI + ModelBuilder — scaffold, exempt)
4. **Service** — test-first per method
5. **Controller** — test-first per endpoint (auth, shape, status)
6. **Frontend models + service**
7. **Frontend components** — test-first where the project tests component behaviour
8. **Route + nav wiring**

**Append a ledger line** after each major
milestone (entity done, service+tests green, frontend done, etc.). For a
test-first unit the ledger line carries the RED proof:
`Phase 4: <unit> — RED <test> failed "<reason>" → GREEN (<commit>)`.

**Noticed but not touching.** Stay inside the approved plan. When you spot something
outside it (a bug, a smell, pre-existing dead code, a missing test elsewhere), don't
fix it. Add one line to the ledger — `Phase 4: noticed — <file:line> <issue>` — and
carry it into the Phase 6 handover under Known Limitations. Phase 9 reads these lines.

If something goes sideways mid-implementation — STOP, reassess, inform user, re-plan if needed. Don't push through blindly.

### Intra-phase checkpoints (scaled by class)

Record milestones without requiring a reply. Honor requested checkpoints.
Pause for material deviations and before applying migrations or irreversible changes.
Reassess new production risks and agree on any scope change. Avoid per-unit reviews.
Map touched E2E flows now. Repair stale specs and add missing meaningful coverage
test-first. A minor E2E exemption requires explicit user approval in the plan. Prepare migration status updates
and other tracked artifacts before final validation.

---

## Phase 5 — Validate

Load `references/verification.md`. Use `cycle.py run` for each planned build, lint,
format, full suite and affected E2E check. Inspect command exits and failure counts.
Prefer configured BACKEND_VALIDATE_CMD, FRONTEND_VALIDATE_CMD and E2E_CMD.
Read config as data. Never source or eval it. Resolve legacy command strings into
literal `argv` and repo-relative `cwd` before registering checks. For example,
`cd "$FRONTEND" && pnpm lint && pnpm test` means two ordered commands in the
detected frontend directory. Substitute the actual directory for `$FRONTEND` and
the solution path for `$SLN` or `${SLN}`. Keep paths with spaces as one argument.
Stop on the first failure. Do not expand arbitrary environment variables or execute
shell substitutions. Resolve unsupported shell constructs with the user if needed.

Defaults when applicable, using the actual detected paths on every call:

- Backend: `dotnet format "$SLN" --verify-no-changes`, `dotnet build "$SLN" -v minimal`,
  `dotnet test "$SLN" -v minimal`.
- Frontend: in `$FRONTEND`, run the project's lint script if present, `npm run build`
  and `npm test -- --watch=false`. Use the repo's nonwatch equivalent on other stacks.

Choose the quietest reporter that preserves exit status and failure count, even
when a trimming hook is absent. Retain the full log in ignored local state. On
success return the command, exit status, totals and log reference. On failure
include failing cases and their first relevant trace. Never pipe away the exit
status, hide diagnostics or rerun just to shorten output.

Use only a confirmed development database or a fresh throwaway database.
Refuse production and unknown targets. Confirm the target before any E2E run.
Use `n2i-unit-runner` or `n2i-e2e-runner` for verbose logs with exact registered
commands and DB target. Keep results concise. Check exit codes, totals and expected
specs. A summary alone is insufficient. Root-cause failures, never retry to obtain a pass.
Reuse results only for unchanged inputs. A blocked required check prevents readiness.

### Pre-push review

Before freeze, count the actual full diff, including staged, unstaged and untracked
changes. Above roughly 400 changed lines, reassess whether to split it. Ask once
if the size creates a new choice. Honor an existing decision for the same scope.

Read `references/diff-review.md`. Run `n2i-diff-scanner` on the complete diff
including untracked files and approved sibling contracts. The author owns mutation
spot-checks, environment runs and measurements. A test that cannot go red needs
the same controlled break before and after correction. Restore the candidate exactly.
The author must remeasure every number in every changed claim, including fixes,
using the exact named inputs and code path. Supply results to read-only reviewers.
Check every reader of a shared default. Report pre-existing issues without editing them.

Record scan evidence, then freeze the candidate. Follow `references/review-budget.md`
for reservations and approvals. Apply `references/models.md` when selecting readers. Use
`references/prepush-prompt.md`. No automatic extra full review, nested skill,
dispute referee or permission question for an already approved role.

Apply the Phase 5 exit gate and review freeze in the active manifest. When there
are findings, use the blocker rules in `references/findings.md`. Freeze one batch
and require one independent verification covering its IDs and direct regressions
through affected consumers. A skip never verifies a fix. Stop on a cascade or
incomplete mandatory or selected fix, even with remaining budget.

After testing authorized fixes re-run the `diff-review.md` checks on the fixes.
Require a verdict per ID. A docs-only exemption applies only to unrelated prose
changing no claim or number. Confirm the reviewed base, complete diff and consumer
coverage. Preserve earlier dispositions. Before readiness run from each active root
`python3 <skill-dir>/hooks/review-gate.py --check-findings .n2i-dev-cycle/progress.md`
and `python3 <skill-dir>/hooks/cycle.py ready`. Use `Review: blocked` to report a stop.
For a split ticket list outstanding PR obligations separately from deferrals.
Follow `references/review-budget.md` to record explicit evidence and seal the PR.

---

## Phase 6 — Handover

Start every handover with the review outcome. Include all applicable sections below.

### Review
- Start with `Review:`, then `Production-critical:` with the finding IDs, or `none` and what the
  reviews traced. List every deferred Required with source, due point, impact and
  ticket. Summarize advisory IDs once. Link evidence and report limitations.
- One line each: final validate run, `diff-review.md` scan, mutation spot-check, pre-push
  review. Say `run` with the finding counts, or `skipped` with the class and reason. This is
  the proof that the Phase 5 exit gate in `SKILL.md` was passed; leave it out and the
  handover is incomplete.

### What Changed
- Files created/modified (grouped by concern)
- Migration scripts added

### What to Test Locally
- Specific flows to verify (step-by-step)
- Edge cases to check
- Mobile/responsive checks if UI was touched

### Known Limitations
- Anything deferred or out of scope
- Every `Phase 4: noticed` ledger line, with `file:line`
- Pre-existing dead code found by `diff-review.md`, awaiting the user's call
- Dependencies on other work

### Compatibility & Docs
- A changed public contract (API shape, event, config key): who breaks, and the
  backward-compatible path or the migration for callers.
- Each migration script's rollback path: the forward-fix script, or why none is needed.
- Docs touched or needing a change, written for the current state, not as a change history.
- Say "none" for each that doesn't apply; do not leave the section out.

### E2E Coverage
Report the affected specs and observed results from validation. State any approved
exemption or unavailable coverage. Never edit the candidate during handover.

### Memory
- Record handover observation with key details for cross-session continuity
