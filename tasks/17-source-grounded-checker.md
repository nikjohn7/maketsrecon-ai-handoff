# Task 17 - Verify candidates against original source evidence

Status: The previous rolling-memory checker is restored for production. The
original source-grounded checker and its comparison remain available for research.
Baseline: Repository base `main` at `35f4368`, including corrected-control
replay fix `4938053` merged through `4f8b2e4`.
Comparison baseline: `280b72b`, using the original recorded chunk assignments.

## Original source-grounded scope

Give the checker captured original source passages with locators and, when
needed, permission to inspect specific physical PDF pages. The checker judges
the proposed quote, direction, adopted stance and asset scope against that
evidence. Evidence from the analyzed chunk or an allowed cited page must
anchor a pass. Related passages can qualify or contradict a grounded claim.
Keep the existing output contract, house conventions, review routing and
bounded qv3 compatibility. Keep the prompt revision separate from code.

The extractor retains its rolling memory. The checker receives the proposed
call and verbatim captured excerpts. A primary passage comes from the analyzed
chunk and carries a runtime-derived character range or physical PDF page. The
quote-location indicator records whether the text check located every span in
primary scope. A proposed text locator still needs independent verification.
The checker receives a PDF path only when at least one candidate has pages
permitted by its citation and original chunk scope. A page request records
permission to inspect that page.

Source passages are supplied by default. The default permits up to three
related excerpts per candidate, and `--checker-context` raises the limit to
six. Related text is filled in this order:
1. passages adjacent to the primary passage;
2. the located primary passages of the source's other proposed calls on the
   same leaf;
3. matches to whole words in the proposed asset labels.

Same-leaf passages carry only source text and location, never the other
call's view or label. They also stay within the same evidence route:
Markdown candidates receive Markdown text and paired-PDF candidates receive
PDF page text. An unlocated quote's fallback window is never shared, and a
cited page whose quote was not located keeps its page image as the only
evidence. Same-leaf passages catch support or contradiction worded
differently from the asset label, but only where the extractor proposed a
call. The selection can still miss paraphrases, abbreviations and relevant
evidence outside the excerpts. The checker verifies individual candidates
within the supplied scope.

The corrected-control harness reconstructs the exact recorded legacy checker
request with context off and matches it to the saved response. That offline
compatibility path uses the pinned historical prompt and exact request checks.
The ordinary checker always uses source passages. qv3 remains bounded to
saved-output compatibility.

Implement and verify against the merged baseline before integrating the
separate paragraph-chunking change. The checker comparison uses the original
recorded chunk assignments on both arms. Verify paragraph chunking separately
so changes in candidate generation and chunk boundaries do not enter the
paired comparison.

## Checker comparison plan

The following plan defined the control. See the comparison execution and
completion evidence below for the approved scope and realized coverage.

### Freeze and dry-run

1. Use the original six documents and parsed analyze outputs from the private
   November 19 Task 14 run. The initial inventory reports 263 candidates
   from 49 chunk sidecars, with 67 PDF-origin candidates, 69 candidates using
   visual evidence and zero text-unverifiable visual candidates. Reconcile
   these counts before running either arm. The historical cases do not cover
   text-unverifiable visual fallback. Exercise that route with synthetic
   fixtures and report its live coverage as zero.
2. Freeze hashes of the 12 original source files, the source snapshots and
   chunk mappings, and all 49 parsed candidate arrays. Pin the archived old
   checker requests and their rolling-memory inputs. The memory preserves
   the extractor summaries and companion ledger that the old arm requires.
   Record each candidate's source, original chunk, position in it and index in
   the checker request. Preserve spans, their order, proposed locators and
   physical PDF page scope. Verify one-to-one matching across both arms and
   account for every candidate, including any missing verdict.
3. Use an offline harness to deserialize each original ordered `CandidateCall`
   from the parsed arrays and reattach trusted chunk scope from the frozen
   inputs. Build the new requests directly with a fake runner. Use the exact
   saved historical request for the old arm, or rebuild it with the frozen
   pre-change implementation, archived rolling memory and a fake runner.
   Reserve the corrected-control adapter for its pinned Task 04 replay.
   The harness exercises only request construction and forbids live dispatch.
