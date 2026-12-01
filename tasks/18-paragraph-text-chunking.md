# Task 18 — Paragraph-boundary text chunking

Status — Paragraph chunking and the source-grounded checker are integrated and
verified on `task/18-paragraph-text-chunking`, based on the merged Task 17
checker at `e284a00`. The user approved the frozen live comparison and
confirmed that Claude Max usage credits are disabled. Both live arms completed
under the approved plan. Adjudication of the final rows and protected cases
is complete. The recommendation is to restore fixed-width text chunking
while retaining the current evidence rules. Production still uses paragraph
chunking.

**2026-12-02 follow-up.** [Task 20](20-whole-document-extraction.md) supersedes
this deployment recommendation. Its separate comparison will decide between
whole-document and fixed-width extraction under the current evidence rules.
Production uses the paragraph layout pending that decision.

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
comparison had yet to run at that revision.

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

### Authorization and billing

On 2026-12-01, the user approved the frozen plan with SHA-256
`48dcb2e3ab1f4a98f875e72b78d1c3d1aa11ea4e975f8d21e630e4a3328d3895`.
The authorization covers the two frozen arms, their exact inputs and model
settings, the approved private output directory, up to 309 combined launches
including repairs, and a US$0 incremental spend ceiling. The user separately
confirmed that personal Claude Max usage credits are disabled. The private
control retains both exact receipts and their context. A fresh operator
billing and concurrency check gates dispatch.

Task 18 live approval SHA-256 `7e07b9511071bb3e068cc267671f50fe5f57c9c9603add9da09cd0f6a7bc9142`.

### Frozen design and dry run

The comparison used product revision
`f124670ea7e00d7444ff5ba14ae86d098119a619` and two frozen local Markdown/PDF
pairs. The private source manifest fixes their order and source hashes, and the
private reference bundle contains six independently verified cases. Both arms
used the same extraction prompt, taxonomy, conventions, restored checker with
`--checker-context` off, current-chunk prose evidence validation, and
reconciliation. The control used the old 8,000-character text ranges without
context marks. The treatment used paragraph ranges with marked governing
headings and the previous paragraph. Both used the same inventory-selected
physical PDF pages.

The comparison CLI used Claude Opus 5.5 at high effort for extraction and
checking, Claude Haiku 5.5 at high effort for arbitration and visual
verification, and Claude Opus 5.5 at medium effort for shared evidence and
exact- and near-leaf reconciliation. These settings measure the paired
all-Claude configuration. The production defaults still use a mixed-provider
matrix for extraction and visual verification.

Each visual request gave the CLI exact-path Read permission for a private PDF
copy with the original physical page numbers. The harness verified that the
permitted pages retained their rendered pixels and extracted text. Every
other page was blank. Attempts record the requested physical pages and the
transport file hash. Actual page openings remain unknown.

| Dry-run measure | Fixed width | Paragraph |
| --- | ---: | ---: |
| Text chunks | 11 | 12 |
| Visual chunks | 7 | 7 |
| Maximum new text characters | 8,000 | 7,980 |
| Maximum carried context characters | 0 | 2,211 |
| Maximum extraction prompt bytes with the starting ledger | 48,988 | 50,071 |
| Maximum extraction prompt bytes with a 48,000-byte ledger | 96,837 | 97,942 |
| Maximum extraction repair probe bytes | 128,992 | 130,097 |

The repair probe added a representative 32,000-byte invalid response. The
largest checker probe with archived candidates and the stress ledger and
repair response was 171,210 bytes. The live guard checked each actual prompt
against the 180,000-byte limit. Both dry runs together used five Git
subprocesses and made zero model launches.

### Live execution and verification

The operator preflight verified the same first-party personal Max account
against the current billing profile, verified that usage credits were
disabled, and found zero concurrent headless model runs. The dispatcher
reserved attempts in the private journal before starting them. It enforced
the combined 309-launch cap, the per-arm and per-stage limits in the frozen
plan, up to two parser repairs per logical request, and a 600-second timeout
per launch. The CLI allowed one text turn or 12 turns when reading a PDF.
Transport retries and non-streaming fallback were disabled.

The run exited 0. Both arms published validated authoritative results and
completed every scheduled analysis request. The 50 successful launches
included zero repairs, zero incomplete model requests, and 73 reported CLI
turns. Visual-verifier and exact-scope launches totaled zero.

