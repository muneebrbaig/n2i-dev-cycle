---
name: n2i-dev-cycle
description: Runs the full N2I development lifecycle from ticket to shipped code: classify, plan, test-first implementation, validation, feedback fixes, MR/PR and CI. Use when the user gives a ticket number or link, a feature or bug prompt, or a spec document; sends "fix: ..." feedback on earlier work; or wants to discuss or brainstorm a change before building it.
argument-hint: "[ticket | prompt | @doc | fix: details]"
type: skill
---

# N2I Development Cycle (Qwen Variant)

Full-lifecycle development skill. 9 phases: Ingest/Classify/Align → Branch → Plan → Implement → Validate → Handover → Feedback → Ship → Improve.

This variant uses the same bundled policy, references and ledger as the main manifest.
Keep the complete skill directory available.

## Contents

- Dynamic Context
- Input Parsing
- Scope Selection
- Phase 1 — Ingest, Classify & Align
- Phase 2 — Branch Management
- Phase 3 — Plan & Approve
- Phase 4 — Implement
- Phase 5 — Validate
- Phase 6 — Handover
- Phase 7 — Feedback Loop
- Phase 8 — Ship & CI
- Phase 9 — Improve
- Model Selection
- Delegation & Context
- Checkpoint Ledger
- Discipline Red Flags — Stop
- General Development Standards
- Memory Integration
- Project-Specific Overrides

## Dynamic Context

Resolve at runtime via shell commands. Values substituted inline — no shell variable persistence across tool calls.

- **Backend:** `find . -maxdepth 3 \( -name '*.slnx' -o -name '*.sln' \) 2>/dev/null | head -1`
- **Frontend:** `find . -maxdepth 3 -name angular.json -not -path '*/node_modules/*' 2>/dev/null | head -1` (fallback: `package.json`)
- **Current branch:** `git branch --show-current`
- **Git remote:** `git remote get-url origin`
- **Forge:** derive from remote URL (gitlab/github). CLI: `glab` or `gh` if available.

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

- **DB engine:** `DB_ENGINE` from config → else migrator call in `*.cs` (`PostgresqlDatabase(`/`UseNpgsql` vs `SqlDatabase(`/`SqlServerDatabase(`/`UseSqlServer`, `old/` excluded) → else csproj packages (`Npgsql.EntityFrameworkCore`/`dbup-postgresql` vs `EntityFrameworkCore.SqlServer`/`dbup-sqlserver`) → else default `postgres`.
- **Project overrides:** repo's `.n2i-dev-cycle/notes.md` + `CLAUDE.md` if present. No cross-repo file.

> If a `FORGE` override is set in config, it wins over remote-URL detection.
> Per-repo config + generated state live in a gitignored `.n2i-dev-cycle/` folder at the
> repo root (`config`, the `progress.md` checkpoint ledger, optional `notes.md`).
> `DB_ENGINE` default is `postgres`; SQL Server apps set
> `DB_ENGINE=sqlserver` in `.n2i-dev-cycle/config`. Ambiguous detection (both Npgsql and
> SqlServer packages — an app mid-migration) → confirm with the user in Phase 1 before emitting DDL.
> A legacy SQL Server `MIGRATION_DOC` source does not change the target dialect.

## Input Parsing

`$ARGUMENTS` determines the mode:

| Input | Mode | Action |
|---|---|---|
| `#17` or `17` (bare number) | **Ticket** | `glab issue view` or `gh issue view` → extract title, description, acceptance criteria. If no CLI, ask user to paste ticket. Spec'd mode → run the alignment gate (Phase 1). |
| `"let's discuss X"`, wiki link, rough `docs/` markdown — no ticket yet | **Discussion** | Run the brainstorming flow (Phase 1) → ticket / sub-ticket draft for Product review. Stop unless told to continue. |
| `"some description or task"` | **Prompt** | Use as-is for requirements |
| `"review and continue migration"` | **Migration** | Read the resolved `MIGRATION_DOCS` file → find first ⬜ sub-phase → use as requirements. If no doc, ask for path. |
| `@path/to/doc.md` | **Document** | Read file → extract requirements |
| `"fix: [details]"` or `"feedback: [details]"` | **Feedback** | Skip to Phase 7. Search Qwen memory for prior context. |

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

