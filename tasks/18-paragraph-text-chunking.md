# Task 18 — Paragraph-boundary text chunking

Status — Implemented and verified on a local Task 18 branch based on
`35f4368`. Rebase and integrated verification await the source-grounded
checker on `main`. The live comparison is unexecuted and awaits separate
authorization.

## Scope

Markdown, transcripts and non-rendered HTML use a soft 8,000-character target
for new text. An oversized paragraph occupies its own chunk to preserve its
claims and qualifications. The extractor receives the governing headings and
the complete previous paragraph as marked verbatim context when available.
Chunk IDs, locators and context ranges use half-open character offsets in the
captured text snapshot. A call requires evidence in the current chunk.
Preserve PDF page selection, PDF reads, locked taxonomy, and deterministic scoring.

## Dependencies

- Start the branch from `main` after the corrected-control replay fix. The fix
  merged as `4f8b2e4` and is in the starting commit `35f4368`.
- Rebase after the source-grounded checker merges. Review its passage lookup and
  checker input alongside the new chunk evidence gate, then rerun the gates below.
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

- The source and replay changes are in `58d8a5d`. The analyze prompt and hash
  updates are in `7fba5be`. Both commits are local. The checker integration
  was exercised separately in a disposable preview and remains pending on the
  delivery branch.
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
  The reviewed patch [marketsrecon-paragraph-checker-integration.patch](/private/tmp/marketsrecon-paragraph-checker-integration.patch)
  was first checked against a disposable copy of the checker draft.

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
- The delivery branch still awaits the local `main` fast-forward and Task 18
  rebase. Repeat the integrated checks on the rebased branch.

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