| Live measure | Fixed width | Paragraph |
| --- | ---: | ---: |
| Analyze launches | 18 | 19 |
| Checker launches | 2 | 2 |
| Arbiter launches | 2 | 3 |
| Shared-evidence launches | 1 | 1 |
| Near-leaf reconciliation launches | 1 | 1 |
| Total launches | 24 | 26 |
| Proposed candidates | 156 | 152 |
| Validated calls | 145 | 147 |
| Authoritative results | 70 | 72 |
| Explicit failures | 86 | 80 |
| Authoritative results flagged for review | 17 | 17 |

Provider usage and amounts were available for every attempt. Actual
expenditure was unreported.

| Provider-reported measure | Fixed width | Paragraph | Combined |
| --- | ---: | ---: | ---: |
| Uncached input tokens | 76 | 70 | 146 |
| Cache creation input tokens | 534,008 | 548,325 | 1,082,333 |
| Cache read input tokens | 427,085 | 286,946 | 714,031 |
| Total input tokens including cache activity | 961,169 | 835,341 | 1,796,510 |
| Output tokens | 145,465 | 140,897 | 286,362 |
| CLI-reported amount (US$) | 7.01240962 | 6.87305049 | 13.88546011 |

The private control is
`../private-controls/task18/20261201-chunk-layout-comparison-v1` relative to the
primary product checkout. The run and review records stay there.

| Artifact relative to the private control | SHA-256 |
| --- | --- |
| `sources.csv` | `d38c4d8be8e73bfee3d1057e788252dd137e223a9ec7428fb2b49ab9a59a8a08` |
| `case-bundle.json` | `0c12f4f2517323b0663fa17b7eeb4783ae669353f9dc9f05e63291ff36f06502` |
| `comparison-plan.json` | `48dcb2e3ab1f4a98f875e72b78d1c3d1aa11ea4e975f8d21e630e4a3328d3895` |
| `user-authorization.json` | `7e07b9511071bb3e068cc267671f50fe5f57c9c9603add9da09cd0f6a7bc9142` |
| `billing-preflight.json` | `be796e59a5d9a1c25037e640cc3076eb8db345f7536a200801fd76ae045df82e` |
| `live/outcome.json` | `445f33f8edcb055089d15d60b19de84309d7331a7d6e8dff4eeb9927aea48b37` |
| `live/launches.json` | `4f791ae8a517db92bfde3f35acfccd895cee5a1a846c4b01433764346b853890` |
| `live/fixed_width/reconciled/results.json` | `910e7e22d1b9ece0a312495d55355453080ec149b82a7ad2a48fb1b5c37ba89b` |
| `live/fixed_width/fixed_width/source_records.json` | `9f30ea0694e47e9cba706793b3a42228bb7b8e2d6a6aee3a794a09cacfc4501a` |
| `live/fixed_width/model-records/index.json` | `0dc6931ec6772c1dd2ada8a78e75854c43ede05988e5a77b7e57e8437039bf82` |
| `live/paragraph/reconciled/results.json` | `f5a10cd2091330b57c16248e1a5d2c35c359597617054fc159558b9f16fa367f` |
| `live/paragraph/paragraph/source_records.json` | `382eb1ffea889d34d507543ded169142d6860b3edb691c487828c981c17fd8b5` |
| `live/paragraph/model-records/index.json` | `cd576d3dadc4bdbc2d99198ec631294e1e502f20b65d1910d31838979feb7fb5` |

The plan pins the harness file and production package with SHA-256 values
`e2c1929154f1ede767421ea1e70b0281b7a773fbcb491dab09cb313c26d09ba1` and
`f41e66247aca1e31e059ff76689b7d9c09c0d65974e2472d16f671c824f2a2c5`,
respectively. Post-run offline verification matched the package and source
pins, all 37 analysis chunk scopes, and the stock attempt identities and
outbound prompt hashes for all 50 launches. It checked the scoped PDF
transport hashes and reverified the protected qv3 references.

The following records the operator's commands. Set `product_root` to the
primary product checkout and `comparison_root` to the canonical private
control path. Verification of the exact plan uses the original Task 18
checkout path recorded in the plan. The live directory is a one-use marker
and blocks a second dispatch.

