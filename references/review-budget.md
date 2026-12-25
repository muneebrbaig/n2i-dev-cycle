# Review and validation commands

## Contents

- Shared review budget
- Multiple PRs
- Verification and recovery
- Mixed implementation checks
- Omitted verdicts

## Shared review budget

Run `python3 <skill-dir>/hooks/cycle.py ACTION 'JSON'` from the target Git root.
Use the actual skill directory. The helper locks the existing progress ledger and
appends `Cycle |` events. Never write these events manually. Keep live commands,
sensitive inputs and reports out of examples. Use sanitized evidence. Terminal
commands below show the action and its single JSON argument.

1. **Resume first.** Read the matching ledger and `status`. Reconcile every earlier
   plan, local diff, feedback, published review and verified delta with the actual
   base, complete working tree, pending changes and remote state when available.
   Account for staged, unstaged, untracked and paired consumers. Preserve review IDs
   and prior approvals. A push, rebase, new session, worktree or reviewer never grants
   another read. Use one authoritative ledger per ticket. Transfer and verify
   state before moving machines. Do not run two independent copies of one budget.
   Evidence follows the point where the branch left the
   base, so a fetch that only moves the base keeps it. Merging or rebasing onto the base
   does not. Keep the ticket heading stable. Use `amend` with `approval`, `reason` and
   changed `checks`, `base` or higher `risk` to update scope without a fresh start.
   Finish pending reviews first. If the candidate has changed underneath a reserved
   review, `recover` needs its `token`, specific `approval` and `reason`. The stale
   reservation stays spent. Recovering it never grants a new discovery or verifies a fix.
   Recover each stale parallel reservation. Each approved replacement blind read
   covers one missing role. Check `covers` on the reservation before dispatch.
   After a risk upgrade, cover any changed inputs with an approved focused `gap`
   before reserving newly required roles. Retain earlier reads and spent batches.
2. **Initialize once** after intent approval and before dispatch. Start from a matching
   ticket heading and choose the actual base ref. Example for one Python suite:
   `start '{"scope":"labels","base":"main","risk":"standard","checks":[{"name":"unit","kind":"suite","argv":["python3","-m","unittest"],"environment":"local Python and fixtures"}]}'`.
   Include separate build, lint, full suite and affected E2E entries for each applicable
   side. Kinds are `build`, `lint`, `suite`, `focused` and `e2e`. Only an unfiltered suite
   qualifies as `suite`. Common filter flags invalidate receipts. Inspect wrappers
   and custom runners yourself. Use literal argv and optional repo-relative `cwd`. Include
   versions, DB identity and fixture revision in environment. Use `extra` paths for
   ignored validation inputs. Default coverage is the entire product tree. Declare
   `inputs` only with a complete dependency list including tests, shared code, tools,
   fixtures, lockfiles and config. By default environment changes invalidate results
   except for session metadata, including every `CLAUDE*` variable. Hooks run in their
   own environment, so they compare file content only. Run `ready` from the same shell
   setup as the checks. Use `env_keys` only for a known complete list of
   relevant variables. PATH, HOME, LANG, LC_ALL and TZ always count. Never store secrets. Reconcile changed commands,
   environments, risk and external dependencies before reusing evidence.
3. **Legacy work.** Never replace old history. When importing, also pass `reconciled`
   (evidence of prior coverage), `covered` (completed stages, e.g. ["plan","code"])
   and `spent` (prior code fix batches). Count local and published reads together.
   Import only established facts. A prior covered stage consumes discovery. If history
   is uncertain, recover reports or obtain a specific decision on the uncovered gap
   first. A completed read counts even if the same line records a skipped extra
   read. A skip alone leaves code uncovered even after publication. Pass `covered:[]`
   when no stage was reviewed. A legacy skip cannot verify a fix. For a published
   change with no review status, recover the missing history before importing it.
   Do not invent receipts or approvals.
4. **Plan** where routed. Use `status` to read the required roles. Reserve each
   with `reserve '{"stage":"plan","role":"contract","plan_digest":"<sha256>"}'`.
   Hash the exact UTF-8 plan and contract together once with SHA-256. Supply the same
   lowercase hex digest for all readers. Use the dispatch protocol below. Reserve
   one `verify` role with the corrected plan digest after the plan blocker batch.
   Require approval before implementation.
