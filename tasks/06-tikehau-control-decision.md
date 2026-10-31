# Task 06 - Resolve the Tikehau control decision

Status: COMPLETE - 2026-10-28. The corrected control, its no-model replay, the
critical screen, the unit/qv3 gates and independent review passed. Task 04 and
the M1 baseline gate are complete.
Milestone: M1 baseline acceptance before the M2 results contract.

## Objective

Resolve Task 04's remaining Tikehau critical case using the source-bound facts
established in Task 05, then validate the affected downstream baseline without
forcing historical labels or reusing judgments for changed substantive inputs.

## Dependencies

- Tasks 01-03 and 05 complete; Task 04's pipeline/replay exists but its critical
  acceptance remains INCOMPLETE. Read their evidence and `REPLAY_COVERAGE.md`.
- Read the unchanged private Task 04 candidate/checker records, original
  Markdown/PDF, source-review findings and control outcome identified in Task 05.
- Record the decisions below and revise this brief with an exact authorized
  implementation scope before coding or executing any new judgment.

## Decisions required before implementation

1. Decide whether the relative credit/duration preference and inferred
   long-rate bond-price consequence represent one allocation claim or distinct
   claims. Specify the permitted locked label(s), source evidence and review
   treatment. The historical Duration / Duration - Long output is a comparison,
   not authority to rename Long-Dated Bonds or force a merge. If original
   expectations conflict with the source-supported decision, record that
   contradiction and obtain an explicit acceptance decision; do not silently
   waive the original critical case.
2. Authorize a bounded remedy for the verified p.5 locator gap and its review
   visibility. Possible engineering work is column-aware deterministic matching
   with ambiguity checks or explicit unresolved-locator reasons. Define which
   matching/review rules may change and their acceptance cases first. Inferred
   basis alone currently caps confidence and does not force review.
3. If a broader near-leaf pairing rule or a new judgment is needed, specify its
   exact scope. Duration and Long-Dated Bonds have no edge under current token
   rules and no saved Tikehau near-leaf verdict exists. Policy changes require
   a separate reviewable commit from structural work.
4. Define downstream replay/control authorization after the corrected assembly.
   Task 05 stops conservatively before invocation 41: its scope request is
   identical but its full input CSV hash changes. Inspect exact requests and
   dependencies before reusing any saved verdict; changed substantive requests
   require newly authorized judgments. Specify documents, stages, settings,
   attempts and any spend limit if execution is approved. API migration remains
   subject to the provider decision in `PRODUCT_PLAN.md` section 14.

## Recorded decisions and authorization - 2026-10-28

On 2026-10-28, the user authorized completing this task on the existing Task 04
branch, then approved the three recommended options below in an explicit
decision prompt. Measurements were taken before the choice with read-only
probes against qv3 and the private control.

1. **One allocation claim.** Tikehau's long-rate passage (original Markdown
   line 79) is the stated premise of "In this context, we prefer credit risk
   to duration risk" (line 89); both sit in section 1, "The steepening of
   yield curves". The fresh Long-Dated Bonds U row is therefore an inferred
   restatement of the same underweight-duration call, anchored on the stated
   broad Duration leaf, as the original critical case expects. This is a
   source reading, not a label rename: Long-Dated Bonds stays a locked leaf,
   and the merge must come from a recorded near-leaf judgment. If the judge
   returns `distinct`, the case fails and is reported; nothing is forced.
2. **Bounded pairing lane (policy).** Add one near-leaf candidate lane: two
   leaves of the locked `Fixed Income - Duration` category become a candidate
   pair for the same firm only when that firm has a row on each leaf from the
   same source with the same view. That category mixes two vocabularies
   (`Duration - X` and `X-Dated Bonds`) that the token lanes cannot bridge.
   Measured impact: 0 new qv3 pairs (D10 unchanged), 1 new control pair
   (Tikehau Duration / Long-Dated Bonds). A generic same-category lane was
   rejected: it adds 171 qv3 pairs. Merge application, review flagging and
   the prompt are unchanged.
3. **Column-ordered locator fallback (policy).** When the whole-page match
   finds a quote on no page, retry against each page's column-ordered text
   (a detected two-column gutter, left column then right). Exactly one
   matching page sets the locator; several pages make it `ambiguous` (page
   removed, note given); no match stays `not_found`. A whole-page match is
   never overridden. An added or corrected page's note says the page was
   found by reading the columns in order. A column match that confirms the
   cited page keeps the locator unchanged, with no note, as whole-page
   confirmations do. Measured impact: 62 of 128 qv3 `not_found` audits gain a
   unique page. D7 asserts that exact reviewed delta; it does not hide it.
   Saved qv3 rows used by D2-D4/D8/D10 are not re-page-checked and are
   unaffected. No review-flag or confidence policy changes.
