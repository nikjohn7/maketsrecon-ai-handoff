# Task 16 - Paired PDF inventory coverage

Status: COMPLETE. The current shortlist policy remains in place. Shadow inventory and visual attempt logging support the planned 105-source audit.

## Scope and acceptance

- Compare the current shortlist with a fixed 25% raster-area addition that retains the opening boilerplate exclusion and every current selection route. Measure page and planned paired-PDF chunk counts, then inspect the added pages against the Markdown for incremental chart evidence and eligible investment calls. Check known misses and independent sources. Treat phrase-coverage alternatives as diagnostic comparisons.
- Adopt a policy only if the evidence supports its incremental yield and workload. Keep any production rule and its synthetic regression tests in a separate policy commit. Run the unit suite and mandatory qv3 gates. If a rule changes historical inventory or ingest behavior, preserve the pinned replay and obtain review of the exact compatibility boundary.
- Record the 25% shadow additions separately from the production inventory. Test the private inventory sidecar and visual attempt metadata with synthetic inputs and fake runners. Check the integrated changes against qv3 and the restored corrected-control replay.
- Store source pairs, page-level adjudication and reports in private storage outside the repository. Record aggregate evidence and the decision here. The 105-source run requires separate authorization.

## Decision

Defer the 25% raster-area rule and phrase-coverage alternatives. The tested area rule uses the existing capped sum of raster bounding-box areas clipped to the page. On the 105-source list it adds 204 pages and a net 64 initial paired-PDF analyze requests using the current chunk grouping. The reviewed additions within the 105 included the known development miss. The held-out pages reviewed from that cohort yielded no independently confirmed new adopted allocation stance. The observed yield and workload do not support the broad threshold. Phrase alternatives also selected substantial prose and layout noise.

One out-of-batch October holdout contained a scorecard stance marker absent from the paired Markdown. An unrelated photograph met the area cutoff and brought the page into the shadow shortlist. Agent readings describe the inspected additions. Extraction recall and changes in final authoritative results were outside this comparison.

The tested area rule would add 28 historical qv3 flags and a net eight planned paired-PDF analyze requests. The mandatory historical compatibility fixture continues to verify the current policy. The screen estimates workload for these candidate additions. Prevalence of misses across the unflagged population remains open.

## Instrumentation

- Successful Markdown+paired-PDF ingest atomically writes a private `pdf_inventory_audit.json` sidecar. Schema version 1 records `source_id`, the Markdown hash in `source_sha256`, `pdf_sha256`, `pdf_page_count`, `selected_pages` and `shadow_addition_pages`. Page numbers are 1-based physical positions. The shadow list includes currently unselected pages with at least 25% measured raster area, subject to the opening boilerplate exclusion. It can include pages excluded from the production shortlist for low extracted word count. Empty lists are valid. Current inventory flags continue to drive chunk planning. Starting an ingest clears the previous sidecar in that source's work directory, so a failed retry leaves it absent.
- Visual analyze, applicable checker and visual verifier attempts record `visual_pdf` in their existing private attempt artifact. It records the PDF path and hash in `pdf_path` and `pdf_sha256`, the `transport`, `requested_pages` and `page_scope_complete`. Known locators identify 1-based physical pages. An incomplete scope may contain only some of the requested pages, or an empty list when none can be mapped.
- The current CLI transport uses `pdf_path`. A reference instructs the reader where to look. `attached_pages` is empty because this transport sends no physical page attachments, and `opened_pages` is null because page opens are unobserved. An accepted analyze response establishes chunk completion. Confirmed page delivery or opening requires separate evidence, such as hash-verified page attachments or trusted open events.
- The sidecar and attempt artifacts support the frame and ledger joins below. The representative sample, adjudicated labels, delivery evidence and final-output comparison remain audit deliverables.

## 105-source audit design

Measure two outcomes independently. The first is whether the inventory selected pages with substantive charts. The second is whether the final authoritative results missed eligible investment calls supported on a PDF page. Shortlist metrics can be computed without models. Final-output metrics require the separately authorized batch and its validated results.

### Freeze the population and record coverage

