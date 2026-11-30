# Markets Recon product - State

_Last updated: 2026-12-01_

## Current State

The installable Python 3.11 engine retains the locked 396-leaf taxonomy,
deterministic confidence and separate Markdown/PDF evidence. Source
processing writes typed diagnostics, and reconciliation owns final calls,
lineage and review status in validated `<batch>/reconciled/results.json`.
Exports and summaries consume those authoritative results. Extraction retains
its rolling memory. The checker judges each proposed call against captured
source excerpts, with permission to inspect cited physical PDF pages when
needed. The checker accepts up to three related excerpts by default or six
with `--checker-context`. Paragraph-mode requests prioritize the nearest
governing heading and previous paragraph. Adjacent excerpts come before
same-leaf peers, and a broader heading can yield a slot for a peer that
adds evidence. An oversized previous paragraph contributes its last 600
characters as verbatim checker context. All 11 model stages retain atomic
attempt artifacts and record unknown usage as null. The mandatory qv3 checks
verify 199 artifacts and 32 documents, preserve bounded 225-row saved-output
compatibility and fail on missing or altered references. The corrected-control
harness replays the legacy checker against its exact recorded request and
pinned prompt. Saved HTML can supply paired visual evidence through a rendered
PDF. Analyst decisions remain in Task 10. The production API adapter,
dashboard and deployment are future milestones.

## Recent Changes

- 2026-12-01: [Task 17](tasks/17-source-grounded-checker.md) completed the
  checker-only comparison on 263 fixed candidates from six documents. In
  the blinded sample, the source-grounded checker made fewer correct
  judgments and returned more unclear judgments. The control fell short of
  the evidence needed for promotion. Failed billing, authentication or
  concurrency preflight leaves the comparison eligible for retry.
- 2026-12-01: Task 16 froze 105 sources, 1,605 physical PDF pages and a
  451-page representative sample in
  `../private-controls/pdf-inventory-coverage/q4-2026-audit-freeze-v1`.
  Manifest SHA-256 `59ecaed9745426a72a00ec814eac68675747503d24b879a27ee3f01eda6a6dbd`.
  Sampling SHA-256 `bbca662834438726b265fb40dcccbabcf3ab75673c0aaaebf8c265777956210c`.
  Reproduce the frozen bundle from `5d4a8dffb4d8cc3f1953b51a294fc941b324af58`.
  [Task 16](tasks/16-pdf-inventory-coverage.md) records the other pins, sample design and checks.
- 2026-12-01: [Task 19](tasks/19-batch-capacity.md) removed the 20-source ceiling.
  One synthetic batch accounted for 105 sources, including two ingest
  failures, and published 102 final calls with cross-boundary merge lineage
  in a validated results file. Unit and qv3 gates passed with zero live calls.
- 2026-12-01: Task 18 integrated paragraph chunking with the source-grounded
  checker. The checker can receive an out-of-chunk prose proposal with
  `source_quote_located=false`. The assembler rejects its unsupported quote
  as `quote_not_found` before the checker verdict can affect the result.
  The adjacency review fix preserves nearby qualifications under the related
  passage cap. All 1,131 unit tests, 588 subtests, 24 qv3 checks and both
  negative gates passed. Corrected-control replay matched 42 requests with
  zero model calls.
- 2026-11-30: Task 17 verified source-grounded checker inputs and retained
  the legacy replay boundary. Related excerpts include located text behind
  other calls on the same leaf, ahead of word matches. Views and labels stay
  hidden, and Markdown and PDF evidence stay separate.
- 2026-11-30: Restored the corrected-control replay using hashed recorded prompts and the approved Task 14 flag change across CSV and XLSX. The summary-control plan passed with four digests and three firm pages planned and zero model calls.
- 2026-11-30: Task 16 deferred the 25% raster-area rule and phrase-coverage alternatives. Paired-PDF ingest records production selections and shadow additions, and visual attempts record request scope. An October holdout page contained a stance marker absent from Markdown.
- 2026-11-28: The output guide records the adopted view codes and definitions for Basis and Checker doubt. The export retains cited pages marked as lacking text verification and omits Stance doubt on `UNCERTAIN`.
- 2026-11-27: Task 14 adopted conventions v1.6 and made `UNCERTAIN` alone informational. No-model replay reduced review flags from 48.9% to 24.8% on the six-document set. Six client decisions remain unresolved.
- 2026-11-27: Task 13 renders saved HTML to private PDFs that can supply paired visual evidence and rejects blank renders.

## Next / Open

- [Task 18](tasks/18-paragraph-text-chunking.md) has a written extraction
  comparison plan. Its live run requires separate authorization.
- Prepare the live 105-source batch brief and obtain separate authorization.
  Task 15 remains optional.
- The frozen Task 16 audit still needs a page ledger, confirmed delivery
  evidence, independent reviewers and labels, adjudication, and final-output
  matching. Compare the frozen configuration pin with the exact run manifest
  and provenance before matching outputs.
- The analyst action set and review organization remain undecided, so Task 10's action step and firm-grouping helpers are blocked. Rebuild experimental results predating the raw-span version fix before using analyst targets.
- The verified Neuberger AI scope difference remains separate. The visual-verifier stage has no recorded response coverage.
- Client decisions in `PRODUCT_PLAN.md` section 14 remain open, including providers, application run location, access and retention. Private fixture access is settled in `FIXTURE_INVENTORY.md` section 5.