4. Produce both request manifests in that zero-launch dry-run. Record the
   exact prompt and conventions hashes, provider, model, effort, candidate
   order, per-request candidate count and input size, evidence coverage,
   allowed pages and repair limits. Check source text and page references
   against the frozen inputs. Compare each arm's requests against its own
   frozen manifest. Check the shared candidate inputs and settings across arms.
   Stop on count, hash, order, scope or request-size mismatch, an
   unsupported request size, or a budget overrun.

### Compare matched checker requests

- **Old checker.** Reuse a saved historical response only when its frozen
  request matches the proposed old arm in content, hashes, candidate order
  and execution settings. The historical checker prompt matches the
  pre-change prompt, and its conventions differ from the current version.
  A historical comparison must use those exact older conventions in both
  arms. With a saved old arm, changes in model service over time and model
  variability can contribute to the observed differences, even with the
  same model identifier and settings. If an exact saved baseline is
  unavailable, the comparison uses current conventions, or contemporaneous
  judgments are needed, seek separate authorization to run both arms under
  one frozen configuration.
- **New checker.** Use the same candidates, order, conventions and model
  settings. Compare the full source-grounded checker change, including the
  revised prompt and its source inputs. Run one checker request per source
  for each live arm and record every attempt, including repairs. The cap
  with two repairs per logical request is six logical requests and 18
  launches when reusing the saved old arm, or 12 logical requests and 36
  launches when running both arms. A failed preflight or an incomplete run
  does not authorize extra launches.
- Obtain separate approval of preparation, the frozen plan and the launch
  cap before dispatch. Use subscription authentication with an approved
  billing preflight and confirm that no other live run is in progress before
  dispatch. The comparison
  excludes extraction, downstream stages and API fallback. Read historical
  materials in place and keep all private evidence and attempts outside Git.

### Adjudicate and report

- Review every disagreement, including missing verdicts or differences in
  evidence strength, and a reproducibly sampled set of agreements. Freeze
  the agreement sampling rule and seed before reviewing. Cover the source
  and evidence types, and include the previously approved protected cases
  from Task 14 that match the frozen candidates. Identify protected cases
  with no matching candidate separately.
- Give independent reviewers the candidate fields and the original source
  evidence, with neither arm's verdicts, notes nor extractor explanations.
  Judge the proposed citation, stance and direction, asset scope and
  evidence strength under the frozen conventions. Use the relevant original
  text and physical PDF pages for headers, legends and qualifications.
  Record evidence locators and preserve unreadable or unresolved judgments.
  Resolve reviewer disagreements before revealing arm outcomes.
- Report per-arm denominators and counts for correct judgments, false
  supports, false rejections, unclear and missing outcomes, with paired
  changes and unresolved reference judgments shown separately. Report any
  protected regression and report coverage by source, Markdown or PDF
  origin, and visual evidence. Keep full-set disagreement counts distinct
  from the adjudicated sample. Distinguish requested physical pages from
  verified page openings. The comparison measures checker judgments on
  fixed candidates.
- Report contradiction handling separately. List every candidate the old arm
  failed or marked unclear because of evidence elsewhere in the document, and
  state whether the new arm received that evidence as a related passage and
  how it judged the candidate. This measures what bounded selection loses
  relative to the rolling memory.

## Done when

- An independent review and synthetic checks cover source provenance,
  supporting and contradicting passages, missing or misattributed quotes,
  elided spans, candidate-specific visual permissions, unreadable pages,
  the `UNCERTAIN` rule and failure behavior.
- The unit suite, mandatory qv3 acceptance wrapper and corrected-control
  no-model replay pass. Verify that POC and private controls remain unchanged.
- The written comparison plan defines the dataset, matching criteria,
  launch limits and independent review procedure. Private manifest
  preparation, the zero-launch dry-run, blinded adjudication and the
  comparison report belong to the separately approved comparison.

## Completion evidence

Focused tests passed with 152 tests and two subtests. The asset check verified
all 15 current asset pins and the locked taxonomy.