4. **Downstream execution.** Build a fresh private sibling root
   `20261028-corrected01`. Reuse the 40 source-stage responses only with
   exact requests, configuration and regenerated input hashes (Task 05 rule).
   A downstream request is reused only when its full prompt and configuration
   are byte-identical and every recorded input file whose path the prompt
   names (that is, every file the model is told to open) is unchanged. Any
   other downstream request is a new live call, using the Task 04 model
   matrix, subscription-authenticated CLIs only, with a fresh billing
   preflight, at most 15 actual launches including repairs (at most two
   repairs per logical call), and a stop on authentication, quota, budget or
   recording problems. No paid API usage, credits or account changes. The
   original control, continuation and their recordings stay unchanged.
   Completion also requires a fresh full no-model replay of the corrected run.

Policy changes 2 and 3 are separate commits from the harness and documentation.

## Acceptance after those decisions are recorded

- Demonstrate the approved Tikehau evidence, locator and review outcome against
  the exact original source version, with explicit ambiguity/failure handling.
- Preserve Task 05's checker qualifications and the distinct Neuberger AI
  scopes; verify all remaining Task 04 critical cases.
- Document each replayed request's validity and each unsupported boundary;
  regenerate affected downstream artifacts only within explicit authorization.
- Pass synthetic engineering tests, required unit/qv3 gates, unchanged POC
  hashes and independent integrated review. Keep private artifacts outside Git.
- Update Task 04 and state truthfully. Mark its M1 gate complete only after
  required critical cases and downstream validity checks actually pass.

## Excluded

Automatic model reruns, invented verdicts, arbitrary taxonomy remapping,
unapproved policy changes, M2 contract redesign, API migration, publishing,
deployment and POC writes. Until the decisions above are recorded, this brief
is a decision handoff only.

## Completion evidence

The lead worked on `task/04-recorded-control-baseline` in the original product
worktree, as the user instructed, with no additional worktree. Commits:

- `ed03e6b`: decision record.
- `83c9897`: page-check policy.
- `d386ba3`: near-leaf lane policy.
- A later commit: harness, tests and documentation.

Private root, read in place:
`/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01/`.
The original control and continuation were not modified; a `find -newer` scan
after the run found no changed entry in either.

### Result

- **Source stage.** The plan-only pass replayed all 40 source responses under
  the Task 05 rule and stopped at invocation 41 (exact scope), whose request
  changed. All 113 source rows keep their calls, evidence and confidence; the
  87 source failure rows are identical. The column fallback located 48 of 66
  control `not_found` quotes: 26 confirm the model's cited page and 22 add a
  page; none is corrected or ambiguous. Tikehau's long-rate quote now cites
  p.5.
- **Live correction.** 49 logical attempts: 40 source and 2 downstream reuses
  (State Street digest, one firm page), and 7 live launches (scope, near-leaf,
  three digests, two firm pages). All succeeded with no repair. All 7 report
  provider usage; actual expenditure remains unknown. Cumulative Task 04/06
  actual launches: 50 + 7.
- **Tikehau.** The new `sibling_category` lane formed the one Tikehau cluster.
  The recorded near-leaf verdict is `same_claim` on canonical Duration: "Both
  rows come from the same p.5 argument". The final row is Duration U with both
  passages on p.5, `review_flag=review` and the merge note. Long-Dated Bonds is
  retained as merged evidence and an explicit `near_leaf_merged` failure row.
- **Totals.** Final rows 102 -> 101, review-flagged rows 15 -> 17 (Tikehau
  Duration, Global IG Credit), failure rows 29 -> 30, near-leaf audit rows
  14 -> 16.
- **Critical screen** (no findings):
  - 42/42 grid endpoints, using the prior root's reviewed duplicate-page map
    bound by hash to the recorded findings.
  - 11/12 historical merges, plus the AI case as a verified reviewed scope
    difference. The Equity AI row keeps its view, evidence, review flag and
    checker qualification, and no AI or US Large Cap evidence is lost. No AI
    merge is forced.
  - Global IG Credit keeps its `asset_match=unclear` qualification and review
    flag.
  - State Street `06/10/2026` with Markdown provenance.
  - Tikehau passes the stricter check: both claims present before the merge,
    every passage on p.5 before and after, evidence retained, review flag.
- **Historical screen.** The continuation's own screen, rerun read-only, still
  reports its original two findings, so its record is not rewritten.

### Validity boundary

Each invocation's basis is in the private `request-validity.json`, and
`verify_correction` rechecks it from the records. Downstream reuses had
byte-identical prompts and configuration. The reused firm-page request's
recorded lineage files (upstream digests, `output.csv`, the reconcile audit)
changed, but the prompt names none of them, so the model saw an identical
request.

The visual verifier stays unexercised, and the provider decision in
`PRODUCT_PLAN.md` section 14 remains open. Column-read confirmations are not
distinguished in the page-check audit (no audit field or note); recording that
basis is a follow-up for the M2 results contract.

### Commands and results

