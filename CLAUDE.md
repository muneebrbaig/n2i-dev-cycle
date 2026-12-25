# Maintaining n2i-dev-cycle

Apply these instructions only when editing this skill repository. Keep the root
`AGENTS.md` and `CLAUDE.md` under version control. If present, consult the ignored
`CLAUDE.local.md` for personal maintenance reminders. Never copy these instructions
into a target project. A symlink exposes the source directory.

## Editing the skill

- Review the working tree, including uncommitted changes. Treat the lifecycle as
  the subject when editing it. Do not start it or dispatch reviewers by default.
- Write failing regression tests first. Use invented fixtures. Keep real project
  details and transcripts out of the skill, tests and examples.
- Keep the active `SKILL.md` within 150 lines. Put procedures in scoped references
  and list them in the phase or trigger table and README. Add a contents list to
  references over 100 lines. Preserve the legacy Qwen entry point unless requested.
- Preserve RTK-safe hidden-file lookup, config precedence, quiet nonwatch commands,
  agent tiers and native model selection. Keep the review freeze, evidence reuse,
  approval boundaries, secret scanning and handover checks consistent across hooks,
  agents, references and examples.
- Verify changed behavior, reference links and startup commands. Check script copies,
  symlinks and pinned consumers. Report rollout steps without updating other repos.
  When commits are forbidden, omit fixtures that create temporary commits.
- Exclude all three maintenance files from installation payloads and manual copies.
  Verify that Git ignores `CLAUDE.local.md` and that it remains untracked.
  Leave publication to explicit instructions.
