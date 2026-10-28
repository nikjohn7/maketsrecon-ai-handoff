# Markets Recon product - State

_Last updated: 2026-10-28_

## Current State

The product has an installable Python 3.11 engine under `src/marketsrecon`,
seeded from the verified POC commit in `SEED_PROVENANCE.md`, with shared helpers
independent of deferred evaluation/crosscheck modules. Operational paths use
the invocation directory; assets and provenance use the installed package.
Runtime prompt corrections have separate hashes, and the locked 396-leaf
taxonomy includes the authorized Canada category correction. The unit suite
passes 626 tests and 464 subtests without skips; task 01 verified an external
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
with cleanup. Task 04 adds a bounded private control harness and strict replay
checks verified with synthetic runners. Its first real control stopped at the
first checker CLI invocation after 12 successful extraction attempts; all 13
attempts are accounted for and the 12 extraction parser payloads replay exactly.
The CLI prompt-argument fix passes a localhost-only probe. No complete recorded
baseline, deployment or client application has been created.

## Recent Changes

- 2026-10-28: Added bounded control/replay tooling and corrected CLI prompt handling; preserved the incomplete first control and verified its partial recordings and unchanged POC.
- 2026-10-28: Fixed nine review findings covering test isolation, non-finite usage, complete input provenance, arbitration attribution, current-directory CLI runs and recording documentation; independent review and qv3 acceptance passed.
- 2026-10-28: Restored original model inputs and fixed recording error handling, invocation counts, reconcile and checker destinations, and incremental index recovery; fake-runner and qv3 checks passed.
- 2026-10-27: Completed independently reviewed recording for all 11 retained model stages, source candidate/verdict JSON, reported usage and downstream provenance; recording and qv3 acceptance checks passed.
- 2026-10-27: Closed the regression model-runner guard gap and clarified integrity and historical acceptance evidence.
- 2026-10-27: Completed independently reviewed deterministic regression checks, coverage inventory and external-scratch acceptance; resolved CSV compatibility while preserving engine escaping and reference hashes.
- 2026-10-27: Corrected the `RE - Canada` category to North America with user authorization and pinned the updated taxonomy hash.
- 2026-10-27: Corrected review findings in validation, source handling, evidence, reconciliation, exports and prompts; recorded current asset hashes.

## Next / Open

- Codex extraction transport is verified for 12 real attempts; completed Claude responses and downstream control behavior remain unverified.
- Recommended next: authorize a fresh bounded Task 04 control after reviewing the CLI fix. The approved single control stopped on error; no replacement run is authorized. Task 04 remains INCOMPLETE and Task 03 remains complete.
- Full extraction/checker/judgment/summary replay remains unavailable because original model requests and verdicts were not recorded. The bounded deterministic reconciliation replay reuses uniquely mapped audit decisions; `REPLAY_COVERAGE.md` records the exact boundary.
- Task 04's four-document scope, critical cases and narrow private working-copy exception were approved on 2026-10-28; fresh-result acceptance remains unperformed.
- Client questions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. The private fixture access decision is settled in `FIXTURE_INVENTORY.md` section 5.
