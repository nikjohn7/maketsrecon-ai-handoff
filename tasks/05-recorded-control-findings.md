# Task 05 - Resolve recorded control findings

Status: COMPLETE - 2026-10-28. Required remediation checks and independent
review passed. The named Tikehau case was later resolved by Task 06, which
completed Task 04.
Milestone: M1 baseline remediation before the M2 results contract.

## Objective

Preserve checker qualifications when same-view candidates merge, and establish
the source-bound cause and disposition of the recorded Tikehau case. Use the
existing recorded responses first; do not rerun models to hide the findings.

## Dependencies

- Tasks 01-03 complete; Task 04's authorized pipeline and downstream replay
  completed, while its critical acceptance remains incomplete.
- Read Task 04, `STATE.md`, `REPLAY_COVERAGE.md` and the private
  `20261028-continuation01/source-review-findings.json` and `control-outcome.json`.
  Original sources and qv3 references remain read-only in the POC.
- No new model execution, paid usage, classification-policy change, publishing
  or deployment is authorized by this brief. The user's 2026-10-28 instruction
  authorizes implementing Task 05 within these boundaries.

## Scope

1. Reproduce qualification loss with synthetic candidates: a decisive primary
   and a same-view duplicate whose retained evidence has an unclear checker
   field. Trace assembly and later merge/export paths using the saved artifacts.
2. Fix deterministic propagation of unresolved qualifications into review flags
   and reviewer-visible reasons without changing taxonomy, prompts, model
   settings, confidence policy or reconciliation ownership. Preserve the
   relationship between retained evidence and its checker qualification.
3. Investigate why Tikehau's fresh Duration and Long-Dated Bonds claims remain
   separate and why the inferred claim has no final locator or review flag.
   Separate a deterministic evidence/review defect from a classification or
   interpretation decision. Do not rename a locked label, invent a near-leaf
   verdict or force the historical Duration - Long result.
4. Reuse saved candidate/checker/judgment artifacts where their exact requests
   remain valid. Report any changed downstream request as a replay boundary;
   do not reuse a verdict for changed substantive inputs or launch a model.
5. Record source-supported differences, including the distinct Neuberger AI
   scopes, and any decision still required before Task 04 can pass. Any proposed
   policy change or further model control needs its own concrete authorization.

## Acceptance checks

- Synthetic tests demonstrate qualification preservation for retained evidence
  and no review flag invented for fully supported duplicates.
- Required unit and qv3 gates pass with unchanged POC/reference hashes; review
  the integrated diff independently and record exact commands/results.
- Source-bound replay or deterministic reassembly demonstrates the correction
  using saved artifacts, with explicit input/verdict validity boundaries.
- Tikehau findings have a traceable disposition or remain named blockers.
  Task 04 is not marked complete while required cases remain unresolved.
- Commit task-only changes on a separate branch, update state and both affected
  briefs, and recommend the next task. No private artifacts enter Git.

## Excluded

Production job recovery, API migration, full M2 contract redesign, automatic
model reruns, prompt/model/threshold tuning, remapping taxonomy labels and
waiving critical cases to obtain a green acceptance result.

## Completion evidence

Tasks 01-03 are COMPLETE in their briefs. Task 04's authorized pipeline and
49-response downstream replay are recorded at base commit `a773a39`; its
critical acceptance remains incomplete, as this dependency explicitly allows.
The lead read the required plan, state, inventories, replay coverage and both
private findings/outcome files before implementation. Work used the original
product worktree on `task/05-recorded-control-findings`. Two independent,
read-only delegates investigated sources and reviewed the integrated changes;
neither wrote files or created a worktree. No other existing worktree was changed.

### Correction and validity boundary

- Assembly had retained duplicate segments while discarding their individual
  validation results. It now carries each segment with its scored result,
  propagates the strongest retained review flag, and labels qualifications by
  source, chunk, locator and exact passage. Categorical unclear fields survive
  even with an empty/generic checker note. Rejected evidence contributes no
  qualification; fully supported duplicates introduce no review flag.
- Primary confidence/band/strength still describe the selected candidate.
  Confidence arithmetic, taxonomy, prompts, models, thresholds and existing
  inferred-call/page-check policies are unchanged. Reconciliation retains its
  existing ownership; export preserves the resulting flag and notes. The
  legacy Full Commentary parser recognizes retained-evidence notes so they
  cannot become verbatim evidence during fallback parsing.
- `scripts/check_control_findings.py` reassembles the original sources in
  external temporary storage. All 40 source-stage responses have exact
  requests/configuration, regenerated input-file hashes and parsed outputs;
  one existing bijective shared-evidence ID adapter is used. All 113 ordered
  source calls, evidence, locators and confidence values remain unchanged.
  Global IG Credit gains the retained `asset_match=unclear` qualification and
  review flag; two Tikehau duplicate rows gain informational checker notes
  without new flags. Client projection preserves the correction.
- The check stops before invocation 41 (`reconcile_scope`). Its generated
  request is identical (SHA-256
  `eb337602f47276ada038546a7f7e4f6149af865f95c4772e699a25f4dbc021f8`),
  but the recorded dependency `live/control/output.csv` has changed content.
  No downstream verdict is reused, and later near-leaf/digest/firm-page
  requests are not generated or claimed valid. This is source reassembly,
  not a corrected full downstream baseline. Original controls, recordings,
  summaries and the historical 27-file replay remain unchanged. Scratch is
  removed; no private artifact enters Git.

