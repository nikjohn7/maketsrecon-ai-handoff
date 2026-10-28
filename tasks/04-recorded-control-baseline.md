# Task 04 - Establish a recorded control baseline

Status: COMPLETE - 2026-10-28. Task 06's corrected control
(`20261028-corrected01`) passed every critical case with a full no-model
replay. The earlier controls below remain as the historical record.
Milestone: M1 (authorized recorded baseline).

## Objective

Use task 03's recording on a small approved control set, then establish and
document downstream no-model replay from the resulting requests and verdicts.

## Dependencies and decisions needed

- Tasks 01, 02 and 03 complete with required checks passing.
- User confirms exact documents, stages, engine/model settings and execution
  authorization, including any repair allowance and cost limits.
- User agrees critical acceptance cases before execution. The selected cases
  from `FIXTURE_INVENTORY.md` section 4 were approved below on 2026-10-28.
- Recordings and source material remain private on this machine; do not copy
  the historical POC reference. Any newly approved source reads, scratch or
  outputs must respect the existing fixture decision and POC boundary.

## Scope after authorization

1. Record the approved scope and authorization here before any model run.
2. Run the bounded control with fresh run/output IDs under the agreed private
   destination. Keep every attempt, usage record, candidate and verdict.
3. Verify attribution and completeness against actual runner invocations,
   including reconcile and summaries if included in approved scope.
4. Replay completed model outputs through their recorded parsers and the
   supported downstream deterministic stages without invoking models.
5. Compare normalized results, evidence, review reasons and explicit failures
   against the approved critical cases and relevant qv3 references. Record
   behavioral differences without treating a fresh model result as exact
   equivalence or the qv3 outputs as ground truth.

## Approved control - 2026-10-28

The user approved all eight items of the concrete proposal with "ok, yes to
all, proceed". This authorizes one control run, not automatic whole-run
reruns, paid API calls, additional paid usage, purchases or subscription changes.

