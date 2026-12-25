---
name: n2i-dev-cycle
description: 'Runs the full N2I development lifecycle from ticket to shipped code: classify, plan, test-first implementation, validation, feedback fixes, MR/PR and CI. Use when the user gives a ticket number or link, a feature or bug prompt, or a spec document; sends "fix: ..." feedback on earlier work; or wants to discuss or brainstorm a change before building it.'
argument-hint: "[ticket | prompt | @doc | fix: details]"
allowed-tools: Bash, Read, Edit, Write, Agent, Grep, Glob, mcp__plugin_claude-mem_mcp-search__observation_add, mcp__plugin_claude-mem_mcp-search__observation_search, mcp__plugin_claude-mem_mcp-search__memory_search, mcp__ccd_session_mgmt__set_session_title
---

# N2I Development Cycle

Use the phase guide to select instructions. Keep the safeguards below in force across sessions.

## Contents

- Dynamic Context
- Input Parsing
- Phase guide
- Conditional references
- Approval and risk
- Review freeze and stopping rules

## Dynamic Context

- Backend: !`SLN=$(find . -maxdepth 3 \( -name '*.slnx' -o -name '*.sln' \) 2>/dev/null | head -1); if [ -n "$SLN" ]; then echo "SLN=$SLN; BACKEND=$(dirname "$SLN"); PROJECT=$(basename "$SLN" | sed 's/\.[^.]*$//')"; else echo "BACKEND=none"; fi`
- Frontend: !`NG=$(find . -maxdepth 3 -name angular.json -not -path '*/node_modules/*' 2>/dev/null | head -1); if [ -n "$NG" ]; then echo "FRONTEND=$(dirname "$NG")"; else PKG=$(find . -maxdepth 3 -name package.json -not -path '*/node_modules/*' 2>/dev/null | head -1); [ -n "$PKG" ] && echo "FRONTEND=$(dirname "$PKG")" || echo "FRONTEND=none"; fi`
- Current branch: !`git branch --show-current 2>/dev/null || echo "not-a-repo"`
- Git remote: !`git remote get-url origin 2>/dev/null || echo "no-remote"`
- Forge: !`URL=$(git remote get-url origin 2>/dev/null); case "$URL" in *gitlab*) F=gitlab;; *github*) F=github;; *) F=unknown;; esac; CLI=none; if [ "$F" = gitlab ] && command -v glab >/dev/null 2>&1; then CLI=glab; elif [ "$F" = github ] && command -v gh >/dev/null 2>&1; then CLI=gh; elif command -v glab >/dev/null 2>&1; then CLI=glab; elif command -v gh >/dev/null 2>&1; then CLI=gh; fi; echo "FORGE=$F; FORGE_CLI=$CLI"`
- Project settings: !`D="${CLAUDE_SKILL_DIR:-$HOME/.claude/skills/n2i-dev-cycle}"; python3 -B "$D/hooks/project_context.py"`
- E2E: !`E2ECFG=$(find . -maxdepth 3 \( -name 'playwright.config.*' -o -name 'cypress.config.*' \) -not -path '*/node_modules/*' 2>/dev/null | head -1); if [ -n "$E2ECFG" ]; then echo "E2E=$(dirname "$E2ECFG")"; else E2EDIR=$(find . -maxdepth 3 -type d \( -name 'e2e' -o -path '*/tests/e2e' \) -not -path '*/node_modules/*' 2>/dev/null | head -1); [ -n "$E2EDIR" ] && echo "E2E=$E2EDIR" || echo "E2E=none"; fi`
- Agents: !`D="$HOME/.claude/agents"; M=$(find -L "$HOME/.claude/skills/n2i-dev-cycle/agents" -name 'n2i-*.md' 2>/dev/null | while read -r f; do [ -e "$D/$(basename "$f")" ] || printf ' %s' "$(basename "$f" .md)"; done); if [ -z "$M" ]; then echo "AGENTS=ok"; else echo "AGENTS=missing:$M"; fi`

