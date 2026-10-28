# Markets Recon product - State

_Last updated: 2026-10-28_

## Current State

The product has an installable Python 3.11 engine under `src/marketsrecon`,
seeded from the verified POC commit in `SEED_PROVENANCE.md`, with shared helpers
independent of deferred evaluation/crosscheck modules. The locked 396-leaf
taxonomy, runtime prompt hashes and separate Markdown/PDF provenance are
verified; operational paths use the invocation directory and assets use the
installed package. The unit suite passes 668 tests and 473 subtests without
skips; task 01 also verified an external wheel install and seven CLI checks.
Default discovery is unit-only, while 23 mandatory qv3 regressions verify 199
artifacts and 32 documents in the unchanged POC, reproduce 225 final rows/13
ordered reconciliation failures, and fail visibly for absent/altered references.
Original qv3 model-stage replay and D9 confidence rescoring remain unavailable.
All 11 retained model stages record requests, responses, parsed judgments,
attempts, hashes and available usage atomically; unknown usage stays null.
Task 04 completed its authorized four-document pipeline with 49 logical records
(12 reused, 37 new launches; 50 actual launches including the original attempt)
and verified the original 27-file/49-attempt downstream replay. Same-view merges
now preserve retained passages' checker qualifications and strongest review flag
through reconciliation/export and legacy commentary parsing without changing
primary confidence or classification policy. Task 05's source reassembly reused
40 exact saved responses and preserved 113 calls while fixing Global IG review;
it stopped before reconciliation because the assembled input hash changed.
Task 04 and M1 remain incomplete on Tikehau's reviewed merge/locator case and
corrected downstream validity; no deployment or client application exists.

## Recent Changes

- 2026-10-28: Preserved duplicate-evidence qualifications and review flags, verified source reassembly and unit/qv3 gates, and documented the remaining Tikehau decision and downstream replay boundary.
- 2026-10-28: Completed authorized control continuation and historical full recorded replay; verified separate historical/new usage accounting and unchanged POC.
- 2026-10-28: Added bounded control/replay tooling and corrected CLI prompt handling; preserved the incomplete first control and its partial recordings.
- 2026-10-28: Completed recording review fixes for isolation, error handling, usage, attribution, input provenance and invocation-directory behavior.
- 2026-10-27: Established independently reviewed recording for all retained stages, source candidate/verdict JSON and downstream provenance.
- 2026-10-27: Completed bounded deterministic regression and CSV/XLSX integrity gates; pinned the authorized Canada taxonomy correction.

## Next / Open

- Recommended next: Task 06's Tikehau control decision. It is BLOCKED pending explicit source interpretation, bounded locator/review remediation and downstream execution/replay authorization. No automatic model run is authorized.
- Tikehau Duration and Long-Dated Bonds have no near-leaf edge/verdict under current token rules. The original long-rate passage is on PDF p.5, but column interleaving defeats the existing locator match; the required reviewed outcome is unmet. Do not force historical labels or waive critical cases.
- Task 05 stops before invocation 41: the scope request matches but its full input CSV hash changes. Original private controls, summaries and replay artifacts remain unchanged; no corrected downstream baseline is claimed.
- The 42 grid endpoints/provenance, 11 overlapping grid merges and State Street date passed structural review. The Neuberger AI scope difference remains reported. `REPLAY_COVERAGE.md` distinguishes the historical full replay, current source reassembly and unexercised visual-verifier stage.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. Private fixture access remains settled in `FIXTURE_INVENTORY.md` section 5.
