# Review and validation commands

## Contents

- Shared review budget
- Verification and recovery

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
   another read. Use one authoritative ledger per approved scope. Transfer and verify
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
   matching the reservation in every plan and code prompt. For verification add
   `Round: delta` and `Findings to verify: F01 F02` with the exact frozen IDs.
   AGY uses the token in a trailing shell comment. A wired PreToolUse hook consumes the token. Without it,
   run `use '{"token":"..."}'` immediately before the native dispatch. Never do both.
   Finish via `report '{"token":"...","ids":["F01"],"evidence":"<report reference and paths checked>"}'`.
   Use an empty array for a clean report. The helper appends the report inventory.
   Record the open entries for each new ID. On interruption recover the report first.
   A proven failed launch with no report permits one `retry` with token, `failure`
   and `no_report:true`. Use the same reservation. Lost results stay unverified.

## Verification and recovery

8. **Fix once.** After all reports, reconcile and adjudicate. Before editing run
   `batch '{"stage":"code","cases":{"F01":"<original failure, expected outcome and consumers>"}}'`.
   Include every actionable ID from that stage. Only IDs from plan reports qualify
   for a plan batch. After closure, unattributed feedback defaults to code even
   when it reopens an old plan ID. Freeze criteria and make one minimal TDD fix
   per root cause. Validate affected inputs and record the updated scan. Reserve one
   `verify` role for that stage. Report only new IDs in `ids`. Supply `verdicts`
   and `proof` maps for every frozen ID. Each resolved ID gets a fixed record.
   Set `blocker:true` for a new blocker during verification. A nonresolved verdict
   stops the cycle even below the cap. No confirmation review.
9. **Stop and resume.** Use `stop` with a reason for cascades or unresolved risk.
   Report exact IDs and evidence. A fresh explicit decision authorizes only its named
   action. Use `extend` with `kind` (resume, batch, blind or gap), `stage`, sorted
   actionable `ids`, `reason` and unique `approval` reference. Use `resume` for an
   approved stop resolution. Each additional full read needs its own approval.
   A gap covers only previously unreviewed changes. Never use it to rediscover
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
