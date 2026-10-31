# Task 10 - Analyst decision overlay and M2 acceptance

Status: PARTLY BLOCKED - waiting for Task 09. The analyst action set for
version one is undecided by the client (`PRODUCT_PLAN.md` section 14), so the
action step is blocked. Firm grouping also waits on client confirmation of
the review organization.
Milestone: M2 (authoritative results), step 4 of 4.

## Objective

Store analyst decisions separately from machine results. Keep them traceable
through merges. Require reconfirmation when a result's relevant inputs change.
Then run the M2 acceptance checks.

## Dependencies

- Task 09 complete: exports and summaries read the results file only.
- **Blocked item:** which actions analysts can take at launch (for example
  approve/reject, correct the view, add a note). Asked on 2026-10-29: not
  decided yet. Do not assume an action set.
- **Blocked item:** review organized by firm, pending client
  confirmation. Confirm it before building the review ordering helpers
  (scope item 6).

## Scope - not blocked

1. **Decision store.** A separate, append-only decisions file per batch. Each
   record holds the actor, time, action, reason, lineage, and the target batch ID,
   result ID and result version (`results.DecisionTarget`, approved 2026-10-31),
   stored whole. Analysts see readable labels, never IDs. Machine results are never
   edited, and a machine-written file leaves `decision_ref` null.
2. **Lineage.** Carry decisions through merges using lineage.
3. **Reconfirmation.** When a rerun changes a result's view, supporting
   evidence or contributing calls, keep the old decision in history, mark it
   as needing reconfirmation, and never apply it silently.
4. **Effective result.** Define the interface that computes the effective
   reviewed result. Summaries built before a material review change are marked
   stale. A changed result produces a new deliverable version; an issued
   version is never overwritten.
5. **Tests.** The overlay is action-agnostic. Tests use a synthetic, test-only
   action; no production action is enabled.

## Scope - blocked until the client decides

- The concrete launch action set, how each action changes the effective
  result and exports, and validation rules per action.
- **Scope item 6 - Firm grouping.** Review ordering and grouping helpers
  wait until the client confirms whether review is primarily by firm,
  document or call. Firm-first review is provisional, not an implementation
  assumption.

## Decision to ask at task start

Can M2 be signed off with the overlay mechanics alone, recording the action
set as a launch dependency for M4/M5? Or must M2 wait for the action set?
Record the answer here before running acceptance.

## M2 acceptance (`PRODUCT_PLAN.md` section 11)

- Baseline checks pass: unit, qv3 and the corrected-control replay.
- Exports and summaries consume authoritative results (Task 09 evidence).
- Synthetic merge, rerun and changed-evidence scenarios show that decisions
  stay traceable through merges and require reconfirmation when relevant
  inputs change.
- Independent review passes. `STATE.md`, `REPLAY_COVERAGE.md`, the plan and
  this brief are updated truthfully.

## Excluded

Dashboard UI, authentication and access control, the legacy human-key
mechanism (removed in Task 09), model runs, and the API adapter.
