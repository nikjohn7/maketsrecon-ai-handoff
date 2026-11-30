# Task 17 - Verify candidates against original source evidence

Status: Engineering complete. The comparison plan is written. Comparison
preparation and execution require separate approval.
Baseline: Repository base `main` at `35f4368`, including corrected-control
replay fix `4938053` merged through `4f8b2e4`.

## Scope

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

The plan is proposed for a later approval. No private comparison manifests
have been created, no comparison dry-run has been executed and no checker
has been launched for the comparison.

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
- This brief authorizes zero model launches. Comparison preparation and
  dispatch require separate approval. Obtain approval of the frozen plan
  and launch cap before dispatch. Use subscription authentication with an
  approved billing preflight and confirm that no other live run is in
  progress before dispatch. The comparison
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

The written comparison plan is complete. Manifest preparation, dry-run,
dispatch and reporting have yet to start. Rebase the paragraph-chunking
branch after the user merges Task 17.