5. **Validation.** `run '{"name":"unit"}'` executes the registered check or reuses a
   success with matching inputs. Different checks may run in parallel. A second run of
   the same check waits for the first. A check that writes unignored files fails any
   check running beside it, so keep outputs ignored. Inspect output and totals. Use `force:true` for
   uncertain external state. After silenced checks, mutation, dead code and consumer
   scans, record `scan '{"evidence":"<checks, results and justified exemptions>"}'`.
   Low and trivial skips need a recorded reason. Tests, review and readiness use the
   same candidate. Resolve any observed mismatch before continuing.
6. **Code discovery.** Reserve `{"stage":"code","role":"contract"}` and each other
   routed role once. Send the same snapshot to all in parallel. Contract covers
   domain, design, defaults, permissions and compatibility. Execution covers actual
   paths, concurrency, boundaries, retry, resources, environments and test strength.
   High-risk code uses two independent native roles even when external providers
   are off. When approved, external Codex can fill the execution role or serve
   as sole standard reviewer. A sole reviewer covers both. All check production-critical risks. A configured
   opinion adds one read. Record unavailable optional opinions as skipped with reason.
7. **Dispatch.** Include separate `Cycle-Review: <token>` and `Role: <role>` lines
   matching the reservation in every plan and code prompt. When a reservation
   returns a `brief`, include the exact JSON object on one `Review criteria: {...}`
   line. Pass this object as `brief` to manual `use` as well. Never change the
   assignment or expand agreed acceptance criteria in surrounding text. Include
   mandatory checks and report genuine defects even outside the assignment.
   Use `Round: gap` for a focused review. For verification add
   `Round: delta` and `Findings to verify: F01 F02` with the exact frozen IDs.
   AGY uses the token in a trailing shell comment. A wired PreToolUse hook consumes the token. Without it,
   run `use '{"token":"..."}'` immediately before the native dispatch. Never do both.
   Finish via `report '{"token":"...","ids":["F01"],"evidence":"<report reference and paths checked>"}'`.
   Use an empty array for a clean report. The helper appends the report inventory.
   Record the open entries for each new ID. On interruption recover the report first.
   A proven failed launch with no report permits one `retry` with token, `failure`
   and `no_report:true`. Use the same reservation. Lost results stay unverified.

## Multiple PRs

Use this only for an approved split. Leave a single PR, legacy history and archives
as they are. Run `start` once. Finish plan reviews and resolve any stop, pending
review or unfinished batch. Keep an immutable copy of the approved plan under
`.n2i-dev-cycle/` with the IDs it covers. The ordered list sets the build order.
Use a stable ID per PR. Each `base` names the review fork and `target` names the
intended merge branch.

1. Preview the exact mapping. Example for a fictional parcel printer:

   ```sh
   python3 <skill-dir>/hooks/cycle.py scopes '{"dry_run":true,"plan":"plan.txt","pieces":[{"id":"parse","work":"read ink","base":"main","target":"release"},{"id":"print","work":"print label","base":"main","target":"release"}],"owners":{"F01":{"parse":"read blue","print":"print blue"}}}'
   ```

   Map every open current Required plan obligation to **all** responsible PRs.
   Use `owners:{}` for none. Review the wording and coverage against the plan.
   Keep optional work in the PR description and advisory inventory. For a real
   deferral with several triggers add `milestones` mapping its ID to an array of
   additional due points. The original due point still applies. Each named point
   blocks independently, including in archived ledgers. Supply exact individual
   names even if the due description says “whichever comes first.”
   For one separate external share of a planned ID include, for example,
   `"external":{"F01":{"ticket":"#842","due":"supply","criterion":"confirm blue stock"}}`.
   Keep all local owners. This adds a distinct obligation without duplicating the finding.
   Use structured deadlines for new registrations. For example, add
   `"deadlines":{"points":["beta","launch"],"triggers":{"F08":["beta","launch"]}}`
   for a Required deferral due at either milestone. List every outstanding Required
   deferral, including single triggers. Use `triggers:{}` when none exist. Declare
   external points too. PR IDs, bases and targets are already known. Choose distinct
   names after normalization. Strict checks reject unknown points. To upgrade a
   legacy scope use `declare-deadlines` with the same `deadlines` object and the
   preview and approval steps below. Preserve prior aliases and original deadlines.
   Unconverted ledgers keep permissive point matching.
