# Doubt Review

Use one independent plan assessment when the risk route calls for it.

## Contents

- When to Run
- The Cycle
- Stopping
- Rationalizations
- Red Flags — Stop

## When to Run

Review high-risk and architectural decisions before presenting the final plan.
A bounded change to a contract between two repos, export or persisted format qualifies
even at one line. Skip spikes, simple renames and other low-risk changes. A request to
skip doubt can remove optional opinions. Confirm any remaining mandatory review gap.

## The Cycle

1. **Claim.** State the decision in two or three lines and why it matters. If you can't,
   you have a feeling, not a decision. Keep this to yourself.
2. **Extract.** Package the artifact (the plan, or one unit's diff) and its contract:
   the ticket's acceptance criteria plus the constraints it must meet (tenant isolation,
   standards, `DB_ENGINE`). Leave out your reasoning, your conclusions, and the claim.
   Split a large change first.
3. **Doubt.** Reserve the routed roles with the same plan digest. Give `n2i-doubter` or an independent native
   reader the artifact and the contract only. Include the dispatch headers from `references/review-budget.md`. Never include the author's reasoning.
4. **Reconcile.** Check each finding against the artifact text, then classify it:
   - contract misread: fix the contract wording, not the artifact;
   - valid and actionable: apply the blocker rules and review freeze in `references/findings.md`.
     Change the plan or code for blockers and user-selected fixes, then re-validate;
   - valid trade-off: surface material scope decisions. Note optional improvements.
   - noise: note the context the reviewer lacked.
   Disagreement from the reviewer is input to classify, not a verdict either way.

Assign IDs before triage under Review findings in `references/findings.md`. For the frozen
batch, have one independent reviewer trace the original counterexample and check for
regressions. Keep partial mitigations open. Carry each behavioral case
into an acceptance test through the affected consumer, even if the plan was corrected.

Record the report and reconcile every ID before editing.

## Stopping

One discovery stage. Verify corrected plan blockers once by frozen ID.
Stop for unresolved decisions, regressions or missing evidence. No automatic arbitration.

## Rationalizations

| Excuse | Reality |
|---|---|
| "I'm confident" | Confidence tracks correctness poorly on novel problems. |
| "The pre-push review will catch it" | It arrives after the structure is built. |
| "The reviewer will nitpick" | Scope the contract to failures, and ignore style. |
| "I'll send my reasoning so it understands" | Then it agrees with you. Send the artifact and contract. |
| "It disagreed, so I'm wrong" | Classify the finding; don't defer to it. |

## Red Flags — Stop

- The reviewer got your conclusion along with the artifact
- Findings accepted without checking them against the artifact
- Repeating discovery or skipping a routed plan review without reconciling the risk
