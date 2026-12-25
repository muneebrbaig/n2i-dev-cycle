# n2i-dev-cycle

[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/muneebrbaig/n2i-dev-cycle)

A development skill for [Claude Code](https://docs.anthropic.com/en/docs/claude-code)
and Codex. Start with a ticket, prompt or spec. The skill helps you agree on scope,
write tests, implement the change and verify it. You decide when to publish.

The default stack uses .NET and Angular. You can [use another stack](#using-with-a-different-stack) through project config.

[Installation](#installation) · [Updating](#updating) · [Usage](#usage) ·
[Multiple PRs](#multiple-prs-on-one-ticket) · [Review rules](#review-and-stopping-rules) ·
[Project settings](#project-detection) · [References](#embedded-references) · [Changelog](CHANGELOG.md)

## What It Does

New work starts with alignment. Feedback resumes the existing ticket. The skill
loads the instructions for the current phase and the checks that apply to your change.

| Phase | What Happens |
|-------|-------------|
| **1. Align** | Establish intent, explicit exclusions and risk. Discussion ends with a draft. Spikes end with advice. |
| **2. Branch** | Reuse the approved branch or obtain permission for a branch or worktree. |
| **3. Plan** | Map requirements to tests, consumers, defaults and rollback. Combine bounded approvals. Review high-risk designs independently. |
| **4. Implement** | RED before GREEN. Prepare affected E2E coverage. Record progress and report noticed issues without widening scope. |
| **5. Validate** | Verify build, lint, suites, affected E2E and diff checks. Freeze the candidate before parallel review. |
| **6. Handover** | Report production risk, evidence, limitations, advisory IDs and compatibility. |
| **7. Feedback** | Resume existing findings and verify only authorized changes. |
| **8. Ship** | Check published coverage, complete suite, secret scan and explicit authority. Investigate CI failures within the same budget. |
| **9. Improve** | Keep local lessons and archive completed work. Ask separately before deleting archives or promoting lessons. |

### Review and stopping rules

Risk depends on what could break. A one-line change to a shared default can
affect every consumer. Above roughly 400 changed lines, the skill revisits whether
to split the work using the actual diff, including untracked files.

| Risk | Typical change | Review route |
|---|---|---|
| Trivial | Prose with no new claims | Record why independent review can be skipped. |
| Low | Local, reversible change with good test coverage | Run applicable checks and record the review exemption. |
| Standard | Ordinary behavior changes or mostly tests | One independent code reviewer checks both the contract and execution. |
| High or architectural | Permissions, money, migrations, shared defaults, public contracts or structural changes | Review the plan before approval. Two independent readers check the same frozen code in parallel. |

The **contract reviewer** checks requirements, defaults, permissions and compatibility.
The **execution reviewer** traces code paths, failure modes, concurrency and tests.
Each works independently. The author waits for all reports before changing the code.

1. Group findings by failure and freeze one batch of actionable IDs. Write a failing
   test for each root cause, then make the smallest fix and rerun affected checks.
2. Have an independent reader verify those IDs and direct regressions through affected
   consumers once. A review exemption never verifies a fix.
3. Stop when the blockers clear. If verification is incomplete, a new blocker appears
   or a fix causes another failure, stop and report the evidence and remaining budget.
   Consider a smaller change or rollback before continuing. Each extra full review
   needs fresh approval.

### Resuming work

The ticket ledger at `.n2i-dev-cycle/progress.md` keeps review reservations, findings,
decisions and validation results. Feedback, CI, a push or a new session all use the
same history. Plan and code have separate fix budgets, each defaulting to one batch.
Raising `REVIEW_ROUNDS_MAX` never authorizes extra work on its own.

From the target Git root, use `cycle.py status` on an initialized ticket to see pending
reviews, actionable IDs, stale checks and any stop reason. For a personal Claude Code
install, run the following command.

```bash
python3 ~/.claude/skills/n2i-dev-cycle/hooks/cycle.py status
```

Recover pending reports before asking for another read. If you are upgrading an
existing ticket, reconcile local and published reviews first. A completed review
still counts when an extra read was skipped. See the [review budget guide](references/review-budget.md)
for importing history, replacing lost reports and recovering stale reservations.

A single implementation check can cover plan and code findings. It counts against
both budgets and leaves required code reviews in place. If an older registration
omitted verdicts, preview `cycle.py reconcile` with the original reviewer tokens.
Approve only the exact IDs and evidence you verified. Recovery appends an audit
record without changing validation, review limits or publication authority.

Reuse successful checks while the relevant code, base, environment and validation
inputs match. Verify live dependencies separately. A focused run cannot substitute
for a full suite. Before handover, `review-gate.py --check-findings` reconciles IDs and
`cycle.py ready` checks review coverage and validation in each active repository.

### Multiple PRs on one ticket

> Split the label change into two PRs. Read the ink color in the first and
> print it in the second. Show me the plan before starting either PR.

Keep one ticket ledger and one plan budget. Each PR needs its own build approval,
code fix budget, checks and independent evidence. In this example, both PRs share
one finding ID. The first review confirms the reader recognizes blue. The second
must still confirm that the label prints in blue.

Use the [multi-PR guide](references/review-budget.md#multiple-prs) to preview
`cycle.py scopes`, return to an earlier PR with `pause` and `activate`, or split
unfinished work with `revise-scopes`.
Keep the ledger active until all PRs have merged and the ticket passes its closing check.

### What the diff checks catch

A green suite can hide a weakened check, so before the review Phase 5 reads the full diff
(`references/diff-review.md`):

- **Silenced checks.** A new skip, suppression comment, lowered threshold, empty `catch`, or
  stub is surfaced to you with `file:line`, not folded into "tests pass".
- **Mutation spot-check.** The skill inverts one condition per logic unit and expects a red
  test, then restores the line and confirms with `git diff`. A suite that stays green names
  the missing test. When the test is the change itself (an e2e spec, say), the skill breaks
  the app instead and expects red.
- **Dead code.** Code your change orphaned is removed; pre-existing dead code is listed in the
  handover and left for you to decide.
- **Duplicated rules.** The same comparison in several places (across repos too), and every
  reader of a value whose meaning the diff changed, so one copy doesn't get fixed while the
  others keep the old meaning.

The read-only `n2i-diff-scanner` reports suspicious changes, dead code and duplicated
rules. The author runs mutation checks and remeasures every number in changed
claims on the named inputs and code path. Reviewers check that evidence and apply
relevant lessons from earlier human reviews within the assigned scope.

Each [finding](references/findings.md) needs a concrete case, evidence and impact.
Confirmed behavioral regressions are at least `Required`. A `Critical` finding or a
`Required` finding caused by this change needs a verified fix or evidence disproving
it. For other `Required` findings, you can accept the impact by ID or defer eligible
work by ID with a ticket, reason and due point. It blocks again when due.

Unselected Optional, Nit and FYI findings are noted without acceptance. They never
delay delivery. Selected work still requires tests and independent verification.
Expanding behavior or changing another default requires a separate scope decision.
Production-critical risks remain mandatory in every review.

### Optional external reviewers

`CODEX` and `AGY` default to `off`. Both require explicit owner approval to share
the spec and code. The [external Codex CLI](references/codex.md) can fill an
assigned role. [Antigravity](references/agy.md) adds an optional parallel opinion
and skips on failure. Starting a Codex session leaves both settings unchanged.

### Session naming

Once the skill knows the requirements, at the end of Phase 1, it renames the session to
`<ticket-number>: <short desc>` via `set_session_title`. Run several `n2i-dev-cycle` sessions at
once and the session list stays readable instead of showing the same name for all of them.
Skips silently if the tool isn't available.

### E2E coverage

Plan coverage early. Update stale specs and run affected E2E tests before freezing
code. Use a confirmed development database or a fresh throwaway database. Stop if
the target is production or unknown. A minor exemption needs your approval in the
plan. The handover lists what ran and any missing coverage.

### What runs in a subagent, and what doesn't

Runners handle verbose builds and tests. A triage agent can investigate CI logs.
Independent reviewers inspect frozen code and supplied evidence without editing
files, running validation or dispatching another reviewer.

The main session reads the full requirements, drafts the ticket and MR/PR, owns
the test-first loop and decides how each finding affects scope. It keeps the
command, exit status, totals and log reference for successful runs. Failures include
the relevant trace. Full logs stay in ignored local state.

## Installation

### Prerequisites

- Git and a skill host: Claude Code or [Codex](#codex).
- Python 3.9+ with `fcntl` for ledger locking on macOS, Linux or WSL.
- (Optional) [glab](https://gitlab.com/gitlab-org/cli) for GitLab ticket fetching, or [gh](https://cli.github.com/) for GitHub. If neither installed, paste ticket text / CI logs manually.
- (Optional) a `PreToolUse`/`Bash` hook that filters noisy build and test output before it reaches context — e.g. the one in [claude-code-starter-kit](https://github.com/muneebrbaig/claude-code-starter-kit#hooks), or `rtk`. Without one, Phase 5 falls back to quiet-reporter instructions (see below).

### Setup

Clone into your skills directory and symlink:

```bash
# Clone
git clone https://github.com/muneebrbaig/n2i-dev-cycle.git ~/projects/skills/n2i-dev-cycle

# Symlink into Claude Code skills
ln -s ~/projects/skills/n2i-dev-cycle ~/.claude/skills/n2i-dev-cycle
```

Or install directly (without separate clone location):

```bash
git clone https://github.com/muneebrbaig/n2i-dev-cycle.git ~/.claude/skills/n2i-dev-cycle
```

### Codex

Codex reads user skills from `~/.agents/skills/`. Link the same clone there:

```bash
mkdir -p ~/.agents/skills
ln -s ~/projects/skills/n2i-dev-cycle ~/.agents/skills/n2i-dev-cycle
```

Restart Codex, then start a task with `$n2i-dev-cycle`. Three things differ from Claude Code:

- The agent files in `agents/` are Claude-only. Codex uses its own subagents with the
  [matching model family](references/models.md#named-agents), so skip the install script.
- The companion hooks are written for Claude Code and are untested on Codex. The skill
  runs the same reservation, evidence and secret checks through the CLI, but nothing
  enforces them automatically.
- The team-project setup in `PROJECT-INSTALL.md` covers Claude Code only.

The `CODEX` setting is a separate thing: it lets a Claude Code session use the external
Codex CLI as a reviewer.

### Subagents

`agents/` holds six Claude subagents with role-specific models and restricted tools:

- `n2i-unit-runner`, `n2i-e2e-runner` and `n2i-diff-scanner` use Haiku.
- `n2i-ci-triage` uses Sonnet.
- `n2i-doubter` and `n2i-prepush-reviewer` default to Opus. Bounded standard code reviews use Sonnet where supported.

None has Edit or Write. All six keep Bash (for git, test runners, CI CLIs), so
"read-only" beyond that rests on each agent's instructions, not on a hard block.

Claude Code doesn't read agents from inside a skill folder, so link them into
`~/.claude/agents/` with the install script (the path below exists under both install
options above):

```bash
~/.claude/skills/n2i-dev-cycle/scripts/install-agents.sh
```

It is safe to re-run. It links each `agents/n2i-*.md` and removes links whose target no
longer exists.

Without them the skill still works: it falls back to the `general-purpose` agent with
an explicit model. Restart Claude Code after linking, since agents load at session start.

### Updating

Update the skill, agents and hooks together. Both `hooks/cycle.py` and
`hooks/review-gate.py` import `hooks/scopes.py`, even for a single PR.
Check the active installation before resuming a ticket.

- **Personal installs.** Update the clone your skills directory links to. For
  Claude Code, rerun `scripts/install-agents.sh` to link any new agents. It only
  manages agent links. Codex users can skip that step. For a personal Claude
  Code checkout, run these commands after the release is available.

  ```bash
  git -C ~/.claude/skills/n2i-dev-cycle pull --ff-only
  ~/.claude/skills/n2i-dev-cycle/scripts/install-agents.sh
  ```

- **Bundled installs.** Follow the [project update instructions](PROJECT-INSTALL.md#how-updates-reach-people).
  Check for a personal copy that shadows the project skill.
- **Manual copies.** Copy `SKILL.md`, `SKILL.qwen.md`, `agents/`, `references/`, `scripts/`
  and the complete `hooks/` directory from the same revision. Exclude local state
  (`.n2i-dev-cycle/`), caches and the root maintenance files `AGENTS.md`,
  `CLAUDE.md` and `CLAUDE.local.md`. Preserve the target project's settings and ledger.

Check [hook registrations](#companion-hooks) for stale or duplicate paths and
restart the host. Read the [upgrade notes](CHANGELOG.md#210-2026-12-26) before
changing an active ledger.

#### Existing tickets

- **Single PR.** Keep the ledger as it is. Splitting work is optional.
- **Already split.** Resume with `cycle.py status`. Keep the existing scope IDs,
  approvals, spent budgets and reports. Do not register the split again.
- **Moving to multiple PRs.** Back up the ledger, plans and reports privately.
  Resolve pending work and preview the [proposed mapping](references/review-budget.md#multiple-prs)
  with `dry_run:true`. Verify owners, deadlines, prior spending and evidence.
  Get explicit approval for that exact preview and the first build. Apply it with
  the returned digest, then check the preserved history and both gates.
- **Strict deadlines.** Use `deadlines` when registering a split or opt in later
  with an approved `declare-deadlines` preview. List each alternative trigger.
  Strict checks reject unknown points. Existing ledgers keep their matching rules
  until you opt in. Pass `--due` for each milestone reached, even after a split.

### Bundling into a team project

To make the skill part of a team repo, so engineers never pull it by hand, add it as a git
submodule with a SessionStart hook that keeps it current. See
[`PROJECT-INSTALL.md`](PROJECT-INSTALL.md) for setup, the copy-in hook
`scripts/project-sync.sh`, and a migration prompt for engineers who already have a personal install.

One hook serves every `n2i-*` skill a project bundles, such as
[`n2i-sec-audit`](https://github.com/muneebrbaig/n2i-sec-audit), a companion skill that audits
a codebase for security gaps. A second skill needs only its own submodule line.

The hook checks for remote updates weekly. For an earlier update, change the
project's submodule pointer. After pulling the project, start a session and
[verify the active checkout](PROJECT-INSTALL.md#how-updates-reach-people).
If a release changes `scripts/project-sync.sh`, copy it over the project's
`.claude/hooks/sync-n2i-skill.sh` in the same change.

### Choosing a session model

Keep the main session on its starting model. Claude subagents use the tiers above.
On Codex prefer Astra for high-impact reasoning, Sol for routine work and Luna
for mechanical tasks. Qwen uses available equivalents. The [role table](references/models.md#named-agents)
guides selection. Model choice does not add a review or reset a stop.
A design decision or missing capability can prompt a suggestion to switch models. Context saturation or repeated assumptions can justify a fresh
session. The skill gives a reason and a handoff. It never changes your session
automatically. The same scope and remaining budget follow the work.

For a proven failed launch with no report, one retry can use the same reservation.
Rate limits and overload keep the same model. An unavailable model or account
denial allows an authorized fallback with the required capabilities. A lost report
requires [explicit recovery](references/review-budget.md#verification-and-recovery).

### Verify

Start Claude Code and check the skill is listed:

```
claude
# Type /n2i-dev-cycle — should appear in skill suggestions
# Type /agents — n2i-unit-runner, n2i-e2e-runner, n2i-diff-scanner, n2i-ci-triage, n2i-doubter, n2i-prepush-reviewer should be listed
```

### Companion hooks

Keep `hooks/scopes.py` beside `hooks/cycle.py` and `hooks/review-gate.py`.
It reads the PR history and needs no separate hook registration. The hooks share
`hooks/project_context.py` for settings. Run the CLI from the target Git root.

| Hook | Event | Purpose |
|---|---|---|
| `pre-push-secret-scan.py` | PreToolUse Bash or explicit `--check` | Require a current scan before publication. |
| `verify-gate.py` | Stop | Check matching successful evidence before a green claim. |
| `review-gate.py` | PreToolUse and Stop | Consume reservations and publication approvals, then check findings and readiness at handover. |

For Claude Code, merge [hooks/settings.snippet.json](hooks/settings.snippet.json)
into the matching arrays in `~/.claude/settings.json`. Update existing entries in
place to avoid consuming a reservation twice. Bundled installations use
[project paths](PROJECT-INSTALL.md).

With interception enabled, the hook consumes the review token. On other hosts,
run `cycle.py use` once immediately before dispatch. Follow the
[dispatch protocol](references/review-budget.md) for the token and arguments.

**Publishing requires separate authorization.** Confirm the base, due findings,
clean reviewed candidate and complete suite evidence. Run a fresh secret scan.
`cycle.py publish` records approval for one exact command. Without interception,
use `cycle.py ship` to consume that grant immediately before running the command.
A commit, push and MR/PR each need their own authorization. See [shipping steps](references/finishing.md).

After changing a hook, run its tests (standard library only, nothing to install):
`python3 -m unittest discover -s hooks/tests`. The agent files have their own
structural test: `python3 -m unittest discover -s tests`. The skill never loads these files.

For build/test **output** trimming (a separate concern), use `rtk` or the
`PreToolUse` filter in
[claude-code-starter-kit](https://github.com/muneebrbaig/claude-code-starter-kit#hooks) —
the skill does not ship its own.

## Usage

For new work, Phase 1 classifies the request as a spike, bounded change or
architectural change. A bounded low-risk or standard change can combine intent,
plan, validation, review route and branch choice in one approval. For high-risk or
architectural work, approve intent first and the independently reviewed plan
separately. Branch and worktree changes always require explicit permission.

Use `fix:` or `feedback:` to [resume an existing ticket](#feedback--fix-mode) in Phase 7.

### Discussion / Brainstorm (no ticket yet)

```
/n2i-dev-cycle "let's figure out how org admins should bulk-invite members"
/n2i-dev-cycle @docs/rough-notes-from-call.md
```

You're still deciding what to build. The skill asks clarifying questions one at a time,
proposes approaches for architectural work, and produces a **ticket / sub-ticket draft
for Product review** — then stops. Brainstorming and building are normally separate
sessions.

### From a GitLab Ticket

```
/n2i-dev-cycle #17
/n2i-dev-cycle 42
```

The skill fetches the ticket via `glab issue view`, restates the requirements,
flags gaps and checks proposed decisions against the spec. It asks for the
approval appropriate to the risk.

### From a Prompt

```
/n2i-dev-cycle "Add user name who prepared the document to the PDF report"
```

Uses the description as requirements. Classified and aligned like a ticket.

### From a Document

```
/n2i-dev-cycle @docs/feature-spec.md
```

Reads the document and extracts requirements.

A report from [`n2i-sec-audit`](https://github.com/muneebrbaig/n2i-sec-audit) works as the
document. Name the finding IDs to fix, for example
`/n2i-dev-cycle @docs/2026-10-13-security-review.md fix C3 and B5`. The skill classifies and
plans them like any other work.

### Migration Continuation

```
/n2i-dev-cycle "review and continue migration"
```

Reads migration tracking docs (e.g., `docs/migrate-web.md`), finds the next incomplete phase/sub-phase, and picks it up.

### Feedback / Fix Mode

```
/n2i-dev-cycle "fix: dropdown not loading cities after selecting a state"
```

Phase 7 reads the matching ledger and recent Git history before editing. It
preserves earlier decisions and checks the root cause with a failing test.
Debugging stops at the first cascade or after three unsuccessful hypotheses,
whichever comes first. Feedback uses the existing review budget.

## Project Detection

The skill auto-detects your project from the current working directory. No hardcoded names.

| What | How |
|------|-----|
| Backend | first `*.slnx`/`*.sln` found (≤3 levels deep); its dir = backend, basename = project |
| Frontend | dir containing `angular.json` (else nearest `package.json`) |
| Forge | `gitlab`/`github` from `origin` remote, with `glab`/`gh` fallback |
| E2E | `playwright.config.*`/`cypress.config.*`, else nearest `e2e/`/`tests/e2e` dir (≤3 levels deep) |

All project-specific input comes from the repo you're in — there is no cross-repo file:
the repo's own `CLAUDE.md` (team conventions) and an optional `.n2i-dev-cycle/notes.md`
(personal gotchas, gitignored).

### Per-repo config: `.n2i-dev-cycle/`

The ignored `.n2i-dev-cycle/` directory at the Git root holds
[project config](n2i-dev-cycle.config.example), the active `progress.md` ledger,
`archive/`, `instincts.md` and optional personal `notes.md`. Root config takes
precedence. If it is missing, the skill looks for a unique legacy config within
three levels and asks about ambiguous matches. It reads settings as data and
ignores reviewer settings exported in the shell.

Each ticket starts at F01. Resuming a ticket preserves its IDs. Phase 9 archives
completed ledgers even without new lessons. The read-only retention report flags
closed records older than 90 days and triggers duplicate consolidation above 50
lessons. Startup loads up to five relevant lessons. Deleting archives and promoting
lessons to the shared skill each require separate explicit approval. See
`references/improve.md` for the command and exclusions.

`config` keys (all optional, `KEY=value`, one per line):

| Key | Purpose |
|---|---|
| `BRANCH_PREFIX` | new-branch prefix (`work/` → `work/842-print-labels`); default: git-user initials, else `dev/` |
| `DEFAULT_SCOPE` | `backend` \| `frontend` \| `both` when both are detected. Infer from requirements or ask if unclear |
| `FORGE` | `gitlab` \| `github`, overriding remote-URL detection |
| `DB_ENGINE` | `postgres` (default) \| `sqlserver` \| `auto` — DbUp only |
| `MIGRATION_DOC` | migration-status doc filename; enables Migration mode |
| `BACKEND_VALIDATE_CMD`, `FRONTEND_VALIDATE_CMD` | Phase 5 command strings resolved into reviewed arguments. Defaults are `dotnet` / `npm` |
| `E2E_CMD` | Phase 5 e2e runner; unset → the detected runner |
| `BACKEND_STANDARDS`, `FRONTEND_STANDARDS`, `MIGRATION_STANDARDS` | path to the repo's own convention file (e.g. `backend/CLAUDE.md`); Phase 3 treats it as authoritative over `references/*` |
| `REVIEW_READ` | space-separated repo files (glossary, standards, conventions) that Phase 3 and every review prompt must read |
| `REVIEW_CHECKLIST` | one repo file of review rules (`### ` heading per rule) that every pre-push review applies; the review-gate hook checks the prompt holds each heading |
| `CODEX` | `off`, `review` or `plan+review` for authorized external reviews |
| `CODEX_FALLBACK` | `wait` or previously approved `opus` where available |
| `REVIEW_ROUNDS_MAX` | Shared batch ceiling per stage, default 1. Spare capacity never authorizes continued fixes. |
| `AGY` | `off`, `review` or `plan+review` for optional parallel opinions |
| `AGY_MODEL` | model for `agy`; default `gemini-4-hydrogen-medium` |

On the **first run in a repo** (no config found), Phase 1 proposes the file from detected
values and, with your consent, creates `.n2i-dev-cycle/config` at the git root and appends
one line to the repo's `.gitignore`:

```
.n2i-dev-cycle/
```

That `.gitignore` change is the only tracked file touched — you commit it. Decline and the
skill just uses detected values for that run. On later runs the config is the source of
truth; if `DB_ENGINE` is pinned and the codebase later disagrees (e.g. finished migrating to
Postgres), the skill flags the mismatch and asks before changing the key.

Every run, Phase 1 also confirms `.n2i-dev-cycle/` is still in `.gitignore` and scans an
existing `notes.md` for accidentally-pasted secrets — its text flows into ledger lines,
memory, and handover summaries. The startup check warns you.
A failed publication scan blocks shipping.

## Embedded References

`SKILL.md` lists the nine phases and the conditions for reading each reference.
Use its tables to load only the current phase and applicable procedures. Keep the
approval gates and review freeze in force throughout the ticket.

- **`references/models.md`** — Claude tiers, native equivalents and session handoffs
- **`references/execution.md`** — delegation boundaries and compatibility index
- **`references/ledger.md`** — ticket checkpoints and resume rules
- **`references/review-budget.md`** — multi-PR setup, deadlines, reservations, evidence reuse and recovery
- **`references/findings.md`** — severity, disposition, independent verification and due dates
- **`references/memory.md`** — optional memory integration
- **`references/intake.md`** — input modes, scope, configuration and project overrides
- **`references/branch.md`** — approved branch and worktree choices
- **`references/brainstorming.md`** — Phase 1: spike/bounded/architectural classification, approval gate, discussion→ticket and spec'd→alignment flows
- **`references/planning.md`** — Phase 3: implementation-plan format, no-placeholders rule, plan self-review
- **`references/build-loop.md`** — Phases 4–6: build order + RED→GREEN loop, review checkpoints, validate commands + noise handling + pre-push review, handover summary format
- **`references/debugging.md`** — Phase 7 (+ Phase 8 CI): root-cause-first steps, boundary instrumentation, cascade stops, parallel investigation, consolidated fixes, `fix:` cold-start resume
- **`references/finishing.md`** — Phase 8: ship gate, suite green → base confirm → push + MR → CI → cleanup → final memory + ledger line
- **`references/improve.md`** — Phase 9: what to distill, instinct shape, near-duplicate search, promotion-to-reference PR, ledger archive

**Discipline (stack-agnostic)** — the iron laws, loaded alongside the phase procedure:

- **`references/tdd.md`** — RED-GREEN-REFACTOR, test-first vs exempt scaffolding, tests that can't go red, rationalization table
- **`references/doubt.md`** — risk-based plan review
- **`references/codex.md`** — optional external role and fallback
- **`references/agy.md`** — Antigravity CLI as a one-run second opinion when `AGY` is set: placement, `scripts/agy-review.sh`, skip on failure, triage
- **`references/prepush-prompt.md`** — fixed prompt template for the pre-push reviewer: slots, standing checks
- **`references/verification.md`** — evidence-before-claims gate, claim→proof table
- **`references/diff-review.md`** — pre-push diff checks: silenced-check scan, mutation spot-check, dead-code handling, duplicated rules

**Standards (stack-specific — .NET + Angular defaults)**:

- **`references/backend-standards.md`** — 7-file entity scaffold, service/controller patterns, DbUp wire-up, xUnit + Moq testing, C# code quality
- **`references/security.md`** — multi-tenancy enforcement, `ResolveWriteContext` pattern, cross-org write checks, FK validation
- **`references/migrations.md`** — DbUp, Postgres (default) + SQL Server (`DB_ENGINE=sqlserver`) dialects, naming rules
- **`references/frontend-standards.md`** — Angular service/component patterns, cascading dropdowns, mobile-first UI, PrimeNG conventions, browser checks for UI verification

**Maintenance and installation**

- **`agents/`** — six subagent definitions (`n2i-unit-runner`, `n2i-e2e-runner`, `n2i-diff-scanner`, `n2i-ci-triage`, `n2i-doubter`, `n2i-prepush-reviewer`); link them into `~/.claude/agents/` (see Installation)
- **`scripts/install-agents.sh`** — links the agents into `~/.claude/agents/`; re-run after each pull
- **`PROJECT-INSTALL.md`** — how to bundle the skill into a team repo as a submodule, and how engineers migrate from a personal install
- **`scripts/project-sync.sh`** — SessionStart hook template for that setup; copy it into the project, don't run it from here. One hook syncs every `n2i-*` skill submodule
- **`tests/`** — structural tests for the agents, the install script and startup check, the project hook, doc references, and Contents lists: `python3 -m unittest discover -s tests`
- **`evals/scenarios.md`** — behavior scenarios with pass/fail checklists, for checking the skill on different models

Project-specific `CLAUDE.md` instructions override on conflict. A repo that keeps
its own conventions (often in
`backend/CLAUDE.md` etc.) points the `BACKEND_STANDARDS` / `FRONTEND_STANDARDS` /
`MIGRATION_STANDARDS` config keys at them, and Phase 3 treats those as authoritative.

## Variants

- **`SKILL.md`** — for [Claude Code](https://docs.anthropic.com/en/docs/claude-code) and [Codex](#codex)
- **`SKILL.qwen.md`** — for [Qwen agent](https://www.alibabacloud.com/) (parallel implementation, same lifecycle)

Use the complete directory with either manifest. On Qwen or Codex without
automatic interception, use the same CLI reservations, evidence and secret checks.
Disclose unavailable enforcement. A manual author review cannot replace independence.

The skill integrates with [claude-mem](https://github.com/anthropics/claude-mem) (if available) to:

- **Search** prior work on the same ticket/feature at the start of each cycle
- **Record** observations at key milestones (plan approved, handover, shipped; everything else goes to the ledger)
- **Resume** across sessions. Start with `"fix: ..."` to recover the ledger and Git history, supplemented by memory when available
- **Learn** — Phase 9 distills reusable patterns into `.n2i-dev-cycle/instincts.md`, surfaced (stack-filtered) at Phase 1 of later cycles; a recurring one gets proposed as a PR to the matching reference file

## Using with a different stack

The nine phases and discipline references are stack-agnostic. Only the four
standards references and a handful of detection/command defaults assume .NET + Angular.
To run the skill on any other stack — **no fork required**:

1. **Set the validation commands** in the repo's `.n2i-dev-cycle/config`:
   ```
   BACKEND_VALIDATE_CMD=cargo fmt --check && cargo build && cargo test
   FRONTEND_VALIDATE_CMD=cd "$FRONTEND" && pnpm lint && pnpm build && pnpm test
   E2E_CMD=npx playwright test
   ```
   Unset → the skill falls back to `dotnet` / `npm`. Phase 5 uses these.

2. **Point at your conventions** — either fork the four standards files for your stack,
   or (simpler) set `BACKEND_STANDARDS` / `FRONTEND_STANDARDS` / `MIGRATION_STANDARDS`
   to paths inside the repo (many teams already keep these in `backend/CLAUDE.md`,
   `web/CLAUDE.md`). Phase 3 reads the pointed-at file as authoritative; the Phase 3/4
   plan vocabulary follows from it.

3. **Ignore the DbUp bits** — `DB_ENGINE` and `references/migrations.md` are
   DbUp-specific. On another migration tool, leave `DB_ENGINE` unset and use
   `MIGRATION_STANDARDS`.

Dynamic Context detection degrades gracefully (`BACKEND=none` / `FRONTEND=none`) when
it doesn't recognize the stack — nothing to edit there.

Deeper changes (renaming phases, restructuring the spine) still mean forking `SKILL.md`
and symlinking your fork into `~/.claude/skills/`.

## License

MIT — see [LICENSE](LICENSE).
