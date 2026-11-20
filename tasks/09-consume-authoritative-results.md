# Task 09 - Exports and summaries consume authoritative results

Status: COMPLETE - 2026-11-20. Live replay passed and the user directed closeout after the firm-page length comparison.
Milestone: M2 (authoritative results), step 3 of 4.

## Objective

Exports, digests and firm pages read only the authoritative results file.
None of them can pick a winner, recompute a review flag or resolve a conflict.
Remove the legacy second decision paths.

## Dependencies

- Task 08 complete: the results file is produced and validated, and the CSV
  projections are proven equal.

## Recorded decisions - 2026-10-29

- **Delete the legacy decision paths:**
  - `summarize.reconcile_firm_calls` and its winner rules;
  - the `crosscheck` / `agent_verdict` input and loader in `summarize.py`;
  - the unused export functions `recompute_review_flags` and
    `resolve_shared_keys`.
  Their removal is a separate refactor commit. Measured before this
  decision: on qv3 (225 rows) and the corrected control (101 rows) these
  functions change nothing, and every firm-call key is single.
- **Summary validation runs are authorized,** bounded as follows:
  - Scope: only the changed digest and firm-page requests on the corrected
    control's four approved documents (at most 4 digests and 3 firm pages).
  - Limit: at most 10 actual launches, including repairs, with at most two
    repairs per logical call.
  - Settings: the Task 04 model matrix (digest `claude/claude-sonnet-5-5/medium`,
    firm pages `claude/claude-sonnet-5-5/high`).
  - Billing: subscription-authenticated CLIs only, with a fresh billing
    preflight. No paid API, credits or account changes.
  - Procedure: a plan-only pass first, then reuse of byte-identical requests,
    and a no-model replay afterwards.
  - Location: a fresh private sibling root under `private-controls/task04/`.
    Earlier controls stay unchanged.
- **Review organization (provisional).** By firm, pending client
  confirmation. Firm pages group results by firm either way. Any other
  review ordering waits for the confirmed answer.
- **Consumer-only field swaps (confirmed 2026-10-31).** The user explicitly
  left export and summary readers in contract section 6 for this task. Replace
  `summarize._date_key`'s cell parsing with document `date_iso`, and near-leaf
  export annotation/note readers with structured review reasons. Task 08
  completed the producer path and retained the saved-CSV compatibility boundary.

## Scope

1. **Export.** Client CSV/XLSX and the failures files are built from the
   results file.
   Task 08 already publishes validated output/failure/audit projections and
   client twins in `reconciled/`; this task changes consumer entrypoints to
   load that results file directly, without re-reading source intermediates.
2. **Digests.** Each digest receives the authoritative results whose lineage
   includes that document's passages, instead of the per-document run output.
3. **Firm pages.** Firm pages receive each firm's results directly. An
   unresolved result keeps all its views and is shown as unresolved. Each
   page records the results-file version it was generated from, so a later
   change can mark it stale.
4. **Removals.** Delete the legacy paths above, along with their tests and
   documentation references, in a separate refactor commit.

## Boundaries and decisions to ask about

- On 2026-11-19 the user approved narrow digest and firm-page prompt edits.
  Native documents and rolling memory remain theme inputs. Stances, review
  status and resolution come from the authoritative results file.
- On 2026-11-20 the user accepted two narrative attribution errors as
  run-to-run variation in model-written summaries. The allocation calls
  matched the authoritative results.
- In the same closeout, the user separately directed that the three
  remaining launches stay unused and that Task 09 be finished after
  comparing the saved firm-page lengths with Task 04 and recording whether
  the overrun already existed. The user directed that no further prompt
  edits be made.
- If the digest or firm-page prompt text must change to describe the new
  input, stop and ask. That is a prompt change, which needs its own approval
  and its own commit.
- If the changed requests would need more than the authorized 10 launches,
  stop before launching and ask.

## Acceptance checks

- Corrected-control client CSV/XLSX produced from the authoritative results
  file are logically identical to today's, or each difference is explicitly
  reviewed and approved.
- qv3 remains a compatibility comparison against saved outputs through the
  existing deterministic regression path. It has no complete contract file:
  candidates and checker verdicts were not saved. Do not reconstruct those
  fields or claim that qv3 exports consume an authoritative results file.
- No remaining code path re-selects a winner or recomputes a review flag
  outside reconciliation. A test enforces this, for example by asserting that
  consumers use only results-file fields.
- Regenerated digests and firm pages stay within the launch cap. A no-model
  replay reproduces them. Content review confirms that firm pages show the
  same final calls as the export, including the Tikehau Duration row and the
  Neuberger AI scope difference.
