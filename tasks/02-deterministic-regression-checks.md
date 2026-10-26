# Task 02 - Deterministic qv3 regression checks and replay coverage inventory

Status: NOT STARTED. Depends on task 01 only. Amended 2026-10-26 after
independent review (scratch policy, complete D1 scope, narrowed D6/D9/D10,
mandatory versus conditional checks).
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

(to be filled)
