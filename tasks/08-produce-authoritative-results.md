# Task 08 - Produce authoritative results

Status: READY, not started - Task 07's contract was approved on 2026-10-31. Start
only on the user's instruction. Task 07's branch is committed but not pushed.
Milestone: M2 (authoritative results), step 2 of 4.

## Objective

Make the pipeline write the approved results file for every batch. Each fact
is recorded as structured data at the point where it is decided. Today's CSVs,
XLSX files and notes become projections of that file, so every client-visible
output stays the same.

## Dependencies

- Task 07 complete, with the contract, ID scheme and reason-code registry
  approved and recorded in its brief.
- The corrected control `20261028-corrected01` and its recorded responses
  stay available for no-model replay.

## Scope

1. **IDs.** Assign the approved stable IDs at ingestion (document version),
   extraction (candidate), assembly (validated call) and reconciliation
   (result).
2. **Review reasons.** Record structured reason codes wherever a review flag
   or judgment is set: confidence, the checker rule, retained-evidence
   qualification, shared evidence, exact scope, near-leaf and arbiter. Existing
   notes are rendered from the codes or kept identical, and review flags
   follow from the codes.
3. **Passages.** Page check records each passage's match basis, including
   `columns`; this closes the Task 06 follow-up. Evidence origin comes from a
   structured field, not the `(read from PDF)` marker. Locator display is
   unchanged.
4. **Lineage.** Reconciliation records merge, supersede and keep-distinct
   lineage. Each result points to its contributing calls, passages and
   decisions, and carries the processing-version references.
5. **Results file.** Write the file per batch to
   `<batch>/reconciled/results.json`, and validate it with `results.py` before the
   final CSVs are written.
6. **Projection.** Derive today's output, failure and audit CSVs/XLSX from the
   results. Keep the existing writers until the projection is proven equal.
   Remove a writer only in a separate refactor commit.

## Boundaries

- No model-visible request may change. If a change would alter any prompt
  content, stop and report. For example, replacing the shared-evidence
  `id(entry)` values with stable IDs changes that request; that needs its
  own decision and a recorded model call.
- No prompt, taxonomy, model, threshold, confidence or review-policy change.
  Business logic must not read review status or evidence origin from note or
  locator wording.
- Structural refactors and any policy change go in separate commits.

## Set by Task 07, approved 2026-10-31

- **The one allowed behaviour change.** The user assigned the `_cited_page` fix to
  this task on 2026-10-31 and accepted its stricter gate. Replace every wording read
  in `docs/RESULTS_CONTRACT.md` section 6 with the listed field, in its own reviewed
  commit. The section lists the expected differences in both directions. Measured
  on qv3 and the corrected control, none affects a saved output. Any other delta
  stops the task for review.
- **Source IDs must not depend on row order.** When `Id` is blank,
  `ingest.load_target_sources` builds the source ID from the row number, so
  reordering its input moves `document_version_id` and every ID built on it. Remove
  the row number, using `slugify(f"{firm} {title}")` with the duplicate check
  `load_sources` already has, in its own commit. A real `Id` stays as it is. Test
  that reordering rows keeps the IDs and that a duplicate is rejected. Preflight is
  the only caller, and the corrected control and qv3 use `load_sources`. If this
  changes a preflight model request, stop and report, as the boundaries above
  require.
- **IDs and labels.** Store whole IDs in every record and reference. Show people
  `result_labels` and `document_label`, and never store or key on a label. Today's
  CSV and XLSX output has no ID column, and this task adds none.
- **Order of work.** The validation rule that table and visual evidence has
  `region_specific` goes live in the same commit as the gate swap, or today's gate
  could pass a call that validation then rejects.
- **Parse once.** Locator wording is read only at candidate intake. Use the shared
  `required_call_reasons`, `derive_score_caps` and `derive_review_status`, so the
  producer and the validator share one rule.
- **Order counts.** Write each list in the order the contract specifies. This
  task's replay is the first real test that a producer creates that order.
- **Source-stage record.** Reconcile reads only `output.csv` today, so this task
  needs an internal record to carry candidates, calls and passages into reconcile.
  It is not authoritative.

## Acceptance checks

- Required unit tests pass, plus synthetic tests for each producer and its
  reason codes, lineage shapes, IDs and the results-file validation failures.
- The qv3 gate passes unchanged. It also builds results records for the saved
  qv3 data where the Task 07 feasibility report says that is possible.
- A no-model replay of the corrected control consumes its 49 recorded
  responses with identical requests. Its 27 compared outputs match the
  recorded corrected control, or every difference is an explicitly reviewed
  delta. Its results file validates and holds 101 results and 99 failures
  (87 source failures and 12 reconciliation failures). Its client failure
  CSV projection has 30 rows. It also covers lineage for the 11 exact-scope
  merges and the one near-leaf merge (Tikehau).
- Independent review passes. `STATE.md`, `REPLAY_COVERAGE.md` and this brief
  are updated.

## Excluded

Changing what exports or summaries read (Task 09), analyst decisions
(Task 10), database work, model runs, and changes to the source documents or
fixture boundaries.