1. Freeze the approved source list, Markdown and PDF SHA-256 hashes, document identifiers and input origin (original PDF or saved HTML render). Pin the inventory rules, renderer audit, model configuration, prompts, taxonomy and review rubric. Create one row for every physical PDF page, keyed by document version, PDF hash and 1-based page number. Store the inventory measures, triggered rules, exclusions and actual flag. Save any candidate flag separately. Verify complete page sequences and per-source totals. Keep source-level exceptions for absent PDFs and unknown page counts, which prevent a complete page estimate. Record render defects such as missing or obscured images separately from misses on readable PDF pages.
2. Join the frame to a private page ledger. Use `pdf_inventory_audit.json` for the paired-PDF identity and production and shadow page lists, `ingest_meta.json` and `DocumentVersion` for the published shortlist, and `chunks.json` for planned ranges. Before joining, verify the ingest succeeded and match the sidecar's source ID, Markdown and PDF hashes, page count and selected pages to the current source. Use recorded visual attempts for request scope and outcome.
3. For each planned page and attempt, record source/PDF identity, physical page, stage, reader, chunk when applicable, call ID, attempt number, transport, timestamps and status. Distinguish scheduled, requested, supplied and opened. Explicit page attachments with hash-verified page mapping confirm supply. Trustworthy page-open events confirm opens. A successful parsed response confirms chunk completion. Join supply evidence to a successful attempt before counting completed delivery. Retain render, dispatch, retry, repair, cancellation, failure and completion events. For observed opens beyond the planned analyze read, including checker or visual verifier, retain the stage and attempt and allow a missing chunk ID. Record unknown status where telemetry is unavailable.
4. Assert every known physical page has exactly one frame row, every flagged page occurs in exactly one planned paired-PDF chunk, and no unflagged page occurs in those chunks. Require every planned chunk to link to attempt records or an explicit failure or interruption. Require every supply/open event to link to a page version and attempt, retain retry events, and prevent failed-only attempts from counting as completed deliveries. Bind the ledger to document versions and processing IDs in the validated results. Report inventory-negative pages, flagged pages with failed or unknown delivery, and pages supplied on successful or failed attempts. Report confirmed opens independently and call out inventory-negative pages observed at a later stage. Count planned workload using the production grouping of consecutive pages in chunks of up to five. Derive retries and downstream calls from execution records.

### Draw and adjudicate a representative sample

Freeze the frame, target precision, sample allocation, random seed and review rubric before looking at labels or results. Stratify by input origin and shortlist status. Assign unflagged pages to mutually exclusive risk strata in this order. Assign the fixed 25% shadow additions first, retaining the boilerplate override. Assign the remaining excluded pages next, then remaining below-threshold raster bands and the remaining low-signal pages. Review small strata in full where practical. Randomly sample without replacement across the other strata, keep all in-scope pages eligible, and retain the number of pages in each stratum and each sampled page's inclusion probability. If sampling documents first, multiply document and within-document probabilities. Keep additional targeted diagnoses out of the representative estimates. Use the same representative pages for paired inventory comparisons.

For initial sizing, design for at least a 95% chance of observing a miss if 1% of unflagged pages contain one. Calculate this against the frozen population using the hypergeometric probability for a simple random sample, or evaluate the stratified allocation across plausible distributions of misses, including concentration in undersampled strata. Report the achieved sensitivity and scope if the sample is smaller. A single miss or a prevalence below 1% can require a much larger sample to detect. Use the achieved design to put bounds on zero observed misses.

Have two reviewers label independently, with inventory, delivery and output status hidden until reference labels are frozen. Resolve disagreements with a third reviewer. Give reviewers adjacent pages and full source context for legends, continuation, scope, stance and qualifications. Keep unreadable and unresolved cases explicit. Report weighted counts and rates with 95% design-based intervals that reflect finite population and source clustering where applicable. Use inverse inclusion probabilities for totals and weighted ratios. Report the weight of unreadable or unresolved observations and sensitivity bounds where identifiable. Include intervals for zero observed misses and report when there are too few positive cases for a decision.

### Chart endpoint

Label a page positive if it visibly contains a substantive chart, regardless of investment relevance or whether the same information appears in the paired Markdown. Tag tables, allocation or stance grids and other data visuals separately. Record both the chart-only count and prevalence across all readable inventory-negative pages and the corresponding measures for the wider visual categories. Use the representative flagged sample to estimate the share of all chart-positive pages flagged and the share of flagged pages with charts. Report confirmed delivery coverage, unknown delivery and failed delivery separately, with splits by input origin and visual type where the sample supports them.

### Final-output missed-call endpoint

Apply the approved stance conventions and locked taxonomy to each sampled page in context. Record firm/group, evidence source and page, exact leaf, stance, date or horizon, scope and qualifications. Distinguish actionable allocation calls from analytical observations and other rows allowed under the rubric. Record whether the call has equivalent evidence in the Markdown. Review same-firm and companion documents for corroboration, competing scopes and legitimate supersession. Assign each eligible reference firm-level call a canonical page using a rule fixed before sampling, such as the earliest qualifying PDF evidence in the frozen source/page order. Count the call only if its canonical page was sampled, using that page's probability. If canonical anchors cannot be established consistently, report pages with at least one missed eligible call and withhold the unique-call estimate.

