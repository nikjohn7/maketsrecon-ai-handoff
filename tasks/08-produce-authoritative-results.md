# Task 08 - Produce authoritative results

Status: COMPLETE - 2026-10-31. Implemented on `task/08-authoritative-results`.
The PR #6 review follow-up appears below.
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

- **Approved locator behaviour change.** The user assigned the `_cited_page` fix to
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

## Scope clarifications approved during implementation - 2026-10-31

- The user explicitly left consumer-only export and summary wording readers
  from contract section 6 for Task 09. Source and reconciliation producers use
  structured fields; saved-CSV adapters retain their compatibility boundary.
- The user approved one further behaviour change: a page-audit row uses the
  cited document's firm instead of the companion group's display firm. Final
  grouped output rows are unchanged. This has its own reviewed commit and
  synthetic test; neither saved dataset is affected.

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

## Completion evidence - 2026-10-31

Ingestion binds source/PDF hashes and structured chunks; extraction assigns
candidate identities/occurrences and scoring assigns call identities. Assembly
captures decision membership, retained evidence, failures and reason facts.
Page check records `whole_page` versus `columns`, physical pages, origin and
the exact copied document version. Successful and failed judgment attempts
remain linked, including missing checker verdicts. Model-visible and recorded
parser payloads retain their original shape.

`source_records.json` is strict internal interchange beside source `output.csv`.
Reconciliation checks row/record correspondence before judgment, rejects missing
records on new runs and captures merge, supersede and distinct decisions. It
validates and atomically publishes `reconciled/results.json` before final CSVs.
Final output, failures, page/reconciliation audits, coverage and client CSV/XLSX
twins are contract projections, compared with retained legacy writers before
publication. Source-stage CSVs remain intermediate diagnostics; consumer
entrypoint migration is Task 09.

| Exact command | Result |
| --- | --- |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short` | PASS: 1,026 tests and 581 subtests; no skips. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS: 24 regression tests; unset and synthetic-tampered references each error visibly in all 24 checks; the guarded unit run passed 1,024 tests/581 subtests before the last two harness-only tests. Product and POC metadata: zero changed entries during the suite. All 199 artifacts and 32 documents reverified. |
| `.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS: 49 identical requests/configurations, parsed judgments and named-input contents; 27 legacy outputs equal; nine contract projections equal. Zero model calls. Results/schema validation passes with 101 results, 99 failures (87 source/12 reconciliation) and 30 client failure rows; all 11 exact merges and the Tikehau near-leaf merge retain lineage. |
| `git diff --check` | PASS. |
| `git diff --name-only da696d1 -- src/marketsrecon/prompts src/marketsrecon/taxonomy src/marketsrecon/engine_settings.py` | Empty: no prompt, taxonomy or model-setting changes. |

qv3 additionally builds 225 typed saved-result projections for available final
fields and checks 403 saved passage locators. These are explicitly partial;
no authoritative qv3 file, candidate/checker data, lineage or IDs are invented.
The original D9 confidence-rescoring boundary remains unavailable.

Two isolated implementation worktrees used the requested Terra 6.1 extra-high
configuration. Cross-review and lead verification resolved findings in grouped
dates/identity, copied-PDF binding, failed-ingest display metadata, missing
checker qualifications/attempt references, strict replay comparison and
projection wiring. Fifteen added source-to-final tests exercise decision shapes
absent from the control; supersession/unresolved and validation-failure tests
cover reconciliation. Final independent review passed without open findings.

The new replay creates and removes external temporary outputs; historical
controls and the POC remain unchanged. Its reported seven historical live
launches and 42 reuses belong to Task 06, not this task. No new model, API,
subscription or paid launch occurred.

`SourceRow.group_date_iso` retains source-stage companion recency, including
valid date tokens from a failed companion with no document version. Successful
documents reuse their parsed dates; impossible dates become null under the
approved locator/date swap. This internal input stays in the sidecar; the final
contract retains the selected precedence rule/detail and display dates, and
consumers must not recalculate precedence. No results-schema change was needed.

The visual verifier still has no real recorded-control response coverage;
synthetic tests cover its attempt references. No Task 08 decision is pending.
Next: `tasks/09-consume-authoritative-results.md`, ready for the user's start
instruction; no summary-validation launches were started here.

After main-worktree validation, `git cherry 8731b52 8cf28c9` (source producers)
reported 10 patch-equivalent commits and `git cherry 8731b52 ceb0d43`
(reconciliation producer) reported seven. Both comparisons returned only
`-` entries. Both temporary worktrees were clean before their removal along
with the two task-created branches.

## PR #6 review follow-up - 2026-11-19

All seven findings were valid and addressed:

| Finding | Root cause and fix |
| --- | --- |
| Results file ownership | The contract grouped the two producers together. It now names source processing as the writer of `source_records.json` and reconciliation as the publisher of `results.json`. |
| Locator verification status | The feasibility expectation remained in future tense after acceptance. The contract now records the measured agreement and Task 08's completed comparison. |
| Delegated commit verification | The completion note omitted the delegated refs from the executed commands. The two explicit commit comparisons above reproduce the 10 and seven patch-equivalent results. |
| Strict JSON tests | Incomplete records could fail shape validation even with the JSON hooks disabled. Full serialized records now exercise both hooks and assert their diagnostics. |
| Visual locator keywords | Substring matching accepted `Stable` as a table label. Candidate intake now matches whole visual terms and still recognizes abbreviations and region separators. |
| Client failure deduplication | The test never supplied a repeated client row. It now exercises distinct internal failure IDs with the same client-facing data and checks that the client projection contains one row. |
| Results write time | Replay checked timestamp format alone, and reconciliation stamped the draft before projection checks. Reconciliation now refreshes the timestamp immediately before the atomic write. Replay checks it against file modification time with a five-second allowance for timestamp precision and serialization. |

| Exact command | Result |
| --- | --- |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS: 1,029 unit tests and 584 subtests, 24 positive qv3 checks, both expected negative gates, 199 artifacts and 32 intake documents reverified, zero changed entries in product and POC. |
| `.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS: write time and contract validation, 49 recorded attempts, 27 saved outputs and nine projections matched, 101 results and 99 failures, zero model calls. |
| `git diff --check` | PASS. |

Independent review found no actionable issues. The focused suite passed 107
tests and 30 subtests.
