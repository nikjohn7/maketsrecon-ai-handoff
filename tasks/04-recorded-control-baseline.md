# Task 04 - Establish a recorded control baseline

Status: INCOMPLETE - authorized control stopped at first checker on 2026-10-28.
The approved single run was attempted; no replacement run is authorized.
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

### Remaining mandatory gates and next work

Critical fresh-result cases, completed checker/judgment/summary recordings,
full downstream replay, and independent approval of a completed baseline
cannot run against this partial control. They are NOT passed or waived.
Task 04 and the remaining M1 baseline gate stay incomplete.

Next recommended work: obtain explicit authorization for a fresh bounded
Task 04 control in a new private directory after review of the CLI fix.
Preserve this attempt and its source-bound findings. Do not rerun automatically,
invent missing verdicts, or treat partial parser replay as downstream replay.
