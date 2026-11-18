# Markets Recon - Product Master Plan

Status: M0 and M1 complete; M2 results producers complete, consumer work next.
Updated: 2026-11-19 (Australia/Melbourne).
Product directory: `/Users/nikhil/Documents/nik-coding/marketsRecon/product`.
Intended repository name: `maketsrecon-ai-handoff`.

## 1. Purpose and agreed direction

Build a client-facing dashboard around the existing Markets Recon extraction engine. The client submits documents, monitors processing, reviews investment calls against their evidence, records decisions and downloads a consistent deliverable.

Keep the engine and its safeguards. This is a productization pass, not a rewrite. The dashboard is the primary client interface; an installable engine package and thin CLI support development, testing, automation and possible integration with the client's own application.

This document approves no model runs, code copying, deployment or remote repository creation by itself. The user has selected the product directory and intended repository name. The exact migration inventory, seed baseline and fixture access arrangement still require agreement before copying code. Creating this planning document does not initialize Git or create a hosted repository.

## 2. Client workflow

| Step | Client action | Product behavior |
| --- | --- | --- |
| Submit | Upload Markdown and paired PDFs, or submit a document package | Validate files, pair documents and identify missing metadata |
| Configure | Confirm the batch and requested outputs | Show document counts, validation issues and processing options |
| Process | Start the batch | Process in the background; show progress, failures and usage |
| Review | Inspect calls and supporting evidence | Explain review reasons and display source text or the cited PDF page |
| Decide | Accept, correct or reject a call | Record the analyst decision while retaining the original machine result |
| Export | Download the deliverable | Produce consistent spreadsheets and requested firm summaries |
| Revisit | Open an earlier batch | Show inputs, results, decisions, usage and exported versions |

Confirm whether analysts primarily review by firm, document or individual call. Existing firm pages and the Word binder inform this question but do not settle it.

## 3. Safeguards to preserve

- Locked taxonomy and deterministic confidence scoring.
- Evidence validation and separate Markdown/PDF provenance.
- Second-reader checks and explicit unresolved judgments.
- Explicit failures rather than silently missing results.
- Selective PDF reading.
- Firm-level reconciliation with traceable decisions.

Initially preserve qv3 behavior within the verified regression boundary. Keep structural changes separate from changes to prompts, model choices, visual-selection thresholds and interpretation policy.

## 4. Repository boundary and migration

The POC at `../poc/` remains unchanged. Its July master, October deliverable and comparison runs remain historical references. All product fixes go into this new product repository; do not maintain the same fix in both repositories.

The regression reference is the October qv3 combined client package:

`../poc/client-runs/runs-23102026-16rows/oct26md-qv3-combined/client-package/`

The July master is not the product regression baseline and remains frozen.

Before seeding:

1. Identify and verify the exact POC baseline commit and whether any uncommitted changes contributed to the intended baseline. Current POC records identify `5eb5699` for qv3; verify this against manifests and Git before copying.
2. Produce an exact file inventory with one disposition per file: copy now, extract shared functionality, defer, or remain in POC.
3. Agree the private fixture location and how developers and CI obtain access.
4. Record the approved seed provenance in the product repository.

Copy the agreed modules, prompts, taxonomy and matching tests, with fresh product documentation. Do not copy POC run history, deliverables, pilot material or historical launcher/combine scripts into the product source tree.

The working module scope includes Markdown/PDF ingestion, PDF inventory, a reduced runner, assembly, page checks, confidence, commentary, taxonomy, schemas, reconciliation, shared-evidence checks, export, summaries, model execution, provenance, CSV handling and relevant preflight checks. Evaluation functionality is retained where useful; normalization and row-loading helpers currently shared through evaluation/crosscheck modules should move into appropriate common modules. This is provisional scope, not the approved file list.

### Fixture access is an M0 gate (decided 2026-10-26)