2. Check the preview against the ticket, approvals, original reports and snapshots.
   Obtain explicit approval of the exact mapping and first build. Repeat the request
   without `dry_run`, adding the returned `digest`, a unique `approval` reference
   and `reason`. The first PR owns existing code history. Every later PR starts
   with its own unused code budget. The plan budget stays shared. Mixed batches
   still charge both. Never rename or split work to regain a review.
3. Read `status.remaining` for the active PR. Add `"assign":["F01"]` to a
   contract or execution reservation for the IDs that reader will check.
   Assign each ID once. Supply the full independent file as `report.evidence`.
   Include one explicit verdict row per assigned ID. The gate derives `fulfills`
   from all resolved rows. A partial, open, regressed or unverified result
   stops work without erasing other resolved rows. A clean summary proves
   nothing. Keep new defects in `ids`. If a defect is confined to this PR,
   include a reason such as `"local":{"F09":"only the new paper tray calls this code"}`
   on its original report. Otherwise keep it ticket-wide.
   No fix batch is due for a clean initial implementation. For first-time missing
   proof on unchanged work, obtain a single approved `gap` for all pending IDs.
   Never use a gap to verify a correction or repeat a completed assignment.
4. Run both gates for the PR. Use `--due` for additional milestones even before the
   next PR exists. After handover, run `seal` on the reviewed head. Only a clean
   seal can support a merge record. For the next approved build or to return to
   a sealed PR, use `activate` with `piece` and a fresh `approval`. This restores
   existing reviews and spending. Check the approved branch separately. Use
   `amend` for approved check changes. Checks registered before the split apply to
   every PR. Later amendments affect only the active PR. Repeat a common change
   with approval on each affected PR. Each PR needs its own checks and scan.
5. For publication confirm the intended `target` and include it in `publish`.
   Specify the target explicitly on PR creation (`--base` or `--target-branch`).
   Check the actual target diff, due points and outgoing commits. After confirmed
   merge, record `merged` with `piece`, sealed `head`, `target` and independent
   merge `evidence`. This records an outcome and grants no publishing rights.
   Pass each reached milestone in `due` on `ready`, `publish` and `merged`.
   The publication grant carries these points into `ship`. Merge recording uses
   the named seal even during another build. It still checks ticket blockers,
   predecessor seals, due owners, target and external deadlines.
   Run the ticket closing check only after all PRs merge and external proof is complete.

**Focused verification.** Resume a stopped review only with explicit approval.
Freeze every actionable ID in the owning PR's code `batch` before editing,
including failed obligations. The diff must change. A scoped `verify` reserves
the original cases and rechecks prior proof by default. Supply the usual
`verdicts` and `proof` maps for frozen cases and the complete independent report
file covering those cases and the brief's criteria. Use one row for any overlap.
If evidence proves some prior IDs unaffected, include `changes` describing the
delta and affected consumers and `unchanged` mapping each such ID to a reason
when reserving verification. The independent reviewer must confirm each with
`Unchanged F01: <specific trace>`. Otherwise stop and obtain a decision on the
uncovered impact. No proof carries across uncertain changes automatically.

**Recovering evidence.** Use the same preview, digest, approval and reason
protocol. For a historical gap with an intact grant and full report,
`credit-report` takes its `token` and an independently checked original `sha256`.
Confirm reviewer independence and the exact original assignment before applying.
For missing evidence alone, `supplement` takes the unchanged review's `token`
and a separate independent `evidence` file. Its first line must be
`Supplement | <token> | <snapshot>`, followed by resolved rows for every
unverified obligation in that report. No other verdict can be replaced.
Both actions require the same candidate with no intervening review, amendment
or activation. Keep the original files. Recovery grants no resume or redispatch.

