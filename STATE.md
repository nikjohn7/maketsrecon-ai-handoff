# Markets Recon product - State

_Last updated: 2026-10-28_

## Current State

The product has an installable Python 3.11 engine under `src/marketsrecon`,
seeded from the verified POC commit in `SEED_PROVENANCE.md`, with shared helpers
independent of deferred evaluation/crosscheck modules. Operational paths use
the invocation directory; assets and provenance use the installed package.
Runtime prompt corrections have separate hashes, and the locked 396-leaf
taxonomy includes the authorized Canada category correction. The unit suite
passes 581 tests and 464 subtests without skips; task 01 verified an external
wheel install and all seven CLI help/resource checks. Default discovery is
unit-only; explicit qv3 checks verify 199 artifacts and 32 documents before
replay and error when `MR_POC_ROOT` is unavailable or altered. Task 02 is
complete with all 23 regression tests passing; D4 checks canonical CSV
encoding and compares decoded current values with literal legacy values.
D10 reproduces 225 final rows and 13 ordered failures from recorded decisions;
D9 confidence rescoring is unavailable. Generated XLSX comparisons reject
formula cells, D9 reads pinned source paths only, and the regression guard
blocks the default model runner even through pre-imported aliases.
Every retained model stage records explicit context, requests, raw responses,
parsed outputs, attempts, hashes and available usage in atomic private work
artifacts; unknown usage stays null. Per-source candidate/checker JSON, run
indexes and downstream provenance are verified with fake runners, including
independent reconcile and summarize generation. The private reference remains
in the unchanged POC, and replay writes use external temporary directories
with cleanup. No real model run, deployment or client application has been created.

## Recent Changes

- 2026-10-28: Restored original model inputs and fixed recording error handling, invocation counts, reconcile and checker destinations, and incremental index recovery; fake-runner and qv3 checks passed.
- 2026-10-27: Completed independently reviewed recording for all 11 retained model stages, source candidate/verdict JSON, reported usage and downstream provenance; recording and qv3 acceptance checks passed.
- 2026-10-27: Closed the regression model-runner guard gap and clarified integrity and historical acceptance evidence.
- 2026-10-27: Completed independently reviewed deterministic regression checks, coverage inventory and external-scratch acceptance; resolved CSV compatibility while preserving engine escaping and reference hashes.
- 2026-10-27: Corrected the `RE - Canada` category to North America with user authorization and pinned the updated taxonomy hash.
- 2026-10-27: Corrected review findings in validation, source handling, evidence, reconciliation, exports and prompts; recorded current asset hashes.
- 2026-10-27: Seeded and independently reviewed the engine package, synthetic unit fixtures, package resources and local development hooks; recorded acceptance evidence in task 01.
- 2026-10-26: Approved migration and fixture boundaries, pinned the qv3 reference hashes, and recorded packaged-application delivery decisions.

## Next / Open

- Independent review noted that non-finite usage or cost in a malformed provider envelope can still prevent attempt publication; actual CLI output formats remain unverified pending an authorized run.
- Recommended next: agree scope, critical cases and execution authorization for `tasks/04-recorded-control-baseline.md` (BLOCKED). Task 03 is complete; no real control run is authorized.
- Full extraction/checker/judgment/summary replay remains unavailable because original model requests and verdicts were not recorded. The bounded deterministic reconciliation replay reuses uniquely mapped audit decisions; `REPLAY_COVERAGE.md` records the exact boundary.
- Proposed critical cases for a future control run await confirmation in `FIXTURE_INVENTORY.md` section 4.
- Client questions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. The private fixture access decision is settled in `FIXTURE_INVENTORY.md` section 5.
- Task 03's integrated temporary adapter worktree remains at `/private/tmp/marketsrecon-task03-adapter`; automatic approval rejected deleting its uncommitted files. Integration and commit use the primary product worktree.
