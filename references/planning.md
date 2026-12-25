# Implementation Plan Format

Use in Phase 3. Apply the following scope rules before drafting.

## Contents

- Scope and standards
- Plan structure
- No Placeholders
- Plan Self-Review
- Approval and transition

## Scope and standards

**Load the standards for the active `SCOPE` first** (they stay in context through Phase 5):
- backend in scope → read `references/backend-standards.md` + `references/security.md`
- frontend in scope → read `references/frontend-standards.md`
- plan includes a migration script → read `references/migrations.md`

**Repo-owned standards override.** If `BACKEND_STANDARDS` / `FRONTEND_STANDARDS` /
`MIGRATION_STANDARDS` is set in config, read that repo file as authoritative for the
side and skip the matching skill reference (the reference only fills gaps the repo
file leaves). The working directory's own `CLAUDE.md` auto-loads and wins on any
conflict regardless. Repos on a non-.NET/Angular stack point these at their own
convention files (often `backend/CLAUDE.md`, `web/CLAUDE.md`) — see the README
"Using with a different stack".

If `REVIEW_READ` is set, read each listed file too, and pass the list to every review prompt.
If `REVIEW_CHECKLIST` is set, read it and put its rules in every review prompt (`{checklist}`).
Load `references/codex.md` and `references/agy.md` for configured external reviews only.
An active Codex session can use native agents. CODEX controls external CLI use only.

## Plan structure

Produce the plan in this shape,
emitting only the subsections for the active `SCOPE`. The **Backend** / **Frontend**
vocabulary below is the .NET + Angular default — on another stack it follows the
`*_STANDARDS` file the repo points at (README "Using with a different stack").

### Requirements Summary
- Bullet list of what the ticket/prompt asks for

### Implementation Plan

**Backend:**
- Entities to create/modify (list fields, FKs, business rules)
- Services to create/modify (list methods, validation logic)
- Controllers to create/modify (list endpoints, auth levels)
- Migration scripts needed (table creates/alters) — note target dialect (`DB_ENGINE`) and the rollback path (a forward-fix script, or why none is needed)
- Wire-up steps (DI, ModelBuilder)

**Frontend:**
- Models/interfaces to create/modify
- Services to create/modify
- Components to create/modify (list vs form vs report vs calendar)
- Route changes
- Sidebar/nav changes

**Tests:**
- Unit tests needed (list test cases)
- What to verify manually

**Migration-specific** (only if a `MIGRATION_DOC` is configured):
- Legacy source files to reference
- Fields to port vs drop
- Business rules to port
- Sub-phase status update needed

### Questions / Ambiguities
- List anything unclear — ask before implementing

### Estimated Scope
- Files to create: N
- Files to modify: N
- Migration scripts: N
- Unit tests: N
- Changed lines (rough): N

## No Placeholders

Every item carries the concrete content, not a description of it:
- entity fields with types + FKs, not "the fields"
- service method signatures + validation rules, not "validation logic"
- exact endpoint routes + auth level, not "the endpoints"
- named test cases, not "unit tests for the above"

An item an implementer can't act on without guessing is a plan failure — fix it
before presenting.

## Plan Self-Review

Before presenting: re-read the spec, confirm every requirement maps to a plan
item (list any gaps), scan for the placeholders above, and check names /
signatures are consistent across sections — a method called one thing under the
entity and another under tests is a bug. Fix inline.

**Decisions and costs.** Check each recommended decision against the spec's general rule it
touches (`brainstorming.md`, alignment gate step 4). For any cost the plan accepts (a fetch,
a copy, a recompute), say which path pays it, and check the default path (every option off,
the most common view): a new cost there needs the user's explicit yes, not a footnote.

**Size check.** Review quality drops as a change grows: about 100 changed lines reviews
easily, 300 is fine as one logical change, and past roughly 400 it should be split. If
the estimate is over 400, propose the split (stacked branches or commits, one logical
change each) in the plan, and plan any refactor as its own change, apart from the feature.

## Approval and transition

Before plan review, load `references/review-budget.md` and initialize or resume the
approved scope. Apply `references/doubt.md` once for high-risk or architectural work. Run all
authorized plan readers in parallel. Verify corrected blockers once and carry
consumer cases into tests. Present the result with approval requests still needed.
Reuse explicit approval covering an unchanged bounded plan.

Plan approval alone never closes a finding.
For multiple PRs, agree on the ordered IDs, work, review bases, targets and each
finding's acceptance criteria per PR. Include the exact required evidence and
individual deadline triggers. Obtain approval before expanding a criterion.
Get build approval separately for each PR.
Register the split via `scopes` in `references/review-budget.md` before the first build.

**After approval, append `Phase 3: plan approved` to the ledger** (writing its first line
now if Phase 1 hasn't). Check the ticket before any ledger write. Record the decision
per `references/memory.md` when available. For an approved build, begin the Phase 4
section of `references/build-loop.md` with `references/tdd.md`. Stop here for planning only.