**Feedback during another build.** Save the checkout safely. Run `pause` with a
`reason` at a checkpoint with no pending check, reader, partial review, batch,
stop or unresolved code finding. Unbuilt planned work can remain. This records
the candidate and fork without changing files or branches. Restore the earlier
checkout and use `activate` with fresh approval. Reseal after both gates pass.
Restore the paused candidate and activate it with separate approval. If its fork
changed, compare the work first and include a `reconciled` explanation. A changed
predecessor invalidates later unmerged seals, checks and proofs in build order.
Repeat stale checks and the scan. If `needs_read` is true, cover the change with
an independently approved focused review, even if no finding IDs remain. Resume
unstarted discovery normally. Never reset spending or reuse a publication grant.

**Adding work.** Preview `revise-scopes` with a distinct retained amendment plan.
Use the same preview, digest, approval and reason steps as registration.

```json
{"dry_run":true,"plan":"addition.txt","after":"parse","add":{"id":"paper","work":"check paper","base":"main","target":"release"},"split":{"F01":{"keep":"read blue","add":"verify blue on paper"}}}
```

Insert one distinct PR after the named PR before any later PR starts. For
a split, name each affected ID in the plan, keep the exact unfinished criterion
and add a separate one. Split only before code review starts on the source.
Use `split:{}` for additional work at the end. Preserve IDs, owners, existing
deadlines, evidence and spent budgets. Reject disguised repeats of reviewed work.
Approve the new build separately. A repeated identical request adds nothing.

To divide an unreviewed criterion, replace that ID's split entry with, for example,
`{"original":"read blue and print blue","keep":"read blue","add":"print blue","coverage":[["read blue","keep"],["and print blue","add"]]}`.
The ordered source fragments must reconstruct the original and cover both shares.
Check semantic coverage against the plan before approving. After migration you can split
an unfinished, unreviewed share without editing the original deferral or its deadline.
Checking the retained PR alone does not declare the original milestone reached.
When it is reached, always pass `--due <original>` and include that point in `due`.
Every redistributed share must then be complete.

**External proof.** Local reviews cannot settle the external share or vice versa.
Retain the independent report under `.n2i-dev-cycle/` with exactly three lines.

```text
Independent review | #842 | supply | revision-7 | inspector
confirm blue stock
F01: resolved — checked the signed stock count
```

Verify reviewer independence, the actual revision and evidence against the
approved criterion. The gate checks the format and file digest. It cannot
authenticate the reviewer. Preview `resolve-external` with `dry_run:true`,
`id` and the relative `evidence` filename. Apply with the reviewed digest,
fresh approval and reason. Retain this file through archive. This works after
the final merge. Until then the named milestone, responsible ticket closure
and overall completion stay blocked.

**Existing managed tickets.** Back up the ledger and retained reports privately
before applying the preview. Include an `inventory` list only for missing noted
advisories. An invalid historical deferral can be accounted for only at its exact
line, for approved pre-code work, preserving its first later due point. Reopening
cannot erase it. A current code defect or Critical finding cannot move. Optional
`proofs` maps an ID to a consumed independent code report token for the first
PR. Require an explicit resolved row at the same snapshot. Compare any previously
unhashed file with the retained original. Stop if provenance is uncertain.

Apply once. Repeating an identical approved request returns the same event.
Verify the unchanged prefix, reports, budgets, pending work, authorizations and
both gates. If the append was interrupted, stop all writers and compare against
the backup. Restore the exact backup only with approval and only if no later
activity would be lost. Never discard subsequent history. Keep old hook versions
away from scoped ledgers.

## Verification and recovery

