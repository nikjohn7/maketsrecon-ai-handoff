# Markets Recon product - State

_Last updated: 2026-12-02_

## Current State

The installable Python 3.11 engine retains the locked 396-leaf taxonomy,
deterministic confidence and separate Markdown/PDF evidence. Source
processing writes typed diagnostics, and reconciliation owns final calls,
lineage and review status in validated `<batch>/reconciled/results.json`.
Exports and summaries consume those authoritative results. The production
paragraph layout preserves governing headings and the previous paragraph.
Task 20 adds selectable whole-document and fixed-width layouts. Assembly
requires current-chunk evidence for prose calls. The production checker uses
the candidate quote and extraction ledger. The optional `--checker-context`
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

- 2026-12-02: [Task 20](tasks/20-whole-document-extraction.md) added the
  two text layouts and the progress-aware CLI watchdog. The full qv3 wrapper
  and strict corrected-control replay passed. The frozen dry run measured
  397 fixed-width versus 109 whole-document text requests across 105
  sources, with identical PDF selection and zero model launches.
- 2026-12-01: [Task 18](tasks/18-paragraph-text-chunking.md) completed the
  paired extraction comparison on two documents. The paragraph arm had one
  more supported final row and one more unresolved row, with no confirmed
  protected boundary recovery. The comparison recommended restoring
  fixed-width chunking while retaining current evidence rules.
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
  Paired-PDF ingest logs production selections, shadow additions and visual
  request scope. Task 16 deferred the 25% raster-area and phrase-coverage
  alternatives. An October holdout page contained a stance cue absent from
  Markdown. [Task 16](tasks/16-pdf-inventory-coverage.md) records the other
  pins, sample design and checks.
- 2026-12-01: [Task 19](tasks/19-batch-capacity.md) removed the 20-source ceiling.
  One synthetic batch accounted for 105 sources, including two ingest
  failures, and published 102 final calls with cross-boundary merge lineage
  in a validated results file. Unit and qv3 gates passed with zero live calls.
- 2026-11-30: Restored the corrected-control replay using hashed recorded prompts and the approved Task 14 flag change across CSV and XLSX. The summary-control plan passed with four digests and three firm pages planned and zero model calls.
- 2026-11-28: The output guide records the adopted view codes and definitions for Basis and Checker doubt. The export retains cited pages marked as lacking text verification and omits Stance doubt on `UNCERTAIN`.
- 2026-11-27: Task 14 adopted conventions v1.6 and made `UNCERTAIN` alone informational. No-model replay reduced review flags from 48.9% to 24.8% on the six-document set. Six client decisions remain unresolved.

## Next / Open

- Obtain approval for the [Task 20](tasks/20-whole-document-extraction.md)
  frozen comparison and adjudicate the final rows before changing the
  production text layout.
- Prepare the live 105-source batch brief and obtain separate authorization.
  Task 15 remains optional.
- The frozen Task 16 audit still needs a page ledger, confirmed delivery
  evidence, independent reviewers and labels, adjudication, and final-output
  matching. Compare the frozen configuration pin with the exact run manifest
  and provenance before matching outputs.
- The analyst action set and review organization remain undecided, so Task 10's action step and firm-grouping helpers are blocked. Rebuild experimental results predating the raw-span version fix before using analyst targets.
- The verified Neuberger AI scope difference remains separate. The visual-verifier stage has no recorded response coverage.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. Private fixture access is settled in `FIXTURE_INVENTORY.md` section 5.
