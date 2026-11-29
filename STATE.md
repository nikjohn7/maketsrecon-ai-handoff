# Markets Recon product - State

_Last updated: 2026-11-30_

## Current State

The installable Python 3.11 engine under `src/marketsrecon` retains the locked
396-leaf taxonomy, deterministic confidence, separate Markdown/PDF evidence and
explicit checker/failure safeguards from the verified seed. Source processing
writes internal typed records; reconciliation owns final calls and validates
`<batch>/reconciled/results.json` before publishing output, failure, audit and
client CSV/XLSX projections. Stable IDs, structured reasons, passage origins,
column-read matches, merge/supersede/distinct lineage and recorded judgment
references are produced at their decision points. Visual locator intake
matches whole terms, and replay verifies the results timestamp against the
file write time. All 11 model stages retain atomic attempt artifacts, with
unknown usage left null. The unit suite passes 1,077 tests and 588 subtests.
The 24 mandatory qv3 checks verify 199 artifacts and 32 documents in the
unchanged POC, preserve the existing bounded
225-row compatibility checks and fail visibly for missing/altered references.
Original qv3 model-stage replay and D9 confidence rescoring remain unavailable;
its new typed saved-result projections deliberately omit unavailable facts.
The corrected control `20261028-corrected01` replays 42 upstream responses
with the recorded prompts and validates 101 results and 99 failures without
model calls. The check verifies three retained citations and a single approved
Task 14 review flag change. Its final client export includes Basis, Checker
doubt and retained citations marked not text-verified. Checker doubt omits
Stance on UNCERTAIN rows. Exports and summaries read authoritative results.
Saved HTML can supply paired visual
evidence through a rendered PDF. Analyst decisions remain in Task 10. No
deployment, production API adapter or client application exists.

## Recent Changes

- 2026-11-30: Restored the corrected-control replay using hashed recorded prompts and the declared Task 14 flag change across CSV and XLSX. The summary-control plan passed with four digests and three firm pages planned and zero model calls.
- 2026-11-30: Task 16 deferred the 25% raster-area rule and phrase-coverage alternatives. Paired-PDF ingest records production selections and shadow additions, and visual attempts record request scope. An unrelated photograph triggered inclusion of an October holdout page with a scorecard stance marker absent from the Markdown. Agent page readings measured neither extraction recall nor final-output changes.
- 2026-11-28: Integrated Task 12 with Task 14. The output guide (Markdown and PDF) now gives the adopted view codes (conventions v1.6) and states that `UNCERTAIN` alone is not flagged. A test fixture now sets checker answers before the review status is derived, as Task 14's validator requires.
- 2026-11-27: Task 14 adopted the client's stance and evidence rules (conventions v1.6) and a review flag product rule: a flag means the checker or a gate doubts the result, and `UNCERTAIN` alone is informational. The six-document comparison went from 48.9% to 24.8% flagged in a no-model replay. Six client decisions remain unresolved. A second prompt attempt (14b) failed acceptance and was reverted.
- 2026-11-27: Task 13 renders saved HTML sources to private PDFs so their figures can serve as paired visual evidence, and rejects blank renders.
- 2026-11-27: Retained unmatched cited pages in authoritative results, added two client columns and published the two-page output guide. The corrected-control replay, approved qv3 D7 delta and independent review passed.
- 2026-11-19: Aligned the pre-run briefs on client view codes, cited-page retention, checker comparison settings and the Jev evaluation scope. The unit and qv3 gates and corrected-control no-model replay passed.
- 2026-11-19: The extraction default is now `codex/gpt-6.2-sol/high` by the user's instruction. `gpt-6.1-sol` is no longer selectable. Recorded configurations still name it, and only the Task 04 control harness re-allows it, to reproduce that recorded run.
- 2026-10-31: Completed Task 08 with independently reviewed source/reconciliation producers, validated final projections and exact 49-response replay. Preserved grouped dates, failed-ingest metadata and checker qualifications/attempts; approved audit attribution uses the cited document's firm. Consumer-only field swaps remain in Task 09 by the user's decision; no model calls occurred.

## Next / Open

- The 105-source audit in `tasks/16-pdf-inventory-coverage.md` needs a frozen page frame, confirmed delivery evidence and independent reviewers. Final-output comparison requires the separately authorized batch.
- Task 15 is optional and can now run, since Task 14 has merged. The current 20-source limit blocks scheduling the 105-source run until the capacity check in `PRODUCT_PLAN.md` §15 passes.
- The analyst action set and review organization remain undecided, so Task 10's action step and firm-grouping helpers are blocked.
- Source CSVs and `source_records.json` are processing diagnostics, not a second authoritative result. The sidecar retains failed-companion group dates; final results retain the resulting precedence decision. Legacy CSV adapters remain for saved-output compatibility. Rebuild experimental results predating the raw-span version fix before using analyst targets.
- The Neuberger AI scope difference is a recorded, verified difference, not a merge. The visual-verifier stage has no recorded response coverage.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. Private fixture access remains settled in `FIXTURE_INVENTORY.md` section 5.
