# Task 06 - Resolve the Tikehau control decision

Status: BLOCKED - source interpretation and bounded remediation scope need
explicit authorization. No implementation or model execution is authorized.
Milestone: M1 baseline acceptance before the M2 results contract.

## Objective

Resolve Task 04's remaining Tikehau critical case using the source-bound facts
established in Task 05, then validate the affected downstream baseline without
forcing historical labels or reusing judgments for changed substantive inputs.

## Dependencies

- Tasks 01-03 and 05 complete; Task 04's pipeline/replay exists but its critical
  acceptance remains INCOMPLETE. Read their evidence and `REPLAY_COVERAGE.md`.
- Read the unchanged private Task 04 candidate/checker records, original
  Markdown/PDF, source-review findings and control outcome identified in Task 05.
- Record the decisions below and revise this brief with an exact authorized
  implementation scope before coding or executing any new judgment.

## Decisions required before implementation

1. Decide whether the relative credit/duration preference and inferred
   long-rate bond-price consequence represent one allocation claim or distinct
   claims. Specify the permitted locked label(s), source evidence and review
   treatment. The historical Duration / Duration - Long output is a comparison,
   not authority to rename Long-Dated Bonds or force a merge. If original
   expectations conflict with the source-supported decision, record that
   contradiction and obtain an explicit acceptance decision; do not silently
   waive the original critical case.
2. Authorize a bounded remedy for the verified p.5 locator gap and its review
   visibility. Possible engineering work is column-aware deterministic matching
   with ambiguity checks or explicit unresolved-locator reasons. Define which
   matching/review rules may change and their acceptance cases first. Inferred
   basis alone currently caps confidence and does not force review.
3. If a broader near-leaf pairing rule or a new judgment is needed, specify its
   exact scope. Duration and Long-Dated Bonds have no edge under current token
   rules and no saved Tikehau near-leaf verdict exists. Policy changes require
   a separate reviewable commit from structural work.
4. Define downstream replay/control authorization after the corrected assembly.
   Task 05 stops conservatively before invocation 41: its scope request is
   identical but its full input CSV hash changes. Inspect exact requests and
   dependencies before reusing any saved verdict; changed substantive requests
   require newly authorized judgments. Specify documents, stages, settings,
   attempts and any spend limit if execution is approved. API migration remains
   subject to the provider decision in `PRODUCT_PLAN.md` section 14.

## Acceptance after those decisions are recorded

- Demonstrate the approved Tikehau evidence, locator and review outcome against
  the exact original source version, with explicit ambiguity/failure handling.
- Preserve Task 05's checker qualifications and the distinct Neuberger AI
  scopes; verify all remaining Task 04 critical cases.
- Document each replayed request's validity and each unsupported boundary;
  regenerate affected downstream artifacts only within explicit authorization.
- Pass synthetic engineering tests, required unit/qv3 gates, unchanged POC
  hashes and independent integrated review. Keep private artifacts outside Git.
- Update Task 04 and state truthfully. Mark its M1 gate complete only after
  required critical cases and downstream validity checks actually pass.

## Excluded

Automatic model reruns, invented verdicts, arbitrary taxonomy remapping,
unapproved policy changes, M2 contract redesign, API migration, publishing,
deployment and POC writes. Until the decisions above are recorded, this brief
is a decision handoff only.