Decision: no POC run artifact or client document is copied into this
repository or elsewhere. The qv3 reference stays in `../poc/` and the
regression suite reads it in place through an environment variable, after a
hash check; absent artifacts make those checks error visibly. Client-derived
POC test fixtures are not copied. Details in `FIXTURE_INVENTORY.md` section 5.

Task 04 exception approved 2026-10-28: its four explicitly selected original
document pairs may produce new control working copies, snapshots and rendered
pages under the private external destination recorded in its brief. Historical
POC run artifacts remain in place and the POC remains unchanged. This grants
no general fixture-copying permission.

Meaningful regression fixtures may contain client-derived content. Decide their storage and access before seeding a package that depends on them. Private external storage is acceptable; fixtures need not be committed to Git. The plan must specify retrieval, integrity checks and the command that runs the regression suite. A missing private fixture must not silently turn a required regression check into a passing check.

## 5. Application structure

| Part | Responsibility |
| --- | --- |
| Dashboard | Submission, progress, review, decisions and downloads |
| Application backend | Request validation, batch management and result access |
| Background worker | Long-running execution independent of browser sessions |
| Engine package | Ingestion, extraction, validation, reconciliation and outputs |

Version one stores authoritative results in one versioned file per batch
(`<batch>/reconciled/results.json`), with analyst decisions in a separate
append-only file. A database and persisted job state are deferred to M3/M4.
File storage also holds source documents, model artifacts, evidence and deliverables.

The backend and CLI invoke the same engine functions. Business decisions do not live in frontend code. Job state, checkpointing and usage records sit above the provider adapter so they can support either CLI or API execution.

Choose frameworks, database and hosting during the implementation planning that follows the client environment discussion. Avoid multiple services unless a specific requirement justifies them.

### Delivery packaging (decided 2026-10-26)

The client receives one packaged application, not a repository to replicate.
Target: a single container image holding the backend, the background worker
and the built dashboard, with an embedded database (SQLite unless a
requirement forces otherwise), file storage on a mounted volume, Python and
the PDF tools baked in, and API keys supplied through one `.env` file. Setup
is Docker plus a handful of documented commands. Whether that image runs on
the client's machine or on hosting operated for them is decided with the
client (section 14). The CLI is a development and automation tool and is not
the client interface. The client release depends on the M3 API adapter: the
POC's `claude`/`codex` CLI execution on the developer's subscription never
ships to the client.

M2 and M3 must deliver a usable batch pipeline through the CLI. Dashboard delivery must not gate engine hardening.

## 6. Authoritative results and review contract

Use this progression:

`extracted candidate -> validated call -> reconciled result -> analyst-reviewed result -> exported version`

Reconciliation owns the machine's final calls. Export and summaries consume authoritative results rather than independently selecting winners, recalculating review flags or resolving conflicts.

The contract must include:

- Stable batch, document-version, candidate and result identifiers.
- Taxonomy leaf, final view, confidence score and band.
- Review status and a list of structured review reason codes.
- Resolution status, including unresolved conflicts.
- Structured supporting passages with source references and locators.
- Evidence origin per passage, with a derived row-level origin where needed.
- Lineage linking a merged result to its contributing calls and evidence.
- Relevant validation/reconciliation decisions and processing-version references.

Notes and locator markers are display representations. Business logic must not infer review status or evidence origin from their wording. Multiple unresolved views must remain representable; an authoritative result does not mean forcing one view per firm and asset.

### Analyst decisions are an overlay in version one

Store analyst decisions separately from machine results, including actor, time, action, reason, lineage and the target batch, result ID and result version. Preserve the original machine result.

Decisions do not feed back into reconciliation automatically in version one. Do not expose the legacy human-key mechanism as a second hidden dashboard decision path; any retained operator-only mechanism requires explicit documentation and provenance.

Retain decisions through merges using lineage, but do not silently apply an earlier approval to changed evidence. When a rerun changes the view, supporting evidence or contributing calls, preserve the old decision in history and require reconfirmation.

