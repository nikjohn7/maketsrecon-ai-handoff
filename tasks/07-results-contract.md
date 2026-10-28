# Task 07 - Define the authoritative results contract

Status: READY - start once the Task 04-06 pull request is merged into `main`.
Contract approval by the user is this task's exit gate.
Milestone: M2 (authoritative results), step 1 of 4.

## Objective

Define the version-one authoritative results contract: the one official record
of each final call that exports, summaries and (later) analyst decisions read.
Deliver the specification, a typed and validated model, and a versioned JSON
file format. Do not change any pipeline behavior. The user approves the
contract before Task 08 builds on it.

## Dependencies

- Tasks 01-06 complete, with the M1 recorded baseline passed (Task 04).
- Read `PRODUCT_PLAN.md` sections 6, 8 and 10, `STATE.md`, `REPLAY_COVERAGE.md`
  and Task 06's completion evidence.
- Reference data, read in place: qv3 final rows and audits in the POC, and the
  corrected control `private-controls/task04/20261028-corrected01/`.
  No private content enters Git.

## Recorded decisions - 2026-10-29

- **Delivery split.** M2 is four tasks: 07 contract, 08 producers, 09
  consumers, 10 analyst overlay and M2 acceptance. Each later task builds on
  the contract approved here.
- **Storage.** One schema-versioned results file per batch, saved next to
  today's CSVs. CSV/XLSX become projections of it. A database is deferred to
  M3/M4.
- **Review organization (provisional).** By firm, pending the user's
  confirmation with the client. The contract supports grouping and ordering
  by firm, document and call alike, so it does not depend on the answer.
- **Analyst actions.** Not decided by the client (`PRODUCT_PLAN.md`
  section 14). The contract reserves a reference to an overlay decision but
  defines no action set.
- **Legacy decision paths.** Delete them (done in Task 09). The contract must
  not model the legacy crosscheck `agent_verdict` input.

## Scope

1. **Specification.** Write `docs/RESULTS_CONTRACT.md`. Cover each entity:
   batch, document version, candidate, validated call, authoritative result,
   supporting passage, review reason, lineage and decision reference. For each
   field give its type, the stage that produces it, its derivation, and
   whether it is authoritative or display-only. Include a projection table
   that maps every current output, failure and audit column to contract
   fields and back.
2. **Identifiers.** Propose stable batch, document-version, candidate and
   result IDs. Show at least two schemes (for example content-derived hashes
   versus run-assigned IDs), with what each does across reruns, merges and
   unchanged evidence. The user chooses at the gate. Process-local IDs (such
   as the shared-evidence `id(entry)` values) must not appear in the contract.
3. **Review reasons.** Build a registry of structured review reason codes by
   tracing every current place that sets `review` or `strong_review` or
   appends a judgment note:
   - `confidence.review_flag_for` and the checker-status rule;
   - assembly's retained-evidence qualification and shared-evidence review;
   - the exact-scope `needs_human` outcome;
   - near-leaf merge and supersede;
   - arbiter and sibling outcomes.
   Give each code its trigger, severity, producing stage and display text.
   Page-check notes stay information-only, as now.
4. **Passages.** Each passage carries: a source reference (document version,
   title); a locator (pages, region label, character span); a match basis
   (`whole_page`, `columns`, `pdf_read`, `unverified`, `ambiguous`,
   `not_found`); its evidence origin (`markdown` / `pdf`); quote match; and
   the checker's categorical fields. The row-level origin is derived. Nothing
   is read back from note or locator wording.
5. **Resolution.** Resolved and unresolved results, keeping multiple views
   representable for one firm and leaf. Merge lineage links a result to its
   contributing calls and passages, plus the validation and reconciliation
   decisions and processing-version references (implementation, prompt and
   taxonomy hashes).
6. **Model.** Add `src/marketsrecon/results.py`: dataclasses, JSON
   serialization and strict validation, plus a JSON schema file. Write
   synthetic unit tests for round-trip, rejection of invalid or inconsistent
   records, deterministic IDs, unresolved multi-view results, merge lineage
   shapes and firm ordering.
7. **Feasibility report.** A read-only test or script that builds contract
   records from qv3 final rows and audits and from the corrected control. It
   reports which fields today's artifacts already supply and which need Task
   08 producers, like the D9 boundary. Any note-text classification used to
   measure coverage is labelled as measurement and never enters production
   code.

## Acceptance checks

- Contract document, typed model, schema and unit tests are committed.
- The feasibility report covers qv3 (225 results) and the corrected control
  (101 results), with every unrecoverable field named.
- No pipeline output changes. The qv3 gate passes unchanged. Prompts, taxonomy,
  models and thresholds are untouched. The POC and private controls are
  unchanged.
- Independent review of the contract and model passes; findings are resolved
  or recorded.
- The user approves the contract, including the ID scheme, results file
  name/location and reason-code registry. Record the approval here before
  Task 08 starts.

## Excluded

Producer or consumer changes, database work, analyst actions, dashboard work,
model runs, prompt/taxonomy/threshold changes, and API migration.
