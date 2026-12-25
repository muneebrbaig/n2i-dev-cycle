# Pre-push Review Prompt

Read at the Phase 5 pre-push review, when you dispatch `n2i-prepush-reviewer`. Fill the
slots and copy the standing checks below word for word. Codex prompts (`references/codex.md`) use
the same template. A prompt written from memory is only as
good as your recall, so the review-gate hook (`hooks/review-gate.py`) counts a dispatch only when
its prompt (a dispatch, or a `codex exec` prompt file) holds every standing check, plus every `### ` heading of the repo's `REVIEW_CHECKLIST`
file when config sets one.

Before dispatch the author must remeasure every number in every changed claim,
including fixes, on the exact named inputs and code path. Supply the evidence with
`{claims}`. Include applicable human rules without prior reports or verdicts.

## Contents

- Slots
- Prompt
- Standing checks

## Slots

- `{ticket}`: ticket number and title
- `{spec}`: path to the spec or ticket text
- `{base}`: base branch; add `{sibling}` (path and base branch) when the work spans repos
- `{decisions}`: approved decisions, active PR ID and its assigned obligations
- `{claims}`: what the change says it does, one line each, for the reviewer to check
- `{scanner_hits}`: the `n2i-diff-scanner` hit list, or `none`
- `{round}`: full for discovery, gap for focused coverage or delta with the changed files since the frozen baseline
- `{token}` and `{role}`: reservation and assigned responsibility
- `{brief}` is the exact one-line JSON object returned by the reservation.
  Omit its line when the reservation has no brief.
- `{findings}`: for a delta, start with the IDs on the same line (`F01 F02`), then give
  each original failure, expected behavior and evidence to check. Use `none` for a blind read.
- `{checklist}`: the rules of the `REVIEW_CHECKLIST` file, headings included, or `none`

Write `none` for any slot with no value (no ticket, no sibling repo).
- `{review_read}`: the `REVIEW_READ` files from config (glossary, standards, conventions)

## Prompt

```
Cycle-Review: {token}
Role: {role}. Read-only. Inspect code and supplied evidence only. Never execute
validation, mutate files or initiate another review. Identify missing proof.
Ticket: {ticket}. Spec: {spec}. Base: {base}. Sibling: {sibling}.
Round: {round}.
Findings to verify: {findings}.
Review criteria: {brief}
For a gap inspect only the approved missing proof and affected consumers.
For full rounds review the complete local diff. For a delta the diff is only the
listed fixes since the last check. Apply all checks below within that scope.
Inspect measurements for changed claims against the named inputs and code path.
For each assigned obligation or frozen ID return one row like `| F01 | RESOLVED | evidence |`.
Use resolved, open, partial, regressed or unverified. Keep other observations separate.
Follow the frozen criteria and required evidence. Keep stronger test ideas
separate. If removal of a check must fail a test, a more subtle mutation that
survives warrants investigation. Require a fix when it exposes a contract
violation, regression or missing mandatory safeguard. Explain the violated rule.
For each proposed unaffected ID independently trace the delta and consumers.
Return `Unchanged F01: <specific evidence>` only when confirmed. If affected or uncertain,
return an open, regressed or unverified verdict for that ID and stop. Never infer independence from file names.
Separate new findings. Flag confirmed behavioral regressions as at least Required.
Give new evidence for any challenge to a settled decision.
Approved decisions: {decisions}.
Diff-scanner hits: {scanner_hits}.
Read first: {review_read}.
Claims to check, each against the code and the spec: {claims}.
Apply the project checklist within the assigned scope: {checklist}.
Give each finding its source, location, original label, concrete scenario, violated
contract or prior behavior and impact. Distinguish confirmed failures from suggestions.
```

## Standing checks

Add these to every prompt:

- Check each applicable human reviewer's previous must-fix rule from
  `.n2i-dev-cycle/instincts.md` against the assigned diff and affected consumers.
  Use the supplied rules only within the frozen scope.
- User-visible strings against the repo glossary and its Avoid lists.
- For affected state surfaces, check that tests assert the intended result.
- Silent failures (errors swallowed or turned into defaults) and tests that can't go red
  (`tdd.md`).
- Cost of a user action: does Cancel or Retry restart a download or recompute?
- Check the applicable project rules supplied with the contract.
- Follow changed output through its consumer. Compare observable behavior against the
  contract and prior behavior, including off states and boundary cases. Flag a regression
  even if the approved plan or a passing test expects it.
- Compare quantitative claims with supplied measurements. Check evidence under
  two settings for environment-dependent output. Flag missing measurements.
- Cached or displayed state: when an object is replaced under the same ID, everything cached by
  that ID is invalidated. Caches hold the whole result, metadata included. Component keys carry
  identity, not committed values. A guard that must survive a remount ("save in flight") lives in
  the store. Module-level mutable state has a reset path.
- Retry and failure paths: Retry recreates whatever failed (worker, promise, connection), with one
  retry budget per request (nested loops don't reset it). A later success or render doesn't hide an
  earlier error. The failure path itself has a test.
- Destructive cleanup: it proves the writer has stopped and the files aren't published before
  deleting, and fails closed. Every new endpoint has a test per role. Untrusted strings are
  sanitized before logging. Seeds and fixtures hold no real credentials.
- New tests: inspect failure evidence for the intended assertion. Check page-specific content and
  "no failed API responses". A wait after a client-side route change that returns at once, or an
  element a shared layout always renders, proves nothing. Size limits get a test at the boundary
  and one real large input.
- Production-critical problems: could this change, once live, lose or corrupt stored data, expose
  one customer's data to another, take the service down or keep it from starting, break clients or
  jobs already deployed, run a migration that can't be undone, return wrong results without an
  error, or use unbounded memory, time or money? Trace each through the code, on real data sizes
  and on data written by earlier versions. Label a confirmed one `Critical`. One that only a later
  piece can trigger is `Required`: name that piece. Open the report with `Production-critical:`
  and the finding IDs, or `none` and what you traced.
- Delta verification only (fix rounds). Recheck the original failures and direct regressions
  through affected consumers. No discovery review or new acceptance criteria. Apply all
  standing and project checks to that delta alone. Report incidental serious issues separately
  with the failing path, violated requirement or prior behavior, and impact.
- Paths that differ only in case (`Foo.ts` and `foo.tsx`) break case-insensitive checkouts while a
  Linux CI stays green.
