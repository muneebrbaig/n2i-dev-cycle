# Model selection and handoff

**Model choice.** Keep the starting session model for the main session by default.
Choose role-specific subagents by the table below. Use Claude's named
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

## Model Selection

Keep the main session on its starting model unless the user chooses a switch.
Select subagents separately. On Claude use the named agent's pinned tier, even
when the parent uses a different tier. If the named agent is missing, pass its
tier explicitly to an authorized general-purpose reader with the same boundaries.

### Named agents

| Agent | Claude default | Codex family | Qwen capability | Responsibility |
|---|---|---|---|---|
| `n2i-unit-runner` | `haiku` | Luna | Fast | Build, lint and suite evidence |
| `n2i-e2e-runner` | `haiku` | Luna | Fast | Affected E2E evidence before freeze |
| `n2i-ci-triage` | `sonnet` | Sol | Standard | Independent log investigation only |
| `n2i-diff-scanner` | `haiku` | Luna | Fast | Silenced checks, dead-code candidates and stale consumers |
| `n2i-doubter` | `opus` | Astra | Strong reasoning | High-risk plan contract |
| `n2i-prepush-reviewer` | `opus` | Astra | Strong reasoning | Assigned code role or one frozen delta |

Choose one native model per role. The columns are alternatives by host. Claude
agent frontmatter takes one alias. On Codex, check the available models and use
the exact model ID for the indicated family when authorized. Prefer the current
generation. On Qwen, use the corresponding available capability. Never put a
comma-separated list in a model field or call a second provider to fill a column.

For bounded standard code review and its verification use `model: sonnet` on
Claude where supported, Sol on Codex, or standard reasoning on Qwen. Keep
Opus, Astra or strong reasoning for architectural and high-risk decisions.
Use the risk of the original contract for a fix, even for a one-line delta.

For a rate limit or overload, retry the same model. For an unknown model,
unavailability or account denial, move one authorized tier (Haiku → Sonnet → Opus,
or Opus → Sonnet) or its native equivalent. Preserve required capabilities and
independence. Report the actual model and reason for any fallback. With no selector,
use a capable independent native context. Never switch providers without authorization.

For review, only a proven failed launch with no report permits one transport retry
on the same reservation. If that fails, stop and report the missing capability.
For other tasks, if the fallback fails, omit the selector to inherit a capable,
authorized session model.

Model choice never adds a review. Apply the risk route, shared review budget and
freeze first. A permitted retry uses the same reservation. On repeated errors or a
cascade, stop under `debugging.md`. Suggest an appropriate handoff when useful.
Never dispatch another reviewer automatically because the parent model is cheaper.
