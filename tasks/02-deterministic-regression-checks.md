# Task 02 - Deterministic qv3 regression checks and replay coverage inventory

Status: INCOMPLETE - implemented and independently reviewed 2026-10-27;
required D4 export comparison fails on three CSV spreadsheet-escaping cells.
Task 01 dependency complete. No required gate waived or reference changed.
Milestone: M1 (bounded deterministic regression checks).

## Objective

Implement the deterministic checks D1 to D11 from `FIXTURE_INVENTORY.md`
section 4 as a regression suite that reads the qv3 artifacts in place under
the POC root and errors visibly when they are absent or altered. Produce the explicit replay coverage inventory
the plan requires for M1.

## Dependencies

- Task 01 complete (the checks run the seeded modules).
- The POC artifacts present and unchanged at
  `../poc/client-runs/runs-23102026-16rows/` and `../poc/client-inputs/`
  (D1 verifies this with the section 2 hashes).

## Scope

1. `reference/qv3_reference.json` (already generated in M0: 199 files,
   73.7 MB, every file under the three qv3 split dirs, their logs and exit
   files, the three qv3 work dirs, combined, digests, firm pages, pdf
   inventory, splits, intake manifest, source list and taxonomy, plus the 32
   intake documents via the intake manifest's own hashes). D1 verifies all
   of it. Regenerate only if the user approves a change to the reference.
2. `MR_POC_ROOT` environment variable (final name recorded in `README.md`)
   pointing at the POC checkout, with the exact command that runs the suite.
   Nothing is copied out of the POC into any durable location.
   Scratch policy: checks that must write (ingest copies the Markdown and PDF
   into its work directory; export and bind write files) use pytest's
   `tmp_path` or the session scratch directory, never a path under this
   repository or under `../poc/`, and the temporary files are removed at test
   end. Comparisons that can run in memory do so.
3. Regression tests under `tests/regression/`:
   - D1 integrity gate runs first; if the variable is unset, a file is
     missing or a hash differs, every regression test errors with "qv3
     reference unavailable". Never skip silently, never pass.
   Mandatory (must pass; no waiver): D1, D2 combine, D3 failure folding,
   D4 export replay, D5 pdf-inventory replay, D6 ingest replay (with the
   generated PDF path and work-dir paths in `ingest_meta.json` and
   `chunks.json` normalized before comparison), D7 page-check replay on
   post-check rows and audit before-locators, D8 structure audit (port of the
   POC `audit.py`), D11 binder text compare.
   Conditional (implement if the stated precondition holds, otherwise record
   the boundary as unavailable with evidence): D9 confidence rescoring only
   for rows whose full rubric inputs are recoverable from columns and
   `ingest_meta.json`; saved confidence or commentary never substitute for
   a missing input. D10 reconcile merge replay only if the near-leaf audit
   allows unambiguous reconstruction of cluster membership
   (`member_row_ids`) and `primary_row_id` for every judged group in this
   dataset; the audit columns do not record those ids, so the default
   expectation is "unavailable" unless demonstrated.
4. Normalized comparison helper (BOM, newlines, whitespace, dict rows,
   order-insensitive, cell-by-cell XLSX). No byte comparison of XLSX or DOCX.
5. `REPLAY_COVERAGE.md`: for each pipeline stage, inputs available, exercised
   or not, comparison method, and known gaps. This is the M1 deliverable.

## Acceptance checks

- With the POC present: every mandatory check passes; each conditional
  check either passes or has a written unavailability statement with the
  evidence; D4 reproduces 225 client rows, 45 review rows and 88 failure
  rows.
- No file is created under this repository or `../poc/` by the suite
  (checked by comparing directory listings before and after).
- With the variable unset or a tampered file: the suite errors and prints the
  unavailable message; exit status non-zero.
- Unit tests still pass without the POC.
- `REPLAY_COVERAGE.md` lists analyze, checker, arbiter, visual verifier,
  shared-evidence gate, scope gate, near-leaf judgment, digest and firm-page
  generation as not exercised.
- Independent review of the comparison helper and of the D10 replay boundary
  statement.

## Excluded

- Any model call. No regeneration of digests, firm pages or reconciliation
  verdicts.
- Reconstructing assembly from final rows and calling it extraction replay.
- Byte-identical XLSX or DOCX guarantees.
- Changing any engine behavior to make a check pass; a real difference is a
  finding to record, not a fixture to edit.
- Copying any POC artifact or client-derived file anywhere, including the Git tree.
- Writing into the POC directory.

## Completion evidence

Recorded 2026-10-27 (Australia/Melbourne). Implementation is committed for
review, but task 02 is not complete: the required positive suite exits 1.

### Dependencies and implemented boundary

- Confirmed task 01 COMPLETE and the seeded package available. Verified all
  199 artifact hashes and 32 intake-document hashes in place before any
  regression test; repeated that full verification after acceptance.
- Implemented D1-D8 and D11, the D9 unavailable-input boundary assertion and
  D10 canonical reconstruction of recorded scope/near-leaf decisions.
  `REPLAY_COVERAGE.md` records every exercised stage, comparison and gap.
- D9 unavailable: zero of 238 split/pre-reconcile rows (225 final) retain
  every rubric input. Missing candidate taxonomy/conflict/evidence inputs
  and checker answers cannot be recovered from columns or ingest metadata;
  no saved score or commentary substitutes for them.
- D10 precondition holds for this dataset: all 24 scope and 35 near-leaf
  audit entries map uniquely. Twelve near-leaf clusters contain 33 singleton
  distinct groups and one same-view pair with a unique recorded winner.
  All 225 final serialized rows and every audit action reproduce exactly.
  Original verdict JSON, immaterial primary IDs and group ordering remain
  unavailable; no model judgment is recovered or recomputed.
- D7 scope clarification: already checked rows include 128 `not_found` and
  two `ambiguous` segments. These remain unresolved; every one of the 403
  saved before-locator audits reproduces its recorded outcome and locator.
- The explicit scratch allowance in scope item 2 governs ingest's temporary
  document copies. All private replay writes use per-test external
  `TemporaryDirectory` cleanup, including failed tests. No durable private
  copy, engine behavior, prompt, model default, taxonomy or reference change.

### Exact acceptance commands and results

All commands ran from the primary product worktree. The acceptance runner
sets `PYTHONDONTWRITEBYTECODE=1` and disables pytest's cache provider for
every child command; `-B` provides the equivalent direct invocation.

```sh
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py
```

Overall exit 1, correctly retaining the positive regression failure. Child
commands and their observed summaries:

| Exact command (environment noted below) | Result |
| --- | --- |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short tests/regression` with `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc` | FAIL: `1 failed, 21 passed in 74.33s`; only `test_d4_export` failed. D1, D2, D3, D5, D6, D7, D8, D11 and D10 passed; D9's assertion documents unavailability, not rescoring. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short tests/regression` with `MR_POC_ROOT` unset | Expected exit 1: `22 errors in 0.03s`, every test prints `qv3 reference unavailable: set MR_POC_ROOT...`. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short tests/regression` with `MR_POC_ROOT` set to the runner's external synthetic corrupt root | Expected exit 1: `22 errors in 0.03s`, every test prints `qv3 reference unavailable: altered...`. Only synthetic corrupt text at the first pinned relative path was created; no original was copied or modified. |
| `.venv/bin/python -m pytest -p no:cacheprovider -q --tb=short` with `MR_POC_ROOT` unset | PASS: `502 passed, 464 subtests passed in 1.78s`, zero skips; default discovery remains unit-only. |

The runner compared full directory listings and existing-file size/mtime
metadata, including ignored paths: `product: 0 changed entries`,
`poc: 0 changed entries`. Final D1: `199 artifacts + 32 intake documents
unchanged`. All scratch outputs were removed at fixture/process teardown.

Additional checks:

- `env -u MR_POC_ROOT PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider tests/unit/test_qv3_support.py -q`:
  `6 passed in 0.07s`. Synthetic cases exercise BOM/newline/whitespace,
  duplicate multiplicity, ordering, headers/ragged CSVs, XLSX cells/formulas,
  known-prefix path normalization, missing/altered document guards and path
  containment.
- `git diff --check`: PASS. Integrated staged diff reviewed before commit;
  only task 02 tests/support, acceptance tooling and documentation included.
- `git -C ../poc --no-optional-locks status --short --branch`: clean POC
  worktree on its existing branch; `git -C ../poc rev-parse HEAD` remained
  `b4194044e9045a61265def9fe49661f130ef6416`.
- `git worktree list`: work ran in the primary product worktree on new
  branch `task/02-deterministic-regression-checks`. No task worktree was
  created; unrelated pre-existing detached worktrees were not touched.
- No model/API call, paid control, publish, push or deployment.

### Independent review

A second read-only agent reviewed the integrated comparator, reconstruction,
tests, acceptance runner and D9/D10 coverage statements. Its D8 finding
(combined rows lacked the split evidence/source audit) was resolved by
sharing that audit across split and combined rows and checking combined
failure structure. The reviewer rechecked the fix and reported no remaining
blocking code or documentation findings. Independently ran: helper suite
6 passed; focused D10 1 passed; D7/D9 4 passed. The reviewer explicitly
approved the D10 replay boundary statement and strict remaining D4 failure.

### Remaining issue and recommended next work

D4 reproduces the required 225 client rows, 45 review rows and 88 failure
rows. Both generated XLSX files match the saved package cell by cell.
Strict CSV comparisons fail at output CSV logical records 81 and 89
(`Locator`) and failure CSV logical record 28 (`Evidence / notes`), counting
the header as record 1. Each saved cell begins with an apostrophe; the
product writer's existing spreadsheet escaping prefixes another apostrophe.
Generated CSV/XLSX literal-cell comparisons report the same three cells.

This is an observable serialization difference in the existing product, not
a missing fixture or unavailable replay boundary. The brief excludes engine
changes to make checks pass; no escaping behavior, comparison rule or
reference was changed to conceal it. Resolve the CSV escaping compatibility
expectation in a separately authorized follow-up, then rerun acceptance.
Task 03 (artifact recording with fake runners) remains the next numbered
implementation task and can proceed independently; it does not waive D4 or
authorize a real control run.
