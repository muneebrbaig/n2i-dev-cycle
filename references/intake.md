# Intake and project configuration

Use in Phase 1 with `references/brainstorming.md`. Parse the scope token before the input mode.
For feedback use the existing scope and resume through Phase 7.

## Contents

- Input Parsing
- Scope Selection
- Project settings
- Phase 1 procedure
- Project-Specific Overrides

## Input Parsing

`$ARGUMENTS` determines the mode:

| Input | Mode | Action |
|---|---|---|
| `#17` or `17` (bare number) | **Ticket** | `$FORGE_CLI issue view <number>` → extract title, description, acceptance criteria. If `FORGE_CLI=none`, ask user to paste ticket title/description. Spec'd mode — run the alignment gate (`references/brainstorming.md`). |
| `"let's discuss X"`, a wiki link, a rough `docs/` markdown, meeting/call notes — no ticket yet | **Discussion** | Run brainstorming (`references/brainstorming.md`) → produce a ticket / sub-ticket draft for Product review. Stop there unless told to continue. |
| `"some description or task"` | **Prompt** | Use as-is for requirements |
| `"review and continue migration"` | **Migration** | Read `MIGRATION_DOCS` (detected) → find first ⬜ sub-phase → use as requirements. If `MIGRATION_DOCS=none`, ask user for the migration doc path. |
| `@path/to/doc.md` | **Document** | Read file → extract requirements |
| `"fix: [details]"` or `"feedback: [details]"` | **Feedback** | Skip to Phase 7 (Feedback Loop). Search memory for prior context. |

If input is ambiguous, ask.

## Scope Selection

Leading token of `$ARGUMENTS` may set scope (strip it before mode parsing):

| Token | Scope |
|---|---|
| `-b` / `b` / `--backend` | backend only |
| `-f` / `f` / `--frontend` | frontend only |
| `-bf` / `--both` | both |

If no token: infer from detection —
- BACKEND=none → frontend
- FRONTEND=none → backend
- both present → honor DEFAULT_SCOPE or infer from requirements. Ask only if ambiguous

`SCOPE` gates later phases:
- Phase 3 Plan: emit only the matching **Backend** / **Frontend** subsections.
- Phase 4 Implement: skip steps for the excluded side.
- Phase 5 Validate: run only the matching block.

## Project settings

Use the active skill directory. On hosts without inline execution run
`python3 -B "<skill-dir>/hooks/project_context.py"` from the target repo.
Use the returned root for later commands. Values are detected context. Shell
variables do not persist across tool calls. Substitute actual paths for `$SLN`,
`$FRONTEND`, `$FORGE_CLI` and other placeholders each time.

The helper reads hidden files directly. RTK can hide dotfiles in both `find` and
`grep`. For manual checks use `ls -la` or `rtk proxy find` / `rtk proxy grep`.
A filtered miss never establishes `CONFIG=none`. Prefer root config, then a unique
legacy match within depth three. If ambiguous, resolve the target before proceeding.
Keep the ledger at the Git root. Do not create a second config on a legacy setup.

Treat config as data. Never source it. Resolve the registered commands per
`references/build-loop.md`. Read the configured standards and `REVIEW_READ` files.
Include `REVIEW_CHECKLIST` in every assigned review brief.
Ignore inherited provider settings. CODEX and AGY
default off, CODEX_FALLBACK to wait and REVIEW_ROUNDS_MAX to 1. FORGE overrides
remote detection. Use the resolved `MIGRATION_DOCS` path. For an ambiguous or
missing document ask only when needed. Honor a pinned DB_ENGINE. DB_DETECTED
reports code evidence separately. Resolve DB_CONFIRM before writing migrations.

> `DB_ENGINE` resolves as: config value (`postgres`/`sqlserver`) → else migrator call in
> code → else csproj packages → else **default `postgres`**. Postgres is the current
> standard; only legacy apps still on SQL Server set `DB_ENGINE=sqlserver` in their repo's
> `.n2i-dev-cycle/config`. When detection lands on the ambiguous default, confirm with the
> user in Phase 1 before emitting any DDL.
> **Non-.NET/Angular stacks:** detection degrades gracefully (`BACKEND=none` etc). Set
> `BACKEND_VALIDATE_CMD` / `FRONTEND_VALIDATE_CMD` / `E2E_CMD` and the `*_STANDARDS`
> keys in config; `DB_ENGINE` / `references/migrations.md` are DbUp-specific — ignore
> them and use `MIGRATION_STANDARDS` instead. See README "Using with a different stack".
> `REVIEW_READ` (optional) lists repo files, such as a glossary, that Phase 3 and every
> review prompt must read.

## Phase 1 procedure

**First line of your Phase 1 reply, before anything else, in every mode:**
`Class: spike | bounded | architectural — <one-line reason>`. Spike = a feasibility
question ("can we…", "is X possible"); bounded = a change to something that already
exists (a rename, a field, one endpoint, a fix); architectural = a new subsystem or an
interface others depend on.

1. **Detect project** from the manifest's dynamic context. If `AGENTS=missing:` lists agents, tell
   the user once: "n2i agents aren't linked (<names>); run
   `~/.claude/skills/n2i-dev-cycle/scripts/install-agents.sh` to enable them. Until then
   the skill falls back to `general-purpose`." Don't run it unasked — it writes to `~/.claude`. Read project CLAUDE.md if present
   (try `CLAUDE.md`, then `claude.md` in repo root), and `.n2i-dev-cycle/notes.md` if
   present. If `MIGRATION_DOCS` found, read it (plus `docs/phase3-porting-guide.md` if
   present). If BACKEND=none and FRONTEND=none → ask user for project context.

