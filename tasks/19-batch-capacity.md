# Task 19 — Single-batch capacity

Status — Complete. Verified on `task/19-batch-capacity` from `main` at
`280b72b`.

## Objective

Meet the batch-capacity prerequisite in [Product Plan §15](../PRODUCT_PLAN.md)
by processing at least 105 synthetic sources as one batch and publishing one
validated authoritative result from all its source records.

## Scope

- Remove the 20-source ceiling in the run CLI and `run_pipeline`. Keep their
  input handling and command help consistent.
- Use one source CSV, the standard run path and the standard reconciliation
  path. Preserve the locked taxonomy, scoring, evidence checks, model defaults
  and the authoritative results contract.
- Use synthetic inputs and an injected fake runner. Read the pinned qv3
  reference in place solely for the mandatory regression checks. Keep the POC
  read-only and commit only product code, tests and documentation.
- This brief grants no live model runs, paid calls, API calls or use of the
  private 105-source client batch. The live batch needs its own brief and
  explicit authorization.

## Acceptance

- Exercise the normal CLI dispatch into `run_pipeline` with at least 105
  synthetic sources and an injected fake runner. Reconcile the complete
  source-processing artifacts in one invocation, without split runs or a
  combine script.
- Account for each supplied source through successful processing or an
  explicit failure, including failed sources in the authoritative contract.
- Verify that successful calls from the same firm on opposite sides of the
  old 20-source boundary yield the expected reconciled call, with lineage
  and supporting evidence linked to the contributing source documents.
- Validate the single `<batch>/reconciled/results.json` through the existing
  contract reader and verify the CLI help reflects the removed ceiling.
- Run the focused acceptance test, seed-asset check and qv3 acceptance wrapper.
  The wrapper includes the unit suite and the missing and tampered reference
  checks. Obtain independent review of the integrated diff and resolve any
  findings before recording completion.

## Completion evidence

Commands ran from the isolated Task 19 checkout. The unit and qv3 suites ran
with scoped host permission for Chromium to launch in the offline saved-HTML
tests.

```sh
product_root=/Users/nikhil/Documents/nik-coding/marketsRecon/product
poc_root=/Users/nikhil/Documents/nik-coding/marketsRecon/poc
control_root=/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01

env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 \
  "$product_root/.venv/bin/python" -B -m pytest -p no:cacheprovider -q tests/unit/test_batch_capacity.py
env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 \
  "$product_root/.venv/bin/python" -B -m pytest -p no:cacheprovider -q
env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 \
  "$product_root/.venv/bin/python" -B scripts/check_seed_assets.py
env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 MR_POC_ROOT="$poc_root" \
  "$product_root/.venv/bin/python" -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 \
  "$product_root/.venv/bin/python" -B scripts/check_authoritative_replay.py \
  --root "$control_root" --poc-root "$poc_root"
env PYTHONPATH=src "$product_root/.venv/bin/python" -B -m marketsrecon.run --help
env PYTHONPATH=src "$product_root/.venv/bin/python" -B -m marketsrecon.preflight --help
```

- The dedicated acceptance test passed. It accounted for all 105 source IDs:
  103 yielded calls with retained evidence and two invalid UTF-8 inputs
  yielded explicit ingest failures in the results file and client CSV.
  Reconciliation wrote one validated results file with 102 final calls. It
  merged the same firm's US Large Cap overweight calls at source positions 20
  and 21, retaining both evidence passages, call IDs and the merge decision.
- Independent review checked the run and reconciliation paths, the exact
  accounting and merge lineage, and the scope of the integrated changes.
  Both help commands exited 0 with the old ceiling removed. A separate
  `--ingest-only` smoke check created snapshots for all 105 synthetic inputs.
- The full unit suite passed 1,131 tests and 588 subtests. The seed-asset check
  verified all 15 pins.
- The qv3 wrapper exited 0. All 24 positive checks passed, and each of the
  unset and tampered reference checks produced the expected 24 setup errors.
  The wrapper confirmed the same unit counts without `MR_POC_ROOT`,
  reverified 199 artifacts and 32 intake documents, and found zero metadata
  changes in the task checkout and POC.
- Strict corrected-control replay matched 42 recorded requests and their
  configurations and judgments across 49 parser replays, then validated 101
  results, 99 failures and nine projections. The replay left the control and
  POC inputs unchanged. Verification made zero live model calls.

The live 105-source batch still requires its own brief and authorization.
