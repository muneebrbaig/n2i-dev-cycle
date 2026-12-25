# Diff Review Checks

Read at the Phase 5 pre-push review, before you review your own diff or hand it to
`n2i-prepush-reviewer`. Four checks that a green suite
cannot give you: whether a check was silenced to get green, whether the new tests
can actually go red, whether the diff leaves dead code behind, and whether one rule
now lives in several places.

Delegation: the silenced-check scan and the dead-code candidate list are mechanical
and verbose-in, so use `n2i-diff-scanner` or an equivalent independent read-only role
where available. It returns hits with
`file:line`; you judge them. The duplicated-rule list goes to the scanner too. The mutation spot-check and the dead-code decisions stay
in the main agent, since the first edits the tree and the second needs judgment about
hidden callers.

## Contents

- Silenced Checks
- Mutation Spot-Check
- Dead Code
- Duplicated Rules
- Red Flags — Stop
- Common Mistakes to Avoid

## Silenced Checks

A green run proves nothing if the change quietly weakened the check. Scan the full
diff (committed, uncommitted, and untracked) for these moves:

| Move | Looks like |
|---|---|
| Threshold lowered | a coverage floor, lint level, or analyzer severity reduced in config |
| Test made easier | `.skip`, `xit`, `xdescribe`, `fit`, `[Fact(Skip = …)]`, `[Ignore]`; an assertion removed or loosened |
| Checker silenced | `eslint-disable`, `@ts-ignore`, `@ts-expect-error`, `#pragma warning disable`, `[SuppressMessage]`, `NOSONAR`, `// noinspection`, a `.editorconfig` rule set to `none` |
| Unfinished work | an empty `catch`, a stub or `throw new NotImplementedException()` body, a `TODO` standing in for logic |
| New exception | a new ignore-list, baseline, or allow-list entry nobody discussed |

Tightening a check needs no ceremony. **Loosening one is loud:** each hit goes to the
user with the file, line, and why the change needed it. A silenced check the user did
not approve is a finding, not a style note, and it gets fixed at the cause. Pre-existing
suppressions that the diff did not touch are out of scope.

## Mutation Spot-Check

Reuse matching recorded mutation evidence for unchanged logic and tests.
For changed logic or missing evidence, prove the assertion can fail:

1. Pick one branch, condition, or comparison the change added in business logic.
2. Invert it in the working tree (`>` to `<=`, drop a guard, swap a return).
3. Run only the tests for that unit (single-test commands in `tdd.md`).
4. Expect red. Still green means a test is missing or can't go red: name the case
   and add it test-first (`tdd.md`).
5. **Restore the line exactly** and confirm with `git diff` that the tree matches what
   it was before the mutation. Re-run the unit green.

**Vary the environment.** When output depends on thread count, locale, timezone, CPU, or
a worker or process boundary, run it under at least two settings and compare. A test that
cannot fail on this machine (a math library that hides thread effects) is not red until
it fails in a Linux container.

Main agent only; the pre-push reviewer is read-only. One mutation per logic unit is
enough, so skip scaffolding (`tdd.md` exempt column) and pure UI markup. Never leave a
mutation in place across a tool call you might not finish.

## Dead Code

List code the change leaves unused or unreachable: a method nothing calls now, an
unused import or parameter, a branch that can no longer be taken, a commented-out block.

- **Your own orphans** (made unused by this change): remove them.
- **Pre-existing** dead code: list it with `file:line` in the handover under Known
  Limitations and ask before deleting. Never remove code you can't prove is unused;
  reflection, DI registration, and route tables hide callers.

## Duplicated Rules

A rule written in several places drifts: one copy gets fixed and the others keep the old
meaning. Look for:

- the same comparison in two or more places (`startswith("…0.1.")`, `== SOME_CONSTANT`,
  the same ternary), across the backend and frontend too;
- a value whose meaning the diff changes (`None` now means "frozen", a default flipped):
  grep every reader of it, including the ones the diff didn't touch.

Record each new duplicate or stale reader under the review freeze in `references/findings.md`.
A confirmed behavioral regression is at least Required. Check every affected reader
when fixing it. Note optional consolidation without changing scope. Refactor only
when the user selects it and the approved behavior is preserved.

## Red Flags — Stop

- Suite went green in the same diff that touched a skip, a suppression, or a threshold
- A new test that survives every mutation you try
- "The suppression was already there" without checking `git blame` or the diff
- Deleting pre-existing "unused" code because the diff made it look orphaned

## Common Mistakes to Avoid

- Scanning only the committed diff and missing uncommitted or untracked files.
- Treating a lowered threshold as config noise.
- Leaving the mutation in the tree after the run.
- Mutating scaffolding (entity props, DI wire-up) and calling the empty result a gap.
- Deleting pre-existing dead code without asking.
- Fixing one copy of a duplicated rule and calling the finding closed.
