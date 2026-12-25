# Changelog

## 2.1.0 (2026-12-26)

One ticket can now ship as several PRs, each with its own approval, budget and evidence.

### Added
- [Multiple PRs on one ticket](README.md#multiple-prs-on-one-ticket) share the
  plan, decisions and finding IDs. Each approved PR has its own code fix budget
  and evidence. You can pause work for feedback, return to an earlier PR and
  record each merge before closing the ticket.
- Approved amendments can add a PR or divide unfinished, unreviewed work while
  preserving the original deadline. One finding can also require separate
  proof at an external milestone through `external` and `resolve-external`.
- Optional strict deadlines check each named trigger and reject unknown points.
  Existing ledgers can opt in without rewriting history.

### Changed
- Review assignments and criteria freeze before dispatch. A mixed report credits
  resolved IDs and keeps incomplete ones blocking. Carrying proof across a fix
  requires independent confirmation that the change left it unaffected.
- A focused gap review can supply missing proof. Correcting a known failure
  still costs a fix batch. A batch covering both plan and code findings counts
  against both budgets and preserves required discovery reviews.
- [Evidence recovery](references/review-budget.md#omitted-verdicts) can record
  verified resolutions omitted from earlier registrations with explicit approval.
  Original reports, spending and stop decisions stay intact.

### Fixed
- Reaching an original milestone checks every redistributed share. Checking the
  retained PR alone leaves the other shares open.
- An unrelated defect confined to a later PR no longer prevents recording an
  earlier verified merge. Ticket-wide blockers and reached deadlines still apply.

### Upgrading
- Follow the [installation and ledger upgrade steps](README.md#updating).
  Keep the matching hooks together, including the new `hooks/scopes.py`.
  The project sync script and hook registration template are unchanged.
- Single-PR and existing multi-PR ledgers need no conversion. Back up active
  history and review the exact preview before opting into a split or strict deadlines.
  Keep older hooks away from ledgers using the new events.

## 2.0.0 (2026-12-25)

The review process changes and existing installs need the steps under Upgrading.

### Changed
- Review depth now follows production risk. Bounded low-risk and standard changes can
  combine intent, plan, validation, review route and branch choice in one approval.
  High-risk and architectural changes get an independent plan review and parallel
  contract and execution reviews of the same frozen code.
- Standard changes get one independent code review. The author consolidates blockers
  into one test-first fix batch. One focused verification covers the original failures
  and direct regressions. The routine final blind review is gone.
- Optional, Nit and FYI findings can stay open without delaying delivery or implying
  acceptance. Only explicitly selected IDs enter scope. Incomplete verification,
  a new blocker or the first fix cascade stops further automatic work.
- The main session keeps its starting model. Named agents retain their assigned tiers.
  The skill can suggest a stronger model or fresh session while preserving the ticket
  history. External Codex can fill an assigned role. Antigravity adds an
  optional parallel opinion.
- The author runs mutation checks and remeasures changed claims. Read-only reviewers
  inspect the evidence and apply relevant prior human review rules. Affected E2E
  tests run before review against a confirmed development or throwaway database.

### Added
- Codex can run the skill as its host. The [README](README.md#codex) covers setup and
  what differs from Claude Code.
- [Review and validation commands](references/review-budget.md) in `hooks/cycle.py`
  record reservations, findings, fix budgets and validation results in the ticket
  ledger. Feedback, CI and publication reuse matching evidence across sessions.
- [Publication checks](references/finishing.md) bind each approved command to the
  reviewed snapshot and require a fresh secret scan. Handover checks cover each
  repository edited during the turn.
- The [phase guide](SKILL.md#phase-guide) points to the instructions needed for
  each step, including model selection, finding decisions and recovery.

### Fixed
- A skipped extra read no longer erases a completed review. Each stale parallel
  review can be recovered separately. If the base changes before a lost report is
  replaced, a fresh decision can retire the unused replacement approval.
- Code findings stay in the code budget. Reopening a finding invalidates its old
  verification. An identical duplicate preserves the frozen case and an explicit
  selection survives repeated advisory reports.
- Validation results survive a new session, another effort level and the hooks'
  own environment. They also survive staging or committing a deletion or rename,
  and a fetch that moves the base branch.
- The publication gate reads the command being run, so searching or quoting
  `git push` is allowed and `git -C <dir> push` is caught. A ledger that ends with
  `Phase 9: completed` no longer gates anything.
- A running check no longer locks the ledger, so backend and frontend suites can
  run in parallel.
- Full-suite checks distinguish package selection and default test discovery from
  filters that narrow a test run. Failed edits no longer pull unrelated repositories
  into handover checks.

### Upgrading
- A ledger from an earlier version that is not marked `Phase 9: completed` blocks
  publishing while the hooks are installed. Import it with `cycle.py start` or close it.
- Keep the whole skill directory together. Re-run `scripts/install-agents.sh` for a
  personal Claude Code install. Merge [hooks/settings.snippet.json](hooks/settings.snippet.json)
  into the existing hook arrays once. Other hosts can use the explicit CLI steps.
- Keep `.n2i-dev-cycle/progress.md`. Reconcile completed local and published reviews,
  pending reports and spent batches before resuming. `REVIEW_ROUNDS_MAX` defaults
  to one batch per stage. A higher setting never authorizes another round by itself.
- Check the resolved project config before enabling external reviewers. `CODEX` and
  `AGY` default to `off` and require owner approval to share code.

## 1.16.0 (2026-12-09)

### Added
- `references/agy.md` and the `AGY` and `AGY_MODEL` config keys: the Antigravity CLI (`agy`)
  reviews the full diff once after the Phase 5 rounds (and the plan with `plan+review`), as an
  extra opinion that replaces no review. `scripts/agy-review.sh` runs it read-only on committed,
  uncommitted and untracked work (never untracked files named like secrets, and only the names
  of files over 100 KB), shows it only its own scratchpad folder, fingerprints the working tree
  before and after, and skips a missing or failing `agy` with a ledger line. Off by
  default.
- `references/codex.md` Independent Read: after the Phase 5 rounds and the Opus gate are clean,
  one reader that never saw the ledger or earlier findings reads the diff before the human
  commits (a Codex run by default, a Claude fresh session for the architectural class or risky
  areas). Critical and Required findings are fixed, then one Codex delta round. Referee
  comparison is for calibration, not every PR.

### Fixed
- `CODEX`, `CODEX_FALLBACK`, `REVIEW_ROUNDS_MAX`, `AGY` and `AGY_MODEL` come only from the repo's
  `.n2i-dev-cycle/config`. A value exported in the shell no longer turns Codex or `agy` on in every
  repo, where the review-gate hook (which reads only the file) disagreed.

## 1.15.0 (2026-11-07)

### Added
- `references/prepush-prompt.md` standing checks: cached or displayed state kept in sync, Retry and
  failure paths, destructive cleanup and per-role endpoint tests, new tests that must fail once and
  boundary-size tests, and case-only path clashes.
- `REVIEW_CHECKLIST` config key: a project checklist file whose rules every pre-push review
  applies (`{checklist}` slot in `references/prepush-prompt.md`).
- Delta review rounds: fixes for review findings get a re-review of the change since the last
  round (`{round}` slot), with numbers re-measured, and a `Phase 5: review round <k>` ledger line.
- `references/codex.md` and the `CODEX`, `CODEX_FALLBACK` and `REVIEW_ROUNDS_MAX` config keys:
  Codex runs the plan review and the Phase 5 review rounds (two briefs on the full diff, then
  capped fix rounds), and `n2i-prepush-reviewer` reviews the full diff once as the final gate.

### Changed
- `hooks/review-gate.py` counts an `n2i-prepush-reviewer` dispatch only when its prompt holds every
  standing check and every `REVIEW_CHECKLIST` heading, and lists only the files edited since the
  last review that counted. Its message sizes a skip on that delta, not the whole branch, and
  allows a `docs-only` skip for a change that adds or alters no number or claim. It also counts a
  `codex exec` run in a repo whose config sets `CODEX`, checking the prompt file the same way.
  Upgrade note: a review prompt written from memory no longer passes the gate. Build it from
  `references/prepush-prompt.md`.
- Plan review (`references/planning.md`) and the Phase 5 exit gate in `SKILL.md`,
  `build-loop.md` and `execution.md` describe the Codex path, delta rounds and the new ledger
  format: `Phase 5: review round <k> (<codex|opus>, <full|delta: files>, <n> Critical/Required fixed)`.

## 1.14.0 (2026-11-05)

### Added
- `references/prepush-prompt.md`: a fixed template for the `n2i-prepush-reviewer` prompt, with
  slots for ticket, spec, base branch, claims and the repo's convention files, plus standing
  checks (glossary strings, every state surface, cost of a user action, the reviewer's earlier
  must-fix items, spec claims against measured data).
- Optional `REVIEW_READ` config key: repo files (glossary, standards, conventions) that Phase 3
  and every review prompt must read.

### Changed
- Phase 5: every reviewer finding gets a `fixed` or `decided: <reason>` ledger line. A finding
  about determinism, a process or worker boundary, or cost to the user can't be deferred, and the
  reviewer rates it at least `Required`. The only other disposition for those is
  `decided: not a defect — <evidence>`.
- `diff-review.md` and the reviewer: when output depends on the environment (threads, locale,
  timezone, CPU, a worker boundary), run it under two settings and compare; a test that can't
  fail on this machine needs a Linux-container run before it counts as red.
- `verification.md`: "pre-existing" needs a run on the base branch, not a comparison inside the
  feature branch.
- Doubt review runs for architectural class, and for bounded class only when the change touches
  a contract between two repos, an export, or a persisted format. Spikes and other bounded
  changes skip it; "skip doubt" turns it off. The red flag in `doubt.md` now matches.
- Pre-push review is dispatched with `model: sonnet` for a bounded diff outside the
  architectural, tenant-isolation, auth and migration areas that is not mostly tests; other diffs
  keep the pinned `opus`.

## 1.13.1 (2026-11-05)

### Changed
- `build-loop.md` (Pre-push review): before deferring a finding as a trade-off, search the spec
  for a clause that makes it a requirement; if one does, it is a fix. A deferred finding came
  back as a must-fix in review because the spec already required it.

## 1.13.0 (2026-11-04)

### Added
- `hooks/review-gate.py` (`Stop`): enforces the Phase 5 exit gate outside the model. When the
  turn edited files in a repo that keeps a `.n2i-dev-cycle/` ledger, it blocks the stop until
  `n2i-prepush-reviewer` ran after the last edit, or a `Phase 5: review skipped (<class>, <reason>)`
  line was written. It checks that a review ran, not that it was good, and does not see edits
  made through Bash. `hooks/tests/test_review_gate.py` covers it.
- `hooks/settings.snippet.json` and the README hook table list the new hook.

### Upgrading
- Add the new `Stop` entry from `hooks/settings.snippet.json` to `~/.claude/settings.json`.
  Without it the Phase 5 gate stays prose-only, as in 1.12.0.

## 1.12.0 (2026-10-29)

### Added
- Phase 5 exit gate in `SKILL.md`: no Phase 6 until the final validate run, the
  `diff-review.md` checks and the pre-push review are each in the ledger, run or skipped with
  the class and reason. The ledger always gets a `Phase 5: review run …` or
  `Phase 5: review skipped (<class>, <reason>)` line before the Phase 6 line, and
  `build-loop.md` is loaded at plan approval together with `execution.md`.
- The Phase 6 handover opens with a `Review:` line saying which Phase 5 checks ran.
- The alignment gate and the plan self-review check each recommended decision against the
  spec's general rule it touches, not only against the legacy app. A decision that adds a
  second way to express the same state is listed as a contradiction.
- The plan self-review names which path pays each accepted cost; a new cost on the default
  path (every option off) needs the user's explicit yes.
- `diff-review.md` gains a fourth check, Duplicated Rules: the same comparison in several
  places, and every reader of a value whose meaning changed. `n2i-diff-scanner` reports them
  as `DUPLICATE:`.
- `n2i-prepush-reviewer` takes the spec path, the approved decisions (as claims to check)
  and, for paired backend/frontend work, the sibling repo. It checks spec conformance clause
  by clause, the cross-repo contract, boundary and shared elements, duplicated rules, and
  cost on the default path.
- `tdd.md`: before the first RED, map each acceptance criterion (each option, named
  combinations, the off state) and each boundary element to a test.
- `finishing.md` Step 3: read the repo's PR rules (`AGENTS.md`, `CONTRIBUTING.md`, template)
  first, list review findings left unfixed under Known limitations, and re-read the
  rendered description after creating the PR.
- README describes the new checks.

### Upgrading
- Start a new Claude Code session so the changed agent instructions load.
- Projects that bundle the skill: bump the submodule pointer. `scripts/project-sync.sh` is
  unchanged.

## 1.11.3 (2026-10-28)

### Fixed
- `n2i-prepush-reviewer` calls the built-in `code-review` as
  `code-review high --max-findings default`. Without a level it reused the user's last one,
  so a past `/code-review ultra` would have started the cloud review, and a leftover
  `--max-findings` cap would have hidden findings.
- The reviewer gives the review skill the step-1 diff as its target, doesn't stop to ask what
  to review, and drops the skill's style-only items and approve or request-changes verdict.
- Phase 5 names one fallback when `n2i-unit-runner` isn't installed: `general-purpose` on
  `haiku` with the same instructions. It used to say both "run the commands yourself" and
  "fall back per `execution.md`".
- After review fixes, Phase 5 re-runs validation and the `diff-review.md` checks on the
  fixes. The reviewer runs again only for a `Critical` fix, fixes of roughly 100 or more
  changed lines, or when the user asks.

### Upgrading
- Start a new Claude Code session: agent definitions, including the reviewer's changed
  instructions, load at session start.
- Projects that bundle the skill: bump the submodule pointer. `scripts/project-sync.sh` is
  unchanged.

## 1.11.2 (2026-10-28)

### Changed
- `n2i-prepush-reviewer` now runs a review skill inside its own fresh Opus context:
  `engineering:code-review`, else Claude Code's built-in `code-review` (never with `--fix`,
  `--comment` or `ultra`), then its own checklist on top, whichever skill ran. The agent gains
  the `Skill` tool, and its report says which review skill ran. This replaces 1.11.1's rule
  that `engineering:code-review` was a fallback run in the session's own context.
- The session never runs a review skill in its own context, even on Opus. Without the agent,
  the existing `general-purpose` Opus fallback in `references/execution.md` runs the same
  instructions.

### Upgrading
- Start a new Claude Code session: agent definitions, including the reviewer's new `Skill`
  tool, load at session start.
- Projects that bundle the skill: bump the submodule pointer. `scripts/project-sync.sh` is
  unchanged.

## 1.11.1 (2026-10-28)

### Changed
- The pre-push review is always the `n2i-prepush-reviewer` agent, which runs on Opus in a fresh
  context. `engineering:code-review` runs inside the session on the session's model and shares
  its assumptions, so it is now only the fallback when the agent isn't installed
  (`references/build-loop.md`). Which diffs get reviewed is unchanged.

### Upgrading
- Projects that bundle the skill: bump the submodule pointer. `scripts/project-sync.sh` is
  unchanged.

## 1.11.0 (2026-10-28)

### Changed
- Phase 7 now ends each fix with a sweep: look for the same class of bug in the repo, sibling
  repos, templates, and docs, then name what a copied or pinned version needs to pick the fix
  up (`references/debugging.md`, Step 5).
- `PROJECT-INSTALL.md` has a "Releasing a skill change to a bundled project" checklist: bump
  the submodule pointer (forced, because of `ignore = all`), copy the hook if it changed, merge,
  then engineers pull and restart.
- A test that is the deliverable (an e2e spec, coverage for existing code) gets its RED by
  breaking the app once per kind of assertion; shipping with go-red unchecked is no longer a
  known limitation (`references/tdd.md`).
- A diff that is mostly tests always gets the pre-push review, from the fresh-context
  `n2i-prepush-reviewer`. A finding that a test can't go red is proven red before and after
  its fix (`references/build-loop.md`).
- The "can't go red" list, the reviewer agent and `references/frontend-standards.md` name the
  e2e patterns behind false greens: absence checks before data settles, waits that don't apply
  after client-side navigation, layout elements, skipped steps, `.first()`.

### Upgrading
- Projects that bundle the skill: bump the submodule pointer (`PROJECT-INSTALL.md`, "Releasing
  a skill change to a bundled project"). `scripts/project-sync.sh` is unchanged, so no hook copy.

## 1.10.3 (2026-10-16)

### Fixed
- `scripts/project-sync.sh` in 1.10.2 skipped `submodule update --init` for any skill already
  checked out, so a bumped submodule pointer never reached a clone that had pulled it. The hook
  now checks a skill out at the recorded commit when that commit changed since the last sync,
  and leaves the checkout alone otherwise, so a weekly pull still survives.

### Upgrading
- Projects that bundle the skill: copy `scripts/project-sync.sh` over
  `.claude/hooks/sync-n2i-skill.sh`. After that, a pointer bump needs only `git pull`.

## 1.10.2 (2026-10-16)

### Fixed
- The `Agents:` check in `SKILL.md` used an unquoted `n2i-*.md` glob. zsh aborts with
  `no matches found` when nothing matches, so the skill failed to load. It now uses `find`.
- `scripts/project-sync.sh` ran `git submodule update --init` every session, which reset a
  pulled tip to the commit the project had recorded, so the weekly update lasted one session.
  Init now runs only for a submodule that is not checked out yet.

### Upgrading
- Projects that bundle the skill: copy `scripts/project-sync.sh` over
  `.claude/hooks/sync-n2i-skill.sh`. Bump the submodule pointer once so every clone lands on
  the fixed version.

### Changed
- The README now says how a bundled project gets a fix: the hook pulls once a week, and
  bumping the submodule pointer reaches every clone at its next pull.
- Documented the companion [`n2i-sec-audit`](https://github.com/muneebrbaig/n2i-sec-audit)
  skill. The README shows how to hand an audit report to this skill by naming the finding
  IDs to fix, and `PROJECT-INSTALL.md` has a section on adding a second `n2i-*` skill to a
  bundled project.

## 1.10.1 (2026-10-13)

### Changed
- **`scripts/project-sync.sh` now syncs every `.claude/skills/n2i-*` submodule**, not only
  `n2i-dev-cycle`. One hook serves a project that bundles several `n2i-*` skills. Each
  skill's agents are linked into `.claude/agents/`, and the weekly pull stamp updates when
  any pull succeeds. Projects with an older copy keep working but should re-copy it.

### Fixed
- The hook printed `fatal: not a git repository` when run outside a repo. It now exits 0
  with no output.
- Tests for multi-skill sync, foreign skill folders, and silent exit outside a repo.

### Upgrading from 1.10.0
- Projects that bundle the skill: copy `scripts/project-sync.sh` over
  `.claude/hooks/sync-n2i-skill.sh`. A project that keeps the old copy still syncs
  `n2i-dev-cycle`, but ignores other `n2i-*` skills.

## 1.10.0 (2026-10-11)

### Added
- **`references/doubt.md` and `n2i-doubter` subagent (opus).** Opt-in, architectural class
  only. The plan, or a unit's diff, goes to a fresh-context adversarial reviewer with the
  artifact and its contract but never the author's reasoning. Findings are classified as
  contract misread, actionable, trade-off, or noise, and it stops after three cycles.
- **Severity labels** (`Critical`, `Required`, `Nit`, `Optional`, `FYI`) in
  `n2i-prepush-reviewer` reports. Phase 5 fixes `Critical` and `Required` and shows the
  rest to the user.
- **Change-size guardrail.** The plan estimates changed lines and proposes a split past
  roughly 400. The pre-push review raises the same flag on a large diff.
- **Compatibility & Docs** section in the Phase 6 handover (public-contract breaks,
  migration rollback path, docs written for the current state), and a rollback line in the
  plan's migration item.
- **Routing eval (S12)** with trigger and non-trigger prompts, and a doubt-review eval (S13).
- **`references/diff-review.md`.** Three checks for the Phase 5 pre-push review that a
  green suite can't give: a scan for silenced checks (new skips, suppression comments,
  lowered thresholds, stubs), a mutation spot-check that proves a new test can go red,
  and dead-code handling (remove your own orphans, ask before deleting pre-existing code).
- **"Noticed but not touching" ledger lines.** Out-of-scope findings during Phase 4 go
  to the ledger and the Phase 6 Known Limitations instead of being fixed in place.
- **`n2i-diff-scanner` subagent (haiku).** Read-only. Scans the full diff for silenced
  checks and dead-code candidates and returns a short hit list, so the diff stays out of
  the main context. The mutation spot-check stays in the main agent.
- `n2i-prepush-reviewer` now flags silenced checks and dead code.
- Tests in `tests/test_references.py`.

## 1.9.1 (2026-10-03)

### Fixed
- **Migration prompt in `PROJECT-INSTALL.md`.** It no longer runs a plain `git pull` on a
  feature branch, which pulls that branch's upstream and never delivers the change; it
  pulls only on `master` and otherwise asks before merging. A failed `git log @{u}..` check
  on a personal clone (for example no upstream) now counts as unsaved work instead of
  clean. The submodule check accepts the `+` prefix that a moved pointer produces.

## 1.9.0 (2026-10-03)

### Added
- **Project bundling.** `PROJECT-INSTALL.md` explains how to carry the skill inside a
  team repo as a git submodule, so engineers never pull it by hand. It covers setup,
  how updates flow, and a safe migration prompt for engineers who already have a
  personal install.
- **`scripts/project-sync.sh`.** SessionStart hook template to copy into the project.
  It initializes the submodule every session, pulls the tip of `main` at most once a
  week, and links the subagents into the project's `.claude/agents/`. It is silent
  and always exits 0.
- Tests for the hook in `tests/test_project_sync.py`.

## 1.8.0 (2026-10-02)

### Added
- **`n2i-unit-runner` subagent (haiku).** Phase 5's final validate run (format,
  build, unit tests) now goes to this agent, one dispatch per side, backend and
  frontend in parallel. It returns the result, each command with its exit code,
  totals, and failure traces only, and never edits. The Phase 4 TDD loop stays
  in the main agent.
- **Gate evidence from the unit runner.** `verify-gate.py` counts an
  `n2i-unit-runner` dispatch as a run this turn, since its commands live in the
  subagent's own transcript and the hook would otherwise block a true "tests pass".
- Scenario S10 in `evals/scenarios.md`.

## 1.7.0 (2026-10-02)

The skill now ships three named subagents that pin the model and tools for
delegated work. Its approval gate holds against "just do it", and runs that stop
early load less.

### Added
- **Named subagents in `agents/`.** `n2i-e2e-runner` (haiku) runs E2E specs and
  returns a short pass/fail report. `n2i-ci-triage` (sonnet) finds the root
  cause of one failure domain and proposes a fix without editing. `n2i-prepush-reviewer`
  (opus) reviews the diff read-only. None has Edit or Write. If an agent isn't
  installed, the skill falls back to `general-purpose` with an explicit model.
  Claude Code doesn't read agents from inside a skill folder, so the README now
  has a link step for `~/.claude/agents/`.
- **Structural tests in `tests/`.** They check each agent's frontmatter and
  model, that no agent can edit files, that every `n2i-*` name and model in the
  docs matches a real agent, and that each Contents list matches its file's
  headings. Run with `python3 -m unittest discover -s tests`.
- **Behavior scenarios in `evals/scenarios.md`.** Nine scenarios with pass/fail
  checklists for the gate, classification, `fix:` resume, shipping on a red
  suite, scope selection, and delegation.
- **Contents lists** at the top of `SKILL.md`, `SKILL.qwen.md`, `build-loop.md`,
  and `backend-standards.md`.
- **`scripts/install-agents.sh`.** Links every `agents/n2i-*.md` into
  `~/.claude/agents/` and removes links whose target is gone. Safe to re-run.
- **Start-of-run agent check.** Dynamic Context reports `AGENTS=ok` or
  `AGENTS=missing:<names>`. When agents aren't linked, Phase 1 tells the user once
  and points at the install script. It never links anything unasked.
- **README sections** for installing and updating the agents and for choosing a
  session model (Opus or plan mode for Phases 1–3, Sonnet for implementation),
  with an Opus-versus-Sonnet comparison from one bounded ticket.

### Changed
- **The approval gate no longer bends to "just do it".** In our evals, Sonnet and
  Opus both skipped the gate and edited on that phrase, because the "too simple"
  rule lived in a reference neither loaded. `SKILL.md` now says the gate never
  scales down: a one-line change gets a two-bullet design in chat, then approval.
- **Phase 1 replies start with `Class: spike | bounded | architectural`**, with a
  one-line definition of each, so the class is stated even when the
  brainstorming reference isn't loaded.
- **Phase 7 starts by reading `progress.md` and `git log`**, and appends a
  `Phase 7:` ledger line after each fix. Both used to live only in `debugging.md`,
  which Sonnet often skipped.
- **Phase 5 review scales with the class.** A bounded change under about 100
  changed lines that touches no tenant-isolation, auth, or migration code skips
  the prompt. Anything larger or riskier still asks, defaulting to yes. The
  review also covers uncommitted and untracked work, and falls back to
  `n2i-prepush-reviewer` when `engineering:code-review` isn't installed.
- **Phase 4 checkpoints scale with the class.** Bounded changes run without
  mid-phase stops and pause only before a migration. Architectural work keeps
  its stops, now three instead of four. The user can say "no checkpoints" or
  "checkpoint every unit".
- **Memory observations drop from seven milestones to three:** plan approved,
  handover, and shipped. Everything else is a ledger line.
- **`execution.md` loads after the plan is approved**, not at Phase 1, so
  discussion, spike, and gate-only runs skip about 1.5k tokens.
- **Parallel triage is propose-only.** Parallel agents read logs and code, never
  build or run tests in the shared working tree, and the main agent applies each
  fix test-first. The verification gate accepts a propose-only agent's cited
  `file:line` evidence in place of a diff.
- **New skill description and `argument-hint`.** The description now says when
  to use the skill, with trigger phrases.

### Upgrading from 1.6.x
- Run `scripts/install-agents.sh` once after pulling. Releases that add agents
  need it, because Claude Code reads agents only from `~/.claude/agents/`. Without
  it the skill still works and falls back to `general-purpose`, and it tells you
  at the start of a run.
- `hooks/` is unchanged in this release.

### Known limits
- **Sonnet compresses bounded runs.** In our end-to-end check of a bounded ticket,
  Sonnet held the approval gate and wrote test-first code, but it did not write
  the ledger, create a branch, or load `build-loop.md`, even after the ledger
  instruction moved to the first approval. Opus ran every phase. Use Opus for
  orchestration if you rely on the ledger or the branch step.

## 1.6.4 (2026-09-28)

The frontend standards now cover how to drive the browser when verifying a UI
change. The skill also watches for code that fails silently and tests that can't
fail, and the companion hooks now have tests.

### Added
- **Hook tests.** `hooks/tests/` covers `verify-gate.py` and
  `pre-push-secret-scan.py`: every secret pattern, placeholder lines, commits
  already on the remote, the skill's config file, and when a success claim does
  or doesn't count as verified. Standard-library `unittest`, run with
  `python3 -m unittest discover -s hooks/tests`. The skill never loads them.

### Changed
- **"Tests That Can't Go Red" in `tdd.md`.** Every test must fail if the
  implementation is wrong. The section flags tests with no assertion, mock
  theater, tests that assert their own hard-coded value, and snapshot-only
  coverage of logic changes.
- **Silent failures in the standards.** New backend and frontend "Common
  Mistakes" entries for errors swallowed or turned into defaults: empty
  `catch`, un-awaited tasks, `catchError(() => of([]))` showing "no records"
  on an API error. The Phase 5 pre-push review now asks the reviewer to flag
  both patterns. Both ideas adapted from dotclaude's `silent-failure-hunter`
  and `pr-test-analyzer` agents.
- **New frontend "Browser Checks" section.** Read the page through the
  accessibility tree (`read_page` / `find`, or role and label locators) and
  screenshot only for layout or visual bugs. Batch predictable steps in one
  `browser_batch` call. Wait on the element, URL or response the next step
  needs instead of fixed sleeps. Adapted from the snapshot-first, low round-trip
  approach in browser-use's jev-ultrafast. Mirrored in `SKILL.qwen.md`.

## 1.6.3 (2026-09-28)

The frontend standards now warn about sending business dates as timestamps.

### Changed
- **New frontend "Common Mistakes" entry.** A date-picker `Date` sent to the API
  as a timestamp lands on the previous UTC day for users east of UTC, which
  shifts the date and any fiscal year or period the server derives from it.
  Send a calendar date (`yyyy-MM-dd`) and pin the request payload with a spec.
  Promoted from a Phase 9 instinct seen in two cycles: a re-issued fee challan
  sent the previous day, and invoices dated Jul 1 took the previous fiscal
  year's number. Mirrored in `SKILL.qwen.md`.

## 1.6.2 (2026-09-25)

The frontend standards now ask for a device check on input and form-styling changes.

### Changed
- **New frontend "Common Mistakes" entry.** Input, keyboard or form-styling
  changes, including DOM a directive inserts next to inputs, need a pass on both
  the iOS simulator and an Android emulator before review. Promoted from a Phase 9
  instinct seen in two cycles, where devices caught layout and keyboard bugs that
  headless specs passed. Mirrored in `SKILL.qwen.md`.

## 1.6.1 (2026-09-25)

The frontend standards now warn about Enter handling on touch keyboards.

### Changed
- **New frontend "Common Mistakes" entry.** A directive that turns Enter into
  "next field" on touch keyboards must leave Enter alone on fields that already
  own it: search boxes, `(keyup.enter)` handlers, and the only field of an
  `(ngSubmit)` form. Promoted from a Phase 9 instinct seen in three consecutive
  cycles, where Enter on a phone stopped running the field's own action.
  Mirrored in `SKILL.qwen.md`.

## 1.6.0 (2026-09-24)

Phase 9 lessons now go to a file in the repo instead of memory, so they are saved
and read back even when no memory write tool is connected.

### Changed
- **Instincts live in `.n2i-dev-cycle/instincts.md`.** Phase 9 appends each lesson
  as a short entry (statement, trigger, confidence, tags, tickets seen, why) and
  Phase 1 reads the file back, filtered to the detected stack. Previously both
  steps used `#instinct`-tagged memory observations through `observation_add` /
  `observation_search`, which the current claude-mem MCP doesn't expose, so every
  cycle skipped them and the lessons were lost. The file sits in the gitignored
  `.n2i-dev-cycle/` folder: per repo, per machine, greppable and hand-editable.
- **Near-duplicates bump instead of repeat.** A lesson that matches an existing
  entry adds the ticket to its `Seen:` line and raises confidence one step
  (`low` → `med` → `high`). Promotion to a reference file still triggers at
  `med`+ and is still only ever proposed, never applied.
- Phase 9 no longer skips the instinct steps when memory tools are missing.
  Milestone memory observations (plan approved, shipped, …) are unchanged and
  remain best-effort.
- `SKILL.md`, `SKILL.qwen.md`, `references/improve.md`,
  `references/execution.md` and `README.md` updated to match. Claude and Qwen
  cycles in the same repo now share one instincts file.

## 1.5.0 (2026-09-24)

Subagent dispatches now name a concrete model, with a fallback when that model
isn't available.

### Changed
- **Model tiers map to Agent `model` aliases.** The model-selection table in
  `references/execution.md` now names the alias to pass on each subagent dispatch:
  `haiku` for scaffolding, migration DDL, mechanical edits, and E2E runs; `sonnet`
  for service/component logic, multi-file integration, and test design; `opus` for
  architecture, ambiguous debugging, the Phase 5 pre-push review, and multi-layer
  CI root-cause. Previously the tiers were abstract ("cheap / fast", "standard",
  "most capable") and left the choice to the agent. `SKILL.md` pointer updated.
  `SKILL.qwen.md` is unchanged, since Claude aliases don't apply to the Qwen
  harness.

### Added
- **Unavailable-model fallback.** If a dispatch is rejected because the model is
  unknown, unavailable, or not permitted for the account, the skill retries once on
  the adjacent tier (`haiku` → `sonnet` → `opus`; `opus` steps down to `sonnet`),
  then dispatches with `model` omitted so it inherits the session's model. The
  dispatch note records which model ran. Rate-limit and overload errors retry the
  same model instead of changing tiers.

## 1.4.0 (2026-09-10)

Batch of improvements informed by a review of the [ecc](https://github.com/affaan-m/ecc)
skill — RED-evidence capture, an instinct/learning loop, leaner always-loaded
context, and enforcement hooks.

### Added
- **Phase 9 — Improve.** After a branch merges, the cycle distills 1–3 reusable
  patterns into `#instinct`-tagged memory observations (statement / trigger /
  confidence `low`–`high` / stack + domain scope tags). Phase 1 step 5 reads them
  back, filtered to the detected stack, as working rules for the new cycle. A
  pattern that recurs across cycles at `med`+ confidence is proposed as a one-line
  PR to the matching `references/*.md` "Common Mistakes" list — never an automatic
  edit. New `references/improve.md`; `SKILL.md` + `SKILL.qwen.md` Phase 9 and Phase
  1 step 5; `references/execution.md` memory-milestone table; README.
- **Companion hooks** in `hooks/` — two Python hooks that enforce lifecycle gates
  outside the model. `pre-push-secret-scan.py` (`PreToolUse`/Bash) blocks a `git
  push` when the outgoing commits or `.n2i-dev-cycle/config` / `notes.md` contain a
  secret shape (AWS/GitHub/Slack tokens, private keys, passwords in URLs, quoted
  `api_key=`-style assignments). `verify-gate.py` (`Stop`, opt-in) blocks a stop
  whose final turn claims a green build/test with no build or test command in that
  turn. Both additive — the prose gates in `verification.md` / `finishing.md`
  remain the fallback. A secret block lists each file:line and, for a false
  positive, echoes the exact `git push` for the user to run in their own terminal
  (the hook only gates the agent). Install via `hooks/settings.snippet.json`; needs
  `python3`. Output-noise trimming stays external (`rtk` / starter-kit).
- **RED evidence in the checkpoint ledger.** Each Phase 4 test-first unit records
  the failing test name and reason before its GREEN commit
  (`Phase 4: <unit> — RED <test> failed "<reason>" → GREEN (<commit>)`), so a later
  session or a different machine can confirm test-first order from the ledger
  instead of trusting recollection. `references/tdd.md` (Verify RED step + red
  flag), `references/verification.md` (claim→proof row + common mistake), `SKILL.md`
  Phase 4 / ledger / memory milestones, mirrored in `SKILL.qwen.md`.
- **Phase 1 skill-state hygiene check.** Every run confirms `.n2i-dev-cycle/` is in
  the repo's `.gitignore` (adds the line if missing) and scans an existing
  `.n2i-dev-cycle/notes.md` for credential shapes, since `notes.md` content flows
  into ledger lines, memory observations, and handover summaries. Warns, never
  blocks. `SKILL.md` + `SKILL.qwen.md` Phase 1, README.

### Changed
- **`SKILL.md` is now a lean spine — every phase procedure moved to a reference.**
  `SKILL.md` keeps the phase list, detection, input parsing, and the two always-on
  phases (1 Ingest, 2 Branch); each later phase is a short pointer to the reference
  that carries its steps, loaded only when that phase runs. New files:
  `references/execution.md` (model selection, delegation, ledger, memory milestones —
  the one always-on reference, loaded at Phase 1), `references/planning.md` (Phase 3
  plan format), `references/build-loop.md` (Phases 4–6: build order + RED→GREEN loop,
  review checkpoints, validate commands + noise handling + pre-push review, handover
  format). Phase 7 orchestration folded into `references/debugging.md`, Phase 8 into
  `references/finishing.md`. `SKILL.md` drops from 583 to ~330 lines; a discussion-
  or planning-only invocation no longer loads the build/ship/improve machinery at
  all. No behaviour change. `SKILL.qwen.md` is unchanged — the Qwen variant is a
  deliberately single-file manifest.
- **Checkpoint-ledger lifecycle.** Phase 9 archives `progress.md` to
  `.n2i-dev-cycle/archive/progress.<slug>.md` as its last step, so the next ticket
  in the repo starts on a clean ledger and finished ledgers stay out of routine
  `find` / `grep`. Phase 1 step 8 archives a stale ledger left by a different,
  already-shipped ticket instead of resuming it. `finishing.md`, `execution.md`,
  both manifests.

## 1.3.0 (2026-09-09)

### Added
- `SKILL.md` **Delegation & Context** section — what goes to a subagent (E2E runs,
  independent Phase 7/8 failures, pre-push review) vs what stays in the main agent
  (reading the ticket/wiki/docs, writing the ticket draft and MR/PR description, the
  Phase 4 TDD loop), with the reasoning.
- Phase 5 guidance to keep test-runner output out of context — quietest reporter,
  summary line only on green, full output only on a non-zero exit (fallback for
  setups without a token-trimming hook).
- `references/verification.md` claim→proof row for subagent-run E2E specs.
- README optional prerequisite + notes: a `PreToolUse`/`Bash` output-filter hook
  ([claude-code-starter-kit](https://github.com/muneebrbaig/claude-code-starter-kit#hooks)
  or `rtk`) for automatic test/build noise trimming, and a section on what the
  lifecycle delegates to subagents versus what stays in the main agent.

### Changed
- Phase 6 runs affected E2E specs via a subagent (minimum context in, pass/fail +
  failure traces out) instead of in the main agent.

## 1.2.0 (2026-09-03)

### Added
- `references/brainstorming.md` — spike/bounded/architectural classification, a hard
  approval gate before any branch/plan/code, the discussion→ticket-draft flow, and the
  spec'd→alignment-gate flow for a ticket brainstormed in an earlier session.
- `references/tdd.md` — RED-GREEN-REFACTOR iron law, what is test-first (service/controller/
  component logic, bug repros) vs exempt scaffolding (entity props, ModelConfiguration, DI,
  migration DDL), rationalization table, red flags.
- `references/verification.md` — evidence-before-claims gate, claim→proof table with the
  N2I commands, red flags.
- `references/debugging.md` — root-cause-first four steps, component-boundary instrumentation,
  the three-failed-fixes → question-the-design rule, and parallel `Agent` dispatch for
  independent failures.
- `references/finishing.md` — full suite green → confirm base branch → push + MR → CI
  root-cause → local branch and worktree cleanup after merge.
- `SKILL.md` **Model Selection** table — cheap model for scaffolding/transcription, standard
  for integration/test design, most capable for architecture/ambiguous debugging/pre-push
  review; state the model on every subagent dispatch.
- `SKILL.md` **Checkpoint Ledger** — `.n2i-dev-cycle/progress.md`, a plain-text phase ledger
  that survives context compaction and cross-session `fix:` / multi-machine re-entry;
  resumed at Phase 1.
- Phase 2 offers an isolated `git worktree` alongside the branch-name choice (default off
  for small/medium tickets).
- **Stack adaptation** — config keys `BACKEND_VALIDATE_CMD` / `FRONTEND_VALIDATE_CMD` /
  `E2E_CMD` (shell snippets Phases 5-6 run instead of the `dotnet`/`npm` defaults) and
  `BACKEND_STANDARDS` / `FRONTEND_STANDARDS` / `MIGRATION_STANDARDS` (point Phase 3 at a
  repo's own convention files, e.g. `backend/CLAUDE.md`, as authoritative over
  `references/*`). The skill now runs on any stack without a fork.

### Changed
- README: "Embedded References" splits the five stack-agnostic discipline refs from the
  four .NET/Angular standards refs; new "Using with a different stack" section replaces
  "Adapting for Your Projects"; Usage section gains a "Discussion / Brainstorm" entry and
  notes the classify + approval gate on every entry point, the alignment gate for tickets,
  and ledger-aware Fix mode; the phase table's Validate row and a full `config` key table
  reflect the new command/standards keys.
- `references/tdd.md` + `references/verification.md` command tables noted as .NET/Angular
  defaults; tdd.md test-first/exempt table reworded stack-neutrally.
- `references/migrations.md` Postgres heading degeneralized (no project codenames).
- Phase 1 renamed **Ingest, Classify & Align**; adds classification, the alignment gate for
  finalized tickets, and ledger start/resume.
- Phase 3 adds a **No Placeholders** rule (concrete fields/signatures/test names) and a
  **Plan Self-Review** pass (spec coverage + naming consistency).
- Phase 4 reordered to test-first for business logic; scaffolding steps marked exempt. The
  intra-phase checkpoint table folds tests into the service/controller checkpoint.
- Phase 5 wraps validation in the verification gate.
- Phase 7 rewritten around systematic debugging + parallel dispatch.
- Phase 8 rewritten around the finishing flow (base-branch confirmation, MR, cleanup).
- Phase 6 e2e step: reviewing the change's e2e impact is now mandatory (a spec the change
  breaks or makes stale must be fixed, however small the change); writing a *new* spec stays
  conditional (skippable for minor changes with the user's agreement, recorded in handover);
  affected specs are run against a dev/throwaway DB where possible.
- Phase 5 pre-push code review: findings now handled with technical-rigor posture (restate,
  verify, push back on wrong/YAGNI); a finding that's a real bug routes through
  `debugging.md` + `tdd.md`. The review itself is unchanged (`engineering:code-review` off
  the local diff, best-effort).
- Input Parsing gains a **Discussion** mode (chat topic / wiki / rough doc, no ticket yet).
- `.n2i-dev-cycle/` folder description updated to name `progress.md`.
- Internal project codenames removed from the skill/reference bodies (kept only the
  README origin credit) — replaced with generic phrasing ("an app mid-migration",
  "one multi-tenant codebase", "meeting/call notes", "invoice PDF").

- `SKILL.qwen.md` synced — same phase changes, discipline layer inlined (no
  `references/` split): classification + alignment gate, TDD block, verification
  gate, systematic-debugging block, finishing flow, Model Selection + Checkpoint
  Ledger sections, a compact Discipline Red Flags list, and a pre-push review step
  (which the Qwen variant previously lacked).

## 1.1.0 (2026-09-03)

### Added
- `DB_ENGINE` config key (`postgres` default, `sqlserver` for legacy apps, `auto` to detect)
- DB engine detection in Dynamic Context (config → migrator call → csproj packages → default
  postgres); migrator match covers `.PostgresqlDatabase(`/`.SqlDatabase(`/`.SqlServerDatabase(`
  and `UseNpgsql`/`UseSqlServer`
- Postgres DbUp migration template (quoted PascalCase, `GENERATED BY DEFAULT AS IDENTITY`,
  `timestamptz`, `IF NOT EXISTS`, no `GO`) alongside the existing SQL Server form

### Changed
- Development standards moved out of `SKILL.md` into `references/backend-standards.md`,
  `references/security.md`, `references/migrations.md`, `references/frontend-standards.md`.
  Phase 3 loads only the files matching the active scope, so a frontend-only ticket no longer
  pays for backend/security/migration text. `SKILL.md` drops from ~750 to ~390 lines. Each
  reference file carries its own scoped "Common Mistakes to Avoid" list. Qwen variant unchanged
  (single-file, keeps standards inline).
- Per-repo config now lives in a gitignored `.n2i-dev-cycle/` folder at the repo root
  (`config` inside it, plus an optional hand-written `notes.md`) — one `.gitignore` line,
  room for future repo-scoped state.
- Phase 1 "Sync project config" step: on the first run in a repo it proposes
  `.n2i-dev-cycle/config` from detected values, writes it at the git root with consent, and
  adds `.n2i-dev-cycle/` to `.gitignore`. Later runs treat the config as source of truth and
  flag `DB_ENGINE` drift (e.g. repo finished migrating to Postgres) before changing anything.
- Config template file: `n2i-dev-cycle.config.example`.

### Removed
- The skill-dir `projects.local.md` roster. Its content was either auto-detected, already
  in `.n2i-dev-cycle/config`, or belonged in the repo's `CLAUDE.md` / `.n2i-dev-cycle/notes.md`.
  Every run had loaded every repo's block; now the skill reads only the repo it's in.

## 1.0.0 (2026-06-18)

### Added
- Initial release
- 8-phase development lifecycle: Ingest, Branch, Plan, Implement, Validate, Handover, Feedback, Ship
- 5 input modes: ticket (GitLab/GitHub), prompt, migration continuation, document, feedback re-entry
- Generic auto-detection of backend solution, frontend dir, and forge (no hardcoded project names)
- General development standards for vertical-slice .NET + Angular architecture
- Memory integration for cross-session continuity
- Branch management with user confirmation
