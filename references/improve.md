# Improve — Distilling Reusable Patterns

Read in Phase 9, after the branch is merged and Phase 8 cleanup is done.

## Contents

- What to distill
- Shape of an instinct
- Recording
- Consolidation and promotion
- Archive the ledger
- Retention report
- Common Mistakes to Avoid

## What to distill

At most 1-3 items per cycle. Only things that will **recur**. A pattern qualifies if:

- it cost real time this cycle — a wrong assumption, a missed convention, a debugging detour, **or**
- it's a decision worth not re-litigating next time — chose X over Y for reason Z, **and**
- it generalizes past this one ticket.

Skip: one-off ticket facts, anything already in a `references/*.md` "Common Mistakes"
list, vague "be careful" notes. The bar is "will recur", not "was true this time".

## Shape of an instinct

One entry per instinct in `.n2i-dev-cycle/instincts.md`. Each entry carries four fields:

- **Statement** — the rule, imperative. *"Forward the original org id, not the resolved one, into a nested service call's `explicitOrganizationId`."*
- **Trigger** — when it applies. *"Any service method that calls another service with an org-id param."*
- **Confidence** — `low` / `med` / `high`:
  - `low` — seen once, plausibly generalizes
  - `med` — seen twice, or once but clearly a whole class of mistake
  - `high` — seen 3+ times, or a hard rule with a concrete failure behind it
- **Scope tags** — stack + domain: `#stack:dotnet #domain:security`, `#stack:angular #domain:forms`, `#stack:any #domain:process`.

## Recording

Append to `.n2i-dev-cycle/instincts.md` (create it with a `# Instincts` heading if
missing). The folder is gitignored, so this is per repo and per machine. One entry:

```markdown
## <statement, imperative>
- Trigger: <when it applies>
- Confidence: low | med | high
- Tags: #stack:<stack> #domain:<domain>
- Seen: <ticket> (<YYYY-MM-DD>)[, <ticket> (<date>)]
- Why: <one line: the concrete failure or decision behind it>
```

In Phase 1, filter locally by stack and trigger before loading at most five
relevant rules. Keep the full `Seen` history out of the prompt.

## Consolidation and promotion

Check for a matching lesson before appending. Count each ticket once. On a repeat
from another ticket, update `Seen` and raise confidence one step, up to high.

When there are more than 50 entries (`## ` headings), consolidate local duplicates.
Merge only rules with equivalent meaning, scope and trigger. Preserve unique ticket
references, dates, evidence and the highest supported confidence. Check the diff
against the originals. Keep distinct or conflicting rules and flag conflicts. If
there are still more than 50, keep the unique rules. This threshold triggers review
and imposes no limit on useful lessons.

For a recurring lesson at med or high confidence, propose a general rule without
project details. Show the exact target file and wording. **Ask before promoting**
each lesson into the shared skill. Wait for explicit approval before editing any
shared file. A local merge of duplicates grants no publishing or PR permission.

## Archive the ledger

After confirmed merge, run the Phase 5 `--check-findings` check on the current
ticket again, with `--closing <ticket>`: a ticket can't close over its own deferred
Required findings. For a split ticket, require all recorded merges and every
assigned obligation before archiving. Record undecided advisories as noted without acceptance.
If the check fails, keep the ledger active and report the outstanding IDs
or missing evidence. Never fabricate a clean inventory. Skip file operations
outside Git. Even with zero lessons, finish a closed ticket with this last line,
using today's local date and the actual counts.

```text
Phase 9: completed YYYY-MM-DD | <N> lessons recorded, <M> updated
```

Move `.n2i-dev-cycle/progress.md` into its sibling `archive/` directory, creating
the directory if needed. Name it `progress.<safe-ticket-slug>.md`. Never overwrite
an archive. If occupied, append a unique suffix before `.md`. Use a no-clobber move
and verify the archived copy before opening a fresh ledger. Keep the completion date
when retrying an interrupted move. Reopened work gets its own completion date after
it closes again. Do not copy full review transcripts.

## Retention report

After archiving, run this read-only command from the project root, substituting
the loaded skill directory. It returns counts and candidate filenames only.

```sh
python3 <skill-dir>/hooks/review-gate.py --retention-report .n2i-dev-cycle
```

- When `consolidation_due` is true, consolidate as above. Recount after changes.
- Only completed ledgers older than 90 days are candidates. Keep active, reopened,
  unresolved, deferred, unreadable, undated and ambiguous records. Never use file
  modification times to infer completion. If the check fails, retain everything.
- Check the current ticket status before proposing cleanup. Exclude any reopened
  tickets, including older copies that still have a valid completion date.
- Show candidate paths and ask **before deleting** any archived ledger. Require
  separate approval for cleanup and promotion. Silence, shipping approval and
  earlier permissions for other files grant neither. A declined proposal stays local.
- After approval, rerun the report and recheck each approved path against current
  ticket status. Skip changed, reopened or unlisted records. Never use bulk
  deletion by wildcard. Record no duplicate copies of the reports.

## Common Mistakes to Avoid

- Recording ticket-specific facts as instincts — they don't generalize.
- More than 3 instincts in one cycle.
- Editing a reference file directly instead of proposing the change.
- Skipping the near-duplicate read, so the same instinct lands five times at `low`.
- Recording instincts as memory observations instead of in `instincts.md` — Phase 1
  never reads them back from there.
- Skipping archival because the cycle produced no reusable lessons.
