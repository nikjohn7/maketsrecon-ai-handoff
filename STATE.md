# Markets Recon product - State

_Last updated: 2026-12-05_

## Current State

The installable Python 3.11 engine keeps the locked 396-leaf taxonomy,
deterministic confidence and separate Markdown/PDF evidence. Source processing
writes typed diagnostics. Reconciliation owns final calls, lineage and review
status in validated `<batch>/reconciled/results.json`, and exports and
summaries consume those results. All 11 model stages keep atomic attempt
records, record unknown usage as null and support offline replay.

Production extraction defaults to fixed 8,000-character chunks with the
production prompt and checker. Paragraph and whole-document layouts are
selectable. Assembly requires current-chunk evidence for prose calls. The
optional `--checker-context` adds a nearby quote window or the cited PDF page;
judgments that depend on an image the checker cannot inspect are `unclear`.
Saved HTML can supply paired visual evidence through a rendered PDF. The
source-grounded checker and the corrected-control harness remain for
historical comparison.

The experimental qualifier path (`--qualifier-experiment`) carries validated
qualifier quotes, scope and horizon into authoritative results. Markdown and
PDF qualifier quotes must match complete words and amounts. PDF quotes that
fail the text match go to a page-batched visual verifier, capped at five pages
per document. Visual verifier responses must contain exactly one JSON object,
with any surrounding text. Each quote records its locator, verification status and
attachment status. Reconciliation merges duplicate rows within a distinct
stance, keeps exact-scope distinctions and can carry a displaced row's
qualifiers on a recorded same-claim judgment.

The large-batch candidate is the Task 28 qualifier prompt on the 30k
whole-document layout with the Task 30 model matrix. Task 31 runs it through a
plan-pinned launcher: 105 frozen sources in nine resumable shards, three
concurrent shards per round, per-shard launch caps, owner authorization by plan
hash, subscription billing checks and plan-bound completion receipts.

The mandatory qv3 checks verify 199 artifacts and 32 documents and fail on
missing or altered references. Analyst decisions remain in Task 10. The
production API adapter, dashboard and deployment are future milestones.

## Recent Changes

- 2026-12-05: [Task 31](tasks/31-batch-prep.md) final reconciliation published 1,154 rows (431 flagged for review) in 21 of 100 launches. [Task 32](tasks/32-batch-deliverables.md) brief prepared.
- 2026-12-04: [Task 31](tasks/31-batch-prep.md) visual verifiers now accept one JSON object amid prose. An offline replay of 16 sources recovered the discarded qualifier judgments (unchecked 49 → 2) with zero launches. Plan `37a7fc72…` is authorized.
- 2026-12-04: [Task 31](tasks/31-batch-prep.md) extracted all 105 sources live with zero source failures in 673 of 1,294 shard launches. Reconciliation has not run.
- 2026-12-04: [Task 31](tasks/31-batch-prep.md) tightened qualifier quote matching, merged duplicates within distinct stances, pinned all launcher scripts and re-sharded the batch into three rounds of three shards.
- 2026-12-03: [Task 30](tasks/30-batch-canary.md) published validated canary results on four sources.
- 2026-12-03: [Task 29](tasks/29-qualifier-layout-check.md) selected the 30k layout and qualifier prompt for the large-batch candidate.
- 2026-12-03: [Task 28](tasks/28-replicated-qualifier-trial.md) kept the qualifier treatment experimental after it failed the unsupported-exposure and qualifier-quality gates.
- 2026-12-03: [Task 27](tasks/27-leaf-mapping-review-packet.md) prepared a blind mapping review. [Tasks 25](tasks/25-pilot-noise-and-qualifier-gaps.md) and [26](tasks/26-missed-anchor-trace.md) added PDF quote replay and opt-in qualifier carry.
- 2026-12-02: [Task 23](tasks/23-30k-review-savings-trial.md) kept the [Task 22](tasks/22-30k-evidence-selection.md) evidence rule experimental.
- 2026-12-02: [Task 20](tasks/20-whole-document-extraction.md) kept fixed-width extraction and added the watchdog and shared dispatch lock. [Task 21](tasks/21-30k-text-chunking.md) kept the 8k default.
- 2026-12-01: [Task 17](tasks/17-source-grounded-checker.md) restored the production checker. [Task 16](tasks/16-pdf-inventory-coverage.md) froze the PDF audit sample.

## Next / Open

- Task 32: build the deliverables launcher, verify the exports, get owner
  authorization for digests and firm pages (cap 235), then make the Word binder.
- Thirteen Task 31 sources produced no calls. Their saved responses show no
  house stance; spot-check during review rather than re-running.
- The verifier prompt does not require JSON-only output. Changing it is a
  separate prompt decision.
- Complete the Task 27 owner answer sheet and score the four saved runs.
  Task 15 remains optional.
- The frozen Task 16 audit still needs a page ledger, confirmed delivery
  evidence, independent reviewers and labels, adjudication, and final-output
  matching against the exact run manifest and provenance.
- The analyst action set and review organization remain undecided, so Task
  10's action step and firm-grouping helpers are blocked. Rebuild experimental
  results predating the raw-span version fix before using analyst targets.
- The verified Neuberger AI scope difference remains open.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including
  providers, application run location, access and retention. Private fixture
  access is settled in `FIXTURE_INVENTORY.md` section 5.