Exports use the effective reviewed result. Summaries generated before a material review change become stale and must be regenerated or withheld. A changed result produces a new deliverable version rather than modifying an already-issued version silently.

## 7. Inputs and optional capabilities

Markdown with a paired PDF is the standard initial input. Distinguish an intentionally absent optional PDF from a broken reference to an expected PDF.

| Capability | Initial treatment |
| --- | --- |
| PDF-only input | Confirm launch requirement; preserve an extension path |
| HTML and URL fetching | Outside the default workflow unless required by the client |
| Companion grouping | Prefer explicit metadata; model-assisted grouping only if needed |
| Publication-date enrichment | Optional under an agreed date/provenance policy |
| Crosscheck report | Diagnostic capability, separate from final reconciliation |
| Evaluation | Preserve useful functionality; quality evaluation uses approved ground truth |
| Firm summaries and Word binder | Selectable deliverables, enabled where required |

Removing a feature from the default path does not require deleting its POC implementation or porting it immediately. Client-supplied publication dates require an explicit policy before superseding existing document-date rules.

## 8. Batch execution, recovery and accounting

One internal batch operation owns scheduling, source processing, combining, reconciliation and output sequencing. Manual splits and combine scripts are not part of the client workflow.

Persist distinct states for queued, running, processing complete with review required, partially failed, failed and ready for export. Define allowed transitions and completeness checks. Closing a browser must not interrupt processing.

### Source-level resume for version one

Reuse successfully completed, unchanged sources. Restart an incomplete or invalidated source from its beginning. Record chunk artifacts, but do not implement chunk-level resume initially.

Reuse depends on matching relevant document content, taxonomy, prompts, model settings, code/configuration versions and upstream inputs. Companion sources sharing context may need invalidation as a group. Changed source results invalidate affected reconciliation, summaries and exports. Successful source processing is distinct from complete downstream batch processing.

Implement persisted completion records, safe interrupted writes, protection against duplicate execution, bounded retries and defined timeout/cancellation behavior. Prevent partially completed outputs from appearing to be finished deliverables.

### Common model-call interface and API adapter

M3 includes a production API adapter for approved providers. Provider approval is an early dependency for completing that portion of M3; shared job hardening can proceed independently.

API inputs must explicitly supply document text and/or rendered PDF pages. Local file paths in prompts do not reproduce the CLI agent's document-reading tools. Validate equivalent visual behavior on a small control set.

Keep the existing CLI adapter available as needed for development/control comparisons. Do not build job management around subprocess stdout. The client release must use an execution and authentication arrangement approved for its operating environment, not implicitly depend on the developer's personal subscription.

### Usage and cost

Record batch, document, stage, model, attempt, duration, status and available usage for every call, including repairs and failures. Capture raw provider usage metadata where available.

Distinguish reported token usage, provider-reported monetary cost, estimated API-equivalent cost and actual subscription/API expenditure. CLI execution can expose usage; an API migration is not a prerequisite for all token accounting. Missing usage is unknown, not zero.

Measure structured extraction and summaries separately. Evaluate cost alongside analyst review time, correction rate, missed calls and latency.

## 9. Dashboard scope and evidence display

| View | Essential content |
| --- | --- |
| Batch list | History, dates, status and links to results |
| New batch | Upload, document pairing, metadata and validation |
| Batch progress | Source/stage progress, failures and usage |
| Review workspace | Calls, filters, review reasons, evidence and decision controls |
| Deliverables | Readiness, downloads and version history |

Prototype the review experience early using synthetic data. Test firm-first, document-first and row-first navigation with the client before polishing all screens.

Reuse existing PDFs, source references and suitable rendering code where verified. The current checker can rely on CLI-agent tools to inspect pages; this is not proof of an application-owned image service ready for the dashboard. Implement a small evidence-display component with this acceptance rule: the displayed page belongs to the exact source version cited by the result. Confirm physical versus printed page numbering and preserve that distinction.

Specify access control, hosting and retention before deployment. Implement the level required by the agreed client environment.

