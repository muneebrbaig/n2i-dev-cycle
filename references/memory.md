# Optional memory

## Memory Integration

> **Best-effort.** Uses the claude-mem MCP tools (`observation_add`, `observation_search`,
> `memory_search`). If unavailable in the session, skip memory steps silently — never block
> the lifecycle on them. The `.n2i-dev-cycle/progress.md` ledger is the durable fallback:
> it is plain git-tracked-adjacent text and does not depend on any MCP tool.

Record observations at these three milestones using `observation_add`. Every other
milestone (units done, validation, feedback, fixes) is a ledger line only — the ledger
already holds it.

| Milestone | Type | What to record |
|---|---|---|
| Plan approved | `⚖` (decision) | Key decisions, scope, approach chosen |
| Handover | `✓` (change) | Summary of all changes, what to test, RED evidence (test + failure reason) per logic unit |
| Shipped / CI green | `✓` (change) | Final status, branch pushed, CI result |

Also search memory at skill start (`observation_search`, `memory_search`) to surface prior work on same ticket/feature.

Phase 9 instincts are **not** memory observations: they go to `.n2i-dev-cycle/instincts.md`
(`references/improve.md`), so they survive a session without memory tools.