```sh
.venv/bin/python -m pytest -q tests/unit/test_run.py tests/unit/test_visual_pdf_recording.py tests/unit/test_stage_recording.py tests/unit/test_authoritative_replay.py
PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
```

The integrated acceptance commands run from the product checkout with the
original POC and approved corrected control in place.

```sh
poc_root=/Users/nikhil/Documents/nik-coding/marketsRecon/poc
control_root=/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01
env PYTHONPATH=src MR_POC_ROOT="$poc_root" .venv/bin/python -B scripts/check_qv3_acceptance.py
.venv/bin/python -B scripts/check_authoritative_replay.py --root "$control_root" --poc-root "$poc_root"
```

The corrected-control replay exited 0. It matched 42 recorded requests,
configurations and judgments, 19 legacy upstream files and nine projections.
It validated 101 results and 99 failures, and verified that the control and
POC were unchanged. The replay made zero model calls.

Independent integrated review passed after fixes for missing, wrong-chunk
and tangential quote anchors, long elisions, partial PDF citations, related
material on visual pages and same-page contradictions in clipped passages.

The sandboxed acceptance wrapper passed all 24 positive qv3 checks in
117.47 seconds and both negative gates. It verified 199 artifacts and 32
documents, and found zero changed product or POC entries. The unit run
reported 1,080 passed tests and 588 subtests. Two existing tests that start
Chromium failed because the host denied macOS sandbox initialization, so
the wrapper exited 1.

The same wrapper exited 0 with host access for Chromium. All 24 positive
qv3 checks passed in 126.42 seconds. The unset-reference and synthetic
tamper negative gates each produced 24 setup errors and the expected
child exit 1. The unit suite passed 1,082 tests and 588 subtests in 47.84
seconds. The wrapper reverified 199 artifacts and 32 intake documents
and found zero changes in the product or POC entries. Engineering
verification made zero model calls.

A follow-up change added same-leaf passages to related selection, ahead of
word matches. The unit suite then passed 1,086 tests and 588 subtests. All
24 positive qv3 checks and both negative gates passed, with zero changed
product or POC entries. The corrected-control replay matched 42 recorded
requests and validated 101 results and 99 failures. It made zero model calls.

## Comparison execution

The user approved the exact frozen two-arm comparison and its private
destination before dispatch. The authorization and confirmation of no other
live run were recorded privately at the time. The dispatch used the verified
first-party Max subscription with extra usage disabled and a $0 incremental
spend ceiling. Both live arms used the same pinned checker model
(`claude-opus-5-5`, high effort), archived conventions and candidate order.
The old arm rebuilt the exact archived prompt with its rolling memory. The
new arm used the source-grounded prompt and bounded passages with
`--checker-context` off. The archive served as a historical reference. Its
differences from the contemporaneous old arm include time and run variability
and a change in the scope of PDF tool access.

The dry-run matched all 12 request manifests with zero model launches. Each
live arm judged all 263 candidates from the same 49 original chunk sidecars
across six documents. The frozen set included 67 paired-PDF-origin candidates,
69 with visual evidence and zero text-unverifiable visual cases. A synthetic
test exercised that absent live route. All 12 initial requests completed
against the 36-launch ceiling. There were zero repairs, missing verdicts,
extraction launches and downstream launches. The private control captures
provider-reported usage and cost. Actual expenditure was unreported.

The harness and its synthetic tests are in Git. The original and amended
manifests, authorization, attempts, evidence and case-level report are in the
approved private control. The amended harness verifies the preexisting
original manifest at the pinned checkout path. Recreating a manifest with
the amended script produces a different digest because the manifest pins
the harness bytes. The recorded comparison can be verified with the frozen
artifacts and CLI binary in place:

```sh
PYTHONPATH=src .venv/bin/python -B scripts/compare_task17_checkers.py verify-amendment \
  --root "$comparison_root" --plan-sha256 "$original_plan_sha256" \
  --amended-plan-sha256 "$amended_plan_sha256"
```

Independent checks before and after dispatch matched both prompt manifests
and all frozen inputs. Each used a subprocess guard that allowed only 39 Git
commands. The post-dispatch check verified that the private control entries
were unchanged.

