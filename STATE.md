# Markets Recon product - State

_Last updated: 2026-12-04_

## Current State

The installable Python 3.11 engine retains the locked 396-leaf taxonomy,
deterministic confidence and separate Markdown/PDF evidence. Source
processing writes typed diagnostics, and reconciliation owns final calls,
lineage and review status in validated `<batch>/reconciled/results.json`.
Exports and summaries consume those authoritative results. Text extraction
defaults to fixed 8,000-character chunks. The paragraph and whole-document
layouts are selectable. The experimental `--qualifier-experiment` prompt
carries validated qualifier quotes, scope and horizon into authoritative
results. PDF qualifiers use token-preserving normalization and can fall
back to visual verification in page batches. The experiment caps visual
qualifier checks at five attempts per document and records the quote's locator,
verification status and whether its attachment was independently checked.
Reconciliation's opt-in carries a displaced row's validated qualifiers on a
recorded same-claim judgment when the final view matches. Near-leaf reconciliation
keeps exact-scope distinctions and applies independent judgments in the same
cluster. Single-run prompt comparisons remain exploratory. Assembly requires
current-chunk evidence for prose calls. The production checker uses the candidate quote and extraction
ledger. The optional `--checker-context`
adds a nearby quote window or directs the checker to the cited PDF page when
the extracted text is unreliable. When a visual claim depends on an image the
checker cannot inspect, its affected judgments are `unclear`. The source-grounded
checker remains available for historical comparison. All 11 model stages
retain atomic attempt artifacts and record unknown usage as null. The mandatory
qv3 checks verify 199 artifacts and 32 documents, preserve bounded 225-row
saved-output compatibility and fail on missing or altered references. The
corrected-control harness replays the legacy checker against its exact recorded
request and pinned prompt. Saved HTML can supply paired visual evidence through
a rendered PDF. Analyst decisions remain in Task 10. The production API adapter,
dashboard and deployment are future milestones.

## Recent Changes

- 2026-12-04: [Task 31](tasks/31-batch-prep.md) tightened qualifier verification, retained distinct stances through deduplication, and planned fresh extraction of all 105 sources in nine resumable shards with three concurrent shards per round.
- 2026-12-03: [Task 30](tasks/30-batch-canary.md) published validated canary results and source outputs.
- 2026-12-03: [Task 29](tasks/29-qualifier-layout-check.md) selected the 30k layout and qualifier prompt for the large-batch candidate.
- 2026-12-03: [Task 28](tasks/28-replicated-qualifier-trial.md) kept the qualifier treatment experimental after the trial failed its unsupported-exposure and qualifier-quality gates.
- 2026-12-03: [Task 27](tasks/27-leaf-mapping-review-packet.md) prepared a blind mapping review. [Tasks 25](tasks/25-pilot-noise-and-qualifier-gaps.md) and [26](tasks/26-missed-anchor-trace.md) added PDF quote replay and opt-in qualifier carry.
- 2026-12-02: [Task 23](tasks/23-30k-review-savings-trial.md) kept the [Task 22](tasks/22-30k-evidence-selection.md) evidence rule experimental after it missed the review-savings and critical-anchor gates.
- 2026-12-02: [Task 20](tasks/20-whole-document-extraction.md) retained fixed-width extraction and added a progress-aware watchdog and shared dispatch lock. [Task 21](tasks/21-30k-text-chunking.md) kept the 8k default.
- 2026-12-01: [Task 17](tasks/17-source-grounded-checker.md) restored the production checker. [Task 16](tasks/16-pdf-inventory-coverage.md) froze the representative PDF audit sample and recorded replay pins.

## Next / Open

- Complete the Task 27 owner answer sheet and score the four saved runs.
- Task 31 plan `21de5ae66366ee7ae4808fca98b5b4313df3210b695395a02ae88a9785b7c854` requires separate owner
  authorization before live billing checks and dispatch. Task 15 remains optional.
- The frozen Task 16 audit still needs a page ledger, confirmed delivery
  evidence, independent reviewers and labels, adjudication, and final-output
  matching. Compare the frozen configuration pin with the exact run manifest
  and provenance before matching outputs.
- The analyst action set and review organization remain undecided, so Task 10's action step and firm-grouping helpers are blocked. Rebuild experimental results predating the raw-span version fix before using analyst targets.
- The verified Neuberger AI scope difference remains open. Task 29's page-batched
  verifier has saved-request replay and synthetic coverage. Live quality of
  the page-batched judgments remains open.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. Private fixture access is settled in `FIXTURE_INVENTORY.md` section 5.