---

## Phase 1 — Ingest, Classify & Align

**Approval gate.** Before edits wait for approval. For bounded low or standard changes present intent,
concrete plan, validation, review route and branch choice for one decision. For high-risk or architectural work
align intent first and approve the reviewed plan separately. Discussions and spikes stay
read-only unless the user requests an artifact. A task description grants no publishing rights.

**Model choice.** Keep the starting session model for the main session by default.
Choose role-specific subagents per `references/execution.md`. Use Claude's named
tiers or the corresponding available Codex or Qwen model for each role. Resolve
one native model per assignment. Preserve the review budget and freeze across
model changes. A fresh context independent of the author
is required for review. On architectural decisions, difficult concurrency or unresolved high-impact
ambiguity, suggest the strongest available reasoning model once, with the reason.
Suggest a fresh session if context is saturated, assumptions keep recurring, or an
independent reader cannot be isolated. Give scope, base, open IDs, evidence and next
allowed step for a handoff. Keep prior conclusions out of blind briefs. Never switch
models, start a session or send code to another provider without authorization.
A suggestion alone does not pause work. A missing mandatory capability does.

**Risk routing.** Classify by consequences before planning and recheck the actual diff.
A spike ends with advice. Trivial means claim-free prose only. Low means local, reversible
and well tested. Standard includes ordinary behavior and test-heavy changes. High covers
auth, tenant isolation, money, deletion, migrations, shared defaults, concurrency, exports,
persisted formats, public or cross-repo contracts and material resource risk. Architectural
covers structural changes. Risk overrides size. Split large work in planning when useful.
Use the higher risk when uncertain. Escalate changes to approved scope.

**Shared policy.** Run `python3 <skill-dir>/hooks/cycle.py` from the target Git root.
Use the bundled policy with either manifest. See `references/execution.md` for commands,
migration and the ledger. Resume existing local and published work first. Never reset
review history on a commit, rebase, push, feedback, model change or new session.
Without durable state or the required helper, disclose degraded enforcement. Do not
claim completed independent verification or publish on missing evidence.

**First line of your Phase 1 reply, before anything else, in every mode:**
`Class: spike | bounded | architectural — <one-line reason>`. Spike = a feasibility
question ("can we…", "is X possible"); bounded = a change to something that already
exists (a rename, a field, one endpoint, a fix); architectural = a new subsystem or an
interface others depend on.

1. **Detect project** from dynamic context. Read project AGENTS.md/claude.md and `.n2i-dev-cycle/notes.md` if present. If migration doc configured, read it and any linked migration guide. If BACKEND=none and FRONTEND=none → ask for project context.

2. **Sync project config** — `.n2i-dev-cycle/config` under repo root (`git rev-parse --show-toplevel`); the `.n2i-dev-cycle/` folder is gitignored and holds all repo-scoped skill state. Skip if not a git repo (use detected values in memory).
   - **First run (`CONFIG=none`):** propose a `config` from detected values (`DB_ENGINE` from detection — ask "Postgres or SQL Server?" if ambiguous default; `BRANCH_PREFIX` if derivable; `MIGRATION_DOC`/`FORGE` if already known). Show file + path + the `.gitignore` line (`.n2i-dev-cycle/`), ask once. Yes → create folder+file, append `.n2i-dev-cycle/` to repo `.gitignore` if missing (user commits that). No → in-memory for this run, don't re-ask.
   - **Later runs (config exists):** config is source of truth. If explicit `DB_ENGINE` disagrees with current code detection (repo migrated), surface it, ask to update. Never rewrite without consent.
   - Legacy SQL Server `MIGRATION_DOC` source does not change the target dialect.
   - Confirm state is ignored before use. Ask before editing ignore rules. Scan notes
     for credential shapes (password in a URL, Bearer tokens, PEM headers,
     long `key=`/`secret=` literals) — its content flows into ledger lines, observations,
     and handover summaries. Warn; don't block.

3. **Fetch requirements** based on input mode. Read the ticket and every linked wiki / `docs/` page in full.

4. **Classify** — spike / bounded / architectural. Say it out loud so the user can override.
   - **Spike**: feasibility question, output is an answer not kept code.
   - **Bounded**: scoped change to a flow that already exists in the repo. Short design in chat, then implement.
   - Architectural work needs a reviewed design. Write files only when requested.
   - Unsure between two → take the heavier. Hidden complexity mid-task upgrades the class; nothing downgrades.