```sh
plan_sha=48dcb2e3ab1f4a98f875e72b78d1c3d1aa11ea4e975f8d21e630e4a3328d3895
approval_sha=7e07b9511071bb3e068cc267671f50fe5f57c9c9603add9da09cd0f6a7bc9142
"$product_root/.venv/bin/python" -B scripts/compare_task18_extraction.py plan \
  --root "$comparison_root"
"$product_root/.venv/bin/python" -B scripts/compare_task18_extraction.py verify \
  --root "$comparison_root" --plan-sha256 "$plan_sha"
"$product_root/.venv/bin/python" -B scripts/compare_task18_extraction.py record-approval \
  --root "$comparison_root" --plan-sha256 "$plan_sha" \
  --approval-text "$comparison_root/approved-plan-receipt.txt" \
  --credits-disabled-text "$comparison_root/credits-disabled-receipt.txt"
"$product_root/.venv/bin/python" -B -u scripts/compare_task18_extraction.py live \
  --root "$comparison_root" --plan-sha256 "$plan_sha" --approval-sha256 "$approval_sha"
```

### Engineering acceptance

The final focused tests passed 74 tests. They exercise both layouts through
the normal gates, scoped PDF delivery, complete checker coverage, exhausted
repairs, authorization and billing failures, and durable shared-cap
reservations. The seed check verified all 15 asset pins. The qv3 wrapper ran
against a frozen checkout of the reviewed code. It passed all 24 positive
checks, both expected negative gates, and 1,144 unit tests plus 588 subtests.
It reverified 199 artifacts and 32 intake documents, with zero changes in the
frozen product checkout or the protected POC during the run.

Strict corrected-control replay matched 42 recorded requests, configurations,
and judgments, checked 19 upstream files and nine projections, and validated
101 results and 99 failures. The corrected control and the POC stayed
unchanged. Engineering verification made zero model launches.

```sh
env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 \
  "$product_root/.venv/bin/python" -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/unit/test_task18_extraction_comparison.py tests/unit/test_task17_checker_comparison.py \
  tests/unit/test_paragraph_evidence.py tests/unit/test_visual_pdf_recording.py
env PYTHONPATH=src "$product_root/.venv/bin/python" -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT="$product_root/../poc" \
  "$product_root/.venv/bin/python" -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src "$product_root/.venv/bin/python" -B scripts/check_authoritative_replay.py \
  --root "$product_root/../private-controls/task04/20261028-corrected01" \
  --poc-root "$product_root/../poc"
```

### Source adjudication and recommendation

Two independent readers each reviewed an arm-neutral frame of 508 tasks and
974 alternatives. A third independent reader reviewed 23 residual
tasks covering 30 alternatives and checked the disputed source anchors.
The adjudicated final-row counts cover both documents in full. Disagreements
on proposals, validated calls, and failures outside the residual review of
material disputes remain unresolved.

| Adjudicated final-row measure | Fixed width | Paragraph |
| --- | ---: | ---: |
| Supported | 63 | 64 |
| Unsupported | 5 | 5 |
| Unresolved | 2 | 3 |
| Total authoritative results | 70 | 72 |
| Flagged for review | 17 | 17 |

| Protected case | Adjudicated result |
| --- | --- |
| C01 | Both arms preserved the stance and scope. The paragraph arm added an earlier supporting passage. Both arms' displayed final supporting passages omitted the full exposure-limit and monitoring-risk qualification. |
| C02, C04, C06 | Both arms passed. |
| C03 | Both arms preserved the broad neutral call. The source's near-target wording supports an inferred basis. Both arms labeled it stated. |
| C05 | Both arms lacked the exact final case. The fixed-width arm located the required cue in Markdown corresponding to a physical page outside visual selection, then validated the selective issuer-quality call within European investment-grade credit before reconciliation. The paragraph arm missed that Markdown cue at extraction. Its selected-page label alone did not satisfy the frozen evidence and lineage requirement. |

The paragraph arm had two more final rows overall, with a net increase of
one supported row and one unresolved row. The comparison confirmed no
protected boundary recovery and found no carry-only duplicate. The missed or
incomplete protected cases leave the paragraph layout short of the acceptance
gate. Recommend restoring the fixed-width text layout while retaining the
current evidence rules. The counts describe two documents under the matched
Claude CLI configuration. Generalization to other documents and the
mixed-provider defaults remains untested.

The owner-only adjudication records are under the same private control.

| Adjudication artifact | SHA-256 |
| --- | --- |
| `adjudication/coordinator/adjudication-summary.md` | `d41a5eff974840e2a0b4f23522ce9c946349d51d0fdde89e9e9e5bd8c9e9e46b` |
| `adjudication/coordinator/resolved-reviewers.json` | `9451fc4500081c9682303618f726252136e43cce91d07f6201c8547fcc4b6f8e` |