## 10. Regression, replay and quality validation

Keep three distinct validation categories:

1. Regression: preserve agreed qv3 behavior within the available artifact boundary.
2. Engineering: verify recovery, data handling, contracts, exports and dashboard actions.
3. Quality: measure accuracy, missed calls, evidence quality and analyst effort.

### Existing qv3 boundary

The inspected qv3 work directories retain source files, snapshots, chunks, ingest metadata and per-source memory. Run directories retain outputs, failures, manifests and audits; saved digests and firm pages also exist. They do not provide persisted extractor candidates and checker verdicts sufficient for a complete no-model replay.

Therefore:

- Verify fixture integrity with hashes of the unchanged reference files.
- Test deterministic stages only where their required inputs exist.
- Compare normalized rows, evidence, review flags and failure outcomes.
- Do not promise byte-identical regenerated XLSX or Word files.
- Do not reconstruct assembly from final rows and call that extraction/validation replay.
- Do not treat reconciliation, digest generation or firm-page generation as wholly deterministic: they contain model calls.
- Re-exporting saved final results tests export behavior, not the upstream decisions that produced them.
- Reuse saved model outputs only where their format and completeness support a documented replay boundary; never invent missing verdicts from final rows.

M1 must produce an explicit replay coverage inventory: inputs available, stages exercised, stages not exercised and comparison method.

### CSV compatibility (decided 2026-10-27)

Keep the product's existing spreadsheet escaping. D4 compares logical cell
values after decoding exactly one transport escape from known, newly
generated client CSVs with the product reader's explicit
`spreadsheet_escaped=True` option. It also verifies that every raw generated
cell has the canonical current encoding, so missing required escapes fail.
The legacy qv3 CSVs remain literal and are never decoded or rewritten;
leading apostrophes in their content remain significant. Native XLSX cells
compare directly with decoded CSV values and the saved XLSX reference.
No format guessing, global apostrophe stripping or fixture changes are allowed.

### Recording future runs

Before the first new control run, persist model requests, raw responses, parsed candidates, checker and other judgment verdicts, attempt/status records, input hashes and relevant configuration versions. Include reconciliation and summary model calls, not only extraction. Store client-derived artifacts under the agreed access policy.

A fresh small control run then supplies a recorded baseline for downstream no-model replay. Review differences against qv3 on normalized results and evidence. Model variability means a fresh run is behavioral evidence, not proof of exact equivalence. Define critical acceptance cases before the run; do not use an arbitrary row-match percentage as the only gate.

Task 04 continuation approved 2026-10-28 may replay its 12 verified successful
extraction responses before resuming live execution at the failed checker,
within the original cumulative invocation limit. This bounded control exercise
does not add production chunk-level resume or change the M3 recovery contract.

Keep API migration comparisons separate from structural-refactor comparisons where possible. Paid control runs require an agreed scope and execution authorization.

After client feedback, record approved judgments and missed calls. Reserve fresh documents to assess generalization after quality tuning. Existing qv3 output is a regression reference, not automatically ground truth.

## 11. Milestones and acceptance gates

| Milestone | Work | Completion evidence |
| --- | --- | --- |
| M0 - Plan and inventory | Finalize scope, file dispositions, seed baseline, fixture access and early client dependencies | Approved migration inventory and baseline; workable private-fixture access arrangement; open decisions assigned |
| M1 - Seed and recording | Seed the package; establish bounded deterministic regression checks; persist model artifacts | Documented replay coverage; normalized deterministic checks pass; recording verified; authorized small control establishes a replayable new baseline |
| M2 - Authoritative results | Centralize final calls, structured review reasons, evidence origin, merge lineage and analyst overlay | Baseline checks pass; exports/summaries consume authoritative results; decisions remain traceable through merges and require reconfirmation when relevant inputs change |
| M3 - Reliable batch and adapter | Source-level resume, job state, sequencing, timeouts, usage capture and approved API adapter | CLI completes a batch without manual split/combine work; interruption/invalidation tests pass; usage is attributable; API text/visual control checks pass |
| M4 - First dashboard workflow | Submission, progress, evidence review, one analyst decision and export | A small batch completes the full user journey through the dashboard |
| M5 - Complete workflow | History, recovery controls, complete review behavior, summaries and versioned deliverables | Agreed representative acceptance scenarios pass |
| M6 - Deployment and handover | Approved hosting, credentials, access, retention, operational guidance and recovery | Client can operate the product in the intended environment with measured costs and documented limitations |