- Original paired Markdown/PDF inputs, selected by exact title from the
  existing intake: Neuberger Berman's `Equity Outlook 4Q 2026: Rising Rates
  Shift the Balance of Risks` and `Asset Allocation Outlook 4Q 2026: Repricing
  Risk, Recalibrating Exposure`; Tikehau Capital's `CIO Outlook 2027: Start,
  Middle or End of the Cycle?`; State Street's `Sector Market Perspectives:
  Q4 2026`. Verify original hashes before reading for execution.
- Stages: ingestion, selective PDF inventory/reading, extraction, checker,
  applicable arbitration/visual/shared-evidence checks, exact and near-leaf
  reconciliation, CSV/XLSX export, four digests, three firm pages and a binder.
  Checker context remains off; grouping, date enrichment and URL fetching
  are excluded. Prompts, taxonomy, thresholds and policy remain unchanged.
- Explicit engine/model/effort matrix: extraction `codex/gpt-6.1-sol/high`;
  checker `claude/claude-opus-5-5/high`; arbiter
  `claude/claude-haiku-5-5/high`; visual verifier `codex/gpt-6-luna/high`;
  shared evidence and both reconciliation passes
  `claude/claude-opus-5-5/medium`; digest
  `claude/claude-sonnet-5-5/medium`; firm pages
  `claude/claude-sonnet-5-5/high`. No substitution if unavailable.
- Subscription-authenticated CLI execution only, with authentication/billing
  verified before starting. Maximum 120 actual runner subprocess invocations
  across all stages and repairs, maximum two JSON/schema repairs per logical
  call. Stop on authentication/quota problems, budget exhaustion or recording
  failures. Preserve partial results and report incompleteness.
- Private persistent root:
  `/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/<unique-run-id>/`.
  Original input reads and new control working copies/snapshots/rendered pages
  are explicitly approved there. Historical POC run artifacts stay in place;
  the POC is never written. Retain private artifacts for review.
- Critical cases: all 42 documented Neuberger allocation-grid endpoints retain
  current stances and PDF provenance (arrows are not additional positions);
  examine all 12 historical same-view merge cases, preserve evidence/lineage
  for equivalent fresh claims, and report missing/materially different cases;
  Tikehau Duration / Duration - Long duplicate resolves to supported broad
  Duration underweight with traceable evidence; State Street date remains
  6 October 2026 (`06/10/2026`) with source provenance. Verify expectations
  against original documents before execution; contradictions block the
  affected criterion. Historical row counts are not ground truth.
- All original acceptance gates remain mandatory, including independent review
  and downstream no-model replay. Unresolved critical failures leave the task
  incomplete. Coding/review delegates use `gpt-6.1-terra` at `xhigh`.

## Continuation authorization - 2026-10-28

After the failure and the explanation that the 12 saved extraction responses
could be replayed rather than repeated, the user instructed: "ok so do what is
needed, continue what is unfinsihed]". This authorizes validating that prefix,
replaying it without provider calls, retrying the failed checker with the fixed
argument vector, and completing the remaining approved documents and stages.
Preserve `20261028-control01` unchanged; use a fresh sibling destination
`20261028-continuation01`. All original models, prompts, critical cases, private
boundaries and zero-additional-spend conditions remain in force. Count the
original 13 launches against the same 120-invocation ceiling: at most 107 new
launches remain. Reused response usage must be identified as historical, never
counted as new usage. This is control-only replay followed by live execution,
not production chunk-resume functionality. No missing checker/judgment verdict
may be invented or inferred from final rows.

## Acceptance checks

- Approved critical cases pass or the task remains incomplete with findings.
- Index entries account for all attempts and link their requests, raw output,
  parsed payloads, input/configuration hashes, statuses and available usage.
- No-model parser/downstream replay reproduces the supported saved results;
  unsupported boundaries are named explicitly.
- Required unit and qv3 regression checks pass; POC integrity is unchanged.
- Independent review of the recorded baseline and replay coverage passes.

## Excluded

Unapproved documents or stages, full production batches, API migration,
prompt/model/policy tuning, chunk resume, dashboard implementation, publishing
and deployment.

## Completion evidence

Tasks 01-03 were verified complete from their briefs and required acceptance
evidence before implementation. Work is on `task/04-recorded-control-baseline`
in the original product worktree; no additional worktrees were created.

### Result and private evidence

Control root:
`/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-control01/`.

The single approved run launched 13 runner subprocesses: 12 successful
extraction attempts for the Neuberger Equity document, then one failed Claude
checker invocation. The CLI exited 1 with `Input must be provided either through
stdin or as a prompt argument when using --print`. The harness appended the
prompt immediately after variadic `--add-dir`, which consumed it. The shared
runner stopped on that error. No repair, model substitution or replacement
control was launched.

All 13 attempts are in the independent private `live/runner-journal.json` and
`live/model-records/index.json`, with matching commands, streams and exit codes.
The 12 successful raw responses reproduce their recorded parser payloads.
Usage is provider-reported for those 12 attempts; the failed CLI attempt's
usage and actual expenditure remain unknown, not zero. No checker verdict,
assembled source result, reconciliation, export or summary was produced.
`partial-record-audit.json` and `control-outcome.json` record this boundary.
`execution.log` retains the failure; `executed-harness.py` preserves the exact
loaded harness (SHA-256
`ed98d83cafc308986cb7ba2d1d1c2a0a0bf11e547e4fc5996e8a0216b62c757b`).

Preflight verified the 199 qv3 artifacts, 32 original documents and eight
selected input hashes; the source list is bound by SHA-256 to the billing
preflight. Codex reported ChatGPT authentication, included usage available,
8% of the weekly window used, no credits, and both approved models available.
Claude reported claude.ai/Max authentication; its local OAuth account cache
reported extra usage disabled. No API credential overrides were present.
No account/billing settings were changed. The metadata check used the official
[read-only app-server account interface](https://learn.chatgpt.com/docs/app-server).
This is preflight evidence, not a billing statement.

The lead visually inspected AAO physical pages 4-7, and the independent
reviewer checked the two equity grids and supporting source passages. Eleven
historical Neuberger grid merge cases have matching current endpoints. The AI
case has distinct Communication Services and EM scopes that must both survive
any fresh merge. Tikehau expresses a relative credit-versus-duration preference
and a long-rate outlook, so the inferred Duration case requires review. State
Street's original Markdown explicitly says October 6, 2026. These source checks
do not establish that unproduced fresh results passed their critical cases.

### Corrections and implementation boundary

- `scripts/recorded_control.py` supplies the bounded serial runner, exact
  approved model matrix, private source selection, single-use journal, parser
  audit and strict ordered replay runner. Real execution requires the separately
  verified private billing preflight and cannot reuse an existing live directory.
- Added the `--` positional separator to Claude commands. The installed CLI
  delivered the synthetic prompt to a localhost fake API in
  `scripts/check_control_cli_args.py`; the probe used bare mode, isolated
  configuration and a synthetic key, and stopped after receiving the request.
  This verifies argument parsing, not a completed provider response.
- Independent pre-run review found and resolved a digest function-name error
  and failure-record conversion issue before any real dispatch. Later review
  added source-list binding, provider termination on journal-write failure, and
  explicit firm-page input lineage. The stopped run reached neither firm pages
  nor the journal-failure path. Its exact executed harness remains preserved;
  it was not silently replaced in the private evidence.
- `scripts/check_recorded_control.py` compares logical CSV/XLSX results,
  failures, audits, digest JSON, firm-page text and Word document content, plus
  stage/parser/configuration/code and input provenance. Critical-case screening
  checks source/page binding, evidence retention, review flags and date
  provenance; source review remains required for semantic correctness.
- Summary generation uses the real reconciliation audit only after confirming
  reconciled firm/leaf keys are unique; it stops before summaries if duplicate
  keys remain. No empty crosscheck fixture or invented verdict is supplied.
- Synthetic integration exercises ingestion, extraction/checker records,
  reconciliation, failure folding, summaries, exports and strict replay. It also
  covers scope changes, replay drift, the invocation cap, provider failure,
  journal-failure termination, source/page evidence and incomplete-baseline audit.
  No prompts, taxonomy, provider defaults or interpretation policy changed.

### Commands and acceptance results

All commands ran from the primary product worktree using `.venv/bin/python`.

| Command | Result |
| --- | --- |
| `codex login status` | PASS: ChatGPT authentication. |
| `claude auth status` | PASS: claude.ai / Max authentication; no credentials recorded in this brief. |
| `.venv/bin/python -B scripts/recorded_control.py prepare --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-control01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS: four source pairs; integrity checked before execution. |
| `.venv/bin/python -B scripts/recorded_control.py run --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-control01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | FAIL, exit 1: checker CLI argument error after 12 successful extraction attempts; stdout/stderr retained in private `execution.log`. |
| `.venv/bin/python -B scripts/recorded_control.py audit --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-control01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS for partial evidence only: 13 accounted attempts; 12 exact successful parser replays; one explicit checker runner error. |
| `.venv/bin/python -B /private/tmp/task04_finish_audit.py` | PASS: record/input hashes verified, 0 changed POC metadata entries, 199 reference artifacts and 32 originals unchanged. Writes private `control-outcome.json`. |
| `.venv/bin/python -B scripts/check_control_cli_args.py` | PASS: corrected prompt reached localhost fake API, with synthetic credentials and subscription authentication disabled. The probe terminates after receiving the request. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_recorded_control.py` | PASS: 16 tests, no model/network/private-document dependencies. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 positive regressions; unset and synthetic-tampered references fail visibly as expected; 626 unit tests and 464 subtests pass without POC; 0 changed product/POC metadata entries; 199 artifacts and 32 originals unchanged. Log `/private/tmp/marketsrecon-task04-final-acceptance.log`. |
| `git diff --check` | PASS. Integrated task diff reviewed; only code, synthetic tests and public documentation selected for commit. |

Independent review rechecked the integrated implementation and documentation,
and independently matched all 13 private journal/index attempts and the frozen
harness hash. No blocking findings remain for committing the incomplete
control evidence. This is not approval of a completed baseline. Review ran
read-only; no delegate worktree or parallel writer was used. `git worktree list`
confirmed the lead remained in the original product worktree; the existing
unrelated detached worktree was left unchanged.

### Original stopped-control boundary

The first partial control could not supply completed checker/judgment/summary
recordings or full downstream replay. The continuation below now supplies them;
its critical findings still prevent completion of the M1 baseline gate.

The later continuation authorization above supersedes the first attempt's
requirement to obtain permission before further execution. Preserve the first
attempt and its source-bound findings; do not invent missing verdicts or treat
partial parser replay as downstream replay.

### Authorized continuation and verification

Continuation root:
`/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01/`.
The original control remains unchanged. Twelve extraction responses were reused
only after their records, regenerated input hashes, exact requests and failed
checker boundary matched. The retried checker and every subsequent live call
completed successfully. The continuation contains 49 logical attempt records:
12 reused responses and 37 new launches, for 50 actual launches across both
attempts. All 49 parser payloads reproduce exactly; no repair was required.
Available usage is recorded for all 37 new calls separately from the 12 reused
usage records. Actual expenditure remains unknown, not zero.

The completed pipeline produced 102 reconciled rows, 29 explicit failure rows,
CSV/XLSX exports, four digests, three firm pages and the Word binder. Recorded
stages comprise 31 extraction, four checker, four arbiter, one shared-evidence,
one exact-scope, one near-leaf, four digest and three firm-page attempts.
No visual-verifier call was triggered; this control supplies no real response
coverage for that conditional stage. No prompt/model/policy tuning occurred.

`scripts/continue_recorded_control.py` implements this specific approved prefix,
with a separate journal for at most 107 new launches. The combined logical
journal labels each historical response and links its original record/hash.
`verify_continuation` reconciles both journals, verifies original response links
and streams, checks the cumulative cap, and separates reported historical usage
from new usage. `--accounting-only` can audit an incomplete continuation without
requiring or claiming completed downstream replay.

The two unchanged execution-harness files are preserved privately under
`executed-harness/`, with SHA-256 values in `hashes.json`. No core engine,
prompt, taxonomy, model default or interpretation policy changed. Independent
read-only review found no material execution/accounting blocker after the
regenerated-input guard was added. No parallel writing worktree was created.

Source review confirmed that 19 allocation endpoints are duplicated on AAO
physical page 4 as well as their detailed grids on pages 5/6. The verifier now
accepts only the explicitly reviewed equivalent pages, with the same source,
leaf, view, nonempty evidence and PDF marker. The private map is bound to the
original PDF and historical control hashes; its independently reviewed SHA-256
is `548c7c3dc895250a9507f2ccb3310431868f0e5a3f0ca9cd6dca97d63026f287`.
This corrects an overly narrow citation check, not an endpoint expectation.
The Global IG Credit scope qualification still requires final review.

The first downstream replay stopped at shared-evidence invocation 40 because
five `id(entry)` values differ across Python processes. Its directory and log
remain intact. `scripts/replay_recorded_control.py` proves an exact ordered
group/member-content match with only those IDs excluded, substitutes the saved
IDs before the ordinary recorded judgment call, and maps the original verdict's
keep IDs back for deterministic application. It rejects non-bijective IDs,
content/order drift and verdict IDs outside their groups. The normal parsed
payload and saved raw response remain unchanged; no judgment is inferred.
The fresh `replay-02` completed all 49 responses with zero model calls; all 27
supported output files and all 49 attempt records match. Its private mapping
audit contains two groups and five IDs at one shared-evidence invocation.

| Command | Result |
| --- | --- |
| `.venv/bin/python -B scripts/recorded_control.py prepare --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS: four original source pairs and pinned reference integrity. |
| `.venv/bin/python -B /private/tmp/task04_preflight_save.py /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01` | PASS: subscription-only preflight, included usage available, no credits or credential overrides; local Claude account cache reports extra usage disabled. No settings changed; actual expenditure remains unknown. |
| `.venv/bin/python -B scripts/continue_recorded_control.py --validate-only --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --prior-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-control01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS: 12 exact saved requests/responses replayed with regenerated input hashes; failed-checker boundary matched; zero new model launches. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_control_continuation.py tests/unit/test_recorded_control.py` | PASS: 31 tests. Covers reuse versus new dispatch, changed-input/request rejection, cap exhaustion, failed-launch counting, tampered accounting evidence and source-bound duplicate grid pages. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0 after the page-verifier correction: 641 unit tests and 464 subtests; 23 qv3 regressions; unset/tampered references fail as expected; product/POC metadata 0 changed entries; 199 artifacts and 32 originals unchanged. Log `/private/tmp/marketsrecon-task04-continuation-final-acceptance.log`. The earlier 636-test run also passed. |
| `.venv/bin/python -B scripts/continue_recorded_control.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --prior-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-control01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS, exit 0: completed all approved applicable stages, 37 new actual launches, 12 reused responses. Private `execution.log`. |
| `.venv/bin/python -B scripts/recorded_control.py replay --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | FAIL, exit 1 at invocation 40: process-local shared-evidence IDs differ. No model calls. Preserved private `replay/` and `replay.log`. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_control_evidence_replay.py` | PASS: 10 tests, including real recorded/parser equality, equivalent kept/dropped outcomes, multiple batches, non-ID drift and filtered/cross-group verdict rejection. |
| `.venv/bin/python -B scripts/replay_recorded_control.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc --replay-name replay-02` | PASS, exit 0: 49 recorded responses consumed, one verified shared-evidence ID mapping, zero model calls. Private `replay-02.log`. |
| `.venv/bin/python -B scripts/check_recorded_control.py --accounting-only --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS: original 13 + new 37 = 50 actual launches, 12 reused responses, both journals reconciled, every original link/hash verified. Private `continuation-accounting.json`. |
| `.venv/bin/python -B scripts/check_recorded_control.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc --replay-name replay-02` | FAIL, exit 1 on critical screening: Tikehau case and historical AI merge difference. Replay comparison PASS (27 files / 49 attempts), grid page/view screen 42/42, historical merge screen 11/12, State Street date PASS, POC metadata 0 changes. Private `acceptance-report.json` and `acceptance.log`. |
| `.venv/bin/python -B /private/tmp/task04_review_findings.py /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01` | PASS for verifying/reporting findings, not baseline acceptance: lead rechecked independent source-review findings against final rows, checker artifacts and audits. Private `source-review-findings.json`. |
| `.venv/bin/python -B /private/tmp/task04_complete_continuation_audit.py /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01` | PASS: reference/input hashes and original frozen harness verified; POC metadata unchanged; final output hashes and replay/checker harness snapshots saved. Private `control-outcome.json` explicitly says INCOMPLETE. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | Final PASS, exit 0 after replay-adapter integration: 651 unit tests, 464 subtests, 23 positive regressions; both negative gates behave correctly; product/POC metadata 0 changes; 199 artifacts and 32 originals unchanged. Log `/private/tmp/marketsrecon-task04-completed-run-acceptance.log`. |
| `git diff --check` and integrated diff review | PASS: task-only harnesses, synthetic tests and public documentation; no private artifacts, core engine changes or unrelated files. |

