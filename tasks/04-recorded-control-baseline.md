# Task 04 - Establish a recorded control baseline

Status: BLOCKED on explicit user approval of control scope, critical cases and
model execution. This brief grants no model/API execution authorization.
Milestone: M1 (authorized recorded baseline).

## Objective

Use task 03's recording on a small approved control set, then establish and
document downstream no-model replay from the resulting requests and verdicts.

## Dependencies and decisions needed

- Tasks 01, 02 and 03 complete with required checks passing.
- User confirms exact documents, stages, engine/model settings and execution
  authorization, including any repair allowance and cost limits.
- User agrees critical acceptance cases before execution. The proposals in
  `FIXTURE_INVENTORY.md` section 4 remain proposals, not approved scope.
- Recordings and source material remain private on this machine; do not copy
  the historical POC reference. Any newly approved source reads, scratch or
  outputs must respect the existing fixture decision and POC boundary.

## Scope after authorization

1. Record the approved scope and authorization here before any model run.
2. Run the bounded control with fresh run/output IDs under the agreed private
   destination. Keep every attempt, usage record, candidate and verdict.
3. Verify attribution and completeness against actual runner invocations,
   including reconcile and summaries if included in approved scope.
4. Replay completed model outputs through their recorded parsers and the
   supported downstream deterministic stages without invoking models.
5. Compare normalized results, evidence, review reasons and explicit failures
   against the approved critical cases and relevant qv3 references. Record
   behavioral differences without treating a fresh model result as exact
   equivalence or the qv3 outputs as ground truth.

## Acceptance checks

- Approved critical cases pass or the task remains incomplete with findings.
- Index entries account for all attempts and link their requests, raw output,
  parsed payloads, input/configuration hashes, statuses and available usage.
- No-model parser/downstream replay reproduces the supported saved results;
  unsupported boundaries are named explicitly.
- Required unit and qv3 regression checks pass; POC integrity is unchanged.
- Independent review of the recorded baseline and replay coverage passes.

## Excluded

Unapproved documents or stages, full production batches, API migration,
prompt/model/policy tuning, chunk resume, dashboard implementation, publishing
and deployment.

## Completion evidence

Pending authorization. No control run has been performed.
