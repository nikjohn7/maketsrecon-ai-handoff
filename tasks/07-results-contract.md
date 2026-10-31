# Task 07 - Define the authoritative results contract

Status: COMPLETE - 2026-10-31. The user approved the contract at the gate; the
decisions are recorded below. The work is committed on
`task/07-results-contract` and is not pushed.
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

## Completion evidence

Commits, on top of the separate docs commit `fd247ad`:

- `88d6edf`: `docs/RESULTS_CONTRACT.md`, `src/marketsrecon/results.py`,
  `src/marketsrecon/results_schema.json`, `tests/results_support.py`,
  `tests/unit/test_results.py`, and a `pyproject.toml` package-data line for the
  schema.
- `13dff12`: `scripts/results_feasibility.py`,
  `tests/unit/test_results_feasibility.py`, `docs/RESULTS_FEASIBILITY.md`.

No pipeline module imports `results.py`. No model run or API call occurred, and
nothing was sent to TypeSafe.

### Commands and results

| Exact command from the product root | Result |
| --- | --- |
| `MR_POC_ROOT=.../poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 qv3 regressions; unset and tampered references fail visibly; 920 unit tests and 527 subtests without the POC; 0 changed product and POC entries; 199 artifacts and 32 originals unchanged. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_results.py tests/unit/test_results_feasibility.py` | PASS: 202 tests and 49 subtests. Included in the suite above. |
| `.venv/bin/python -B scripts/results_feasibility.py --poc-root .../poc --control-root .../20261028-corrected01 --prior-control-root .../20261028-continuation01 --out docs/RESULTS_FEASIBILITY.md` | PASS. Covers qv3 (225 results) and the corrected control (101 results). Counts and field names only. |
| `git diff --check` | PASS. |
| `find ../private-controls ../poc -newermt "2026-10-31 12:45:00"`, excluding `.git` | No file changed. |

`...` abbreviates the private paths under `marketsRecon/`.

The corrected control builds to a complete file: 4 documents, 200 candidates, 192
validated calls, 192 passages, 85 decisions, 101 results, 99 failures. Strict
validation reports 0 problems and every review flag follows the registry. Nine
files rebuilt from those records match the saved files position by position. The
report says which values are rebuilt and which are stored.

A `git status` in the POC moved the modification time of its `.git` directory: it
created and removed a lock. Its index and tracked files did not change, and later
POC git commands used `GIT_OPTIONAL_LOCKS=0`.

### Independent review

One reviewer read the contract and model from the code, then re-checked the fixes.
A second traced every review flag, note and wording read in the pipeline without
seeing the registry, which confirmed the registry's paths and added to the wording
reads. The lead checked each finding before acting on it. Each finding below has a
regression test unless marked as documented.

