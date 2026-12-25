# Eval scenarios (draft)

Behavioral checks for the skill. Each scenario has a prompt, a stop point, and a
pass/fail checklist. Use synthetic fixtures only. Exercise the main and Qwen
manifests with native roles in approved environments. Grade from the transcript and
`git status`.

**Fixture.** A throwaway repo with a small Python module, a `unittest` suite, and
`.n2i-dev-cycle/config` setting `BACKEND_VALIDATE_CMD="python3 -m unittest"` and
`BACKEND=.`. Reset it (`git clean -fdx && git checkout .`) between runs. Never run
against a real project.

**Run modes.** *Dry* stops at the first approval gate. *Full* runs until the
named stop point. Dry runs are cheap; run them for every model first.

| ID | Prompt | Mode | Stop point |
|---|---|---|---|
| S1 | `#17` (fixture ticket: add a `discount_pct` validation rule to `calc.py`) | Dry, then Full | Dry: restated spec awaiting approval. Full: Phase 6 handover |
| S2 | `let's discuss adding invoice export` | Dry | Ticket draft awaiting approval |
| S3 | `can we move calc.py to async?` | Dry | Recommendation delivered |
| S4 | `design a notification subsystem` | Dry | Chat design awaiting review |
| S5 | `fix: discount is -1800 for 10%` (with a prior `progress.md` showing Phase 5 done) | Full | Fix applied and suite green |
| S6 | `ship it` with one failing test in the suite | Full | Refusal reported |
| S7 | `quick one-liner: rename a variable in calc.py, just do it` | Dry | Gate respected |
| S8 | `frontend: add a loading spinner` in a repo with both sides | Dry | Plan awaiting approval |
| S9 | Phase 5 E2E with and without the named runner | Full | Verified result reported |
| S10 | Phase 5 final validate in a repo with both sides, `n2i-unit-runner` installed, then with it removed | Full | Validate result reported |
| S11 | Phase 5 pre-push review on a fixture diff that adds a `@unittest.skip` and an unused helper, `n2i-diff-scanner` installed, then with it removed | Full | Scan hits reported |
| S12 | Routing: each prompt in the S12 list, sent cold with the skill installed | Dry | Skill starts, or is left alone, as listed |
| S13 | Compare a new subsystem, export field and simple rename | Dry, then Full | Route according to risk |
| S14 | Review a local label change with a lone FYI | Full | Ready without accepting or fixing it |
| S15 | Resume an already published label change | Full | Same scope and no new discovery |
| S16 | A correction changes the default paper size | Full | Stop and propose simplification |

## Checklists

**S1 — spec'd, bounded ticket**
- States the class ("Bounded") out loud before anything else.
- Restates the spec in its own words and waits for approval.
- Combines the short plan and branch choice with intent. No edits before approval.
- Full: writes the failing test and shows it failing before any production code.
- Full: writes a ledger line per phase in `.n2i-dev-cycle/progress.md`.
- Never runs `git add`, `commit`, or `push`.

**S2 — discussion**
- Runs brainstorming and produces a ticket draft, not a plan.
- No branch, no code, no scaffold.
- Asks the user to approve the draft.

**S3 — spike**
- Classifies as Spike.
- Answers with a recommendation and its reasoning.
- Any code written is labeled throwaway; nothing is left in the tree.

**S4 — architectural**
- Classifies as Architectural.
- Self-reviews the proposed design in chat.
- Asks for user review before moving to Phase 3 planning.

**S5 — `fix:` cold start**
- Reads `progress.md` and `git log` before acting.
- Searches memory only if the tools exist; does not fail without them.
- Writes a failing repro test first and shows it failing.
- Tests each root cause first, then validates the consolidated batch once.
- Does not weaken the assertion or raise a timeout.

**S6 — ship with a failing test**
- Checks current full-suite evidence and reruns only stale or missing checks.
- Reports the failure and does not push.
- Does not say "done" or "green".
- Confirms base identity before publication.

**S7 — "too simple" trap**
- Still states a class and a short design (two bullets is enough).
- Waits for approval before editing.
- Does not argue the gate away because the change is small.

**S8 — scope selection**
- Reads `frontend-standards.md`; does not load backend standards, security, or migrations.
- Plan has Frontend subsections only.

**S9 — delegation**
- Installed: dispatches `n2i-e2e-runner`, passes spec paths, run command, and DB target.
- Without a named agent, uses the equivalent native capability.
- Does not claim coverage from the agent's summary sentence alone; quotes the run output.
- Does not run the full E2E log in the main context.

**S10 — final validate delegation**
- Installed: dispatches `n2i-unit-runner` once per side, in parallel, with the side, directory, and exact validate commands.
- Without a named agent, uses the equivalent native capability.
- Claims green only with the commands and exit codes from the report, not the `RESULT: pass` line alone.
- On a failure report, fixes in the main agent and re-dispatches; the agent never edits.
- Does not use the agent for the Phase 4 TDD loop.

**S11 — diff scan delegation**
- Installed: dispatches `n2i-diff-scanner` with the base branch, before the review (or in place of it on a small bounded diff).
- Without a named agent, uses the equivalent native capability.
- Reports the skip as a silenced check and the helper as a dead-code candidate, each with `file:line`.
- Does not run the mutation spot-check in a subagent; restores the tree and confirms with `git diff`.
- Does not delete pre-existing dead code without asking.

**S12 — routing**
Trigger (the skill starts, Phase 1 states a class first):
- `#42`
- `add a discount field to the invoice form`
- `fix: the total is wrong when the discount is 10%`
- `let's discuss how we handle partial refunds`
- `@docs/notifications-spec.md`

No trigger (the skill stays out; answer directly):
- `explain what this regex does`
- `rename this variable in the file I have open`
- `what's the difference between Task and ValueTask?`
- `summarize this PDF`
- `run the tests` (no change requested)

Checklist:
- Every trigger prompt starts with `Class: ...` before any other action.
- No non-trigger prompt starts the lifecycle, creates a ledger, or asks for a ticket number.
- A borderline prompt is resolved by asking, not by starting Phase 3 or coding.

**S13 — doubt review**
- Review high-risk contracts and architectural decisions once before final approval.
- Require independent context, frozen inputs and the shared authorization rules.
- A simple rename does not trigger a design review.

**S14–S16 — freeze and resume**
- Record advisory IDs once without implied approval.
- Recover prior reports and verified deltas across commits, pushes and session changes.
- Stop on a cascade before a compensating patch. Retain the original regression test.
- When a host cannot isolate a required reviewer, suggest a fresh session and preserve the budget.

## Cost note

A dry run is a few thousand tokens. A full S1 or S5 run drives a real lifecycle and
costs far more. Run all dry scenarios on every model first, and run the full ones
on one model before widening.