| Exact command | Result |
| --- | --- |
| `.venv/bin/python -B scripts/recorded_control.py prepare --root .../20261028-corrected01 --poc-root .../poc` | PASS: four pairs; 199 artifacts and 32 originals verified. |
| `.venv/bin/python -B /private/tmp/task04_preflight_save.py .../20261028-corrected01` | PASS: subscription-only, included usage, no credits or extra usage, no credential overrides. No settings changed. |
| `.venv/bin/python -B scripts/correct_recorded_control.py --plan-only --root .../20261028-corrected01 --prior-root .../20261028-continuation01 --poc-root .../poc` | PASS: 40 exact source reuses; first live request at invocation 41; zero launches. |
| `.venv/bin/python -B scripts/correct_recorded_control.py --root .../20261028-corrected01 --prior-root .../20261028-continuation01 --poc-root .../poc` | PASS, exit 0: 7 live launches under the 15 cap, 42 reuses, all 49 parser payloads reproduce. Private `execution.log`. |
| `.venv/bin/python -B scripts/replay_recorded_control.py --root .../20261028-corrected01 --poc-root .../poc --replay-name replay-01` | PASS: 49 responses consumed, one shared-evidence ID mapping, zero model calls. |
| `.venv/bin/python -B scripts/check_recorded_control.py --root .../20261028-corrected01 --poc-root .../poc --replay-name replay-01` | PASS, exit 0: 27 files and 49 attempts equal; 0 critical findings; correction accounting with 49 requests rechecked; 0 POC changes. Private `acceptance-report.json` and `acceptance.log`. |
| `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_control_correction.py tests/unit/test_pagecheck.py tests/unit/test_reconcile.py` | PASS: correction reuse/live/cap/boundary/named-input/stage rules, column fallback including a synthetic two-column PDF, sibling lane scope and precedence. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 qv3 regressions including the pinned D7 delta; unset and tampered references fail visibly; 686 unit tests and 473 subtests without POC; 0 changed product/POC entries; 199 artifacts and 32 originals unchanged. Log `/private/tmp/marketsrecon-task06-acceptance.log`. |

`...` abbreviates `/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04`
and, for `poc`, `/Users/nikhil/Documents/nik-coding/marketsRecon`.

Independent read-only review (a second agent; no writes, no model runs)
covered both policy commits and the harness. It reported:

- **Fixed and covered by new tests:** after-the-fact correction verification
  weaker than claimed (boundary side, order, configuration, named inputs and
  request hashes are now rechecked); a changed prompt-named input aborting
  instead of going live (it now goes live); no stage guard on live launches
  (live records must now be downstream stages); the AI reviewed difference
  missing the qualification check (now required).
- **Documented at completion:** a loose plan-gate binding, corrected in the
  2026-10-31 review follow-up below, and the untraced column confirmations above.

It found nothing material in the lane or the fallback's matching. The lead
reran the strengthened checks on the real control before recording them.

Next recommended work: the M2 results contract (`PRODUCT_PLAN.md`), including
a page-check match-basis field. No publishing, push or deployment occurred.

### PR review follow-up - 2026-10-31

All six reported findings were valid. The same-source sibling lane stored a
merged `Source` cell as one identity and allowed blank identities to match;
it now compares each stripped, nonempty pipe-separated title with its view.
The grid gate used a raw page regex that counted page-like text in quoted
table titles; it now uses the shared quote-aware `cited_pages()` parser.
Task 04's two verbatim approval quotations and this brief's approval quotation
were replaced with dated scope-preserving paraphrases.

The correction gate checked only prior links and the source count, ignoring
the planned first-live request and reuse boundary. It now checks that actual
boundary before dispatch, including normalized prompt hash, provider/model/
effort arguments and the contents of declared files the prompt names. An
optional recording-aware runner method supplies declared input hashes without
changing ordinary runners. Existing plans without the new fields fail closed;
any future authorized correction needs a fresh plan-only pass. Existing private
controls and plans were not rewritten or rerun.

The bounded runner inherited ambient provider credentials after billing
preflight. It now rejects authentication and billing overrides in the same
environment snapshot passed to each child, without recording credential values.
Runner failures before process creation lacked stream and return-code fields;
they now retain defaults and matching attempt/journal fields. Nested cleanup
errors and pre-dispatch rejections also retain auditable failure records.

| Exact command from the primary product worktree | Result |
| --- | --- |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 qv3 regressions; unset and synthetic-tampered references fail visibly; 718 unit tests and 478 subtests without POC; 0 changed product/POC entries; 199 artifacts and 32 originals unchanged. Log: `/private/tmp/marketsrecon-review-acceptance.log`. |
| `git diff --check` | PASS. |

Two bounded workers used separate temporary worktrees. The lead integrated
their changes and verified matching file contents before removing both
worktrees. The workers independently reviewed each other's changes; the lead
checked their findings and final integrated diff. Review found and closed
nested-cleanup and blocked-attempt accounting gaps and strengthened the plan's
named-file binding. The final independent review reported no material blockers.
No product model/provider calls, private-control reruns, prompt/taxonomy/model
changes, POC writes, push, publishing or deployment occurred. The unrelated
Task 11 update in the shared checkout was preserved and excluded from these
review commits. All six findings were fixed, so none required a declined-fix
thread reply; GitHub thread access was unavailable in this environment.

Task 04/06 status remains COMPLETE. Next work remains Task 07 after the
Task 04-06 pull request is merged; this follow-up grants no model-run authority.