5. **Search Qwen memory** for prior work on this ticket/topic. Surface relevant
   context. Also read `.n2i-dev-cycle/instincts.md` if present, filtered to the
   detected stack (`#stack:<stack>`, `#stack:any`). Load at most five relevant lessons by
   confidence as working rules for this cycle (Phase 9 records them).

6. **Take the path:**
   - Discussion mode → group necessary questions and present a ticket draft in chat. Stop unless asked to continue.
   - **Spec'd mode** (ticket already Product-reviewed): **alignment gate** — restate in 3-5 bullets (what changes, entities/features/endpoints, `DB_ENGINE`, prior memory), then list every gap / contradiction / ambiguity you actually see. Don't re-brainstorm a finalized spec. One explicit approval, then Phase 2.

7. **Set session title** (if the runtime supports it): `<ticket-number>: <short desc>`.

8. **Start / resume the checkpoint ledger** per Checkpoint Ledger below. Keep
   archives out of routine context. Read only the matching history for a reopened ticket.

---

## Phase 2 — Branch Management

1. Resolve `BRANCH_PREFIX`: config value → else derive from `git config user.name` initials → else `dev/`.

2. Check current branch vs ticket/task:
   - Ticket mode: expected pattern `<BRANCH_PREFIX><ticket-number>-<slug>`
   - If current branch matches → proceed
   - Reuse an approved branch choice or ask once about branch and worktree together.
   - Confirm isolation and ignore rules before creating a worktree. Leave commits to the user.
   - Never force-create/switch a branch, or create a worktree, without explicit approval.

---

## Phase 3 — Plan & Approve

**Standards source:** if `BACKEND_STANDARDS` / `FRONTEND_STANDARDS` /
`MIGRATION_STANDARDS` is set in config, read that repo file — it is authoritative
over the inline General Development Standards below. The working dir's own
AGENTS.md/CLAUDE.md auto-loads and wins on conflict regardless.

Structured implementation plan. Format:

### Requirements Summary
- Bullet list of what ticket/prompt asks for

### Implementation Plan

**Backend:**
- Entities to create/modify (fields, FKs, rules)
- Services to create/modify (methods, validation)
- Controllers to create/modify (endpoints, auth)
- Migration scripts needed — note target dialect (`DB_ENGINE`)
- Wire-up steps (DI, ModelBuilder)

**Frontend:**
- Models/interfaces to create/modify
- Services to create/modify
- Components to create/modify
- Route changes
- Sidebar/nav changes

**Tests:**
- Unit tests needed (list cases)
- What to verify manually

**Migration-specific** (only if migration doc configured):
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

### No Placeholders + Self-Review

Every item carries concrete content — entity fields with types + FKs, service
method signatures + validation rules, exact routes + auth level, named test cases.
"validation logic" / "the endpoints" / "tests for the above" are plan failures.
Before presenting: re-read the spec, confirm every requirement maps to an item
(list gaps), check names/signatures are consistent across sections. Fix inline.

Apply `references/planning.md` and `references/doubt.md`. Initialize or resume the
ledger before plan review. Wait only for approval still needed.

---

## Phase 4 — Implement

**TDD (iron law):** no business logic without a failing test first. Write the
test, run it, watch it fail for the right reason, write minimal code to pass,
refactor while green. Code written before its test → delete it, redo from the
test. "Keep as reference" / "test after" are violations. Record each RED failure —
test name + reason — in the ledger line for that unit; a GREEN commit with no
preceding RED line reads identical to tests-after. When the test is the deliverable
(an e2e spec, coverage for existing code), it passes first time by design: get RED by
breaking what each kind of assertion checks (a 500 from its endpoint, a renamed
heading), watch it fail, restore.

Test-first: service methods, controller endpoints, component behaviour, bug
repros. Exempt (but exercised by the tests that follow): entity properties,
`ModelConfiguration`, DI wire-up, migration DDL.

Order — each logic step RED→GREEN before the next:

1. Backend entity + `ModelConfiguration` (scaffold, exempt)
2. Migration script (DbUp SQL — scaffold, exempt)
3. Wire-up (DI + ModelBuilder — scaffold, exempt)
4. Service — test-first per method
5. Controller — test-first per endpoint (auth, shape, status)
6. Frontend models + service
7. Frontend components — test-first where the project tests component behaviour
8. Route + nav wiring

**Append a ledger line** after each milestone. A
test-first unit's ledger line carries the RED proof:
`Phase 4: <unit> — RED <test> failed "<reason>" → GREEN (<commit>)`.

If something breaks — STOP, reassess, inform user, re-plan. No blind pushes.

Use `references/build-loop.md`. Record progress without routine questions.
Pause for scope changes, risky irreversible actions or requested checkpoints.
Prepare affected E2E tests before the candidate freezes.

---

## Phase 5 — Validate

Use `references/build-loop.md` and `references/verification.md`. Check successful
evidence against code, base, environment and validation inputs. Decisions alone
never invalidate evidence. Execute only missing checks through the shared policy.

### Pre-push review

Use the quietest reporter that preserves exit status, totals and failure count.
Keep full logs available. Follow the nonwatch defaults and failure handling in
`references/build-loop.md` even without an output filter.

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
blocker rules in `references/execution.md`. Record Optional, Nit and FYI as noted,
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

---

## Phase 6 — Handover

Open with `Review:` and `Production-critical:`. List checks run or skipped with reasons,
each ID and disposition, and any deferred Required findings with due points.

### What Changed
- Files created/modified (grouped by concern)
- Migration scripts added

### What to Test Locally
- Specific flows to verify
- Edge cases to check
- Mobile/responsive checks if UI touched

### Known Limitations
- Deferred items
- Dependencies on other work

### E2E Coverage
Report the affected flows, executed specs and limitations from Phase 5.
Include compatibility and rollback. Handover introduces no new edits.

### Memory
- Append a ledger line with key details.

---

## Phase 7 — Feedback Loop

**Before touching any code:** read `.n2i-dev-cycle/progress.md` and
`git log --oneline -10`, and resume from the ledger's first incomplete phase. **After
each fix:** append a `Phase 7: <what was fixed> (RED → GREEN)` line to the ledger.
Apply the Phase 5 review freeze to feedback before starting fixes.

**Systematic debugging (iron law): no fix without root-cause investigation first.**
Symptom fixes are failure.

1. **Root cause** — read the error fully; reproduce; check recent changes; for a
   multi-layer path (controller→service→repo→DB, frontend→API→handler,
   CI→build→sign) log what enters/exits each boundary and run once to see which
   boundary breaks; trace the bad value back to its source.
2. **One hypothesis** — "X is the cause because Y"; test with the smallest change,
   one variable at a time. Didn't work → new hypothesis, don't stack fixes.
3. **Failing test** that reproduces it (TDD).
4. Apply `references/debugging.md`. Use one consolidated batch, one fix per
   root cause and one independent verification. Stop immediately on a fix cascade
   or incomplete verdict. Never use remaining capacity to keep patching.

---

## Phase 8 — Ship & CI

Only on explicit user request:

Follow `references/finishing.md`. Require complete current validation, explicit
authorization and a fresh secret scan before publication, including without hosts'
hooks. Run `--check-findings` with `--due <point>` for the base and each reached
milestone. The retained PR is checked automatically. Always declare the original
milestone when reached so all redistributed shares are checked.
Compare the published base, head and complete diff with reviewed work and verified
deltas. Stop for unreviewed changes. Apply the same freeze to CI repairs.
Preserve ignored state and archives before any authorized cleanup.

**Save Qwen memory observation + final ledger line** (shipped, CI green, merged).
Keep the ledger active between PRs. Archive only after the whole ticket clears Phase 9.

---

## Phase 9 — Improve

Run after merge and Phase 8 cleanup, even with no new lessons.

1. Record up to three reusable lessons in `.n2i-dev-cycle/instincts.md`. Each
   `## <statement>` has a trigger, confidence, stack and domain tags, dated
   ticket references and one line of evidence. Update a matching rule once
   per distinct ticket. Raise confidence from low through med to high on recurrence.
2. With more than 50 entries, consolidate equivalent local rules. Preserve scope,
   triggers, dates, evidence, distinct ticket references and the highest supported
   confidence. Keep unique lessons even above the threshold.
