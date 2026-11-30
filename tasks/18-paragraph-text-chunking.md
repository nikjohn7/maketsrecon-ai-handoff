# Task 18 — Paragraph-boundary text chunking

Status — Paragraph chunking and the source-grounded checker are integrated and
verified on `task/18-paragraph-text-chunking`, based on the merged Task 17
checker at `e284a00`. The live comparison is unexecuted and awaits separate
authorization.

**2026-12-01 production update.** [Task 17](17-source-grounded-checker.md)
restored the rolling-memory checker. The source-grounded passage rules below
describe the earlier integration. Paragraph extraction, carried headings and
previous-paragraph context remain active. Assembly still rejects unsupported
out-of-chunk prose quotes as `quote_not_found`.

## Scope

Markdown, transcripts and non-rendered HTML use a soft 8,000-character target
for new text. An oversized paragraph occupies its own chunk to preserve its
claims and qualifications. The extractor receives the governing headings and
the complete previous paragraph as marked verbatim context when available.
Chunk IDs, locators and context ranges use half-open character offsets in the
captured text snapshot. A call requires evidence in the current chunk.
Preserve PDF page selection, PDF reads, locked taxonomy, and deterministic scoring.

The checker locates prose and formatted table or visual evidence in the
current captured text. The checker may receive a proposal whose prose quote is
outside the current chunk with `source_quote_located=false`. The assembler
rejects the unsupported quote as `quote_not_found` before the checker verdict
can affect the result.

Carried headings and the previous paragraph are marked related context in
the checker request. A long previous paragraph supplies its last 600
characters with its original snapshot offsets. The related budget remains
three excerpts by default and six with `--checker-context`. The checker
prioritizes the nearest governing heading and previous paragraph. Adjacent
excerpts come before same-leaf peers. A broader heading can yield a slot to
a distinct eligible peer. Extraction keeps the full governing heading path
available in its chunk context.

## Dependencies

- Start the branch from `main` after the corrected-control replay fix. The fix
  merged as `4f8b2e4` and is in the starting commit `35f4368`.
- The source-grounded checker merged and Task 18 rebased onto `e284a00`.
  Independent review checked passage lookup, peer context, and current-chunk
  evidence validation on the rebased branch.
- Complete the checker-only comparison before scheduling the chunking comparison.
  Get explicit approval of its inputs, model settings, budget, launch limits, and
  private output location before any live calls.

## Deterministic acceptance

- Exercise the normal source-processing path with synthetic Markdown, HTML text,
  and fake runners. Cover multiple paragraphs, nested headings, section changes,
  a long paragraph, the first and final chunks, and unmarked historical or PDF
  input. Assert exact snapshot slices, preserved offsets, and visible context
  roles. Verify valid new-evidence calls survive while context-only calls are
  rejected as explicit failures. Exercise repeated text at different offsets.
- Run the seed asset check, unit suite and all qv3 acceptance gates. D6 uses the
  recorded fixed-width layout and compares all saved fields. The corrected-control
  replay uses the recorded layout and prompt inputs and still compares actual
  requests, configurations, judgments and projections with zero model calls.
  Use the recorded Git revision for full historical replay with summaries.
- Obtain independent review of the integrated diff, including the historical paths.

```sh
env PYTHONPATH=src "$product_root/.venv/bin/python" -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT="$product_root/../poc" \
  "$product_root/.venv/bin/python" -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src "$product_root/.venv/bin/python" -B \
  scripts/check_authoritative_replay.py \
  --root "$control_root" --poc-root "$product_root/../poc"
```

Set `product_root` to the primary product checkout and `control_root` to the
approved Task 04 `20261028-corrected01` directory. Keep both references read-only.

### Pre-checker branch evidence

- The first delivery verified the source and replay changes at `58d8a5d`
  and the analyze prompt and hash updates at `7fba5be`. The checker
  integration was first exercised in a disposable preview.
- The seed asset and current hash check passed. The full acceptance wrapper
  above exited 0 on delivery revision `7a99a9d`, with host permissions for
  the two offline Chromium tests whose launch the shell sandbox denied.
  It passed all 24 qv3 checks and 1,107 unit tests plus 588 subtests without
  POC access during the unit stage. The unset and tampered reference gates
  each produced the expected 24 setup errors. The frozen run reported zero
  changed entries in the delivery checkout and POC, and D1 reverified all
  199 pinned artifacts and 32 intake documents.
- Corrected-control replay matched 42 recorded requests, configurations and
  judgments, 19 legacy upstream files and nine projections with zero model
  calls. The authoritative contract validated 101 results and 99 failures.
  Three retained citations, the two client columns and the declared review
  flag change matched. The control and POC were unchanged.
- The disposable checker preview passed 1,118 unit tests and 588 subtests.
  Its corrected-control replay matched 42 recorded requests with zero model
  calls. The preview located duplicates and formatted evidence in the current
  raw text and supplied carried headings and the previous paragraph as bounded
  related context.

### Combined checkout at the Task 17 tip

