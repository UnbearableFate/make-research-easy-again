---
name: research-plan
description: Design or revise a research plan, comparison, experiment matrix, or division of work. Use for planning, not execution, progress checks, or interpreting results alone.
---

# Design a study someone else can run

Start with the decision the research should change. Planning does not authorize starting agents, reserving resources, or running experiments. A single researcher and a short plan are fine. Follow project conventions; default to English for durable research documents and the user's language for discussion.

## Design the comparison

- Check the current plan, original evidence, counterexamples, ongoing work, and project constraints. With `mrea`, follow its skill to check exact revisions and later corrections. Say which results were already seen. Reuse a verified baseline where appropriate, but never count it as independent replication.
- For each question, state the strongest alternative explanation, the smallest comparison that distinguishes it, and what outcome would change the decision. Separate observations from hypotheses and exploration from independent confirmation.
- Specify inputs and versions, sampling or pairing, controls, primary outcome, decision rule and stopping conditions. Where relevant, define selection and ties, uncertainty, blinding, missing cases, invalid runs, conflicting outcomes and safety limits. Equal time, equal data and equal cost answer different questions. Mark changes made after seeing outcomes with their reasons.

## Work backwards from the evidence needed

- Give work items stable IDs when dependencies matter. Distinguish what must be ready to **start**, **analyze**, or **reveal results**. A missing reference may delay comparison without delaying data collection. State who verifies each prerequisite and what minimal evidence they can share.
- List the first possible actions, independent work, critical path, conditional branches and bounded retries. For each branch cover success, a false trigger and upstream failure. Identify who receives results or a stop notice, who takes over if absent, and when shared inputs can be released.
- Split by independent question, not by row or phase. Add an executor only to unlock earlier work, resolve an independent uncertainty or preserve isolation. For a team, show initial, later and peak staffing, overlap assumptions, write boundaries, restricted evidence and useful work while waiting. Do not invent actual assignments or approvals.
- Estimate cost in project units: quantity × unit cost, required and conditional work, verification, retries and reserve. Count shared work once; take the maximum only for genuinely exclusive branches. Compare worst case and peak concurrency with authorized limits. Unknown cost is not zero; specify how to bound it before committing resources.

## Deliver and rehearse

Use the project's existing format or adapt the [worked template](references/execution.md). Walk through one success and one failure or skipped branch. Check for circular waits, missing owners, unauthorized work and decisions that require hidden evidence. State the first action, blockers, stopping and recovery conditions, and what to archive even for a negative result.

Preserve prior versions. If using `mrea`, link a `plan` to its sources and version; if unavailable, keep a dated draft. Report the plan and unresolved decisions, not a launch.