3. For recurring rules at med or high confidence, show the proposed general wording
   and target file. Ask before promoting any lesson into the shared skill.
4. Reconcile all finding IDs. Leave incomplete or uncertain records active. Run the same
   `--check-findings` command with `--closing <ticket>`: a ticket can't close over its own
   deferred Required findings.
   After verified closure append `Phase 9: completed YYYY-MM-DD | <N> lessons recorded, <M> updated`
   using today's date. Archive `progress.md` under `.n2i-dev-cycle/archive/progress.<safe-slug>.md`.
   Never overwrite an archive. Use a unique suffix on collision and verify the move.
5. Only completed archives older than 90 days from their explicit completion date
   qualify for cleanup. Exclude unresolved, deferred, reopened, undated, malformed
   and ambiguous records. Show exact paths and ask before deleting any archived
   ledger. Require separate approval for cleanup and promotion. Do neither without
   explicit permission. Recheck approved files and skip any that changed.

---

## Model Selection

Use the session model and capability guidance in Phase 1.

## Delegation & Context

Follow `references/execution.md`. Use native independent readers where available.
The author cannot verify their own fixes. No routine reviewer chains.

## Checkpoint Ledger

`.n2i-dev-cycle/progress.md` (gitignored folder). Plain text, no MCP dependency —
survives context compaction and cross-session `fix:` / multi-machine re-entry.
Skip if not in a git repo.

- First line: `# <ticket-or-slug> — <one-line goal>`
- One line per phase as it completes: `Phase N: <what landed> (<commit range>)`
- Phase 4 intra-phase checkpoints get a line too.
- Phase 4 test-first units record the RED failure line before the GREEN commit —
  that's where test-first order is proven across sessions/machines.
- Start each new ticket at F01. Preserve IDs, dispositions and concise supporting
  evidence on resume. Never duplicate full review transcripts.
- Follow the shared findings, review limits and ledger commands in `references/execution.md`.
  Preserve approval references, deferred due points and prior verification evidence.
- Resume the matching ticket at its first incomplete phase. For a different ticket,
  finish Phase 9 for confirmed merged work first. Protect ongoing work and ask
  about conflicts. Keep archives gitignored.
- After compaction, `git log` + this ledger outrank recollection.

## Discipline Red Flags — Stop

- Code before test / "test after achieves the same" / "keep as reference"
- A GREEN commit with no RED failure line recorded before it
- A test that stays green if the implementation is wrong: no assertion, mock theater (asserting the mock got what the test set up), asserting its own hard-coded value, snapshot-only coverage of logic
- Claiming success without matching evidence, skipping a cascade stop or continuing after a failed verification
- Trusting a subagent "success" without reading its diff (propose-only agents: its cited `file:line` evidence)
- Editing before approval

## General Development Standards

Baseline conventions for all N2I projects. Project-specific AGENTS.md/claude.md overrides on conflict.

### Backend — .NET Vertical-Slice Architecture

#### Entity Scaffold (7 files per entity)

```
Features/<Name>/
  <Name>.cs
  <Name>Dto.cs
  Create<Name>Request.cs
  Update<Name>Request.cs
  <Name>ModelConfiguration.cs
  I<Name>Service.cs
  <Name>Service.cs
```

#### Entity Rules

```csharp
public class MyEntity : IOrganizationEntity, IAuditable
{
  public long Id { get; set; }
  public string? CreatedBy { get; set; }
  public DateTime CreatedOn { get; set; }
  public string? UpdatedBy { get; set; }
  public DateTime? UpdatedOn { get; set; }
  public string OrganizationId { get; set; } = string.Empty;  // CHAR(26) ULID
}
```

#### ModelConfiguration Rules

```csharp
public static void ConfigureMyEntity(this ModelBuilder builder)
{
  builder.Entity<MyEntity>(entity =>
  {
    entity.ToTable("MyEntities");
    entity.HasKey(e => e.Id);
    entity.Property(e => e.OrganizationId).IsRequired().HasMaxLength(26);
    entity.Property(e => e.Name).IsRequired().HasMaxLength(100);
    entity.HasIndex(e => e.OrganizationId);
    entity.HasIndex(e => e.SomeForeignKey);
  });
}
```

#### Service Patterns