2. **Sync project config** — `.n2i-dev-cycle/config` under the repo root
   (`git rev-parse --show-toplevel`). The `.n2i-dev-cycle/` folder is gitignored and holds
   everything repo-scoped the skill generates (`config`, the `progress.md` checkpoint
   ledger, an optional hand-written `notes.md`). Skip this whole step if not in a git
   repo — carry detected values in memory.

   **First run for this repo** (`CONFIG=none`): propose a `config` file from detected values:
   - `DB_ENGINE` — from the detection chain; if it landed on the ambiguous default (both
     Npgsql and SqlServer packages — an app mid-migration) ask "Postgres or SQL Server?" first
   - `BRANCH_PREFIX` — config value, else git-user initials if derivable, else omit
   - `MIGRATION_DOC` / `FORGE` — only if already known (migration doc read this run, or
     remote detection was `unknown` and the user named a forge)

   Show the exact file contents and target path (`<root>/.n2i-dev-cycle/config`), plus the
   one `.gitignore` line (`.n2i-dev-cycle/`). Ask once.
   - **Yes** → create the folder + file; append `.n2i-dev-cycle/` to the repo's `.gitignore`
     if missing and tell the user to commit that `.gitignore` change (the only tracked file
     touched).
   - **No** → carry the detected values in memory for this run; don't re-ask this session.

   **Later runs** (config exists): it's the source of truth. If `DB_ENGINE` holds an
   explicit value and code detection now disagrees (e.g. the repo finished migrating to
   Postgres), surface the mismatch and ask whether to update that key. Never rewrite the
   file without consent.

   A `MIGRATION_DOC` describing a legacy SQL Server source does **not** change the target —
   new DDL follows the current `DB_ENGINE`, not the legacy dialect.

   **Skill-state hygiene.** Confirm local state is ignored. Ask before editing ignore rules.
   If declined, do not create unignored state. If `.n2i-dev-cycle/notes.md`
   exists, scan it for credential shapes — a password in a URL, `Bearer ` tokens, PEM
   headers, long `key=` / `secret=` literals. `notes.md` content flows into ledger lines,
   memory observations, and handover summaries, so a secret left there leaks into durable
   stores. Warn the user; don't block. (The `hooks/pre-push-secret-scan.py` companion
   hook runs this check automatically at push time; this pass is the fallback.)

3. **Fetch requirements** based on input mode (see Input Parsing above). Read the
   ticket and every linked wiki page / `docs/` markdown in full.

4. **Classify** the work — spike / bounded / architectural (`brainstorming.md`).
   Say the class out loud so the user can override.

5. **Search memory** for prior work on this ticket/topic:
   - `observation_search` with ticket number or key terms
   - `memory_search` for related past decisions
   - Filter `.n2i-dev-cycle/instincts.md` locally by stack (including `#stack:any`)
     and relevance. Bring at most five matching lessons into context, highest
     confidence first. Leave archived ledgers out of routine searches.
   - Surface relevant context to avoid re-deriving

6. **Take the path** (`brainstorming.md`):
   - **Discussion mode** (no finalized ticket): run the brainstorming flow →
     ticket / sub-ticket draft for Product review → **stop** unless told to
     continue. Brainstorming and building are normally separate sessions.
   - **Spec'd mode** (ticket already Product-reviewed): run the **alignment
     gate** — restate in 3-5 bullets (what changes, entities/features/endpoints,
     `DB_ENGINE`, prior memory), then list every gap / contradiction / ambiguity
     you actually see. Do not re-brainstorm a finalized spec. Get one explicit
     approval, then check step 8 before writing a new ledger's first line
     (`# <ticket-or-slug> — <one-line goal>`
     in `.n2i-dev-cycle/progress.md`) and append one `Phase N: <what landed>` line per
     phase from here on. If this approval also covers the plan (a bounded change), write it
     at that approval. Then Phase 2.

7. **Set session title** via `set_session_title`: `<ticket-number>: <short desc>`
   (e.g. `17: add user name to invoice PDF`). Skip silently if the tool is unavailable.

8. **Resume the checkpoint ledger** per `references/ledger.md`. Check the ticket
   before writing `.n2i-dev-cycle/progress.md`. Resume its existing IDs and open
   findings. Start at F01 only for a new ticket. Never replace another ticket's ledger.

## Project-Specific Overrides

Detection (Dynamic Context) handles paths generically — no project name needed. Everything
project-specific is read from the repo you're in, nothing from a cross-repo file:

1. `.n2i-dev-cycle/config` — the KEY=VALUE settings (already loaded in Dynamic Context).
2. `.n2i-dev-cycle/notes.md` in the repo, if present — free-text personal gotchas
   (gitignored, this repo only). Read it when it exists; never require it.
3. The repo's own `CLAUDE.md` — team-shared conventions and overrides, wins on conflict.

Repo quirks worth writing down: team-facing ones go in `CLAUDE.md`, personal ones in
`.n2i-dev-cycle/notes.md`. There is no skill-dir roster of repos.
