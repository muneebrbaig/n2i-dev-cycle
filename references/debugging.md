# Systematic Debugging

Read in Phase 7 (feedback) and Phase 8 (CI failures).

These are internal steps of the debugging technique — not the skill's numbered
phases. It is loaded from the skill's Feedback and Ship phases.

## Contents

- The Iron Law
- Step 1 — Root Cause
- Step 2 — Pattern
- Step 3 — Hypothesis
- Step 4 — Fix
- Step 5 — Sweep and Propagate
- Parallel Dispatch
- Phase 7 orchestration (Feedback Loop)
- Common Mistakes to Avoid

## The Iron Law

```
NO FIX WITHOUT ROOT-CAUSE INVESTIGATION FIRST
```

Symptom fixes are failure. If you haven't done Step 1 below, you can't propose a
fix.

## Step 1 — Root Cause

1. **Read the error fully** — stack trace, line numbers, error codes. It often
   contains the answer.
2. **Reproduce reliably** — exact steps, every time? Not reproducible → gather
   data, don't guess.
3. **Check recent changes** — `git diff`, recent commits, new deps, config.
4. **Instrument component boundaries** — for a multi-layer path (CI → build →
   sign, controller → service → repo → DB, frontend → API → handler), log what
   enters and exits each boundary, run once, and see *which* boundary breaks
   before touching any one component.
5. **Trace data flow backward** — where does the bad value originate? What passed
   it in? Keep going up until you reach the source. Fix at the source.

## Step 2 — Pattern

Find similar working code in the same repo. Read any reference implementation
completely — every line, not a skim. List every difference between working and
broken, however small.

## Step 3 — Hypothesis

State one hypothesis: "X is the root cause because Y." Test it with the smallest
possible change, one variable at a time. Didn't work → new hypothesis, don't
stack fixes. Don't know → say so, research more.

## Step 4 — Fix

1. Failing test that reproduces the bug first (see `tdd.md`).
2. One fix, addressing the root cause. No bundled refactoring.
3. Re-run the focused test. Validate the consolidated batch once.
4. Stop at the first cascade or after three unsuccessful hypotheses, whichever comes first.
   If a repair changes another default, expands behavior, requires a compensating patch,
   reopens a verified ID or causes a new blocker, use `cycle.py stop` immediately.
   Compare a smaller correction, simplification and rollback of only your own change.
   Keep the failing regression test and preserve unrelated work. Explain the impact
   and wait for a specific decision. No automatic fix after a failed verification.

## Step 5 — Sweep and Propagate

A fixed bug usually has siblings and downstream copies. Before reporting done:

1. **Sweep for the same class** — grep the repo, sibling repos and skills, templates,
   scripts, and docs and tests that describe the old behavior. Run the failing repro
   or a check for the pattern against each hit. Report what you found, even if nothing.
2. **Check propagation** — if the code is copied, bundled, or pinned elsewhere
   (submodule pointer, template copied into projects, installed copy), name what must
   be updated and who has to act. Not done until that is covered.

## Parallel Dispatch

When there are **2+ genuinely independent failures** — different subsystems,
unrelated test files, separate CI jobs with different root causes — dispatch one
`Agent` per failure domain in a single message so they run concurrently.

Use `n2i-ci-triage` or a native equivalent for independent log investigation.
Give each reader one domain, the errors and failing names. Ask for the root cause
and a proposed fix. Preserve timeouts and assertions.

Parallel agents share one working tree, so they read CI logs and code only; tell
each agent not to build or run tests locally. Reproduce in the main agent.

Do **not** parallel-dispatch when failures might share a cause (fixing one could
fix the rest — investigate together first) or when you don't yet know what's
broken.

On return: read each root cause, check the proposed fixes don't overlap, apply
each one test-first, then validate the batch once under Phase 5.

## Phase 7 orchestration (Feedback Loop)

Read the matching ledger and `git log --oneline -10` before edits. Resume the first
incomplete phase. Import feedback under the original IDs. After each fix append
`Phase 7: <what was fixed> (RED → GREEN)`. Feedback never restarts discovery.

Apply the review freeze in `references/findings.md` before dispatch. Run these steps only for
blockers and fixes the user selected. For decisions alone, return to the Phase 5 gate.

1. **Root cause first** (Step 1) — read the error, reproduce, check recent
   changes, instrument boundaries on a multi-layer path, trace the bad value back.
2. **Failing repro test** (`tdd.md`), then **one fix** at the root cause — no
   bundled refactoring.
3. Run focused checks per root cause, then the shared Phase 5 gate once per batch.
4. **Sweep and propagate** (Step 5) — same class of bug elsewhere, and how the fix
   reaches users of any copy or pinned version.
5. **Report** what changed and what the sweep found; append a ledger line.

The cascade and independent verification stops take precedence over retry limits.

**Independent findings** (different subsystems, unrelated) → Parallel Dispatch
above. Not for findings that might share a cause.

Starting a new session with `"fix: [details]"`:
- Read `.n2i-dev-cycle/progress.md` and recent `git log` — they outrank memory.
- Search memory for prior context on this feature/ticket.
- Resume from the ledger's first incomplete phase.

Continue only for explicitly authorized new work within the same budget.

## Common Mistakes to Avoid

- Proposing a fix before tracing data flow.
- "Quick fix now, investigate later" — the first fix sets the pattern.
- Multiple changes at once — you can't tell which one worked.
- Adapting a reference pattern from a skim instead of reading it fully.
- Fix #4 after three failures instead of questioning the design.
- Parallel-dispatching related failures.
