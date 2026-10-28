# Task 05 - Resolve recorded control findings

Status: PROPOSED - next recommended work; not implemented by Task 04.
Milestone: M1 baseline remediation before the M2 results contract.

## Objective

Preserve checker qualifications when same-view candidates merge, and establish
the source-bound cause and disposition of the recorded Tikehau case. Use the
existing recorded responses first; do not rerun models to hide the findings.

## Dependencies

- Tasks 01-03 complete; Task 04's authorized pipeline and downstream replay
  completed, while its critical acceptance remains incomplete.
- Read Task 04, `STATE.md`, `REPLAY_COVERAGE.md` and the private
  `20261028-continuation01/source-review-findings.json` and `control-outcome.json`.
  Original sources and qv3 references remain read-only in the POC.
- No new model execution, paid usage, classification-policy change, publishing
  or deployment is authorized by this proposed brief.

## Proposed scope

1. Reproduce qualification loss with synthetic candidates: a decisive primary
   and a same-view duplicate whose retained evidence has an unclear checker
   field. Trace assembly and later merge/export paths using the saved artifacts.
2. Fix deterministic propagation of unresolved qualifications into review flags
   and reviewer-visible reasons without changing taxonomy, prompts, model
   settings, confidence policy or reconciliation ownership. Preserve the
   relationship between retained evidence and its checker qualification.
3. Investigate why Tikehau's fresh Duration and Long-Dated Bonds claims remain
   separate and why the inferred claim has no final locator or review flag.
   Separate a deterministic evidence/review defect from a classification or
   interpretation decision. Do not rename a locked label, invent a near-leaf
   verdict or force the historical Duration - Long result.
4. Reuse saved candidate/checker/judgment artifacts where their exact requests
   remain valid. Report any changed downstream request as a replay boundary;
   do not reuse a verdict for changed substantive inputs or launch a model.
5. Record source-supported differences, including the distinct Neuberger AI
   scopes, and any decision still required before Task 04 can pass. Any proposed
   policy change or further model control needs its own concrete authorization.

## Acceptance checks

- Synthetic tests demonstrate qualification preservation for retained evidence
  and no review flag invented for fully supported duplicates.
- Required unit and qv3 gates pass with unchanged POC/reference hashes; review
  the integrated diff independently and record exact commands/results.
- Source-bound replay or deterministic reassembly demonstrates the correction
  using saved artifacts, with explicit input/verdict validity boundaries.
- Tikehau findings have a traceable disposition or remain named blockers.
  Task 04 is not marked complete while required cases remain unresolved.
- Commit task-only changes on a separate branch, update state and both affected
  briefs, and recommend the next task. No private artifacts enter Git.

## Excluded

Production job recovery, API migration, full M2 contract redesign, automatic
model reruns, prompt/model/threshold tuning, remapping taxonomy labels and
waiving critical cases to obtain a green acceptance result.