Dashboard design may proceed during M1-M2. Parallel frontend/backend implementation starts only after the relevant contracts are agreed. M2/M3 remain independently usable through the CLI if dashboard work is delayed. If provider approval is pending, record M3's API portion as incomplete without blocking independent reliability work.

## 12. Claude and Codex development workflow

Use one shared plan and one lead agent per active task. Either Claude or Codex can lead; the other reviews substantive changes.

1. Read shared guidance, current state and the task brief.
2. Implement within the task's scope.
3. Run acceptance checks.
4. Obtain an independent review for substantive changes.
5. Resolve findings, validate integration and commit.
6. Record completion evidence and the next work so either tool can continue.

Sub-agents are allowed for bounded independent subtasks. Start with at most two sub-agents; use three or four only when absolutely necessary. Allow at most four sub-agents under one lead, one level of delegation and clear ownership. Use separate branches/worktrees for parallel writing. The lead owns integration and final validation. Avoid concurrent redesign of shared contracts.

Keep coding-agent model selection separate from the product's extraction-model configuration. Agent review agreement is not a substitute for tests and acceptance evidence.

## 13. Planning files and Git practice

| File | Purpose |
| --- | --- |
| PRODUCT_PLAN.md | Scope, architecture, milestones, decisions and acceptance gates |
| STATE.md | Current working state, limitations and next work |
| AGENTS.md | Shared development, delegation and verification rules |
| CLAUDE.md | Short pointer to shared guidance |
| tasks/NN-description.md | Objective, dependencies, scope, acceptance checks, status and completion evidence |
| README.md | Setup and operating instructions |

Prepare detailed briefs for the next few tasks, not a fixed script of prompts for the entire project. Task briefs are the durable instructions used by both tools. Update later briefs as dependencies become understood.

Use reviewable commits and record checks and material limitations. Keep structural refactoring separate from prompt, model and quality-policy changes. Do not copy chat transcripts or POC run history into current-state documentation.

## 14. Client decisions and dependencies