Private evidence root, read in place:
`/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01/`.
The source findings hash is checked against `control-outcome.json`; its
checker artifact hash is verified before replay. Source and qv3 hashes are
checked before/after, and POC/control directory metadata remains unchanged.

### Tikehau disposition and source differences

The following paths are relative to the private root above:

- `live/work/control/tikehau-capital-cio-outlook-2027-start-middle-or-end-of-the-cycle/candidates/chunk-0.json`:
  candidate 0 is inferred Long-Dated Bonds U; candidate 4 is stated Duration U.
  Both originally cite `char:0-8000`. Their extraction record is
  `live/model-records/attempt-d40c31223f1e4cd9b7696512ef3ec6c5-1.json`.
- `checker-verdicts.json` beside that candidate directory gives indices 0/4
  three passes, adequate strength and no qualification. Its model record is
  `live/model-records/attempt-d9b51a01044246388989bf8a22884456-1.json`.
  No Tikehau arbiter judgment exists: the views agree and the leaves differ.
- Existing near-leaf generation requires token overlap or containment.
  `{duration}` and `{long, dated, bonds}` meet neither lane; their shared
  category alone creates no edge. The lead reproduced zero Tikehau candidate
  pairs. No saved Tikehau near-leaf verdict exists to apply to a new cluster.
- `live/control/pagecheck-audit.csv` records Duration as `added`, p.5, and
  Long-Dated Bonds as `not_found`, with a blank before/after locator. The
  original Tikehau Markdown lines 79/89 and PDF physical p.5 support the
  respective long-rate and relative credit/duration passages. The lead
  independently verified that the long-rate quote matches p.5's left column
  but not the whole-page interleaved text. This is a deterministic locator
  limitation; no locator was guessed or PDF-reading provenance invented.
- The existing display code suppresses `char:` locators; page checking emits
  no not-found note without an originally cited page and never sets review
  flags. An inferred Medium call with a confirmed checker also does not force
  review under the current rubric. These explain the observed result; they
  do not satisfy the required reviewed-locator case. Whether the two claims
  are one allocation claim, their canonical leaf, any broader pairing rule,
  and changes to missing-locator/review handling remain explicit decisions.
  Task 04 and M1 remain INCOMPLETE until that case passes under authorized work.
- The distinct Neuberger scopes remain reported: Equity Markdown line 635
  concerns AI within Communication Services; AAO lines 141/238 concern
  targeted/AI-exposed emerging-market exposure and U.S. large caps. The
  retained AI qualification and the separate AAO passage must survive. No
  historical AI merge or locked label was forced.

### Commands and results

| Exact command | Result |
| --- | --- |
| `.venv/bin/python -B /private/tmp/task05_baseline_repro.py` | PASS, exit 0: five synthetic baseline tests reproduce six expected qualification failures against committed original assembly; the supported-duplicate control stays unflagged. Log `/private/tmp/marketsrecon-task05-baseline-repro.log`. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_control_findings.py tests/unit/test_assemble.py tests/unit/test_commentary.py tests/unit/test_confidence.py` | PASS: 189 tests, 40 subtests. Covers unclear/missing verdicts, empty notes, strongest flags, grouped PDF/Markdown, stated/implied resolution, rejected evidence, reconciliation/export, legacy parsing and replay drift rejection. |
| `.venv/bin/python -B scripts/check_control_findings.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-continuation01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | PASS, exit 0: 40 exact responses, 113 preserved source calls, qualification/client projection fixed, explicit invocation-41 dependency boundary, zero model launches; 0 changed POC/control entries; scratch removed. Log `/private/tmp/marketsrecon-task05-reassembly.log`. |
| `.venv/bin/python -B /private/tmp/task05_source_audit.py` | PASS, exit 0: lead verified candidate/checker facts, zero Tikehau pairs, locator audits, and p.5 whole-page mismatch/left-column exact match. Private text remains only in external scratch/log. Log `/private/tmp/marketsrecon-task05-source-audit.log`. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 qv3 regressions; unset/tampered references fail visibly as expected; 668 unit tests and 473 subtests pass without POC, no skips; product/POC metadata 0 changed entries; 199 artifacts and 32 originals unchanged. Log `/private/tmp/marketsrecon-task05-acceptance.log`. |
| `git diff --check` and integrated diff review | PASS: task-only implementation, synthetic tests, bounded replay checker and documentation; no private artifacts, prompt/taxonomy changes or unrelated work. |

Independent review identified two issues: unnamed unclear fields and legacy
parser contamination. Both were reproduced, fixed and re-reviewed; no
implementation findings remain. Lead validation is separate from the
independent review. Task 05's acceptance explicitly permits a traceable named
Tikehau blocker; it does not waive Task 04's critical cases.

Final independent review also reran the 189-test/40-subtest focused suite,
checked the source/full-acceptance logs and integrated documentation, and
confirmed the source-only replay boundary. The final source checker additionally
rehashes approved inputs after replay; its rerun and six boundary tests passed.

Next recommended task: [06 - Resolve the Tikehau control decision](06-tikehau-control-decision.md).
Its decision/authorization gates must be settled before implementation or new
judgment execution. No model run, publishing, push or deployment occurred.