### Final findings and next work

- **Unresolved safeguard:** a retained Neuberger Global IG Credit grid passage
  has an `asset_match=unclear` checker qualification. Same-view duplicate merging
  retains that passage but presents the final row as decisive with no review
  flag and omits the qualification. Structural grid checks alone do not pass
  this semantic review requirement.
- **Required Tikehau case fails:** fresh extraction produced Duration U and
  Long-Dated Bonds U, rather than Duration / Duration - Long. They remain
  separate, with no Tikehau near-leaf audit entry; the long-bond inference has
  no final locator or review flag. Do not remap a locked label or invent a
  judgment to reproduce historical output.
- **Reported source-supported difference:** the historical AI merge is absent.
  The Equity AI row preserves its Communication Services scope qualification
  and review flag; the distinct AAO passage is retained in US Large Cap
  evidence. Both original scopes were reviewed; forcing an AI merge would not
  establish equivalence. This is explicitly reported under the agreed case.

Independent read-only review confirmed final artifacts, the private review-map
hash, 27-file/49-attempt replay equality, the five-ID bijection, usage separation
and cumulative accounting. The lead checked these findings before recording
them. This approves committing the implementation and truthful incomplete-task
evidence, not a completed baseline. The original worktree and task branch are
used; no delegate writing worktree, push, publication or deployment occurred.