- Standalone dashboard or integration into an existing application? Packaged image runs on their machine or hosted for them?
- Repository and application ownership and hosting?
- Number of analysts and required access controls?
- Review primarily by firm, document or call? (Provisional 2026-10-29: by firm, pending the user's confirmation with the client. Document and call views stay derivable either way.)
- Publication-date and companion/group metadata supplied in packages?
- URLs or PDF-only documents required at launch?
- Acceptable providers, credentials and execution methods? Needed for M3 API completion.
- Expected volumes and turnaround times?
- Document retention? (Fixture access was decided on 2026-10-26: POC artifacts read in place, nothing copied.)
- Analyst decision actions and summary outputs required at launch? (Asked 2026-10-29: actions not decided yet; Task 10's action step is blocked on this.)

Answered 2026-11-19, after the client's qv3 feedback review (private analysis in the ignored `outputs/kyle-feedback-analysis/`):

- **Interpretation rules (D1–D4).** The client's feedback is final: his "master rules" and per-row final decisions replace the current conventions where they differ.
  - A relative preference alone does not establish `O` or `U`. Within a neutral
    or effectively neutral broader stance, record `N` and note the tilt. A
    relative preference can establish a directional call on a quality-tier
    leaf or when backed by an absolute view. Explicit portfolio actions remain
    calls.
  - Two-sided, conditional or hypothetical scenarios without an adopted
    stance are `UNCERTAIN`. Risk and implementation caveats qualify the
    conviction of an adopted stance while preserving its direction.
    A stated neutral, including explicit non-conviction, gives `N`.
  - Observations and forecasts alone give `UNCERTAIN` where a row is emitted.
    A house statement that an asset is at or near its target or has limited
    upside gives `N`.
  - Weak hedges alone give no O/U.
  - Map by section and instrument.
  - Applied in Task 14.
- **HTML-original sources (D5).** They have no PDF. Render the saved HTML with a headless browser and use the existing Markdown+PDF visual route (Task 13).
- **Client columns (D6).** Add `Basis` and `Checker doubt`, defined in a product output guide (Task 12).
- **Run timing (D7).** The 105-source batch runs after Tasks 12–14 are complete
  and approved and the capacity prerequisite in section 15 is met.
- **Page check (D8).** Keep the cited page as "not text-verified" instead of removing it, and re-pin the qv3 D7 delta (Task 12).
- **Authorisations (D9).** One live comparison on six qv3 documents (Task 14,
  at most 100 launches) and one Jev test using qv3, the corrected control and
  the Task 14 run (Task 15, $5 cap).

Record answers in the plan and affected task briefs. Do not let unresolved client choices silently become implementation assumptions.

## 15. Immediate next steps

M0 and M1 are complete (see `STATE.md`). M2 runs as four tasks, decided 2026-10-29:

1. `tasks/07-results-contract.md` - define the authoritative results contract; the user approves it before any producer work.
2. `tasks/08-produce-authoritative-results.md` - the pipeline writes one schema-versioned results file per batch; CSV/XLSX become projections of it.
3. `tasks/09-consume-authoritative-results.md` - exports and summaries read only the results file; the legacy re-selection paths are deleted; at most 10 subscription launches validate the regenerated summaries.
4. `tasks/10-analyst-overlay-and-m2-acceptance.md` - the analyst decision overlay, reconfirmation and M2 acceptance. Its action set waits on the client (section 14).

Storage decision (2026-10-29): version one keeps authoritative results in one versioned file per batch. A database is deferred to M3/M4, together with job state.

Contract decisions (2026-10-31, Task 07 gate): content-derived identifiers, stored whole, with readable labels for people; the results file is `<batch>/reconciled/results.json`; the review reason registry is as in `docs/RESULTS_CONTRACT.md` section 8.

Order decided 2026-11-19, before the 105-source run:

1. Task 09.
2. Task 12: cited pages, two client columns, output guide.
3. Task 13: HTML visuals and the 105 source list. Independent; may start earlier.
4. Task 14: client rules and the six-document comparison.
5. Task 15: Jev test after Task 14. Optional for the run.
6. Complete the batch-capacity prerequisite before scheduling the live run.
7. The 105-source run, under its own brief and authorisation.

The current run CLI and `run_pipeline` both reject more than 20 sources.
Task 13 verifies that the CSV loads. The source loader has no batch cap, so
that check leaves execution capacity unverified. Define and complete a scoped
capacity brief for the supported batch path. Its acceptance check must process
at least 105 synthetic sources through that entry point with an injected fake
runner. Account for every source, including explicit failures, and verify
that firm-level reconciliation across the whole input publishes one validated
`<batch>/reconciled/results.json` without manual splits or combine scripts.
Include successful calls on opposite sides of the old 20-source boundary
and assert their expected reconciled result and lineage.

Task 10 stays blocked on the analyst action set and does not gate the run.

Tasks 09, 13 and 14 may run in parallel, each on its own branch and worktree.
Task 12 starts after Task 09 merges. The user merges every branch into `main`.

Task 08 clarifications (2026-10-31): consumer-only wording readers move in
Task 09. Page-audit firm attribution uses the exact cited document's firm even
when a companion group has another display spelling; the user approved this
additional internal-audit change. Task 08's no-model corrected-control replay
retains all 27 saved outputs and 49 requests/judgments while validating the new
101-result/99-failure file. No model execution was authorized or performed.
