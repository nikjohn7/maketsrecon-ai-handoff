# Task 14 - Apply the client's rules and compare on six documents

Status: FIRST POLICY SELECTED - 2026-11-27. Review flag replay verified
for the 105-source run.
Milestone: preparation for the 105-source run.

**Working rule:**
- Change only what the rules below need.
- Edit or replace the conflicting text and examples. Do not add sections,
  options, code or tuning for individual rows.
- If something is unclear, or the launch limit would be exceeded, stop and
  ask.

## Goal

1. Change the extraction and checker prompts to the client's rules.
2. Confirm on six qv3 documents that the results match Kyle's decisions
   without losing good calls.

## Decisions (user, 2026-11-19)

**D1–D4.** Kyle's feedback is the client's final decision. His "master
rules" are in the cell comment on V1 of
`pre-build/output-client.xlsx PC version.xlsx`. His per-row "Final Decision"
column holds the row decisions. Both replace the current conventions where
they differ. The rules:

a. **Relative preference** alone establishes no O/U. When the source supports
   a neutral or effectively neutral broader stance, record `N` on the leaf and
   describe the relative tilt in the reasoning. The following cases can still
   support directional calls.
   - An absolute view backs the preference. Example: preferring credit risk
     to duration risk, together with a stated view that long-term rates are
     too low, gives Duration `U`.
   - Explicit portfolio actions (bought, added, exited, rotated holdings)
     remain calls.
   - On quality-tier leaves (High/Low Quality Issuers), the relative
     preference is the call.

   Confirm the view code with the user if a relative-only case has no neutral
   broader context, no applicable exception and no client Final Decision.
b. **Scenarios without an adopted stance** give `UNCERTAIN`. This includes
   two-sided scenarios, hypothetical views and a stance the author would
   take only if a trigger occurs. A stated neutral, including explicit
   non-conviction, gives `N`. Rules a and c specify the other `N` cases.
c. **Observation, forecast or market structure** is not a call. Where the old
   rules made a call from one, record `UNCERTAIN`. A house statement that an
   asset is at or near its target, or has limited upside, gives `N`. A
   forecast may back a stated preference (rule a).
