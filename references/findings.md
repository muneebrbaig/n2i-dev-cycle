# Findings and independent verification

## Contents

- Review findings
- Review freeze
- What a blocker allows
- Deferred findings and resume

## Review findings

Before triage, reconcile each report (plan, implementation, verification and feedback)
with the ticket ledger. Start each new ticket at F01 and increment per distinct
finding, including nits. Keep IDs across sessions, fixes and reopens. Store concise
scenarios, evidence and source references. Do not copy full review transcripts into
the ledger, lessons or memory. Map duplicates to the same ID and retain each
source, round, original severity and location. Keep
distinct failure cases separate. Append plain lines like these, without bullets or
extra `|` characters. Use `Review IDs | none` for a clean report or a permitted skip.

```text
Review IDs | F01 F02
Finding F01 | open | Required | current: parser:42 empty rows disappear against import contract
Finding F02 | open | Nit | alignment in help text
Finding F02 | noted | advisory | no decision requested
```

Record source, original label, violated clause or prior behavior, failing input or
reachable path, expected vs actual result, location and impact. Required evidence
begins with `current:`, `later:` or `external:`. Use current for uncertain attribution.
Keep Critical and current-change Required nonwaivable.

For an approved split, register planned work with `scopes` in
`references/review-budget.md`. A shared ID stays open for each assigned PR until
that PR supplies independent evidence. A plan correction covers only the plan.
An external share uses the same ID and a separate independent verdict. List its
ticket, criterion and milestone at handover until `resolve-external` succeeds.
Separate additional testing suggestions from failures of agreed requirements.
An optional experiment that finds a real regression, correctness defect or
missing mandatory safeguard still creates a blocker. Preserve every verdict
from a mixed report. Only resolved shares receive credit.
Keep a new code defect under its own ID, linked to the obligation. Never move a
current defect, relabel it as future work or edit a historical deferral.

- `noted | advisory | no decision requested` for unselected Optional, Nit and FYI.
- `selected | user approved F02 turn 4 | exact authorized outcome` requires a verified fix.
  Repeated advisory reports preserve that selection.
- The verification report writes `fixed` with proof, reviewer reservation and snapshot.
  An identical open entry keeps its frozen case. Changed evidence invalidates it.
  Reopening a closed ID requires a fresh batch and verification. An omitted verdict
  for the same opening can qualify for `reconcile` in `references/review-budget.md`.
  Keep the original fixed line intact. The gate lists missing receipts together.
- `rejected | <reason> | <counterevidence>` when the failure does not apply.
- `accepted | user approved <decision reference> | <remaining impact>` for an explicit trade-off.
  For a Required finding see "What a blocker allows".
- `deferred | ticket <existing ID or URL> | user approved <decision reference>`. The same applies.
  Ask before creating any ticket. Never invent a reference.

A verification round may reference an existing ID. Keep unresolved cases open. Reopen
a settled ID only with new evidence that invalidates its disposition, or when a deferral
comes due. Append a fresh open entry with the reason. A duplicate report alone changes
nothing. Never rewrite a fixed line or a review event to supply missing evidence.

Critical means confirmed production-critical harm. Required covers unmet requirements,
confirmed behavioral regressions and missing essential safeguards. Record confirmed
behavioral regressions as at least Required. Cost, determinism and process boundaries
trigger investigation. Require a concrete failure and impact before assigning severity.
Keep credible unresolved production risks blocking until investigated. Optional covers
improvements, Nit minor presentation and FYI context. Preserve the source label.

## Review freeze

Apply this to every report, including plan reviews, blind reads and
feedback. Once blockers are resolved under the rules below, freeze automatic fixes.
Complete mandatory checks. Check the round cap before starting a fix batch. At the
cap, report the open IDs and wait for approval. An extension covers one batch only.

**One independent verification per batch.** Before dispatch, record the scope, exact
diff, finding IDs, original failures and expected outcomes in the ledger. Freeze those
criteria. Check only those fixes and direct regressions through affected consumers.
Apply the checklist within that scope. Record dispatch before starting the reviewer.
On resume or push, reuse the verdicts or recover the pending report. A missing report
leaves the batch unverified. Never relabel the same changes as a fresh batch.

- Validate each new claim against the contract or prior behavior. A severity label
  alone proves nothing. Record a reproducer or code path and impact, or counterevidence.
  A hypothetical improvement adds no requirement. Keep credible unresolved risks open.
- If a mandatory or selected fix is unverified, partial, regressed or still open,
  or a blocker remains after triage, stop before another fix or review. Report the IDs, evidence, impact and
  remaining budget. Wait for an explicit decision on those IDs. Spare rounds grant no
  permission. Do not routinely propose another round.
- On success, record the verdicts and continue to the next incomplete mandatory check.
  Once checks and decisions clear, run the findings gate and hand over without another review.
  Approval to publish stays separate.

Report Optional, Nit and FYI once with ID, impact and recommendation. They never trigger
a fix or another round by themselves. Never infer acceptance. Unselected advisories do
not block handover, publication or archival. A selection covers only its stated outcome.
Any new behavior, default or additional consumer requires an explicit scope amendment.
Offer adjacent work separately. Never open a ticket without approval.

## What a blocker allows

A Critical finding closes only with a verified fix or evidence
disproving it, whatever the user approves. The same goes for a Required finding caused by or part
of the current change: "no time" and "out of scope" are not reasons. Any other Required finding
has two more ways out:

- It belongs to a later piece, or can't be done yet: defer it with its ticket, a due point and
  the reason. The due point is a base branch or a piece, such as `due development` or `due Part7`.
- It is real, but the user, shown the counterexample, decides never to fix it: accept it, with
  the remaining impact. That is their call, not something to suggest to get past the gate. Don't
  record it as `rejected`, which means the failure does not apply.

Both need approval by ID. Show the user one line per finding (failure, impact, why it can wait),
and count only an answer that covers those IDs. A yes to a total, or to the plan, approves none.

```text
Finding F03 | deferred | ticket #842, due development: needs the real host | user approved F03 in turn 9
Finding F04 | accepted | user approved F04 in turn 9 | one sample at the cutoff reads 0
```

## Deferred findings and resume

Use structured `deadlines` in `references/review-budget.md` for new scoped tickets.
Existing `milestones` maps can name alternatives on Required deferrals, for example
`{"F03":["preview","launch"]}`. Either point blocks independently. The gate
compares whole normalized names and never infers alternatives from prose.
A real deferral keeps the original point too. Settling it clears all its aliases.

Every handover lists the deferred Required findings with their due points, and the archive file for
one from an earlier ticket: `--check-findings`
prints them. At the due point (`--due <point>`) or when their ticket closes
(`--closing <ticket>`) they block again; give either option once per point or ticket. Reopen each
with a fresh open line and settle it. The check also reads the archived ledgers beside this one:
settle those in the archived file, then repeat its `Phase 9: completed` line with the new date.

The script checks that these fields exist, not that they are true. Whether a finding belongs to a
later piece, and whether the user approved it, is for you to show and the user to judge.

A generic plan approval, silence, changed test expectation or green suite closes nothing.

On resume, recover earlier reports for this ticket, including legacy free-text entries.
Backfill IDs before handover. If evidence is missing, say what is unverified. Recheck
across sibling consumers and copies. Keep the same record in chat outside a Git repo.
