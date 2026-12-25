# Execution mechanics

Use this page for delegation. For entries referring here for other procedures,
load only the matching file. These routes also support older manifests.

| When | Read |
|---|---|
| Selecting model tiers, named agents or a handoff | `references/models.md` |
| Starting, resuming or recording a checkpoint | `references/ledger.md` |
| Reconciling previous work, reserving reviews, validating or using the CLI | `references/review-budget.md` |
| Recording findings, applying the review freeze or checking blockers | `references/findings.md` |
| Searching memory or recording a milestone | `references/memory.md` |

## Delegation & Context

Delegate to a subagent only work that is **verbose-in / small-conclusion-out and
independent**:

Runners collect evidence. Independent reviewers inspect it. No nested reviews,
automatic referees or duplicated scans. CI triage may read unrelated logs in parallel.
The main agent resolves disagreements from counterexamples and the contract.

**Keep in the main agent** — do not hand off:

- **Reading the ticket / wiki / linked docs (Phase 1).** The spec is the artifact
  the alignment gate, plan self-review, and every TDD assertion check back
  against. A subagent returns a lossy summary; the gap between the summary and the
  real wording is where scope drift enters — the same reason `brainstorming.md`
  keeps the restate in-session.
- **Writing the ticket draft / MR/PR description.** Synthesis from context the
  main agent already holds, and quality-sensitive (product-facing tone,
  stop-slop). Handing off means re-passing almost everything for near-zero saving.
- **Writing the contract for a doubt review.** Extracting the artifact and its
  contract, and reconciling the findings, need the spec in your head; the agent only
  supplies the fresh eyes.
- **The mutation spot-check (`diff-review.md`).** It edits the working tree and must be
  restored exactly; the agents are read-only, and an interrupted run could leave a
  mutation behind. The scan's hits also need a human call on what to fix, which
  stays with the main agent.
- **The Phase 4 TDD loop.** Rapid RED→GREEN iterations; per-run subagent latency
  kills the loop, and the verification gate requires the main agent to run and
  read the command itself. Only the Phase 5 final validate run is delegated.

The real context lever is the **checkpoint ledger** + memory observations, not
delegation — write the ledger line at each checkpoint and don't re-read what it
already captured.