- The unit and qv3 gates pass, the POC and private references are unchanged,
  and independent review passes.

## Excluded

Analyst decisions, dashboard work, prompt changes without approval, the API
adapter, and any other model runs.

## Completion evidence

Offline acceptance passed on 2026-11-19 before the live summary run.

| Exact command | Result |
| --- | --- |
| `uv venv --seed --no-python-downloads --python /Users/nikhil/.local/share/uv/python/cpython-3.11-macos-aarch64-none/bin/python3.11 .venv` | Created the worktree environment with CPython 3.11.15. The Python pre-tool hook rejected the direct bootstrap command before the environment existed. |
| `.venv/bin/python -m pip install -e '.[dev]'` and `.venv/bin/python -m pip check` | PASS. The install required sandbox escalation for PyPI resolution. |
| `.venv/bin/python -B scripts/check_summary_control.py plan --prior-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261119-task09-summaries-v3` | PASS. Replayed 42 upstream attempts and matched 19 saved files, including all corrected-control client CSV and XLSX twins. Nine contract projections match. The file contains 101 results, 99 failures and 30 client failure rows. The plan has four digest and three firm-page requests with zero identical historical requests. No launches. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS. 1,013 unit tests and 584 subtests, 24 qv3 tests, expected failures for missing and altered references, zero tree changes during the gate, and 199 pinned artifacts plus 32 original documents verified. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_summarize.py tests/unit/test_stage_recording.py` | PASS. 51 tests, including unresolved rendering, rejection of mismatched source bytes and Markdown repair. |
| `.venv/bin/python -B scripts/check_seed_assets.py` and `git diff --check` | PASS. Only the approved summary prompts and the prompt registry have updated asset hashes. |

Independent review identified incomplete unresolved rendering, source-version
binding, subscription billing evidence, Markdown repair and the full historical
replay boundary. The lead verified the findings and addressed them. The final
plan verifies both source hashes for paired Markdown inputs and supplies the
captured Markdown to the digest. This preserves selective PDF reading. A fake
runner exercised ten launches including three repairs, rejected the eleventh
and replayed the seven generated pages. The Task 08 full historical replay
matched 49 attempts and 27 legacy files before the migration. The current
corrected-control gate compares the unchanged 42 upstream requests and their
19 files. The seven historical summary responses are verified and offered for
exact reuse by the Task 09 harness.

The plan supplies all 101 results to the firm pages. It includes Tikehau's
reviewed Duration U result with two p.5 passages and Neuberger's separate
reviewed AI and US Large Cap scopes.
The final private plan is at `/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261119-task09-summaries-v3`. The earlier
`20261119-task09-summaries` and `20261119-task09-summaries-v2` directories are
earlier dry runs. Neither contains live launches.

### Live validation on 2026-11-20

The user confirmed there was no competing model run before live dispatch.
The fresh preflight verified subscription authentication with extra usage
disabled.

| Exact command | Result |
| --- | --- |
| `.venv/bin/python -B scripts/check_summary_control.py run --prior-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261119-task09-summaries-v3` | PASS for execution and replay. Four digest and three firm-page launches, zero repairs or reuses, seven recorded responses replayed without model calls. Digests, firm pages, version sidecars and the Word binder matched. The corrected control and POC were unchanged. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS on rerun. 1,013 unit tests, 584 subtests and 24 qv3 tests passed. Both negative gates failed as expected. No worktree or POC metadata changes occurred during the gate. The 199 pinned artifacts and 32 original documents matched. |
| `wc -w /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01/live/firm-pages/*.md /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261119-task09-summaries-v3/live/firm-pages/*.md` | All six pages exceed the roughly 500–800 word target. See the per-firm comparison below. |

Lead and independent read-only reviews found that all 101 firm-page input
calls match the export, including views and review flags. All four digest
stance sets match their document lineage. All three page sidecars match the
page bytes and results version. Tikehau's page presents a single underweight
Duration stance grounded in both p.5 passages. Neuberger keeps the reviewed
AI preference within Communication Services and the US Large Cap overweight
as a separate call. All 11 State Street sector directions match the export.
This control has no unresolved calls. The synthetic tests cover their
rendering.

### Known limitations of model-written summaries

Two attribution errors originated in Task 09 digests and carried into the
firm pages. The allocation calls match the export. On 2026-11-20 the user
accepted those attribution differences as run-to-run variation.

- Neuberger's Asset Allocation Outlook places the committee's concern on
  the broad global and emerging-equity allocations moving to neutral
  alongside its continued US Large Cap overweight and AI conviction.
  The Task 09 page links the concern to the two retained narrower
  overweights. The earlier Task 04 corrected control correctly says
  “the neutral stance sits uneasily beside the continued overweight”
  (`private-controls/task04/20261028-corrected01/live/firm-pages/neuberger-berman.md:27`).
- State Street describes rising capital intensity and higher rates as
  pressures on AI infrastructure valuations. The Task 09 page says higher
  rates caused capital intensity to rise. The earlier Task 04 corrected
  control correctly says “Higher rates and rising capital intensity have
  caused a valuation reset”
  (`private-controls/task04/20261028-corrected01/live/firm-pages/state-street-investment-management.md:17`).

### Firm-page length at closeout

All three Task 09 firm pages remain above the prompt's roughly 500–800 word
target. All three Task 04 pages already exceeded the target. Counts use
`wc -w` on the saved Markdown.

| Firm | Task 04 words | Task 09 words | Change |
| --- | ---: | ---: | ---: |
| Neuberger Berman | 999 | 1,024 | +25 |
| State Street Investment Management | 940 | 926 | −14 |
| Tikehau Capital | 1,060 | 1,069 | +9 |

The comparison requested for closeout confirmed that the overrun predated
Task 09. The saved pages were retained with seven launches used and no
further prompt edits.

The live run and replay are preserved under `/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261119-task09-summaries-v3`.

### Pull request review verification on 2026-11-20

The review restored control coverage checks before binding, corrected the
exhausted Markdown repair diagnostic and restored the current-format pagecheck
CSV guidance. Summary generation now verifies the captured document version
and keeps separate digests when a stable source ID has multiple versions.
Independent review verified rejection of a missing declared run sidecar and
of a firm-page filename collision in the control.

| Exact command | Result |
| --- | --- |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS. 1,018 unit tests, 584 subtests, and 24 qv3 tests. Missing and altered references failed as expected. The gate verified 199 pinned artifacts and 32 original documents with zero tree changes. |
| `.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS. Matched 42 recorded upstream attempts, 19 legacy files and nine contract projections. The results contain 101 calls, 99 failures and 30 client failure rows. |
| `.venv/bin/python -B scripts/check_seed_assets.py` and `git diff --check` | PASS. Seed and current asset hashes match. |

A separate no-model replay used the Task 09 live journal with `ReplayRunner`
and `run_control_summaries` in a temporary directory. All four digests, three
firm pages, three version sidecars and the Word binder matched across seven
saved responses. The POC and both private control directories were unchanged.

### Prompt follow-up on 2026-11-20

**Offline preparation completed.** The user requested a hold before the
first live launch. Zero launches have been used.

The user approved edits to the digest and firm-page prompts, with registry
and current asset hashes in the same dedicated commit. The firm pages must
match the export's calls and contain 500–800 words by `wc -w`. An independent
reviewer checks each explanatory sentence against its source, including the
two attribution errors identified above. Unit, qv3 and replay checks apply.

The user approved one summary-only run at
`private-controls/task04/20261120-task09-summaries-v4`, capped at 10 launches
including repairs and using subscription authentication only. Live dispatch
requires the user's go-ahead before the first launch. Record any
failed acceptance check from this run without using more launches. One run
can show improvement for this control.

Commit `d43e769` reduced the digest prompt from 542 to 243 words and the
firm-page prompt from 540 to 264 words. The digest checks each relationship
in the native source. The firm page uses digest themes and retained source
quotes for explanations and applies the 500–800-word range to the full
Markdown. Independent prompt review led to explicit requirements to show
every final call and mark every unresolved call.

| Exact command | Result |
| --- | --- |
| `.venv/bin/python -B scripts/check_seed_assets.py` and `git diff --check` | PASS. Both new prompt hashes and the registry hash match. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS. 1,018 unit tests, 584 subtests and 24 qv3 tests. Missing and altered references failed as expected. Zero product or POC directory metadata changes during the final gate. The 199 pinned artifacts and 32 intake documents matched. |
| `.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS. Matched 42 upstream attempts, 19 legacy files and nine contract projections without model calls. The corrected control and POC were unchanged. |
| `.venv/bin/python -B scripts/check_summary_control.py plan --prior-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261120-task09-summaries-v4` | PASS. Four digest and three firm-page requests, with zero exact historical reuses and zero launches. All 101 planned firm-page input calls match the export by firm, leaf, view and review flag. |

Generated page lengths, rendered call coverage, independent sentence review
and replay of the new summary responses await the live run.