Context resolution: check for a shared `IOrganizationContextAccessor` extension
(e.g. `ResolveWriteContext`) before writing a per-service private method. See Security rule 3.

```csharp
public class MyEntityService(IUnitOfWork unitOfWork) : IMyEntityService
{
  // var ctx = unitOfWork.ContextAccessor.ResolveWriteContext(explicitOrganizationId);
  // ctx.Role / ctx.UserOrgId / ctx.OrgId — don't hand-roll this locally.
  // Reads: GetOrganizationScoped
  // Writes: stamp OrganizationId
  // Validation: throw N2IException
  // FK validation: server-side, check same org
  // ScopedDictionary for batch name lookups
  // ConfigureAwait(false) on every await
  // _sortColumns static dict — include id, name, createdOn
}
```

#### Controller Pattern

```csharp
[Route("api/<area>/[controller]")]
[ApiController]
public class MyEntityController(IMyEntityService service) : BaseController
{
  [HttpGet]
  [N2IAuthorize(minimumRole: OrganizationRole.ReadOnly)]
  public async Task<IActionResult> GetAll(...) { ... }

  [HttpPost]
  [N2IAuthorize(minimumRole: OrganizationRole.Admin)]
  public async Task<IActionResult> Create(...) { ... }
}
```

- Return `Response { Success, Message, Data }` envelope
- Lists return `PaginatedResponseDto<T>`
- Create returns `CreatedAtAction`
- Catch `N2IException` → 400

#### Wire-Up (3 steps)

1. `Features/FeatureServiceExtensions.cs` → `.AddScoped<IMyService, MyService>()`
2. `Features/ModelBuilderExtensions.cs` → `builder.ConfigureMyEntity();`
3. `Migration/Scripts/YYYYMMDD_HHMMSS_NN_Area_Desc.sql`

#### Database Migration (DbUp)

Dialect from `DB_ENGINE`. **Postgres = default**; SQL Server only when `DB_ENGINE=sqlserver`.

**Postgres** (all current work):

```sql
-- 2026-09-03 Add MyEntities (#NN)
CREATE TABLE IF NOT EXISTS "MyEntities" (
  "Id"              bigint GENERATED BY DEFAULT AS IDENTITY NOT NULL,
  "Name"            varchar(100) NOT NULL,
  "SomeForeignKey"  bigint NOT NULL,
  "OrganizationId"  char(26) NOT NULL,
  "CreatedBy"       varchar(450) NOT NULL,
  "CreatedOn"       timestamptz NOT NULL DEFAULT now(),
  "UpdatedBy"       varchar(450),
  "UpdatedOn"       timestamptz,
  CONSTRAINT "PK_MyEntities" PRIMARY KEY ("Id"),
  CONSTRAINT "FK_MyEntities_Organizations" FOREIGN KEY ("OrganizationId")
    REFERENCES "Organizations" ("Id") ON DELETE CASCADE,
  CONSTRAINT "FK_MyEntities_SomeParent" FOREIGN KEY ("SomeForeignKey")
    REFERENCES "SomeParents" ("Id")
);
CREATE INDEX IF NOT EXISTS "IX_MyEntities_OrganizationId" ON "MyEntities" ("OrganizationId");
CREATE INDEX IF NOT EXISTS "IX_MyEntities_SomeForeignKey" ON "MyEntities" ("SomeForeignKey");
```

- Quoted PascalCase identifiers, no schema prefix (EF maps `MyEntity`→`"MyEntities"`)
- `bigint GENERATED BY DEFAULT AS IDENTITY`; `varchar(n)`/`text`; `timestamptz DEFAULT now()`; `boolean`; `numeric(p,s)`
- `IF NOT EXISTS` on table/index/column — idempotent. No `GO`.
- DbUp `NoTransactionStrategy`: destructive bulk-data scripts wrap own `BEGIN;`/`COMMIT;`
- Migrator: `DeployChanges.To.PostgresqlDatabase(...)`, `dotnet run --project backend/Migration`

**SQL Server** (legacy only, `DB_ENGINE=sqlserver`):

