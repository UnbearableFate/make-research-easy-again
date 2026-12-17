# Executable plan template

Keep facts in one place. Link the design, work list and actual results by stable IDs. Drop fields that do not affect the decision.

- **Decision and version:** question, scope, source versions, prior observations, alternatives, outcome that changes the decision.
- **Comparison:** inputs, controls, pairing, measurement window, selection, uncertainty, missing or invalid cases, stop and recovery rules.
- **Work:** ID, question, proposed owner, first action, prerequisites for execution / analysis / disclosure, deliverable and acceptance evidence.
- **Handoff:** producer → consumer, minimal receipt and version, trigger or stop notice, substitute recipient, access and release conditions.
- **Capacity:** units and assumptions, required and conditional costs, retries, concurrency, limits, actual authorization and unknowns.
- **Archive:** original inputs, results including failures, deviations, conclusions and limits, open questions and retained dependencies.

## Worked example: compare two indexing methods

Illustrative only. On the same frozen queries, advance B if median latency falls by at least 10% relative to A with no loss in correct answers. This is a screening rule, not a claim of general superiority. Confirm once on untouched queries using the same rule. Missing pairs invalidate the comparison; do not select replacements after seeing scores.

| ID | Can start after | Analysis or disclosure waits for | Output | Cost units |
|---|---|---|---|---:|
| CHECK | Input access granted | — | Verified versions and query IDs | 1 |
| A | CHECK | — | Baseline timings and answers | 4 |
| B | CHECK | A for comparison only | Candidate timings and answers | 4 |
| DECIDE | A and B | Complete paired data | Advance or stop, frozen versions | 1 |
| PAIR | Advance, fresh inputs and separate approval | Keep scores sealed | Two complete output receipts | 8 |
| VERIFY | PAIR | Both receipts validated without scores | Paired confirmation or invalidity report | 1 |

One owner can run A and B concurrently on isolated resources. If they compete for the measurement device, use a predefined interleaved order instead. A separate verifier is useful only if needed to protect unseen queries. Give that verifier the frozen versions, not exploratory rankings.

- Success: CHECK → (A and B) → DECIDE → PAIR → VERIFY. Required cost 10, conditional cost 9, worst case 19 with no retries. Estimates are not approvals.
- Failure: if A is invalid, preserve B but make no comparative claim. Notify the verifier that confirmation is blocked. If B validly misses the threshold, report a negative screen and mark confirmation not triggered. If B passes but permission is missing, record the pending permission rather than a negative result.