## Comparison completion evidence

Two blinded readers reviewed each of 132 cases. A third independent reader
adjudicated 42 disputed axes across 34 cases. The private comparison report
holds the evidence locators, candidate-level dispositions and protected-case
coverage.

The contemporaneous arms differed on at least one checker axis or evidence
strength for 87 of 263 candidates. The table counts every checker outcome.

| Arm | Pass | Unclear | Fail | Missing |
| --- | ---: | ---: | ---: | ---: |
| Archived old | 182 | 77 | 4 | 0 |
| Old, current run | 179 | 81 | 3 | 0 |
| Source-grounded, current run | 160 | 95 | 8 | 0 |

The new arm moved 26 passes to unclear, seven unclear to pass, and five
unclear to fail. Isolated assembly flagged 32 of 257 eligible old-arm
candidates and 52 of 252 new-arm candidates. Of 252 jointly eligible cases,
32 gained a flag and nine lost one. Five candidates lost eligibility, three
of which previously carried a flag. The archived old arm differed from the
contemporaneous old arm on 35 of 263 cases and flagged 28 of 256 eligible
candidates in isolated assembly.

The directional contradiction screen covered all 110 relevant cases. An
elsewhere-in-document contradiction drove 10 old-arm failures or unclear
judgments. The new arm failed six of those cases, returned unclear on four,
and passed zero. Its supplied text contained the contradiction in related
passages for five cases, including two also covered by primary passages.
Primary passages alone carried it for the other five. None of the 26 old
passes that the new arm declined was driven by a confirmed contradiction
elsewhere in the document. Actual PDF page openings are unknown.

One of the 132 adjudicated cases had an unresolved reference judgment. On
the remaining 131, the matched contemporary results were:

| Arm | Correct | False support | False rejection | Unclear |
| --- | ---: | ---: | ---: | ---: |
| Old | 72 | 1 | 0 | 58 |
| Source-grounded | 55 | 3 | 1 | 72 |

Thirty-seven of 38 protected case labels mapped to 43 distinct candidates.
The source-grounded arm regressed on two distinct protected candidates
against the contemporaneous old arm. The contemporaneous old arm had zero
protected regressions against the archive.

The blinded review covered disagreements and selected agreements. The
adjudicated counts describe that sample. The comparison held extraction
fixed and measured checker judgments and isolated assembly on those inputs.
The control fell short of the evidence needed for promotion.

The focused command passed 163 tests and two subtests. The seed asset check
verified all 15 pins. The full qv3 wrapper
exited 0 with 1,138 unit tests, 588 subtests, 24 positive checks and both
expected-negative fixture gates. It reverified 199 pinned artifacts and 32
intake documents. The corrected-control replay matched 42 recorded requests
and nine projections, validated 101 results and 99 failures, and made zero
model calls. The POC and the replay control stayed unchanged.

```sh
.venv/bin/python -m pytest -q tests/unit/test_task17_checker_comparison.py tests/unit/test_run.py tests/unit/test_visual_pdf_recording.py tests/unit/test_stage_recording.py tests/unit/test_authoritative_replay.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT="$poc_root" .venv/bin/python -B scripts/check_qv3_acceptance.py
.venv/bin/python -B scripts/check_authoritative_replay.py --root "$control_root" --poc-root "$poc_root"
```

The [Task 18 comparison](18-paragraph-text-chunking.md) is the next planned
quality check and requires its own authorization.

## Historical comparison preflight retry review fix

The dispatch setup created `live/` before billing preflight, so a failed
check left the started marker and made a retry fail. The harness now runs
preflight under the dispatch lock before creating `live/` and uses a
temporary private directory for authentication. It checks the started
marker again after acquiring the lock. Historical verification of the
completed comparison requires the original harness bytes pinned in its
amended plan.