```sql
CREATE TABLE dbo.MyEntities (
  Id              BIGINT IDENTITY(1,1) NOT NULL,
  Name            NVARCHAR(100) NOT NULL,
  SomeForeignKey  BIGINT NOT NULL,
  OrganizationId  CHAR(26) NOT NULL,
  CreatedBy       NVARCHAR(100) NULL,
  CreatedOn       DATETIME2 NOT NULL DEFAULT GETUTCDATE(),
  UpdatedBy       NVARCHAR(100) NULL,
  UpdatedOn       DATETIME2 NULL,
  CONSTRAINT PK_MyEntities PRIMARY KEY (Id),
  CONSTRAINT FK_MyEntities_Organizations FOREIGN KEY (OrganizationId)
    REFERENCES dbo.Organizations(Id) ON DELETE CASCADE,
  CONSTRAINT FK_MyEntities_SomeParent FOREIGN KEY (SomeForeignKey)
    REFERENCES dbo.SomeParents(Id)
);
CREATE INDEX IX_MyEntities_OrganizationId ON dbo.MyEntities(OrganizationId);
CREATE INDEX IX_MyEntities_SomeForeignKey ON dbo.MyEntities(SomeForeignKey);
GO
```

- `dbo.` schema, `IDENTITY(1,1)`, `NVARCHAR` for text, `DATETIME2 DEFAULT GETUTCDATE()`, end batches with `GO`

Both:
- Filename: `YYYYMMDD_HHMMSS_NN_<Area>_<Description>.sql`
- OrganizationId CHAR(26) + FK ON DELETE CASCADE + index — always
- Non-org FKs: no CASCADE
- Never edit shipped scripts

### Frontend — Angular Patterns

#### File Structure

```
features/<area>/<entity>/
  components/
    <entity>-list.component.ts
    <entity>-form.component.ts
models/
  <entity>.model.ts
  index.ts
services/
  <entity>.service.ts
  index.ts
<area>.routes.ts
```

#### Service Pattern

```typescript
@Injectable({ providedIn: 'root' })
export class MyEntityService extends BaseService<Response<any>> {
  private readonly base = '<area>/MyEntity';
  getAll(pageIndex = 1, pageSize = 20, ...): Observable<...> { ... }
  getById(id: number): Observable<...> { ... }
  create(request: ...): Observable<...> { ... }
  update(id: number, request: ...): Observable<...> { ... }
  remove(id: number): Observable<...> { ... }
}
```

#### Component Patterns

**List:**
- Use `app-data-table` — never raw `p-table`
- Sync page/sort/filter to URL query params
- Load parent dropdown options on init
- Edit: load full entity by ID before dialog

**Form:**
- `@Input() visible` / `@Output() visibleChange`
- `@Output() save, cancel, delete`
- Reactive forms with `FormBuilder`
- `ConfirmationService` for delete
- Cascading dropdowns: parent change → reset children
- `appendTo="body"` on every overlay in dialog
- Dialog responsive: `[style]="{ width: '95vw' }"` + breakpoints
- Dates: `{{ date | userTimezoneDate }}`

**Rich UI:**

| Data type | Use instead |
|---|---|
| Calendar events | `@fullcalendar/angular` |
| Hierarchical/tree | PrimeNG `p-tree` or `p-treeTable` |
| Grid data | Custom grid or `p-table` with spans |

#### Mobile-First (non-negotiable)

- Single column default; `md:` breakpoint for multi-column
- Full-width inputs, ≥44px tap targets
- No horizontal overflow
- Test at ~360px viewport

#### Browser Checks

When driving the running app to verify a UI change (in-app browser or Playwright):

- Read structure before pixels: `read_page` / `find` refs, or `getByRole` / `getByLabel` locators. Screenshot only for layout, styling or visual bugs
- Batch predictable steps (navigate → fill → submit → read) in one `browser_batch` call; break where a result decides the next step
- Wait for the element, URL or response the next step needs; no `sleep` / `waitForTimeout`

### Unit Testing

```csharp
public class MyEntityServiceTests
{
  private static (Mock<IUnitOfWork> uow, MyEntityService service) Setup(
    List<MyEntity>? entities = null)
  {
    var uow = new Mock<IUnitOfWork>();
    var accessor = new OrganizationContextAccessor { TargetOrganizationId = "org1" };
    uow.Setup(u => u.ContextAccessor).Returns(accessor);
    uow.Setup(u => u.CommitAsync()).ReturnsAsync(1);
    return (uow, new MyEntityService(uow.Object));
  }

  [Fact] async Task Create_ValidRequest_ReturnsDto() { ... }
  [Fact] async Task Create_EmptyName_Throws() { ... }
  [Fact] async Task Create_FkNotFound_Throws() { ... }
  [Fact] async Task GetAll_ReturnsOrgScopedResults() { ... }
}
```