8. **Fix once.** After all reports, reconcile and adjudicate. Before editing run
   `batch '{"stage":"code","cases":{"F01":"<original failure, expected outcome and consumers>"}}'`.
   Include every actionable ID from that stage. Only IDs from plan reports qualify
   for a plan batch. After closure, unattributed feedback defaults to code even
   when it reopens an old plan ID. Freeze criteria and make one minimal TDD fix
   per root cause. Validate affected inputs and record the updated scan. Reserve one
   `verify` role for that stage. Report only new IDs in `ids`. Supply `verdicts`
   and `proof` maps for exactly the frozen IDs. Use lowercase verdicts. Give the
   exact report path relative to `.n2i-dev-cycle/` in `evidence`, without commentary,
   or supply the actual verdict rows inline. Use one `| F01 | RESOLVED | evidence |`
   or `F01: RESOLVED — evidence` line per ID. Keep the file with the ledger.
   The helper checks file rows and saves the file hash. Correct missing, extra or
   conflicting registrations against the same report before retrying `report`.
   Never dispatch again or change the report. Each resolved fix gets a fixed record.
   Record incidental rows for unselected or deferred advisories in a separate
   `observations` map of IDs to verdicts. These never close findings. A partial
   observation alone needs no stop. A regression, `blocker:true` or an incomplete
   mandatory or selected fix stops work even below the cap. A selected advisory
   stays actionable until verified or explicitly disposed of. No confirmation review.
9. **Stop and resume.** Use `stop` with a reason for cascades or unresolved risk.
   Report exact IDs and evidence. A fresh explicit decision authorizes only its named
   action. Use `extend` with `kind` (resume, batch, blind or gap), `stage`, sorted
   actionable `ids`, `reason` and unique `approval` reference. Use `resume` for an
   approved stop resolution. Each additional full read needs its own approval.
   A gap covers only missing proof or uncovered dependencies. Never use it to rediscover
   settled work. Below a legacy cap, pass `approval` on any subsequent batch.
   At the cap obtain an explicit one-batch extension. Spare capacity
   never overrides the freeze. Keep plan and code allowances distinct.
   When a dispatched report is confirmed lost on unchanged inputs, stop first.
   Obtain specific approval for one replacement and `recover` the used token with
   `lost:true`, `reason` and `approval`. After a separate approved resume, reserve
   the same role, stage, snapshot and plan digest with `replaces` set to the lost
   token. Verification keeps its frozen batch. Never reuse the original token.
   If inputs change before reserving the replacement, retire its unused approval
   with `recover` on the original token, a fresh `approval` and `reason`. Follow
   stale recovery rules. Outstanding fixes still require independent verification.
10. **Exit.** Run `ready` and the closure check in every active repo. Keep the original
    history when archiving. Readiness grants no publication authority.

The helper checks recorded facts. The caller must verify the actual authority, semantic
scope, independence, evidence quality and the matching published diff. Hosts without
interception rely on the explicit CLI protocol. State the limitation.

## Mixed implementation checks

Check `status.origins` before edits. If one approved implementation addresses active
IDs from both stages, freeze them together with `batch`, `stage:"code"`,
`implementation:true` and `cases` covering all active IDs. Finish routed plan reads
and any prior plan verification first. The batch spends one round from each stage.
For a previously spent plan budget, use a fresh plan `extend` of kind `batch` for
the exact active IDs. Code approvals and limits still apply. Validate the changed
candidate and reserve one code verifier. This leaves all routed discovery roles
in place. Reopened IDs without a new plan attribution belong to code.

## Omitted verdicts

Use this only for an older completed verification whose original independent file
contains an explicit resolution omitted from registration. Recover pending reports
through `report`. Never edit product files to create a delta for evidence recovery.

1. Match each opening and original failure to the reviewer, dispatch, file, batch
   and snapshot. Check later reports and any changed consumers. An old file without
   a registered hash cannot prove its original bytes or authorship. Compare it with
   the retained independent output. If provenance or coverage is uncertain, stop.
2. Preview `reconcile '{"dry_run":true,"sources":{"F02":"<verification token>"}}'`.
   Map every affected ID to its own resolving token. Check the returned line numbers,
   file hashes and snapshots. Duplicate or ambiguous rows, a later conflicting report,
   a changed opening or a mismatched fixed line block recovery. An earlier partial
   cannot substitute for a later explicit resolution.
3. Obtain fresh approval for those exact IDs and evidence. Repeat `reconcile` with
   the same `sources`, returned `digest`, unique `approval` reference and `reason`.
   Omit `dry_run`. The helper appends an audit event, preserves existing fixed rows
   and supplies any missing ones. The gate rechecks the evidence on each replay.
   Run `--check-findings` and `ready`. Stops, validation, review coverage, budgets
   and publication approvals remain in force.