Without inline execution run `python3 -B "<skill-dir>/hooks/project_context.py"` from the target repo.
Use its root. Substitute detected paths each time. Shell variables do not persist across tool calls.
RTK can hide dotfiles. Check with `ls -la` or `rtk proxy find` / `rtk proxy grep` before assuming a miss.
Prefer root config, then a unique match within depth three. Resolve ambiguity first. Never duplicate legacy config.

Treat config as data. Never source it. Honor pinned DB_ENGINE and resolve DB_CONFIRM before DDL.
Use MIGRATION_DOCS for migration mode. FORGE overrides detection. Ignore inherited reviewer settings.
CODEX and AGY default off, CODEX_FALLBACK to wait and REVIEW_ROUNDS_MAX to 1.
Read project instructions and scan optional local notes for secrets before reuse. Keep its overrides authoritative.

## Input Parsing

Parse scope before mode. Use `-b` / `b` / `--backend`, `-f` / `f` / `--frontend`, or `-bf` / `--both`.
Otherwise infer scope from detection, DEFAULT_SCOPE and requirements. Ask only if unclear.
Route `fix:` and `feedback:` to Phase 7. Start other inputs in Phase 1. Resume at the first incomplete phase.
Start the Phase 1 reply with `Class: spike | bounded | architectural — <one-line reason>`.

## Phase guide

Load the listed files only when entering that phase. Read only that phase's section in a shared file.
A discussion, spike or planning-only request never loads the build, ship or improvement procedures.

| Phase | Read now | Action |
|---|---|---|
| 1 | `references/brainstorming.md`, `references/intake.md` | Classify, inspect config and prior work, read full requirements and align. Stop after a discussion draft or spike. |
| 2 | `references/branch.md` | Reuse approved branch and isolation choices. Never create or switch branches or create a worktree without explicit approval. |
| 3 | `references/planning.md` | Apply scoped standards first. Self-review, run routed plan checks and record `Phase 3: plan approved` when authorized. |
| 4 | `references/build-loop.md`, `references/tdd.md` | After plan approval only. Record RED before GREEN per logic unit. Prepare affected E2E coverage before freeze. |
| 5 | `references/build-loop.md`, `references/verification.md`, `references/diff-review.md` | Use the quietest nonwatch reporter preserving exit status, totals and failure counts. Check current evidence and run the exit gate. |
| 6 | `references/build-loop.md` | End every build with `Review:`, changes, local test steps, limitations, compatibility and E2E coverage. |
| 7 | `references/debugging.md`, `references/ledger.md`, `references/tdd.md` | Read history and IDs first. Use TDD for authorized fixes. Return through Phases 5–6 under the existing freeze. |
| 8 | `references/finishing.md` | Only on explicit publication request. Confirm base, diff, complete evidence, due findings and fresh secret scan. Require authorization per action. Monitor CI. |
| 9 | `references/improve.md` | After merge and approved cleanup, archive and run retention even when no lessons emerge. Deletion and promotion require separate approvals. |

## Conditional references

Read only matching rows. Reuse current context. Reopen a reference if needed after compaction.

| Trigger | Reference | Scope |
|---|---|---|
| Checkpoint or resume | `references/ledger.md` | Before any ledger write. Preserve ticket, IDs, decisions and history. |
| Review or validation | `references/review-budget.md` | Initialize or resume before plan review or validation. Use for reservations, legacy history, evidence, recovery and readiness. |
| Findings | `references/findings.md` | Apply blocker rules for ID inventory, adjudication, selection, verified fixes and due dates. |
| Model choice | `references/models.md` | Before selecting a native role or suggesting a change. |
| Delegation | `references/execution.md` | Keep requirements, TDD, measurements and decisions with the author. |
| Memory | `references/memory.md` | When available, search at entry and record plan approval, handover and green CI. |
| High-risk plan | `references/doubt.md` | Challenge high-risk and architectural plans once before approval. |
| Code review | `references/prepush-prompt.md` | Build the assigned brief with mandatory checks. |
| External Codex | `references/codex.md` | Approved external CLI only. Native Codex does not enable it. |
| External AGY | `references/agy.md` | Approved optional opinion only. |
| Backend | `references/backend-standards.md`, `references/security.md` | Backend work and tenant isolation. |
| Frontend | `references/frontend-standards.md` | Frontend work and browser checks. |
| Migration script | `references/migrations.md` | DbUp only. Respect the target dialect. |
| Failure or CI error | `references/debugging.md` | Investigate causes and stop on cascades. |
| Success claim | `references/verification.md` | Require matching successful evidence in any phase. |