Minimum per service: create happy path, create invalid (name + each FK), GetAll org-scoped, business rule violations.

### C# Code Quality

- 2-space indent
- Private fields: `_camelCase`; public: `PascalCase`
- Primary constructors preferred
- No `.Result` / `.Wait()` — always async
- `ConfigureAwait(false)` on every await
- Remove unused params, unused imports
- Return empty collections, not null

### Security (non-negotiable)

1. Every entity `: IOrganizationEntity`. Every query org-scoped. Every write stamps `OrganizationId`.
2. Never trust client-supplied identity/role/org. Derive from JWT.
3. Cross-org: `organizationId` param only for `>= SuperOrgManager` — on writes too, not just reads (reads get this free from `GetOrganizationScoped`; writes need an explicit check, centralized as a `ContextAccessor` extension, not inlined per-service). Never forward the *resolved* org id into a nested service call's `explicitOrganizationId` param — forward the original through instead.
4. FK validation server-side in service.
5. When correct behaviour not obvious → **ask, don't guess.**

### Common Mistakes to Avoid

- `int` instead of `long` for IDs
- Wrong SQL dialect for `DB_ENGINE` (Postgres: quoted PascalCase, `varchar`/`timestamptz`, no `GO`; SQL Server: `dbo.`, `NVARCHAR`, `GO`)
- Missing `ConfigureAwait(false)`
- FK validation only in controller
- Missing `appendTo="body"` on overlays in dialogs
- Fixed-width dialogs
- Forgetting wire-up steps
- Forgetting barrel exports
- Forgetting route swap from placeholder to real component
- Enter-to-next-field on touch keyboards overriding fields that own Enter (search boxes, `(keyup.enter)`, single-field `(ngSubmit)` forms)
- Shipping input or form-styling changes (incl. DOM inserted next to inputs) without checking both the iOS simulator and an Android emulator
- Sending a picker `Date` as a timestamp for a business date (UTC+ zones shift it, and any server-derived fiscal year, to the previous day); send `yyyy-MM-dd` and pin the payload with a spec
- Naming entity `Task` (conflicts with `System.Threading.Tasks.Task`)
- Failing silently: empty/log-only `catch`, exception turned into success or a default, un-awaited `Task`/promise, `catchError(() => of([]))` showing "no records" on an API error. Ask "if this fails in production, who finds out?"
- Shipping without updating migration docs (when in migration mode)
- Writing a local `ResolveContext`/`ResolveOrg` per service instead of using/adding a shared `ContextAccessor` extension
- Calling a scalar context helper and separately re-deriving role/userOrgId in the same method (double throw-check)
- Trusting an audit/dedup ticket's stated file count without re-grepping the actual pattern first
- Bulk sed/regex edits across many files bleeding into unrelated helper methods that reuse the same variable names — rebuild after every batch
- Folding a bug found mid-audit into a "pure refactor" ticket's scope instead of filing it separately

---

## Memory Integration

Use Qwen's built-in memory system. Save observations at these three milestones only (everything else is a ledger line):

| Milestone | What to record |
|---|---|
| Plan approved | Key decisions, scope, approach |
| Handover | Summary of changes, what to test, RED evidence (test + failure reason) per logic unit |
| Shipped / CI green | Final status, branch pushed, CI result |

Search Qwen memory at skill start to surface prior work on same ticket/feature.
Reusable rules from past cycles come from `.n2i-dev-cycle/instincts.md`
(stack-filtered), not memory.
The `.n2i-dev-cycle/progress.md` ledger is the durable fallback when memory is unavailable.

---

## Project-Specific Overrides

All project-specific input comes from the repo you're in, nothing cross-repo:
1. `.n2i-dev-cycle/config` — settings (loaded in Dynamic Context).
2. `.n2i-dev-cycle/notes.md` in the repo, if present — personal gotchas (gitignored).
3. Active project's AGENTS.md/claude.md — team overrides, wins on conflict.