d. **A weak hedge** ("may", "could", "could potentially") gives no O/U on its
   own. A governing heading that states conviction (for example "Asset class
   convictions") can supply the stance.
e. **Map to the leaf the statement applies to.**
   - A section, geography or instrument qualifier selects the qualified leaf
     when one exists. Examples: "financing" or "senior debt" goes to a debt
     leaf such as `Infra Debt`; US Treasuries go to a US leaf.
   - A within-sector preference stays in that sector.
   - The most granular explicit rating wins.
f. **The reasoning** states the evidence's scope and conditions and never goes
   beyond them.
g. **Stance hierarchy.** Use the printed grid, score or stated stance first,
   then explicit favour/prefer, then inferred commentary. When the evidence
   establishes a current stance, retain its direction and reflect any risk
   or implementation caveat in the reasoning and its description of
   conviction. Apply rule b when the author would adopt the stance only if
   a trigger occurs.

## Do

1. **One policy commit, prompts only.**
   - Edit `conventions.md`, `brain.md`, `analyze_chunk.md` and
     `check_candidates.md`. Edit `arbitrate_conflict.md` only if it
     contradicts the rules.
   - Replace these specifically:
     - "Explicit cross-market rankings cut both ways";
     - "A two-sided path nets to N", the ECB example, and the checker's N
       definition;
     - the forecast and implied-call rules and examples. Stop asking for
       `forecast_delta`; leave its code alone.
   - Bump versions in `prompts/REGISTRY.md`.
   - Update `CURRENT_ASSET_HASHES.json` with `scripts/check_seed_assets.py`.
2. **Live comparison (authorised 2026-11-19).**
   - Run the new prompts once on the exact qv3 Markdown+PDF copies of six
     documents, read in place from the POC:
     - NB Asset Allocation Outlook;
     - MetLife Relative Value & TAA;
     - Amova GISC Outlook;
     - State Street EM debt outlook;
     - Tikehau CIO Outlook 2027;
     - BlackRock Equity Market Outlook.
   - Working copies and records go in `../private-controls/task14/<date>/`.
   - During the plan-only pass, freeze the six-source list and each pair's
     Markdown and PDF SHA-256 values. Verify them against the qv3 pins and
     keep the list and hashes with the completed private run records.
   - Use the saved qv3 rows as the baseline; do not re-run the old prompts.
   - Leave checker context off by omitting `--checker-context`. All three qv3
     split manifests record `checker context: off` (see `FIXTURE_INVENTORY.md`
     §1). Verify the effective setting in the plan-only pass and record it in
     the private report. A checker-context A/B requires separate authorisation.
   - Limits:
     - at most 100 model launches, including repairs, with at most two
       repairs per logical call;
     - the Task 04 model matrix, except extraction uses `codex/gpt-6.2-sol/high`
       (the pipeline default from 2026-11-19);
     - subscription-authenticated CLIs only, after a fresh billing preflight;
       no paid API or account changes;
     - a plan-only pass first;
     - record every attempt;
     - a no-model replay afterwards.
3. **Private report.**
   - Each of Kyle's Final Decisions on these documents: matched or not, with
     the source-checked explanation for each miss and which causes the
     available evidence supports. Flag any cause that cannot be determined.
   - Record the effective model settings and material differences from qv3.
     The extraction model changes from `codex/gpt-6.1-sol/high` to
     `codex/gpt-6.2-sol/high`, the comparison uses six documents from the
     original 15-document batch, and the current engine includes later page
     checking and reconciliation changes (see Task 06). Interpret the results
     as a behavioural comparison subject to those differences and model
     variability. The saved rows cannot isolate the effect of the new prompts.
   - Every qv3 stated call missing from the new run, with a source-checked
     reason.
   - `UNCERTAIN` count and review-flag rate, before and after.
   - Launches, usage and duration.
4. **Output guide.** Check the view rules against Task 12's guide requirements
   before editing prompts. Before merging, if Task 12 has landed, check the
   integrated `docs/OUTPUT_GUIDE.md` and delivery PDF against the adopted
   policy and refresh both as needed in a separate documentation commit.
   Recheck if the other branch merges after review.

## Do not

- Change code, scoring, thresholds or the taxonomy.
- Tune wording to particular rows.
- Run any other documents.

## Done when

- Kyle's Final Decisions on these documents are reproduced, or each miss is
  explained.
- These calls are unchanged: NB TIPS `N` (qv3 row 51), MetLife agency MBS `N`
  (108), MetLife private equity `N` (111), Tikehau Duration `U` (194), Amova
  Quality `UNCERTAIN` (149).
- No stated call is lost without a source-checked reason.
- Check the extraction and checker guidance with a generic pair. A house that
  would overweight only after a trigger gives `UNCERTAIN`. A house that is
  already overweight and flags a downside scenario keeps `O` and records
  the risk in the reasoning.
- The forecast-only qv3 rows (101, 113, 114, 133–141) are now `UNCERTAIN`, or
  not emitted, as rule c predicts.
- Unit and qv3 gates pass.
- The completed run records include the verified source list and input hashes.
- The adopted view definitions agree across the prompts and the guide, or
  the guide requirements in Task 12 if it has yet to land.
- Independent review passes.
- The user approves the result before the 105 run.
- `STATE.md` and this brief are updated.

## Completion evidence

The policy commit is `b351976`. It changes the extraction examples,
conventions, extraction prompt, checker and conflict arbiter. The versions
and current asset hashes were refreshed. The integrated policy diff
passed independent review. The generic trigger-only case reached review
as `UNCERTAIN`. The existing overweight stayed `O` with its downside
caveat in the reasoning. The Task 12 guide requirements agree with the
adopted definitions. The integrated guide and PDF check remains a merge
step if Task 12 lands.

The user confirmed on 2026-11-20 that the other run had finished and
approved the boundary through reconciled export. The plan-only pass
verified six document pairs against all 12 qv3 working-copy pins, 49
analysis chunks and checker context off. The billing preflight verified
subscription execution. The live run took 1 hour, 2 minutes and 46
seconds and used 62 launches with no repairs. All 62 attempts reported
usage. Actual expenditure is unknown. The private records, pinned source
list, input hashes and reviewed report are under
`../private-controls/task14/2026-11-19/`, relative to the main product
directory. The live run followed the previous day's frozen plan.

The five protected calls and 12 forecast controls passed. Of 27 client
decisions, 15 matched on the original leaf and six matched after scoped
mapping or correction of the misclassification. The report explains
the six misses and all 16 original stated rows without an exact
source, leaf and view match. Ten of those 16 retain the same direction
on a source-supported replacement leaf. The baseline had 135 results,
5 `UNCERTAIN` and 27 flagged for review (20.0%). The new run had 141
results, 37 `UNCERTAIN` and 69 flagged (48.9%). The comparison uses
different extraction models, engine versions and sample scope.

| Command or check | Result |
| --- | --- |
| `uv --no-cache venv --seed --python /Users/nikhil/.local/share/uv/python/cpython-3.11-macos-aarch64-none/bin/python3.11 .venv` | Created the isolated environment with the requested interpreter after the session hook blocked the direct `venv` invocation. |
| `.venv/bin/python -m pip install -e '.[dev]'` | Installed the editable package and development dependencies in the worktree environment. |
| `.venv/bin/python -B scripts/check_seed_assets.py` | All 15 installed assets matched the pins. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q` | 1,031 tests and 584 subtests passed. |
| `MR_POC_ROOT=../../poc .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/regression` | 24 checks passed. Verified 199 saved artifacts and 32 original inputs. |
| `.venv/bin/python -B -m marketsrecon.run --sources /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-19/sources.csv --run-id task14 --out-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-19/plan --ingest-only` | Six pinned pairs and 49 chunks ingested with zero launches. The plan-only request capture verified the matrix and checker context. |
| `.venv/bin/python -B -u /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-19/operator.py live` | 62 launches, 62 successful parser replays, six sources, 141 validated results, 122 typed failures. Reconciled CSV and XLSX twins verified. |
| `.venv/bin/python -B -u /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-19/operator.py replay` | Matched 62 attempts and 21 artifacts with zero model launches. The four XLSX files matched cell values and types in a read-only follow-up. The authoritative content hashes matched. |
| `.venv/bin/python -B /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-19/review-ledger.py` | Verified workbook alignment and frozen input hashes and prepared the private 27-decision comparison. |
| `git diff --check` and `git diff --cached --check` | Passed. |

Independent review covered the prompts, run and replay, source-based
dispositions and report. Findings were resolved. The user will update
`STATE.md` and `PRODUCT_PLAN.md` at merge.

## Task 14b - follow-up comparison

The user approved one six-source rerun on 2026-11-27 after the plan-only
pass. The authorization covers the pinned inputs, the existing model
settings and checker context off, and ends at reconciled export. The
runner allows at most 70 launches and two repairs per logical request.
The policy under test is commit `4468ec0`.

The comparison protects the 21 matched decisions, five fixed anchors
and 12 forecast controls from the first run, as well as the four
specified uncertain calls. The recovery gate requires at least four
of five targeted decisions to match and roughly 20 or fewer uncertain
results. Record all six decision outcomes, explained stated differences,
uncertain dispositions, review flags, launches and checks in the
completion evidence. Stop and report if a gate fails.

**Outcome (2026-11-27): acceptance failed.** The one approved rerun
completed within the limit, and the lower uncertain count met the volume
target. Two of five required recoveries passed. The sixth diagnostic
decision also recovered. Five of 21 prior decisions regressed, with one
additional exact-leaf change that preserves the assessment at a
source-supported scope. Three of 12 forecast controls failed. Three of five
protected anchors matched exactly and a fourth held in substance. Two of
four specified uncertain decisions held in substance.

| Measure | First comparison | Task 14b |
| --- | ---: | ---: |
| Reconciled rows | 141 | 125 |
| Uncertain rows | 37 | 11 |
| Review flags | 69 (48.9%) | 48 (38.4%) |
| Model launches | 62 | 61 |
| Repairs | 0 | 0 |

Of the 37 former uncertain rows, nine stayed uncertain and two recovered a
supported view. Five changed to unsupported directions and 21 ceased to
appear as standalone propositions. Two additional rows entered the uncertain
set. Of the 90 first-run stated rows, 83 kept the same source, leaf and view.
The private audit covers all 90 and explains the seven scope or view changes.

The six edited runtime prompts were 8.2% shorter. Independent review found
and resolved wording issues in the prompts and final report. Both runs used
the same six pinned source pairs, 12 input hashes, engine code, model
settings, 49 extraction chunks, and checker context off. The private report,
exact-source crosswalk and replay artifacts are under
`../private-controls/task14/2026-11-27-v2/` relative to the product directory.

| Command or check | Result |
| --- | --- |
| `.venv/bin/python -B scripts/check_seed_assets.py` | All 15 assets checked. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q` | 1,031 tests and 584 subtests passed. |
| `MR_POC_ROOT=../../poc .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/regression` | All 24 qv3 checks passed. |
| `.venv/bin/python -B -m marketsrecon.run --sources /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-27-v2/sources.csv --run-id task14 --out-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-27-v2/plan --ingest-only` | Confirmed 49 chunks and all 12 source pins. The separate plan-only request capture recorded the first-request hash and confirmed dispatch 71 blocks. Zero model launches. |
| `.venv/bin/python -B -u /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-27-v2/operator.py live` | Fresh subscription billing preflight passed. Reconciled export completed with 61 successful attempts, 129 typed failure records, zero repairs, and reported usage for all 61. Wall duration 54m 54s. Actual expenditure is unknown. |
| `.venv/bin/python -B -u /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-27-v2/operator.py replay` | 61 saved attempts and 21 artifacts matched with zero launches. A read-only follow-up confirmed four workbook cell-type and value comparisons and the authoritative content hash. |
| `.venv/bin/python -B /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task14/2026-11-27-v2/compare.py` | Both result files matched the six source identities and hashes. The private report and audit accounted for the comparison outcomes. |
| `git diff --check` | Passed. |

Task 14b stopped at this result under the one-pass instruction. The trial
evidence stays on the Task 14 branch.

## First policy selected for the 105-source run (2026-11-27)

The user selected `b351976`. Revert `d95470b` restores its prompts and
keeps the 14b evidence in `6520a32`. The 14b trial recovered two of five
required decisions, introduced five unsupported directional calls,
changed protected row 194, and dropped two required UNCERTAIN rows.

The first policy still has unresolved baseline rows 32, 37, 103, 147,
167 and 226. Rows 147, 167 and 226 remain unresolved with the corresponding
results unflagged under the updated review rule.

Commit `6bdd2b2` makes `uncertain_view` informational. An unclear
`forward_looking` answer on UNCERTAIN no longer contributes
`checker_unclear`. Checker doubt about direction or scope still flags
these rows. Independent review checked the implementation and archive
compatibility. Merge `65eef5a` retains both prompt registry histories
and refreshes the asset hashes.

| No-model replay | Before | After |
| --- | ---: | ---: |
| First comparison, all rows | 69/141 (48.9%) | 35/141 (24.8%) |
| First comparison, UNCERTAIN | 37/37 | 3/37 |
| Corrected control, all rows | 17/101 | 16/101 |

The first comparison consumed all 62 saved responses and checked 21
artifacts. Two reconciliation attempts named the updated source CSV.
One request included the updated informational note. The replay
verified those differences and kept the recorded judgments. First
comparison data ordinals 32, 79 and 94 remain flagged for direction or
scope doubt. The private audit lists all 34 cleared data ordinals.
Views, confidence, bands and the number of results stayed the same.

The corrected replay matched all 42 historical upstream requests
against their original prompts. The sole re-pinned flag is one
UNCERTAIN row whose checker passed direction and scope. Its source
data ordinal is 89 and reconciled data ordinal is 77, both one-based.
Five CSV and three XLSX cells for that row changed from `review` to
`none`. All 99 failures, 12 merge decisions and nine projections
passed. The qv3 reference pins were retained.

| Command from the Task 14 worktree | Result |
| --- | --- |
| `.venv/bin/python -B -u ../../private-controls/task14/2026-11-27-review-policy/replay-review-policy.py ../../private-controls/task14/2026-11-27-review-policy --verify-existing` | First comparison replay audit passed. |
| `.venv/bin/python -B -u ../../private-controls/task14/2026-11-27-review-policy/replay-corrected-control.py` | Strict historical gate and updated-code comparison passed. |
| `MR_POC_ROOT=../../poc .venv/bin/python -B -m pytest -p no:cacheprovider -q` | 1,027 tests and 584 subtests passed with Chromium allowed to launch for the two local HTML tests. |
| `MR_POC_ROOT=../../poc .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/regression` | All 24 checks passed. Verified 199 saved artifacts and 32 original inputs. |
| `.venv/bin/python -B scripts/check_seed_assets.py` | All 15 asset hashes passed. |

Zero model launches. The report and replay evidence are under
`../private-controls/task14/2026-11-27-review-policy/`, relative to the
main product directory.

## Review fix: senior debt scope (2026-11-28)

Review found that the `conventions.md` example could send corporate
senior debt to `Infra Debt`. The prompt had shortened rule e's "a debt
leaf such as `Infra Debt`" example into a direct mapping. It now selects
that leaf for infrastructure financing, including senior debt that
finances infrastructure. The `brain.md` example was already scoped.

This changes one rule in the selected `b351976` prompts. The live
comparison and saved replays used the earlier wording. The new wording
has not been run live, and those results do not measure its effect.

## Authoritative replay follow-up (2026-11-30)

The corrected-control checker verifies prompt templates and template variables
from the original attempts and enforces the flag change pinned above. The
same upstream check runs during summary-control planning.

| Command from the product checkout | Result |
| --- | --- |
| `.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | Passed independent replay with zero model calls. Checked 42 requests, 19 legacy upstream files and nine projections. The three retained citations and the single flag change across five CSV and three XLSX cells matched. The contract validates 101 results and 99 failures. The corrected control and POC were unchanged. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | All 24 regression checks and both negative reference gates passed. The harness reported two Chromium HTML tests blocked by the sandbox. |
| `env -u MR_POC_ROOT .venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short tests/unit` | 1,061 tests and 588 subtests passed with Chromium allowed to launch. |
| `.venv/bin/python -B scripts/check_summary_control.py plan --prior-root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261130-summary-plan-check` | Passed. Matched 42 upstream attempts and 19 legacy files, planned four digests and three firm pages, and made zero model calls. The corrected control and POC were unchanged. |