### Task 05 disposition - 2026-10-28

[Task 05](05-recorded-control-findings.md) corrected deterministic qualification
loss and passed its unit/qv3, source-reassembly and independent-review gates.
The saved artifacts above remain unchanged: they still document the original
failure. A fresh temporary reassembly reused 40 exact saved source responses
and preserved all 113 source calls/evidence/confidence; Global IG Credit now
carries its retained `asset_match=unclear` reason and review flag. The check
stopped before invocation 41: the scope request itself matches, but its full
assembled-input CSV hash changes. No downstream verdict was reused or corrected
reconciled baseline/digest/firm page issued. See Task 05 for exact commands.

Tikehau remains a named blocker. Fresh Duration and Long-Dated Bonds have no
edge under the existing token-based near-leaf rules and no saved Tikehau
near-leaf verdict. The long-rate quote is on original PDF physical p.5; column
interleaving prevents the current whole-page locator match. Missing original
page citations receive no not-found note, and the current inferred/Medium and
page-check policies do not themselves require review. Source support does not
decide whether the two claims are one allocation claim. The required reviewed
merge/locator outcome remains unmet; no label, policy or critical case was
changed to obtain a pass. Distinct Neuberger AI scopes remain reported.

Next recommended task: [06 - Resolve the Tikehau control decision](06-tikehau-control-decision.md).
It is blocked pending explicit interpretation/remediation and downstream
authorization decisions. Task 04 and M1 remain INCOMPLETE; no automatic model rerun.

### Task 06 disposition and completion - 2026-10-28

The user decided [Task 06](06-tikehau-control-decision.md)'s gates and
authorized at most 15 subscription launches. Two separate policy commits
followed: a column-ordered page-check fallback and a `Fixed Income - Duration`
same-source sibling near-leaf lane. No prompt, taxonomy, model, confidence or
review-flag policy changed.

The corrected control reused 40 source and 2 downstream responses under exact
request rules and made 7 live launches. A fresh `replay-01` reproduced all
27 files and 49 attempts with zero model calls. The critical screen passed
with no findings:

- **Grid:** 42/42 grid endpoints keep current stances and PDF provenance.
- **Historical merges:** 11 match; the AI case is a verified reviewed scope
  difference with both scopes preserved and no forced merge.
- **Global IG:** Global IG Credit keeps its qualification and review flag.
- **State Street:** the date is `06/10/2026`.
- **Tikehau:** one reviewed Duration U row from a recorded `same_claim`
  verdict, with the stated and inferred long-rate passages both located on
  original PDF p.5.

Unit and qv3 gates passed with unchanged POC/reference hashes, and the review
findings were resolved. Task 04's acceptance and the M1 recorded-baseline gate
are complete. The earlier controls and their failure records above are
unchanged.