After labels are frozen, match the reference calls to validated `reconciled/results.json` by firm, leaf, view, scope and horizon. Use source records, document versions, passages, lineage and decisions to distinguish preserved equivalents, legitimate merges or supersessions, review-flagged results, wrong leaf or direction, unresolved matches and absent calls. Count equivalent support elsewhere as covered for the firm-level result and record missing local support separately. Report the weighted count and prevalence of readable inventory-negative pages supporting at least one otherwise absent eligible call. Report pages with materially wrong leaf, view or scope separately from pages with an absent call. Keep source, page and canonical-call denominators explicit and split results by Markdown availability and shortlist/delivery where supported. Trace misses through inventory, delivery, analyze, evidence validation and reconciliation. An unflagged page alone does not identify the cause of a final miss.

### Prerequisites and deliverables

- Complete the batch-capacity acceptance in `PRODUCT_PLAN.md` section 15 before scheduling the 105-source run. Loading the source list does not verify execution capacity.
- Establish page-level delivery evidence, test the ledger and failure paths with synthetic inputs and fake runners, and agree the rubric, reviewer pool and precision targets before the audit. Keep the design and any build separate from execution. Authorize the exact run, launch limits and private output location separately.
- Deliver the frozen private source and page frames, coverage ledger, sample and probabilities, adjudicated labels and matches, and weighted report. Keep source-level materials, paths and artifacts out of Git. Record aggregate evidence and reproducible checks in the task brief.

## Verification

### Initial comparison

The deterministic comparison classified 507 previously unflagged page records across the paired inputs that at least one candidate rule would add. No model execution was necessary for the comparison. Independent review checked the policy decision, audit design, privacy boundary and verification evidence. The full audit and launch remain future work.

From the task worktree, with `product_root` pointing to the primary product checkout, the acceptance command was:

```sh
PYTHONPATH=src MR_POC_ROOT="$product_root/../poc" \
  "$product_root/.venv/bin/python" -B scripts/check_qv3_acceptance.py
```

The wrapper exited 0. All 24 qv3 regression checks passed in 120.39 seconds. Both negative gates exited 1 as expected and reported the unavailable or altered reference. The unit gate passed 1,038 tests and 588 subtests in 50.61 seconds. The wrapper found zero changed entries in the product worktree and POC during execution and reverified 199 artifacts and 32 intake documents. The local Chromium tests required the host sandbox exception.

### Instrumentation follow-up

The integrated code was verified in the Task 16 worktree, rebased onto `4f8b2e4`, the merge of the restored replay fix into `main`. Set `product_root` to the primary product checkout and `control_root` to the approved corrected-control directory documented in `tasks/04-recorded-control-baseline.md`.

```sh
env PYTHONPATH=src MR_POC_ROOT="$product_root/../poc" \
  "$product_root/.venv/bin/python" -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src "$product_root/.venv/bin/python" -B \
  scripts/check_authoritative_replay.py \
  --root "$control_root" --poc-root "$product_root/../poc"
```

The qv3 wrapper exited 0. All 24 positive checks passed in 119.78 seconds and both expected negative gates exited 1. The unit gate passed 1,077 tests and 588 subtests in 48.49 seconds. The wrapper found zero changed entries in the task checkout and POC, and reverified 199 artifacts and 32 intake documents. The local Chromium tests required the host sandbox exception.

The corrected-control replay matched 42 recorded requests, configurations and judgments, 19 legacy upstream files and nine projections. It validated 101 results and 99 failures, the three retained citations and the declared review-flag change across five CSV and three XLSX cells. It made zero model calls and verified that the control and POC were unchanged.

Independent review confirmed that an ingest retry clears the old shadow audit and that a failed retry leaves it absent. A replay probe in temporary storage used the same source and test files and matched four sidecars to authoritative document versions, with nine visual analyze attempts covering 25 production-selected pages. Four shadow additions stayed outside those requests. Attempt records showed zero attached pages and unknown opens. Sidecars were readable by their owner only.

The combined verification checkout exposed an inherited unit failure that reproduced on merged `main` under `PYTHONHASHSEED=6`. The synthetic review-flag fixture omitted its required page-audit CSV. A separate test correction adds the same empty audit on both sides of the comparison. The replay unit file passed all 46 tests with hash seeds 6 and 0 after the correction. The complete seeded unit gate passed 1,077 tests and 588 subtests in 48.47 seconds.

```sh
env -u MR_POC_ROOT PYTHONHASHSEED=6 PYTHONPATH=src \
  "$product_root/.venv/bin/python" -B -m pytest -p no:cacheprovider \
  -q --tb=short tests/unit
```
