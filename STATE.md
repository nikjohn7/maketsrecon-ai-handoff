# Markets Recon product - State

_Last updated: 2026-12-03_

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

- 2026-12-03: [Task 31](tasks/31-batch-prep.md) fixed the cluster-wide review
  cascade. Saved Run A reconciliation went from 28/29 flags to 12/26 with all
  contributing calls retained. Nine offline-checked shards cover 101 new
  sources and reuse four canary inputs in final reconciliation. The guarded
  launcher checkpoints each source and caps the plan at 1,271 launches.
- 2026-12-03: [Task 30](tasks/30-batch-canary.md) ran two guarded canaries in
  parallel on four frozen sources. Both published validated results in 26
  launches with 37 final rows, 31 review flags and 34 qualifier placements.
  All 37 qualifier proposals verified by text. The page-batched qualifier
  verifier had no live requests. Private source outputs are available for
  the full batch.
- 2026-12-03: [Task 29](tasks/29-qualifier-layout-check.md) selected the 30k
  layout for the qualifier candidate. Both 8k repeats retained 21 complete
  anchors against 23 and 22 at 30k. The owner selected the qualifier prompt
  as the next large-batch candidate. Task 28's gate verdict stands. Offline
  replay projected 3 and 8 verifier batches against 5 and 19 recorded launches.
- 2026-12-03: [Task 28](tasks/28-replicated-qualifier-trial.md) completed all
  four arms on six firms in 176 launches. The qualifier repeats kept 23 and 22
  complete anchors against 19 in each revised repeat. One unflagged unsupported
  row and one qualifier that misstated the action failed two of the three
  deciding gates on both the 35-anchor and 17-anchor samples. The qualifier
  treatment remains experimental. Production settings are unchanged.
- 2026-12-03: [Task 27](tasks/27-leaf-mapping-review-packet.md) prepared a
  40-case blind review and offline anchor scorer for the four-arm
  [Task 24](tasks/24-qualifier-slot-pilot.md) pilot.
  [Tasks 25](tasks/25-pilot-noise-and-qualifier-gaps.md) and
  [26](tasks/26-missed-anchor-trace.md) found 20 of 41 anchors missed in all
  four runs and traced 73 of 80 misses to extraction or taxonomy mapping.
  PDF normalization recovered 13 qualifier quotes and zero call quotes.
  All four later-only qualifiers attached in replay. The opt-in carry
  passed synthetic checks and the saved runs had zero eligible same-claim
  supersessions.
- 2026-12-02: [Task 23](tasks/23-30k-review-savings-trial.md) repeated the
  [Task 22](tasks/22-30k-evidence-selection.md) evidence-selection trial on
  six held-out documents. It had zero verified avoidable review savings
  and lost three critical control anchors. The evidence rule stays
  experimental.
- 2026-12-02: [Task 20](tasks/20-whole-document-extraction.md) selected
  fixed-width extraction after 121 source-supported final rows versus 102
  with whole-document extraction in a blinded ten-source comparison. It added
  a progress-aware CLI watchdog, extraction-only layout-aware processing
  references and a shared comparison dispatch lock. [Task 21](tasks/21-30k-text-chunking.md) kept
  the 8,000-character default after flags rose from 25 on the saved baseline
  to 32 on the mixed-provider 30,000-character arm. [Task 18](tasks/18-paragraph-text-chunking.md)
  found one more supported and one more unresolved row on paragraph chunks,
  with no confirmed boundary recovery on its two-document pair.
- 2026-12-01: [Task 17](tasks/17-source-grounded-checker.md) restored the
  previous production checker and clarified the two cited-page routes.
  The comparison covered 263 fixed candidates across six documents. In the
  blinded sample, the source-grounded checker made fewer correct judgments
  and returned more unclear judgments. The follow-up memory caution also
  fell short on correct judgments and review flags.
- 2026-12-01: Task 16 froze 105 sources, 1,605 physical PDF pages and a
  451-page representative sample in
  `../private-controls/pdf-inventory-coverage/q4-2026-audit-freeze-v1`.
  Manifest SHA-256 `59ecaed9745426a72a00ec814eac68675747503d24b879a27ee3f01eda6a6dbd`.
  Sampling SHA-256 `bbca662834438726b265fb40dcccbabcf3ab75673c0aaaebf8c265777956210c`.
  Reproduce the frozen bundle from `5d4a8dffb4d8cc3f1953b51a294fc941b324af58`.
  The paired-PDF ingest sidecar records production selections and shadow
  additions; visual attempts log their request scope. Task 16 deferred the
  25% raster-area and phrase-coverage
  alternatives. An October holdout page contained a stance cue absent from
  Markdown. [Task 16](tasks/16-pdf-inventory-coverage.md) records the other
  pins, sample design and checks.

## Next / Open

- Complete the Task 27 owner answer sheet and score the four saved runs.
- Refresh the Task 31 frozen batch plan after the Task 20 merge changed pinned
  files, then obtain separate owner authorization before live billing checks
  and dispatch. Task 15 remains optional.
- The frozen Task 16 audit still needs a page ledger, confirmed delivery
  evidence, independent reviewers and labels, adjudication, and final-output
  matching. Compare the frozen configuration pin with the exact run manifest
  and provenance before matching outputs.
- The analyst action set and review organization remain undecided, so Task 10's action step and firm-grouping helpers are blocked. Rebuild experimental results predating the raw-span version fix before using analyst targets.
- The verified Neuberger AI scope difference remains open. Task 29's page-batched
  verifier has saved-request replay and synthetic coverage. Live quality of
  the page-batched judgments remains open.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. Private fixture access is settled in `FIXTURE_INVENTORY.md` section 5.
