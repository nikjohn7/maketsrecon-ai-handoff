# Task 02 - Deterministic qv3 regression checks and replay coverage inventory

Status: BLOCKED. Needs the private fixture decision (`FIXTURE_INVENTORY.md`
section 5) and task 01.
Milestone: M1 (bounded deterministic regression checks).

## Objective

Build the private fixture bundle, its integrity manifest and retrieval
convention, then implement the deterministic checks D1 to D11 from
`FIXTURE_INVENTORY.md` section 4 as a regression suite that fails visibly
when fixtures are absent. Produce the explicit replay coverage inventory
the plan requires for M1.

## Dependencies

- Decision: fixture location, contents, retrieval, CI policy, retention and
  the treatment of the three POC test fixtures (all in section 5).
- Task 01 complete (the checks run the seeded modules).
- The POC artifacts still present and unchanged at
  `../poc/client-runs/runs-23102026-16rows/` (verify with the section 2
  hashes before bundling).

## Scope

1. `scripts/build_fixture_bundle.py` (name provisional): reads the section 2
   list, copies files from the POC paths into the agreed private location,
   writes `fixtures-manifest.json` (path, bytes, sha256). The manifest with
   hashes only is committed; the bundle is not.
2. Retrieval convention: an environment variable or config key for the bundle
   root, documented in `README.md`, with the exact command that runs the
   suite.
3. Regression tests under `tests/regression/`:
   - D1 integrity gate runs first; on failure or missing bundle, every
     regression test errors with "private fixtures unavailable". Never skip
     silently, never pass.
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

- With the bundle present: all D-checks pass or are individually documented
  as not replayable with the reason; D4 reproduces 225 client rows, 45 review
  rows and 88 failure rows.
- With the bundle absent or a tampered file: the suite errors and prints the
  unavailable message; exit status non-zero.
- Unit tests still pass without the bundle.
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
- Copying any client-derived file into the Git tree.

## Completion evidence

(to be filled)
