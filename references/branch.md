# Branch management

Use in Phase 2. Reuse decisions already approved in Phase 1.

1. Resolve `BRANCH_PREFIX`: config value → else derive from git user
   (`git config user.name` initials, lowercased) → else `dev/`.

2. Check current branch vs ticket/task:
   - If ticket mode: expected branch pattern is `<BRANCH_PREFIX><ticket-number>-<slug>`
     (e.g. with prefix `mb/` → `mb/17-add-user-name-to-kashaf-pdf`)
   - If current branch matches ticket → proceed
   - Reuse an approved branch choice. If still undecided and on main or another branch:
     - Suggest branch name based on ticket/prompt
     - Ask user: create this branch, modify name, or "I'll create it myself"
     - In the same question, offer isolation:
       **"Work on the branch in place, or set up an isolated git worktree?"**
       Default in place for small/medium tickets. Worktree is worth it for long
       or risky features, or a multi-session/multi-machine effort.
     - Wait for confirmation before proceeding

3. **Worktree, only if chosen:** first detect existing isolation
   (`git rev-parse --git-dir` vs `--git-common-dir` differ, and not a submodule)
   — if already in one, skip creation. Otherwise prefer a native worktree tool;
   else `git worktree add .worktrees/<branch> -b <branch>`. Verify `.worktrees/`
   is ignored. Ask before changing ignore rules. Leave commits to the user.

4. Never force-create or switch branches, or create a worktree, without explicit
   user approval.
