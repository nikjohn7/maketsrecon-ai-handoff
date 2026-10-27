# Markets Recon product - State

_Last updated: 2026-10-27_

## Current State

The product has an installable Python 3.11 engine under `src/marketsrecon`,
seeded from the verified POC commit recorded in `SEED_PROVENANCE.md`.
The runtime prompts include product corrections tracked separately from their
seed hashes; the locked 396-leaf taxonomy remains unchanged. Shared
normalization, row loading and engine-setting helpers no longer require the
deferred evaluation and crosscheck modules. Relative operational paths use
the invocation directory, while assets and provenance hashes use the installed
package. The unit suite passes 495 tests and 464 subtests with no skips, and
a wheel installed in a fresh external venv passes all seven CLI help and
resource checks. Default pytest discovery is unit-only; explicit regression
collection errors when `MR_POC_ROOT` is unavailable, and task 02 still needs
to implement the deterministic checks. The qv3 private reference remains in
place in the unchanged POC; no client document, private fixture or run artifact
was copied. No model run, deployment or client application
has been created.

## Recent Changes

- 2026-10-27: Corrected review findings in validation, source handling, evidence, reconciliation, exports and prompts; recorded current asset hashes and review evidence in task 04.
- 2026-10-27: Seeded and independently reviewed the engine package, synthetic unit fixtures, package resources and local development hooks; recorded acceptance evidence in task 01.
- 2026-10-26: Approved migration and fixture boundaries, pinned the qv3 reference hashes, and recorded packaged-application delivery decisions.

## Next / Open

- Task 04: the locked taxonomy assigns `RE - Canada` to a UK category; an authorized taxonomy owner must resolve the locked-source inconsistency. Review threads could not be accessed in this environment.
- Recommended next: `tasks/02-deterministic-regression-checks.md` (READY). Implement the mandatory deterministic checks and explicit replay coverage inventory against the in-place qv3 reference.
- `tasks/03-model-artifact-recording.md` is also READY after task 01; it authorizes fake-runner recording work only, with any real control run requiring separate authorization.
- Full extraction/checker/reconciliation/summary replay remains unavailable from qv3 because the original model requests and verdicts were not recorded.
- Proposed critical cases for a future control run await confirmation in `FIXTURE_INVENTORY.md` section 4.
- Client questions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. The private fixture access decision is settled in `FIXTURE_INVENTORY.md` section 5.
