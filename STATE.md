# Markets Recon product - State

_Last updated: 2026-10-27_

## Current State

The product has an installable Python 3.11 engine under `src/marketsrecon`,
seeded from the verified POC commit in `SEED_PROVENANCE.md`, with shared helpers
independent of deferred evaluation/crosscheck modules. Operational paths use
the invocation directory; assets and provenance use the installed package.
Runtime prompt corrections have separate hashes, and the locked 396-leaf
taxonomy includes the authorized Canada category correction. The unit suite
passes 502 tests and 464 subtests without skips; task 01 verified an external
wheel install and all seven CLI help/resource checks. Default discovery is
unit-only; explicit qv3 checks verify 199 artifacts and 32 documents before
replay and error when `MR_POC_ROOT` is unavailable or altered. Task 02's
bounded suite has 21 passing tests and one required export failure on three
CSV apostrophe-escaping cells, so task 02 remains incomplete. D10 reproduces
225 final rows from recorded decisions; D9 confidence rescoring is unavailable.
The private reference remains in the unchanged POC, and replay writes use
external temporary directories with cleanup. No model run, deployment or
client application has been created.

## Recent Changes

- 2026-10-27: Added independently reviewed deterministic regression checks, coverage inventory and external-scratch acceptance runner; exposed the remaining three-cell CSV export difference.
- 2026-10-27: Corrected the `RE - Canada` category to North America with user authorization and pinned the updated taxonomy hash.
- 2026-10-27: Corrected review findings in validation, source handling, evidence, reconciliation, exports and prompts; recorded current asset hashes.
- 2026-10-27: Seeded and independently reviewed the engine package, synthetic unit fixtures, package resources and local development hooks; recorded acceptance evidence in task 01.
- 2026-10-26: Approved migration and fixture boundaries, pinned the qv3 reference hashes, and recorded packaged-application delivery decisions.

## Next / Open

- Resolve the CSV spreadsheet-escaping compatibility expectation recorded in `tasks/02-deterministic-regression-checks.md` (INCOMPLETE), then rerun its required acceptance gate. Counts and both XLSX exports already match; the strict CSV differences remain visible.
- `tasks/03-model-artifact-recording.md` is also READY after task 01; it authorizes fake-runner recording work only, with any real control run requiring separate authorization.
- Full extraction/checker/judgment/summary replay remains unavailable because original model requests and verdicts were not recorded. The bounded deterministic reconciliation replay reuses uniquely mapped audit decisions; `REPLAY_COVERAGE.md` records the exact boundary.
- Proposed critical cases for a future control run await confirmation in `FIXTURE_INVENTORY.md` section 4.
- Client questions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. The private fixture access decision is settled in `FIXTURE_INVENTORY.md` section 5.