The regression test reproduced the leftover directories on the original
code, then verified a failed authentication preflight, a successful retry
with a fake dispatcher, and rejection of a duplicate start. Independent
review found no blocking issues. The focused suite passed 164 tests and two
subtests. The qv3 wrapper passed 1,139 unit tests, 588 subtests, 24 positive
checks and both expected-negative fixture gates. It reported zero changed
product or POC entries and reverified 199 artifacts and 32 intake documents.
All 15 seed asset pins matched. Corrected-control replay matched 42
requests, validated 101 results and 99 failures, and verified that its
control and the POC were unchanged. Verification made zero model calls.

```sh
.venv/bin/python -m pytest -q tests/unit/test_task17_checker_comparison.py tests/unit/test_run.py tests/unit/test_visual_pdf_recording.py tests/unit/test_stage_recording.py tests/unit/test_authoritative_replay.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=../poc .venv/bin/python -B scripts/check_qv3_acceptance.py
.venv/bin/python -B scripts/check_authoritative_replay.py --root ../private-controls/task04/20261028-corrected01 --poc-root ../poc
```

## Production checker restoration

Commit `7b2e3b1` restored the previous production checker request path and
byte-identical v1.10 prompt. The checker receives the proposal and the
extraction ledger. The opt-in `--checker-context` again supplies a nearby
quote window or routes degraded PDF text to the cited page image. Paragraph
extraction, current-chunk prose validation and reconciliation retain their
existing contracts.

The source-grounded checker remains available through the historical Task 17
comparison harness. An offline reconstruction with the current adapter
matched all six original sources and their per-arm request manifests. The
original plan also pins the old harness bytes. Its original verifier at
`3c40580` matched all 12 archived manifests in a temporary checkout that
mapped the recorded harness path to the copy of that revision. Both checks
made zero model calls. To run the exact archive verification with the original
harness at its recorded checkout path:

```sh
PYTHONPATH=src .venv/bin/python -B scripts/compare_task17_checkers.py verify-amendment \
  --root ../private-controls/task17/checker-comparison \
  --plan-sha256 c918a7a82358bf1eb1dcaf3e148907d2cacc8601130aed0b96d7db96d650a1a7 \
  --amended-plan-sha256 01c87419a0a31ac9f513096fda9e932131eab62626ac7b4262a55b4be870f7d1
```

Independent integration review verified both the restored production route
and archived request builder. The synthetic 105-source capacity test passed
after its fake checker was updated to assert the exact submitted quote. All
1,132 unit tests and 588 subtests passed. The seed check verified all 15 asset
pins. The qv3 wrapper exited 0 with all 24 positive checks and both
expected-negative fixture gates. It reran the full unit suite, verified 199
artifacts and 32 intake documents, and found zero changed product or POC
entries. Strict corrected-control replay matched 42 requests, configurations
and judgments and validated 101 results and 99 failures. The replay and POC
inputs stayed unchanged. Engineering verification made zero model calls.

