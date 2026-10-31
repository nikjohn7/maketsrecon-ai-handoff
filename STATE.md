# Markets Recon product - State

_Last updated: 2026-10-31_

## Current State

The product has an installable Python 3.11 engine under `src/marketsrecon`,
seeded from the verified POC commit in `SEED_PROVENANCE.md`, with shared helpers
independent of deferred evaluation/crosscheck modules. The locked 396-leaf
taxonomy, runtime prompt hashes and separate Markdown/PDF provenance are
verified; operational paths use the invocation directory and assets use the
installed package. The unit suite passes 946 tests and 569 subtests without
skips; task 01 also verified an external wheel install and seven CLI checks.
Default discovery is unit-only, while 23 mandatory qv3 regressions verify 199
artifacts and 32 documents in the unchanged POC, reproduce 225 final rows/13
ordered reconciliation failures, and fail visibly for absent/altered references.
Original qv3 model-stage replay and D9 confidence rescoring remain unavailable.
All 11 retained model stages record requests, responses, parsed judgments,
attempts, hashes and available usage atomically; unknown usage stays null.
Same-view merges preserve retained passages' checker qualifications and the
strongest review flag. Page check retries quotes that match no page against
column-ordered page text, using the same one-page rule; qv3 D7 pins the reviewed
62-audit delta. Near-leaf candidates include a same-source sibling lane limited
to `Fixed Income - Duration`; the judge still decides every merge.
M1's recorded baseline is complete. The private corrected control
`20261028-corrected01` (40 source and 2 downstream exact reuses, 7 live
launches) passes a 27-file/49-attempt no-model replay and every approved
critical case. The approved authoritative results contract (`results.py`,
`docs/RESULTS_CONTRACT.md`) defines final calls, passages, reasons and lineage, but
no pipeline stage uses it yet. No deployment or client application exists.

## Recent Changes

- 2026-10-31: Resolved all 18 Task 07 review findings and completed independent review of the final validation rules and decision helpers. Raw passage text now changes result versions; dates/timestamps and decision IDs have schema constraints, targets reject absent/stale results, and test guards exercise the claimed invariants. Task 08 requires 99 contract failures and 30 client failure rows; Task 09 limits qv3 to saved-output compatibility; Task 10 firm grouping waits for client confirmation.
- 2026-10-31: Completed Task 07 with user approval: results contract, strict model, JSON schema and a read-only feasibility report (`docs/RESULTS_FEASIBILITY.md`). Approved content-derived IDs stored whole with readable labels, analyst decisions targeting batch, result ID and version, `<batch>/reconciled/results.json`, and the reason registry. The corrected control validates with 0 problems and nine rebuilt files match saved outputs; its results-file write time is unrecoverable and the in-memory build uses an explicit placeholder. No pipeline output changed.
- 2026-10-31: Fixed review findings in source identity matching, grid page citations and control dispatch: plans bind the first live request and named inputs, ambient API credentials block dispatch, and failed or blocked attempts retain auditable journals. Approval records use dated paraphrases; synthetic tests and required qv3 gates passed.
- 2026-10-31: Preserved the authorized one-off TypeSafe Jev trial logs and outcome report in a byte-verified private archive (`tasks/11-jev-feasibility-trial.md` records the location and audit limits). Removed client-derived trial outcomes and conclusions from source documentation. No product integration occurred.
- 2026-10-28: Completed Task 06 and Task 04/M1: column-ordered page-check fallback and Duration sibling near-leaf lane (separate policy commits), corrected-control harness with exact-reuse rules, 7 authorized live launches, full no-model replay and a clean critical screen; Tikehau resolves to one reviewed Duration U call with both passages on p.5.
- 2026-10-28: Preserved duplicate-evidence qualifications and review flags and verified source reassembly from saved responses.
- 2026-10-28: Completed authorized control continuation and historical full recorded replay; verified separate historical/new usage accounting and unchanged POC.
- 2026-10-28: Completed recording review fixes for isolation, error handling, usage, attribution, input provenance and invocation-directory behavior.

## Next / Open

- Next: `tasks/08-produce-authoritative-results.md`, ready but not started; it waits on the user's instruction. Decided 2026-10-29: one results file per batch, legacy re-selection deleted, at most 10 summary-validation launches. The analyst action set and review organization are undecided, so Task 10's action step and firm-grouping helpers are blocked. Rebuild experimental results made before the raw-span version fix before using analyst targets.
- Column-read page confirmations are not yet distinguished in the page-check audit. Task 08 records each passage's match basis, replaces the wording readers including `confidence._cited_page`, and removes the row number from `ingest.load_target_sources`' fallback source ID.
- The Neuberger AI scope difference is a recorded, verified difference, not a merge. The visual-verifier stage has no recorded response coverage.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. Private fixture access remains settled in `FIXTURE_INVENTORY.md` section 5.
