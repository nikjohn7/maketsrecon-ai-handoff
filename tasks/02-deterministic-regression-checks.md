# Task 02 - Deterministic qv3 regression checks and replay coverage inventory

Status: NOT STARTED. Depends on task 01 only; the fixture decision is made.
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

1. `tests/regression/qv3_reference.json`: the section 2 file list with
   bytes and sha256, committed (hashes only, no content).
2. `MR_POC_ROOT` environment variable (final name recorded in `README.md`)
   pointing at the POC checkout, with the exact command that runs the suite.
   Nothing is copied out of the POC.
3. Regression tests under `tests/regression/`:
   - D1 integrity gate runs first; if the variable is unset, a file is
     missing or a hash differs, every regression test errors with "qv3
     reference unavailable". Never skip silently, never pass.
   - D2 combine, D3 failure folding, D4 export replay, D8 structure audit
     (port of the POC `audit.py` checks), D11 binder text compare.
   - D5 pdf-inventory replay and D6 ingest replay against the work dirs.
   - D7 page-check replay on post-check rows and audit before-locators.
   - D9 confidence rescoring where rubric inputs are recoverable; report the
     rows that are not.
   - D10 reconcile merge replay with stubbed verdicts from the audit CSVs,
     only if the audit covers every judged key; otherwise document why not.
4. Normalized comparison helper (BOM, newlines, whitespace, dict rows,
   order-insensitive, cell-by-cell XLSX). No byte comparison of XLSX or DOCX.
5. `REPLAY_COVERAGE.md`: for each pipeline stage, inputs available, exercised
   or not, comparison method, and known gaps. This is the M1 deliverable.

## Acceptance checks

- With the POC present: all D-checks pass or are individually documented
  as not replayable with the reason; D4 reproduces 225 client rows, 45 review
  rows and 88 failure rows.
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

(to be filled)
