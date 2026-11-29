# Task 16 - Paired PDF inventory coverage

Status: COMPLETE. The policy was deferred and the 105-source audit design is ready for follow-up.

## Scope and acceptance

- Compare the current shortlist with a fixed 25% raster-area addition that retains the opening boilerplate exclusion and every current selection route. Measure page and planned paired-PDF chunk counts, then inspect the added pages against the Markdown for incremental chart evidence and eligible investment calls. Check known misses and independent sources. Treat phrase-coverage alternatives as diagnostic comparisons.
- Adopt a policy only if the evidence supports its incremental yield and workload. Keep any production rule and its synthetic regression tests in a separate policy commit. Run the unit suite and mandatory qv3 gates. If a rule changes historical inventory or ingest behavior, preserve the pinned replay and obtain review of the exact compatibility boundary.
- Store source pairs, page-level adjudication and reports in private storage outside the repository. Record aggregate evidence and the decision here. This task authorizes a deterministic screen and audit design. Instrumentation and live execution require separate scope and approval.

## Decision

Defer the 25% raster-area rule and phrase-coverage alternatives. The tested area rule uses the existing capped sum of raster bounding-box areas clipped to the page. On the 105-source list it adds 204 pages and a net 64 initial paired-PDF analyze requests using the current chunk grouping. The reviewed additions within the 105 included the known development miss. The held-out pages reviewed from that cohort yielded no independently confirmed new adopted allocation stance. One out-of-batch holdout contained additional stance evidence. The observed yield and workload do not support the broad threshold. Phrase alternatives also selected substantial prose and layout noise.

The tested area rule would add 28 historical qv3 flags and a net eight planned paired-PDF analyze requests. This comparison measures a hypothetical shortlist change. The mandatory historical compatibility fixture continues to verify the current policy. The screen inspected candidate additions for chart and eligible-call evidence. It did not estimate the prevalence of misses elsewhere in the unflagged population or compare final model results.

## 105-source audit design

Measure two outcomes independently. The first is whether the inventory selected pages with substantive charts. The second is whether the final authoritative results missed eligible investment calls supported on a PDF page. Shortlist metrics can be computed without models. Final-output metrics require the separately authorized batch and its validated results.

### Freeze the population and record coverage

1. Freeze the approved source list, Markdown and PDF SHA-256 hashes, document identifiers and input origin (original PDF or saved HTML render). Pin the inventory rules, renderer audit, model configuration, prompts, taxonomy and review rubric. Create one row for every physical PDF page, keyed by document version, PDF hash and 1-based page number. Store the inventory measures, triggered rules, exclusions and actual flag. Save any candidate flag separately. Verify complete page sequences and per-source totals. Keep source-level exceptions for absent PDFs and unknown page counts, which prevent a complete page estimate. Record render defects such as missing or obscured images separately from misses on readable PDF pages.
2. Join the frame to a private page ledger. Existing artifacts provide the shortlist in `ingest_meta.json` and `DocumentVersion`, planned ranges in `chunks.json`, and attempted ranges and statuses from analyze request artifacts. The CLI supplies a PDF path and page instructions. An accepted response confirms chunk completion, while per-page delivery and inspection remain unknown unless independently logged.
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

The deterministic comparison classified 507 previously unflagged page records across the paired inputs that at least one candidate rule would add. No model execution was necessary for the comparison. Independent review checked the policy decision, audit design, privacy boundary and verification evidence. The full audit and launch remain future work.

From the task worktree, with `product_root` pointing to the primary product checkout, the acceptance command was:

```sh
PYTHONPATH=src MR_POC_ROOT="$product_root/../poc" \
  "$product_root/.venv/bin/python" -B scripts/check_qv3_acceptance.py
```

The wrapper exited 0. All 24 qv3 regression checks passed in 120.39 seconds. Both negative gates exited 1 as expected and reported the unavailable or altered reference. The unit gate passed 1,038 tests and 588 subtests in 50.61 seconds. The wrapper found zero changed entries in the product worktree and POC during execution and reverified 199 artifacts and 32 intake documents. The local Chromium tests required the host sandbox exception.
