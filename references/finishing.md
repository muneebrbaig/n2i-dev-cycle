# Finishing a Development Branch

Read in Phase 8. **Only when the user explicitly asks to ship** — nothing here runs
otherwise.

## Step 1 — Full Suite Green

Confirm the base before relying on validation. Compare actual committed and local
content with the reviewed snapshot. Preserve the Phase 5 review freeze. Reuse
successful full-suite evidence only for matching inputs. Run missing checks and
`cycle.py ready`. A focused run cannot replace the complete suite. Check
`--check-findings` before publication and again after CI changes.
Add `--due <point>` for the target branch and every milestone reached. Pass the same
points in `due` to `ready`, `publish` and `merged`. These check the retained PR automatically.
Always declare `--due <original>` when the original milestone is reached. It checks all
redistributed shares. Compare the full diff against the target and review base before
shipping. Check uncovered changes. Include `target` in `publish`. Record confirmed merges
via `references/review-budget.md` before cleanup, even during another build. Use the actual
sealed head and target. The only code finding exemption is for an independently
reported current Required defect attributed solely to a later active PR through
`report.local`. Treat ambiguous impact, shared defects, reopens, Critical and
unattributed findings as ticket blockers. This exception only records a completed
merge. It grants no permission to publish, pause or close.
Keep the ledger active through the last merge and any
outstanding external proof.

## Step 2 — Confirm Base Branch

The base is whatever this work forked from — usually in the ticket or the branch
upstream. If it isn't certain, ask: "This branch split from `<best guess>` — is
that right?" Merging or targeting the wrong base is expensive to undo.

## Step 3 — Push & MR

Only publish the exact authorized command against the reviewed clean candidate.
Run `python3 <skill-dir>/hooks/pre-push-secret-scan.py --check <confirmed-base>` and stop on any
failure. Use `cycle.py publish` with `command`, unique `approval` reference and
`due` array for each authorized external action. With interception append
`# Cycle-Publish: <token>` to that command. Without it, consume the grant with
`cycle.py ship` using the same command and token immediately before publishing.
Do not infer permission for a subsequent push, PR, merge, comment or commit.

Create the MR/PR against the confirmed base with the forge CLI (`glab mr create`
/ `gh pr create`), following the repo's template and conventions. First read the PR
rules in the repo's `AGENTS.md`, `CONTRIBUTING.md` and PR template (screenshots for UI
changes, required sections) and meet each one. Description in PM tone: problem → what
changed → test notes. Fold in the pre-push review one-liners if they were captured in
Phase 5, and list every review finding left unfixed under Known limitations, with the
reason. After creating it, re-read the description as the forge renders it
(`gh pr view` / `glab mr view`) and fix stray text. Report the URL.

Before recommending merge compare published base, head and complete diff to the
reviewed snapshot plus verified deltas. A push or changed commit identity cannot
restart discovery. Stop for uncovered changes, integration risks or missing evidence.
Recover existing reports. Check only the gap under the shared review limit. Every
additional blind read requires fresh approval. Recheck remote identity and findings
before merge. Complete migration status changes before freezing the candidate.

## Step 4 — CI

Read logs by forge: `glab ci trace` / `gh run view --log-failed`. Root-cause per
`debugging.md` — no blind re-push. Multiple independent job failures → parallel
dispatch for investigation only. Reuse the same batch budget, cascade stop,
independent verification and publication requirements. Never push automatically.

## Step 5 — Cleanup (after merge)

Before removing a worktree, check its ignored `.n2i-dev-cycle/` folder. Preserve
the active ledger, archives and local lessons in the persistent checkout first.
Verify the copies. If files conflict or the destination is unclear, leave the worktree
intact and ask. If removal would delete any archived files, list the exact paths
and obtain separate explicit approval first, even if copies exist elsewhere.
Otherwise keep that worktree. Never remove the only copy during cleanup.

Only once the MR is merged, and with the user's go-ahead:

```bash
git checkout <base-branch> && git pull
git branch -d <feature-branch>          # -d, not -D — refuses if unmerged
git worktree remove <path>              # only if a worktree was created in Phase 2
git worktree prune
```

Worktree removal refused (modified / untracked files) → show the user the file
list, ask whether to commit, move, or drop them. Never `--force` on your own.

Other local `[gone]` branches → mention them, don't delete unasked.

Continue in the checkout holding the preserved ledger. Phase 9 archives it
after recording the outcome, even if there are no new lessons.

Record a memory observation and a final ledger line (shipped, CI green, merged).

## Common Mistakes to Avoid

- Shipping off a suite run from before the last fix.
- Assuming the base is `main` without confirming the fork point.
- Blind re-push on CI failure instead of root-causing the logs.
- `git branch -D` (force) when `-d` refuses — the refusal means unmerged commits.
- Force-removing a worktree that holds uncommitted files.