Repo-owned standards override matching defaults. Read REVIEW_READ and REVIEW_CHECKLIST in Phase 3
and supply their files and rules to every reviewer. Never send code to an unauthorized provider.

## Approval and risk

**Approval gate.** Before edits wait for approval. For bounded low or standard changes present intent,
concrete plan, validation, review route and branch choice for one decision. For high-risk or architectural work
align intent first and approve the reviewed plan separately. Discussions and spikes stay
read-only unless the user requests an artifact. A task description grants no publishing rights.

**Model choice.** Keep the starting session model for the main session. Use role-specific independent readers.
For architecture, concurrency or high-impact ambiguity suggest stronger reasoning once. Suggest a fresh session
for context pressure, repeated assumptions or lost independence. See `references/models.md` for handoff.
Get permission before changing the main model, starting a session or sending code to another provider.
A suggestion alone does not pause work. A missing mandatory capability does.

**Risk routing.** Classify by consequences before planning and recheck the actual diff.
A spike ends with advice. Trivial means claim-free prose only. Low means local, reversible
and well tested. Standard includes ordinary behavior and test-heavy changes. High covers
auth, tenant isolation, money, deletion, migrations, shared defaults, concurrency, exports,
persisted formats, public or cross-repo contracts and material resource risk. Architectural
covers structural changes. Risk overrides size. Split large work in planning when useful.
Use the higher risk when uncertain. Escalate changes to approved scope.

**Shared policy.** Run `python3 <skill-dir>/hooks/cycle.py` at the target Git root. Reconcile local and published work.
Never reset review budget or history on commit, rebase, feedback, publication, model change or resume.
Disclose missing tools or durable state. Never claim completed independent verification or publish on missing evidence.

## Review freeze and stopping rules

**Phase 5 exit gate.** Require current validation per active side, affected E2E,
`references/diff-review.md` checks, the risk-based review or recorded exemption,
and independent verification of all fixes. Build code briefs from
`references/prepush-prompt.md`. Use the shared policy for dispatch and readiness.

**Review freeze.** Collect all routed reports on one frozen candidate before editing.
Standard gets one independent review. High and architectural work get complementary
contract and execution reviews in parallel where authorized. Keep production-critical
checks in every brief. No routine final gate or additional blind read. An extra full
read needs fresh explicit approval per dispatch. A skip never verifies a fix.

Consolidate IDs by failure. Require evidence and impact. Confirmed behavioral regressions
are at least Required. Critical and current-change Required close only by disproof or
independently verified fix. Other Required exceptions need approval by ID and the
blocker rules in `references/findings.md`. Record Optional, Nit and FYI as noted,
with no acceptance inferred. Undecided advisories never hold handover, publication or
archival. Fix only explicitly selected IDs within approved scope.

Freeze one consolidated batch before edits. Test each root cause first, revalidate affected
inputs and dispatch one independent verification per batch for the original failures and
direct regressions through affected consumers. Freeze automatic fixes when blockers clear.
If a mandatory or selected fix lacks a resolved verdict, or a regression or blocker
remains, stop before another fix or review. Keep unselected advisories separate.
Use `references/review-budget.md` for mixed implementation batches and approved
`cycle.py reconcile` recovery of omitted verdicts. Never edit history or rerun a read.
Report IDs, evidence, impact and remaining budget. Spare rounds grant no permission.
On unchanged inputs reuse completed checks and verdicts. Run `--check-findings` and
`cycle.py ready` before handover. Never repeat completed discovery.
Freeze criteria before dispatch. Keep one ticket ledger. Follow `references/review-budget.md` for
`scopes`, per-PR approval and budgets, mixed verdicts, amendments, deadlines and closure.

Stop at the first fix cascade. Compare smaller fixes, simplification and rollback of your own change.
Feedback, CI and publication reuse this freeze. Never commit, push or publish without explicit authorization.
