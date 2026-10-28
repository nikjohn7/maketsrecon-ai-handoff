# Markets Recon product - State

_Last updated: 2026-10-28_

## Current State

The product has an installable Python 3.11 engine under `src/marketsrecon`,
seeded from the verified POC commit in `SEED_PROVENANCE.md`, with shared helpers
independent of deferred evaluation/crosscheck modules. Operational paths use
the invocation directory; assets and provenance use the installed package.
Runtime prompt corrections have separate hashes, and the locked 396-leaf
taxonomy includes the authorized Canada category correction. The unit suite
passes 651 tests and 464 subtests without skips; task 01 verified an external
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
artifacts; unknown and non-finite provider usage stays null. Stage input
hash entries use sanitized identifiers, and digest provenance covers the CSV,
memory ledgers, chunk manifests and native documents. Per-source candidate/checker JSON, run
indexes and downstream provenance are verified with fake runners, including
independent reconcile and summarize generation. The private reference remains
in the unchanged POC, and replay writes use external temporary directories
with cleanup. Task 04's authorized continuation completed the four-document
pipeline, including exports, four digests, three firm pages and a binder.
Its 49 logical records contain 12 reused responses and 37 new launches; combined
with the original attempt, 50 actual launches are accounted for. No-model replay
matches 27 output files and all 49 attempts, with an exact private mapping for
five process-local shared-evidence IDs. Critical source/review findings keep
Task 04 and the M1 baseline gate incomplete. No deployment or client application
has been created.

## Recent Changes

- 2026-10-28: Completed authorized control continuation and full recorded replay; verified separate historical/new usage accounting, unchanged POC and source-bound critical findings.
- 2026-10-28: Added bounded control/replay tooling and corrected CLI prompt handling; preserved the incomplete first control and verified its partial recordings and unchanged POC.
- 2026-10-28: Fixed nine review findings covering test isolation, non-finite usage, complete input provenance, arbitration attribution, current-directory CLI runs and recording documentation; independent review and qv3 acceptance passed.
- 2026-10-28: Restored original model inputs and fixed recording error handling, invocation counts, reconcile and checker destinations, and incremental index recovery; fake-runner and qv3 checks passed.
- 2026-10-27: Completed independently reviewed recording for all 11 retained model stages, source candidate/verdict JSON, reported usage and downstream provenance; recording and qv3 acceptance checks passed.
- 2026-10-27: Closed the regression model-runner guard gap and clarified integrity and historical acceptance evidence.
- 2026-10-27: Completed independently reviewed deterministic regression checks, coverage inventory and external-scratch acceptance; resolved CSV compatibility while preserving engine escaping and reference hashes.
- 2026-10-27: Corrected the `RE - Canada` category to North America with user authorization and pinned the updated taxonomy hash.

## Next / Open

- Recommended next: Task 05's proposed remediation of recorded control findings. Same-view merging loses a retained Global IG passage's checker qualification; the required Tikehau Duration merge and reviewed locator evidence remain unmet. Do not mark Task 04 complete or force historical labels/merges.
- The 42 grid stances/provenance, 11 overlapping grid merges and State Street source date pass structural review. The historical AI merge is a reported source-scope difference. Task 04 records exact commands and private evidence paths; further model execution is not automatic.
- Full recorded replay is verified for the exercised Task 04 stages; its conditional visual-verifier stage did not run. Original qv3 extraction/checker/judgment/summary replay remains unavailable. `REPLAY_COVERAGE.md` distinguishes both references and the process-local-ID mapping.
- Client questions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. The private fixture access decision is settled in `FIXTURE_INVENTORY.md` section 5.
