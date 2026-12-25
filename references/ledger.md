# Ticket history

## Checkpoint Ledger

Use the gitignored `.n2i-dev-cycle/progress.md`. Outside Git keep discussion in chat.
A missing durable ledger cannot establish review history.

Keep one ledger through all PRs on the ticket. Read `cycle.py status` before resuming.
Check `activated`, `paused`, `remaining`, `external`, `needs_read` and `stale` on scoped tickets.
When inactive, `piece` identifies the last PR. Restore the intended checkout before activation.
Match the active PR, branch, review base and target. Label phase notes with the PR ID.
Use the multiple-PR procedure in `references/review-budget.md` before switching work.
Never copy a budget into a second checkout or archive a PR as a completed ticket.

- First line: `# <ticket-or-slug> — <one-line goal>`
- One line per phase as it completes: `Phase N: <what landed> (<commit range>)`
- Phase 4 intra-phase checkpoints get a line too.
- Record coverage or a justified exemption before handover. Keep reports concise.
- Phase 4 test-first units record the RED failure line before the GREEN commit
  (`references/tdd.md`) — the ledger is where test-first order is proven across
  sessions and machines.
- Check the current ticket before creating a ledger. Resume a matching ticket at the
  first incomplete phase. For another ticket confirmed merged, finish its Phase 9
  archive per `references/improve.md` before starting fresh. If still active or
  uncertain, preserve it and ask how to separate the work. Never overwrite a ledger.
- Keep archived ledgers out of normal context. For a reopened ticket, retrieve only
  its matching history and carry forward IDs and decisions. Preserve the original.
  Deleting any archived ledger requires explicit approval for the named files.
- After compaction, `git log` and this ledger outrank your own recollection.

Before the first reservation or validation, reconcile prior reads and batches using
`references/review-budget.md`. Use `references/findings.md` for ID reconciliation.