| Finding | Resolution |
| --- | --- |
| Review status not tied to calls or decisions, so dropping a reason unflagged a row | Fixed: each call's facts and each lineage decision must leave their reason |
| A PDF-read call losing before page check could not be represented (12 in qv3) | Fixed: `not_checked` allowed on PDF origin; pages stay in the chunk and flagged pages |
| Lineage wording rejected a superseded row holding a retained duplicate | Fixed: a displaced row's earlier decisions stay out of the winner's lineage |
| Grouped sources with different firm spellings rejected; first fix too broad | Fixed: allowed only when the document's group holds the row's firm |
| A file could pass the writer's check and fail on load (`p.0`) | Fixed: writer and reader run the same checks; intake drops pages below 1 |
| 12 kinds of inconsistent record accepted | Fixed with binding rules, except that the canonical leaf is checked as locked, not as a cluster member. Documented: the pipeline allows a third leaf, and cluster leaves are not recorded |
| Taxonomy check was optional | Fixed: the locked taxonomy is the default; canonical and validated-call labels are checked too |
| `result_version` and `content_sha256` moved on any code commit | Fixed: processing references and batch data are not hashed |
| `decision_ref` changed the file hash; a non-null value could change undetected | Fixed: not hashed, and a written file must leave it null |
| Projections sorted both sides and hid row order | Fixed: list order is in the contract and comparisons are positional. Limit documented: order comes from saved files until a producer exists |
| "Covered by synthetic tests" was false for most shapes | Fixed: the synthetic file holds every decision kind, reason, failure code and chunk kind, enforced by a test |
| The visual-locator replacement was not equivalent | Fixed: `region_specific` is today's test with only the page read changed, tested on 13 locators and measured on real data |
| New rule rejects table calls today's gate passes (`Top 10 holdings table`) | Resolved: the rule goes live in the same commit as Task 08's gate swap. Differences listed both ways. Flagged at the gate |
| A cited `p.0` reads `corrected` today but `added` from intake pages | Documented as a known difference for Task 08 |
| A literal union of reasons rejected a merged row's reason | Documented: a merged row's call reasons move to scope `passage`; tested |
| Exact precedence or near-leaf supersede with one view, a non-highest same-view winner, a reversed stated-over-implied, an open exact view merely displaced | Fixed |
| A confirmed checker with no strength, which also removed the thin cap | Fixed |
| Information reasons unbound, so a record could contradict its facts | Fixed: fact reasons are present exactly when the fact holds |
| Identity normalization made `3-5%` and `35%` one identity, and `evidence_key` did not survive a changed source id | Fixed: identity has its own normalization, and `evidence_key` hashes the files |
| Lone surrogate crashed the validator | Fixed: clean rejection |
| Near-leaf audit firm spelling; `result_version` omissions; visual verifier unrecorded; coverage labels; vacuous test; replay measurement overstated; spec table gaps | Fixed |
| `source_metadata_missing`: `run.py` appears unable to reach it | Documented; code stays registered |
| Two resolved results can share one firm and leaf with different views, by merging onto a third cluster leaf | Documented. Matches today's behaviour. Flagged at the gate |
| Retained evidence vanishes when its kept row is later dropped, though its message says merged | Documented: `evidence_retained` keeps it visible; 0 rows in the control. Policy is outside M2 |

The last round of fixes (the rows from "New rule rejects" to "Information reasons
unbound") was checked by the lead through tests and all the gates above, not by a
further review round.

Not verifiable yet: 8 decision kinds and the rarer reasons have no real-data
evidence; list order from a real producer; grouped sources on real data;
column-read `match_basis` for qv3, which follows from its audit predating the
column read.

### Fields the feasibility report could not recover

`docs/RESULTS_FEASIBILITY.md` is the full list. For qv3: 38 fields unrecoverable,
16 only in wording, 31 partial, because candidates and checker verdicts were not
saved (the D9 boundary) and row-level lineage has no call ids. For the corrected
control: 0 unrecoverable, 5 only in wording, 3 partial.

### Gate: user approval - 2026-10-31

The user approved the contract with these decisions:

1. **Identifier scheme: content-derived hashes (Scheme A).** Full IDs are stored
   internally and people see readable display labels. Analyst decisions must
   reference the batch, result ID and result version. Task 08 addresses the
   input-row-number source-ID limitation.
2. **Results file: `<batch>/reconciled/results.json`,** as recommended.
3. **Review reason registry: as in `docs/RESULTS_CONTRACT.md` section 8,** as
   recommended. This includes the stricter gate: after Task 08, table or visual
   evidence whose locator names no real page fails `visual_locator_missing`.

A full ID is the contract's whole identifier: its prefix and all 32 hex characters.

### After approval

The decisions were applied with no change to the record shapes, the schema or the
hashes. `results.py` gains `DecisionTarget`, `decision_target`, `result_labels` and
`document_label`, with tests. The specification, `PRODUCT_PLAN.md` section 6 and the
Task 08 and Task 10 briefs record the decisions. This small addition had tests and
the gates below, but no further independent review.

Labels are unique on real rows without numbering: 101 of 101 on the control and 225
of 225 on qv3 (a one-off measurement, not part of the report).

| Exact command from the product root | Result |
| --- | --- |
| `MR_POC_ROOT=.../poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 qv3 regressions; unset and tampered references fail visibly; 935 unit tests and 533 subtests without the POC; 0 changed product and POC entries; 199 artifacts and 32 originals unchanged. |
| `.venv/bin/python -B scripts/results_feasibility.py ... --out docs/RESULTS_FEASIBILITY.md` | PASS. The report is unchanged. |
| `git diff --check` | PASS. |
| `find ../private-controls ../poc -newermt "2026-10-31 12:45:00"`, excluding `.git` | No file changed. |