- A separate temporary checkout combined Task 18 with the official Task 17
  tip `330feb7`. Both prompt revisions, the combined registry hash and all
  other asset pins passed the seed asset check.
- The full acceptance wrapper above exited 0 with all 24 qv3 checks, 1,120
  unit tests and 588 subtests passing. Both negative fixture gates produced
  the expected 24 setup errors. The temporary checkout and POC showed zero
  changed entries, and D1 reverified 199 artifacts and 32 intake documents.
- The strict corrected-control replay above matched 42 recorded requests,
  configurations and judgments with zero model calls. It validated 101
  results, 99 failures and nine projections. The control and POC were unchanged.

### Rebased checker integration

Commit `2744606` adds original-snapshot quote lookup, marked carry and heading
passages, and their allocation alongside same-leaf peers. Fake-runner tests
verified exact offsets, the default and expanded related budgets, and
rejection of carried-only quotes. Independent review passed.

```sh
.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_paragraph_evidence.py tests/unit/test_run.py tests/unit/test_visual_pdf_recording.py
env PYTHONPATH=src /Users/nikhil/Documents/nik-coding/marketsRecon/product/.venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc /Users/nikhil/Documents/nik-coding/marketsRecon/product/.venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src /Users/nikhil/Documents/nik-coding/marketsRecon/product/.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

- Focused tests passed 98 tests and two subtests. The seed asset check
  verified all 15 pins.
- The full wrapper exited 0. The unit suite passed 1,126 tests and 588
  subtests in 50.77 seconds. All 24 qv3 checks passed in 118.39 seconds.
  Both negative fixture gates passed. The wrapper reported zero metadata
  changes in product or POC and reverified 199 artifacts and 32 intake
  documents.
- Strict corrected-control replay matched 42 recorded requests,
  configurations and judgments. It reproduced 49 parsed replays, checked
  19 legacy upstream files and nine projections, and validated 101 results
  and 99 failures. The control and POC were unchanged. Verification made
  zero model calls.

### Adjacent evidence review follow-up

The review finding was valid. A reserved same-leaf peer could consume the
last related slot ahead of an adjacent qualification. A quote at the start
of a new chunk could also leave a blank separator in the available slots
after the carried paragraph was excluded.

Commit `121878f` restores adjacent precedence and discards blank residuals
before allocating slots. It releases a broader heading only when a distinct
peer can use the space. Synthetic regressions cover the default and expanded
budgets, quote-first boundaries, and an adjacent excerpt that already covers
the peer. Independent review passed.

The same focused command above passed 103 tests and two subtests. The same
acceptance wrapper exited 0 with 1,131 unit tests and 588 subtests in 50.01
seconds, all 24 qv3 checks in 118.62 seconds, and both expected negative
fixture gates. It reported zero metadata changes in the product or POC and
reverified 199 artifacts and 32 intake documents. The seed asset check
passed all 15 pins, and strict corrected-control replay matched 42 recorded
requests, configurations and judgments with zero model calls. The live
comparison remains unexecuted.

## Old-versus-new extraction comparison

1. Before approval, freeze a private list of paired Markdown/PDF inputs and
   verify their hashes against the chosen reference. Include source-verified
   cases where a fixed-width boundary separates scope from its stance, a
   previous paragraph contains an already captured call, and a source makes a
   genuine global or broad call near a narrower section. Include control calls
   away from boundaries and from selected PDF pages. Freeze the expected leaf,
   view, scope, qualification and source evidence for each case. Use the focused
   cases to diagnose behavior and report all calls across the selected documents.
2. Pin the post-checker revision, checker treatment, taxonomy, effective prompts,
   model settings, input order, and PDF route for both arms. Run fixed-width text
   as the control and paragraph-boundary text with marked context as the treatment.
   Use the same analyze template in both arms, including the marked-context rule
   that applies only when those markers are present. Keep the applicable downstream
   gates and reconciliation fixed and record the effective configuration.
3. Dry-run both layouts without model calls. Record text and visual chunk counts,
   maximum current-text length and maximum carried-context lengths for each
   arm. Check the rendered prompt size, allowing for rolling memory, against
   the chosen model limits before approval. Calculate a worst-case
   invocation budget that includes analysis, checker batches, repairs,
   arbitration, visual verification, shared evidence, and reconciliation.
   Freeze a hard combined cap and any cost ceiling in the approval and enforce
   both at dispatch. Stop on exhaustion, failed recording, or input/configuration
   drift and account for the unattempted work. Store inputs, attempts and output
   evidence in the approved private location. Keep private materials out of Git.
4. Compare source-validated candidates and authoritative final calls by document,
   exact leaf, view, scope, horizon and supporting passage. Review additions,
   omissions and changes independently with verbatim source support. Report
   boundary-scope recoveries, unsupported direction or scope, duplicates from
   carried context, preservation of global calls, changes to review flags and
   lineage, and explicit failures. Report text chunk counts, attempts, repairs and usage
   by arm. Require the frozen critical cases to pass and adjudicate material losses
   before calling the treatment accepted. Record live comparison limits and
   unresolved findings without including client-derived excerpts in this brief.
