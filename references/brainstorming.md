# Brainstorming, Classification & Alignment

Read at the start of every run (Phase 1). Governs how much process the work needs
and gates everything after it.

## Hard Gate

Obtain explicit intent approval before editing. For bounded work combine the
restatement, plan, route and branch choice. For architecture align intent first.
A discussion or spike ends in chat unless the user requests more.

## Classify First

State the class out loud so the user can override it.

| Class | What it is | Output |
|---|---|---|
| **Spike** | Feasibility question ("can we…", "is X possible"). Output is an answer, not kept code. | A recommendation. Anything built is labelled throwaway. |
| **Bounded** | Well-scoped change to a flow that already exists in the repo — a flag, one endpoint, a field, a fix. | Short design in chat, then implement. No spec file. |
| **Architectural** | New subsystem or structural contract | Review design in chat. Write a spec only on request. |

When unsure between two, take the heavier one. Hidden complexity found mid-task
upgrades the class — stop and say so. Nothing downgrades mid-task.

"Too simple to need approval" is the trap that wastes the most work. Simple means
a short design, not no design.

## Two Entry Situations

### Discussion mode — no finalized ticket yet

Input was a chat topic, a wiki page, a rough `docs/` markdown, or meeting /
call notes. We are still deciding what to build.

1. Explore project context — files, recent commits, the linked doc.
2. If the request spans multiple independent subsystems, decompose first — name
   the pieces, how they relate, what order. Each piece gets its own ticket.
3. Group independent questions. Ask only for decisions that change the plan.
4. For architectural work, propose 2-3 approaches with trade-offs, lead with your
   recommendation.
5. Present the design in chat and check for ambiguity, contradictions and scope gaps.
6. Produce the **ticket / sub-ticket draft** for Product review — title,
   problem, proposed direction, scope (covered vs adjacent-excluded), out of
   scope. PM tone.
7. **STOP.** Brainstorming and building are normally different sessions. Continue
   into Phase 2 only if the user explicitly says so.

### Spec'd mode — ticket already reviewed and finalized

The usual case: the ticket was brainstormed and Product-reviewed in an earlier
session. This session starts cold.

1. Fetch the ticket + every linked wiki / doc. Read all of it.
2. **Alignment gate** — restate in 3-5 bullets:
   - what gets built or changed
   - entities / features / endpoints involved
   - target DB engine (`DB_ENGINE`)
   - prior work found in memory
3. List every **gap, contradiction, or ambiguity** you actually see. Do not
   re-brainstorm a finalized spec — only surface what an implementer would have
   to guess at.
4. For each decision you recommend, find the spec's general rule it touches (how
   "off" is encoded, which pass is shown, what a missing value means) and check the
   decision against it, not only against the legacy app. A decision that adds a
   second way to express the same state is a contradiction: list it in step 3.
5. Get one explicit approval, then Phase 2.

## Common Mistakes to Avoid

- Skipping the alignment gate because "the ticket looks clear" — a cold session
  has none of the brainstorm context; the restate is where cross-session drift
  surfaces.
- Re-litigating a finalized spec instead of flagging only the unclear parts.
- Justifying a decision by legacy parity ("as on the desktop") when the spec states a
  general rule that says otherwise.
- Editing before approval.
- Treating a new project as bounded because the *kind* of app is familiar — no
  existing flow to change means architectural.