```sh
env PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 \
  .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_batch_capacity.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
  .venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

## Restored checker comparison authorization

The user authorized one live comparison on 2026-12-01 using the original
fixed-candidate plan with
SHA-256 `c918a7a82358bf1eb1dcaf3e148907d2cacc8601130aed0b96d7db96d650a1a7`.
The private authorization record also binds the paired execution plan with
SHA-256 `0bab334ca5958425a1d8b319d07975e68b83a7d2e1f7259afb8dde57c555809a`.
The baseline is the restored old checker. The treatment is the same checker
with a single clarification to the inferred-call guidance. Rolling memory
may reveal a contradiction that warrants `unclear` or `fail`. It must never
strengthen a `pass`, and the candidate's own quote must support a pass on
its own.

Use Claude CLI with `claude-opus-5-5` at high effort for six logical requests
per arm, with at most two repair launches per request and a hard cap of 36
launches in total. Before dispatch, confirm that no other project model run
is in progress and pass a fresh billing preflight confirming US$0 incremental
spend. Authorization covers only this checker comparison. Preserve all run
outputs outside Git under
`/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task17/`.

Reuse the existing blinded adjudications and use fresh blinded reviewers
for newly disagreeing cases only. The treatment must match or exceed the
baseline's correct judgments, produce at most as many false supports and
increase review flags by no more than two.

## Restored checker comparison results

The paired comparison judged all 263 frozen candidates per arm across six
sources. The dry run and postcomparison verification matched all 12 request
manifests to the pinned inputs. Both live arms completed six requests each.
There were 13 launches, including one repair. Fresh preflight verified
first-party subscription authentication, extra usage disabled, and no
concurrent project model run. Provider-reported amounts totaled US$4.4901074
across the 13 launches. Actual incremental expenditure was unreported.

The blinded reference set covered 140 candidates, with 139 resolved. It reused
132 original adjudications. Two independent readers judged the eight newly
disagreeing cases, and a third reader resolved one dispute. There were 46
differences in a categorical axis or evidence strength across the fixed
frame. The original private comparison stayed unchanged across 98 entries.

| Acceptance measure | Restored | Caution tweak | Result |
| --- | ---: | ---: | --- |
| Correct judgments among resolved cases | 77 | 74 | Fail |
| False supports among resolved cases | 4 | 1 | Pass |
| Review flags in isolated assembly | 28 | 33 | Fail (+5, limit +2) |

Isolated assembly had 257 eligible candidates in each arm out of 263. On the
resolved reference set, unclear judgments rose from 58 to 64. Both arms had
zero false rejections. The 131 resolved prior cases accounted for 73 versus
69 correct judgments. The eight fresh cases accounted for four versus five.
On all candidates, the restored arm returned 181 passes, 79 unclear and
three failures. The tweak returned 175 passes, 85 unclear and three failures.
Neither arm missed a verdict.

The caution tweak failed the correctness and review-flag gates. The
comparison selected the restored v1.10 prompt. Private comparison artifacts
remain in `../private-controls/task17/rolling-memory-caution/`.

| Private artifact | SHA-256 |
| --- | --- |
| `dual-live-plan.json` | `0bab334ca5958425a1d8b319d07975e68b83a7d2e1f7259afb8dde57c555809a` |
| `billing-preflight.json` | `2f9202ba8afbb5b42c8e3051c2d42dc9e578ec2c9d54394384d6c36b449f5f22` |
| `comparison.json` | `f295f01087ead2c3d948ffbeb5a9b8a560eae97e4a2aacca7a7ac2b0d6762f5a` |
| `adjudication-report.json` | `2bd00496ef1bfe7ddb9b2d36ae3a9472136d567fce6926ff6b4879bb59a87bd9` |

The operator's offline verification command matched all 12 request manifests
and pinned source, authorization and reference files with zero launches. Use
the comparison revision `bfe2369` at the original checkout path to verify its
exact production prompt pin.

```sh
env PYTHONPATH=.:src .venv/bin/python -B \
  ../private-controls/task17/rolling-memory-caution-operator.py verify \
  --amendment-sha 0bab334ca5958425a1d8b319d07975e68b83a7d2e1f7259afb8dde57c555809a
```

## Restoration PR review fixes

The restored v1.10 checker had two problems in its visual instructions. The
code already requested cited-page inspection for `context_unreliable: true`, but
the evidence-strength guidance limited source access to
`text_unverifiable_visual: true`. Also, the visual failure rule could treat an
unavailable or unreadable image as evidence that the graphic was missing.

The v1.12 prompt permits the cited-page check for either flag. If degraded
prose context cannot be inspected, the checker falls back to the quote and
records the limitation. For text-unverifiable visual claims, an unavailable or
unreadable image leaves the affected judgments `unclear`. An inspected,
readable page can establish that a graphic is absent or contradicts the claim.
The rolling-memory policy and recorded comparison inputs retain their prior
behavior.

Independent review verified the two cited-page routes and the distinction
between an uninspectable image and a missing or contradictory claim. All 15
asset pins, 24 qv3 checks, both expected-negative fixture gates, and 1,132
unit tests plus 588 subtests passed. Strict corrected-control replay matched
42 recorded requests, configurations and judgments with zero model calls.
The qv3 wrapper detected zero file changes in the product and POC during its
run and reverified 199 reference artifacts and 32 intake documents.

```sh
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root ../private-controls/task04/20261028-corrected01 --poc-root ../poc
```
