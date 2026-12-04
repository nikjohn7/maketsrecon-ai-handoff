# Task 28 - Replicated six-document qualifier trial

**Complete. The qualifier treatment failed on both the 35-anchor primary sample and the 17-anchor sensitivity sample.** Both Q runs retained more complete anchors than both R runs. One unflagged unsupported row and one incorrectly attached qualifier that misstated the action failed the other two deciding gates. All four arms published validated results. The opt-in treatment stays experimental. Branch `task/28-replicated-qualifier-trial` is stacked on Task 27 at `9976619`.

## Continuation authorization and decision amendment

The owner authorizes Q2 alone to continue after verifying and reusing all 46 successful responses. Q2 now has an 80-launch cumulative limit and a 40-launch cumulative Claude limit, including the original 46 and 20 respectively. The trial retains its 240-launch ceiling, first-party subscription checks and US$0 incremental spend ceiling. Stop and report if Q2 would exceed a limit. Reuse the Task 28 launcher, model matrix, inputs and treatments. Preserve all original receipts.

This amendment was recorded after the stop and before any blinded packet or grade existed. The full 35-anchor set determines the result. Repeat the analysis on the predeclared 17-anchor sensitivity set. Three gates decide the result:

1. Each Q run must exceed each R run in complete anchors.
2. Q mean unflagged unsupported rows must be at most R mean.
3. At least 90% of validated final-row qualifier placements must be material and correctly attached, with zero misstated actions.

Report the original stable-loss, support, review-work and conflict gates individually as diagnostics. Stable complete counts remain descriptive. A difference above three complete anchors between R repeats makes the result inconclusive. An unresolved grade that can change a deciding gate or the repeat veto also makes the result inconclusive. Publish every existing table and add visual-verification cost per document and per qualifier, repeated quotes on a physical page, and the counterfactual launch count for one call per document/page within each Q run.

## Original design and authorization

The owner approves one live comparison on six new documents from six firms, with four arms, at most 60 launches per arm, 240 combined and US$0 incremental spend. Use the Task 23 and 24 first-party subscription billing, disabled credits, concurrency, payload, attempt and one-use guards. Stop before dispatch and ask the owner if the frozen scope exceeds a limit. Keep all source-derived records and run data in the private controls area. Keep commits local.

Draw deterministically from archived metadata, excluding all documents and firms used by Tasks 18 and 20 through 24. Prefer multipart documents or documents with paired PDF pages. Freeze the ordered inputs, prompts, runtime, limits and adjudication design before output. R1 and R2 use the exact Task 23 revised prompt. Q1 and Q2 use the Task 24 qualifier prompt with only the sentence “A changed view or contradiction is never a duplicate: emit it and set `conflict`.” removed, plus Task 25 PDF qualifier verification and Task 26 carry-through via `--qualifier-experiment`. All arms use the 30,000-character target and 40,000-character ceiling. Inherit all other Task 24 settings. Preserve production prompts, the default 8,000-character layout and model defaults.

| Stage | Frozen model and effort |
| --- | --- |
| Extraction | GPT-6.2 Sol high |
| Production checker | Claude Opus 5.5 high |
| Arbitration | Claude Sonnet 5.5 high |
| Visual quote verification | Claude Haiku 5.5 high |
| Shared evidence | GPT-6.1 Terra high |
| Exact-leaf and near-leaf reconciliation | GPT-6.2 Sol medium |

## Reference and scoring protocol

Before any arm output, two independent source-only readers seal critical anchors and a resolver compares their lists. Score only agreed anchors. Record separate scope, direction, horizon and individual material limits, acceptable locked leaves (allowing no locked leaf fits) and source locators. Report every result both including and excluding any document with over 35% of agreed anchors.

Blind support, claim-match and individual retention judgments to arms and flags, adjudicate disagreements and lock grades before unblinding. Capture requires a supported final row matching scope, direction and an acceptable leaf. For a no-fit anchor a taxonomy_no_match entry matching scope and direction counts. Completeness requires the same witness to retain the horizon and every sealed limit. Stable means true in both repeats of the prompt.

| Gate | Requirement |
| --- | --- |
| Completeness (original gate, superseded by the continuation amendment) | Each Q run exceeds each R run in complete anchors and stable complete Q exceeds stable complete R by at least three. |
| Stable losses | At most one anchor captured by both R and neither Q, strictly fewer than the reverse. |
| Support | Q mean supported rows at least R mean minus one. |
| Unsupported exposure | Q mean unflagged unsupported rows at most R mean. |
| Review work | Absolute gap in mean flags at most the larger absolute within-prompt gap. |
| Qualifier quality | At least 90% of validated qualifiers on final rows material and correctly attached, zero misstated actions. |
| Conflicts | Q mean final rows in unresolved conflict groups at most R mean plus one. |

If the two R runs differ by more than three complete anchors, or a gate-changing judgment remains unresolved, report inconclusive. Otherwise all gates must pass. A missed gate yields fail. Report the Task 24 same-prompt noise table for each pair, leaf errors by main text/PDF prose/designed layout, taxonomy_no_match entries, call evidence failures by cause including stitched Markdown tables, conflict-marked candidates and multi-view groups, live later-part attachment examples and counts, and launches per arm and stage. End with the decision and recommendation.

## Acceptance

Test the scorer on invented data before live execution. Independently review substantive changes, verify private artifacts and receipts, and run the full unit set, seed pins, qv3 positive and expected-negative gates and strict corrected-control replay. Keep the experimental prompt change in its own commit. Record results, incomplete checks and the decision here and update STATE.md.

## Pre-dispatch evidence

The corrected frame has 70 eligible documents. The initial draw selected BlackRock. Both the earlier iShares and HPS sources use BlackRock's publishing domain. The revised exclusion key groups these labels and also matches the two archived spellings of MetLife Investment Management. The seed, source ranking and historical hash exclusions stayed fixed. The first private packet was retired before any arm output. The five retained source packages matched by content and selected page.

The six ordered source aliases are `596f8af8d4a442ee`, `a90d9caab3b3769b`, `8657c6efa730ef57`, `04d65cf366e6cb5e`, `fe1b3d8f5776a2c3` and `01b14d917d3145a7`. They supply ten text parts and twenty PDF requests covering 44 selected physical pages out of 172 per arm. Thirty initial analyses, up to six first checker requests, twelve conditional calls and two repairs give a planning screen of 50 per arm. The per-provider hard stops are 52 and 20 within the 60-launch arm limit. The repair and actual payload guards apply at every attempt.

The private destination is `../private-controls/task28/20261203-replicated-qualifier-trial-v2`. Source packet SHA-256 is `d31c776a039471fc435c1a84419798161a38259e688f970a11467fff719f1520`. The two independent readers sealed 39 and 50 anchors. The lead checked all input hashes, locked leaf spellings, text offsets and selected-page membership in both submissions.

The full sample controls the decision. Report any required document-exclusion analysis independently. Qualifier quality uses placements pooled across the two Q runs, with separate per-arm totals. A zero denominator cannot demonstrate 90% quality. Score alternative resolutions of uncertain grades to determine whether a gate can change. Grade the scope and direction even when a system assigned the wrong leaf. Use the agreed anchor's wording site for that diagnostic. Attribute batch-wide reconciliation launches separately in the sensitivity table. Use `stitched_markdown_table` for a failed quote that joins separated Markdown table cells or rows into a purported verbatim span.

The prompt-only commit is `7a43538`. The new prompt has SHA-256 `637b3f905dd3522783fcb138f5eabb5192e940b8ac71d15ea20dd25225a28afb`. Independent integration review verified the seven stage routes, budget, blind scoring and Q-only physical-page transport at `f7a05fb`. The invented gate tests passed before dispatch. A fake-provider test proved the verifier received only physical page three at its original index and rejected page two outside its extraction chunk. A read-only rehearsal of the adjudication adapter reproduced the pilot's 0/0/5/6 unresolved conflict rows, 0/0/5/5 marked candidates and 15/16/16/16 recorded launches in R1/R2/Q1/Q2 order.

The resolver sealed 35 positions with unique witnesses from both readers and accounted for every remaining proposal in 15 exclusion groups. Eight positions have no fitting locked leaf. Agreed counts in source order are 2, 9, 2, 1, 18 and 3. Source `fe1b3d8f5776a2c3` contributes 18/35 (51.4%), requiring a second report on the other 17 anchors. The pre-output seal verified all 109 text proofs and the selected-page locators of 61 visual proofs. The independent resolver inspected the visible page evidence.

| Frozen private artifact or executable | SHA-256 |
| --- | --- |
| Agreed anchor seal | `fe9e6857770632ecbd69cac23c806ad7c1d09d9b53adff423b91d6793ddfe792` |
| Ordered source CSV | `e407ea82e17efb524289fdb1557f8655039e3dc01242d6f9ad5f297e8165238b` |
| Verified scope | `370c0f6821d2cf1cdd9ede2f3063ba6cdeb0083b9a8b67e2d6afcb9222b90cd7` |
| One-use launcher | `76c203aac6de562aa79fa130994e9b46488183278da392464cdbb5a384918a70` |
| Blind packet and lock tool | `7302e352cc609f96af3f0ec5bfe121c575f89e3b60fd1fd8321119d9cfac4d6d` |
| Gate scorer | `8dfc3f2c68506e978a7d5a2c417283383f2315529770d162b8fd3fffa0210608` |

Task 28 live approval SHA-256 `e39139f6743aadca91cf419d895a49897567a2ff40cad05b85f1cbc459884005`.

## Execution and terminal audit

The approved one-use dispatch reserved 163 of 240 launches. All 163 returned successfully, with zero repairs. Q2 reached the inherited ceiling of 20 Claude launches after four production checker calls and 16 visual verifications. Its next visual verification stopped before a reservation or provider process. The 47th Q2 recorder entry is that local rejection. Q2 had four frozen extraction requests outstanding and had not published an authoritative result. The process exited 1. The source packet, closed reference, three completed arms and partial Q2 records remain in the owner-only trial directory.

Each cell gives all launches / launches after excluding the dominant source's attributed requests. Both columns include recorded batch-stage launches. This is an attribution of actual work.

| Stage | R1 | R2 | Q1 | Q2 partial |
| --- | ---: | ---: | ---: | ---: |
| Extraction | 30 / 24 | 30 / 24 | 30 / 24 | 26 / 20 |
| Production checker | 5 / 4 | 5 / 4 | 5 / 4 | 4 / 4 |
| Arbitration | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Visual quote verification | 0 / 0 | 0 / 0 | 5 / 2 | 16 / 15 |
| Shared-evidence check | 1 / 1 | 1 / 1 | 1 / 1 | 0 / 0 |
| Exact-leaf reconciliation | 0 / 0 | 0 / 0 | 1 / 1 | 0 / 0 |
| Near-leaf reconciliation | 1 / 1 | 1 / 1 | 1 / 1 | 0 / 0 |
| **Total** | **37 / 30** | **37 / 30** | **43 / 33** | **46 / 39** |

The fresh preflight verified the first-party subscription identities, disabled extra usage and zero paid credits. Claude's local billing profile initially exceeded the inherited 24-hour freshness window. An interactive startup in an empty folder refreshed the profile without a model prompt. The dispatch preflight passed under lock. Incremental spend was capped at US$0. The providers did not independently report actual incremental expenditure.

The lead and independent reviewer matched every returned reservation to the stage, source, chunk, attempt and full-prompt hash of its recorder entry. All three completed results passed contract and source-coverage validation. The terminal audit binds all 47 Q2 recorder files, including the rejected request, and verifies every completed-arm attempt and result against the frozen receipts.

| Private receipt | SHA-256 |
| --- | --- |
| Runtime | `0381979cefeec8f6cac225bf4f4805453c3db062e5d5d87cee8c26e1d0fe501c` |
| Stopped outcome | `e402a80532ca0c94a46f774679c37c32d7301fb73ad270c78fa24008495ec600` |
| Terminal audit | `97a125a93d1236f1f0fcb7f832bed24e26949f805042bf7512f8a2f8c7c13540` |

## Decision at the original stop (superseded)

**Inconclusive.** Completeness, stable losses, support, unsupported exposure, review work, qualifier quality and unresolved conflicts are all **unscored**, both on 35 anchors and on the 17-anchor sensitivity set. The R-repeat noise veto was also unscored. The four-arm terminal check requires a published Q2 result before generating the blinded packets. Primary grading, disagreement resolution and qualifier-quality grading did not start. The repeat-noise tables, wording-site leaf errors, taxonomy review counts, evidence failure causes, conflict candidate and multi-view counts, and later-part attachment examples and accuracy remain pending. The launch counts above are verified.

Retain the current production configuration. A Q2-only continuation would require separate authorization, strict replay verification of its 46 returned requests and a fresh one-use continuation guard with cumulative limits. The original authorization has been consumed.

## Verification commands

From the repository root, the frozen dispatch and read-only terminal audit used the following commands. The live command is one-use.

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
SCOPE=370c0f6821d2cf1cdd9ede2f3063ba6cdeb0083b9a8b67e2d6afcb9222b90cd7
LAUNCHER=76c203aac6de562aa79fa130994e9b46488183278da392464cdbb5a384918a70
APPROVAL=e39139f6743aadca91cf419d895a49897567a2ff40cad05b85f1cbc459884005
.venv/bin/python -B scripts/run_task28_qualifier_trial.py verify-scope --scope-sha256 "$SCOPE"
.venv/bin/python -B scripts/run_task28_qualifier_trial.py live --scope-sha256 "$SCOPE" --approval-sha256 "$APPROVAL" --launcher-sha256 "$LAUNCHER"
.venv/bin/python -B scripts/verify_task28_stopped_run.py
.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_task28_qualifier_trial_launch.py tests/unit/test_task28_qualifier_score.py tests/unit/test_task24_qualifiers.py tests/unit/test_resources.py
.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_task28_adjudication.py
.venv/bin/python -B scripts/check_seed_assets.py
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py
.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

The integrated branch passed 69 focused tests with 15 subtests, plus two adjudication tests. The gate scorer's 18 invented tests ran before dispatch. All 15 seed assets matched. The full unit set passed 1,413 tests and 590 subtests. All 24 positive qv3 checks and both expected-negative fixture checks passed. Both checkouts had zero changed entries during the suite. All 199 artifacts and 32 intake documents matched. Strict corrected-control replay matched 42 recorded requests, configurations and judgments, 19 upstream files and nine projections, validating 101 results and 99 failures with zero model calls.

## Continued execution and verification

Commit `8abe258` recorded the continuation and amended decision before any blinded packet existed. The offline rehearsal matched the bytes, configuration, parser, lineage and page scope of all 46 successful requests and the blocked 47th request. The live continuation repeated that check, retained the original response identities and issued 13 new launches. Seven used the extraction/reconciliation provider and six used the checker/visual provider. The first new reservation was visual request 17. All 59 Q2 launches returned successfully, with zero repairs. Q2 used 26 of its 40 Claude launches. The inherited 20-request visual ceiling remained in place and Q2 used 19. All four arms published validated results for all six documents. Total reservations were 176 of 240.

After Q2 completed, the owner confirmed that a 21st in-scope visual request could have run under the 40-Claude and 80-Q2 ceilings. The completed run required 19. No launch or rerun followed this clarification.

Both billing receipts passed before live dispatch, with the original subscription identities, disabled extra usage and zero paid credits. The US$0 incremental ceiling was enforced. The providers supplied no independent incremental-charge statement. An independent reviewer checked the cumulative journal and recorder and reproduced the visual cost report from the saved attempts and source PDFs. Every file containing client text or grades is in the owner-only trial directory.

| Continued artifact | SHA-256 |
| --- | --- |
| Verified continuation launcher | `aef0513b4df3d1d04a9fc8c2fc91b943e6d25aa629e9484b5eeafd560dab0494` |
| Continuation outcome | `5261df9aac689ae794c0c94d362de94c0020ef1de1a68a1612a6d2f837cf306b` |
| Published Q2 result | `2cc68ac7caafae66544dc2bfe9fb69b0079bcbcbec7b98fc00623d99fd9e464a` |
| Blinded primary packet key | `da23b5ca1725bd4d5693b3014a2a4383cfbb3def5acfbd115f764f04d14141c1` |
| Verification cost, including individual proposals | `327122e9274fa84826a9c17aed50430aacfc08515c517aa01f6a0cccf2738afe` |

From the product root, the following commands reproduce the offline checks. The live and blind steps were one-use. The lead verified the recorded launcher SHA-256 immediately before invoking its `live` entry point.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src
OUTCOME=5261df9aac689ae794c0c94d362de94c0020ef1de1a68a1612a6d2f837cf306b
.venv/bin/python -B scripts/continue_task28_q2.py preflight
.venv/bin/python -B scripts/continue_task28_q2.py live
.venv/bin/python -B scripts/grade_task28_continuation.py blind --outcome-sha256 "$OUTCOME"
.venv/bin/python -B scripts/continue_task28_q2.py verify-result --outcome-sha256 "$OUTCOME"
.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_task28_q2_continuation.py tests/unit/test_task28_continuation_score.py tests/unit/test_task28_continuation_grading.py tests/unit/test_task28_adjudication.py
.venv/bin/python -B scripts/check_seed_assets.py
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py
.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

The integrated checks passed 22 focused tests, all 15 seed pins, 1,435 unit tests and 590 subtests, 24 positive qv3 checks and both expected-negative qv3 checks. Neither checkout changed during the suite. All 199 reference artifacts and 32 intake documents matched. Strict corrected-control replay matched all 42 recorded requests, configurations and judgments, 19 upstream files and nine projections, validated 101 final rows and 99 failures, and made zero model calls.

To reproduce the saved cost report offline with the same environment, run the following with `.venv/bin/python -B` from the product root. The JSON round trip normalizes numeric histogram keys to the on-disk representation.

```python
import json
from scripts import continue_task28_q2 as resume, grade_task28_continuation as grading
from scripts.report_task28_verification_cost import verification_cost

receipt = grading.base.read_pinned(
    resume.CONTINUATION / "verification-cost.json",
    "327122e9274fa84826a9c17aed50430aacfc08515c517aa01f6a0cccf2738afe",
)
state, roots = resume.verify_completed(receipt["outcome_sha256"])
scope = grading.base.read_pinned(resume.ROOT / resume.trial.SCOPE, grading.SCOPE_SHA)
assert json.loads(json.dumps(verification_cost(scope, state, roots))) == receipt["report"]
```

## Blinded review

Two readers independently graded 190 distinct final-row versions, 16 taxonomy review entries and one evidence failure across six documents. They agreed on every support label, every anchor nomination and the evidence failure cause. Both nominated 136 row-to-anchor and 10 taxonomy-entry-to-anchor matches. They differed on 37 retained elements across 30 rows and one taxonomy entry. These were 26 direction, four scope, two horizon and five material-limit judgments. Their claim-class names differed on all 190 rows, but only 25 within-document row pairs differed on whether they represented the same claim.

The blinded adjudicator checked disputed judgments against the sources, preserved agreement, and assigned 81 claim classes. The private rationale is in `scoring/adjudication-notes.md`. The primary lock verified all three sets of six submissions and their packet hashes before releasing the qualifier packets. The separate quality reader received 57 distinct placements with their receiving rows and source evidence.

| Review receipt | SHA-256 |
| --- | --- |
| Primary grades lock | `377c100dda4e060b58781d58c71e4735388bd51d57cf93e9e5b57b884912c189` |
| Qualifier packet seal | `55499f0d4a4ac1bd69b328ad7c03f992fc5f1ecab990e3db64178b7852c6d8bc` |
| Qualifier grades lock | `a1c1f80b21b499e046f62ad09aee8ccba877f840bfcbf5e10d6223c611bf22ce` |
| Full score and sensitivity report | `e65a0bf033a152a5e96bf8c106cb4e7ec9793fe74e2d1c2134455acde054f45b` |

The lock and score commands use the private review outputs under the verified trial directory.

```sh
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src
GRADES=/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task28/20261203-replicated-qualifier-trial-v2/scoring
KEY=da23b5ca1725bd4d5693b3014a2a4383cfbb3def5acfbd115f764f04d14141c1
PACKETS=55499f0d4a4ac1bd69b328ad7c03f992fc5f1ecab990e3db64178b7852c6d8bc
.venv/bin/python -B scripts/adjudicate_task28_qualifier_trial.py lock-primary --key-sha256 "$KEY" --reader-a "$GRADES/reader-a" --reader-b "$GRADES/reader-b" --resolver "$GRADES/resolver"
.venv/bin/python -B scripts/grade_task28_continuation.py score --key-sha256 "$KEY" --packet-sha256 "$PACKETS" --quality-reader "$GRADES/quality-reader"
```

## Final decision and report tables

**Fail on both samples.** Q1 and Q2 retained 23 and 22 complete anchors against 19 in each R run. Excluding the dominant document gives 10 and 9 against 6 and 6. One Q2 row interpreted discussion of emerging-market diversification and issuance as a debt allocation call. Both independent readers judged it unsupported, and it carried no review flag. This raised Q's mean exposure to 0.5 against R's zero in both samples.

All 57 validated qualifier placements were material. Of these, 56 were correctly attached (98.2%). The sensitivity result was 33 of 34 (97.1%). In Q2 a portfolio-specific implementation choice about balancing two kinds of technology exposure was attached to a firm-wide position. That attachment misstated the action and failed the zero-misstatement condition on both samples. The unsupported row and the misstated attachment came from different documents. The R repeats tied on completeness in both samples, and all deciding grades were resolved.

Stable losses, support and conflicts passed on both samples. Review work passed on the full sample (mean gap 1.5 flags, allowable repeat gap 2) and failed on the sensitivity sample (gap 2, allowable gap 1). Keep the current production configuration and the qualifier treatment experimental.

Each paired cell gives the full six-document result first and the five-document sensitivity result second. The samples contain 35 and 17 agreed anchors.

| Decision or diagnostic | 35 anchors | 17 anchors |
| --- | --- | --- |
| Completeness (amended gate, each Q run beats each R run) | pass | pass |
| Stable complete anchors (descriptive, Q vs R) | 21 vs 19 (+2) | 8 vs 6 (+2) |
| Unsupported exposure | fail | fail |
| Qualifier quality | fail | fail |
| Stable losses | pass | pass |
| Support | pass | pass |
| Review work | pass | fail |
| Conflicts | pass | pass |
| Absolute R-repeat difference in complete anchors | 0 | 0 |
| Decision | fail | fail |

The 17-anchor sensitivity analysis omits the 18-anchor document. The primary analysis retains all six.

| Document | Sealed anchors | R1 captured / complete | R2 captured / complete | Q1 captured / complete | Q2 captured / complete |
| --- | --- | --- | --- | --- | --- |
| `596f8af8d4a442ee` | 2 | 1 / 1 | 1 / 1 | 2 / 2 | 2 / 2 |
| `a90d9caab3b3769b` | 9 | 7 / 3 | 6 / 3 | 7 / 6 | 9 / 5 |
| `8657c6efa730ef57` | 2 | 1 / 1 | 1 / 1 | 1 / 1 | 2 / 1 |
| `04d65cf366e6cb5e` | 1 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| `fe1b3d8f5776a2c3` | 18 | 15 / 13 | 13 / 13 | 15 / 13 | 15 / 13 |
| `01b14d917d3145a7` | 3 | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |

| Per-arm results, full / sensitivity | R1 | R2 | Q1 | Q2 |
| --- | --- | --- | --- | --- |
| Captured anchors | 25 / 10 | 22 / 9 | 26 / 11 | 29 / 14 |
| Complete anchors | 19 / 6 | 19 / 6 | 23 / 10 | 22 / 9 |
| Final rows | 42 / 21 | 47 / 27 | 52 / 30 | 49 / 27 |
| Supported rows | 42 / 21 | 47 / 27 | 52 / 30 | 48 / 26 |
| Unsupported rows | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 |
| Unresolved support | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Unflagged unsupported rows | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 |
| Review flags | 9 / 7 | 7 / 6 | 10 / 9 | 9 / 8 |
| Rows in unresolved conflict groups | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Validated final qualifier placements | 0 / 0 | 0 / 0 | 25 / 17 | 32 / 17 |
| Material and correctly attached | 0 / 0 | 0 / 0 | 25 / 17 | 31 / 16 |
| Misstated action | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 |

| Repeated-prompt comparison | R full / sensitivity | Q full / sensitivity |
| --- | --- | --- |
| Stable captured anchors | 22 / 9 | 26 / 11 |
| Stable complete anchors | 19 / 6 | 21 / 8 |
| Captured in both repeats and neither opposite repeat | 0 / 0 | 1 / 1 |
| Mean supported rows | 44.5 / 24 | 50 / 28 |
| Mean unflagged unsupported rows | 0 / 0 | 0.5 / 0.5 |
| Mean review flags | 8 / 6.5 | 9.5 / 8.5 |
| Mean final rows in unresolved conflict groups | 0 / 0 | 0 / 0 |

Within-prompt row matching uses each reader-adjudicated claim class. Counts for the left and right repeat are shown in run order.

| Noise measure | R1/R2 full | R1/R2 sensitivity | Q1/Q2 full | Q1/Q2 sensitivity |
| --- | --- | --- | --- | --- |
| Matched rows | 36 | 18 | 36 | 19 |
| Unmatched rows | 6, 11 | 3, 9 | 16, 13 | 11, 8 |
| Captured anchors only | 3, 0 | 1, 0 | 0, 3 | 0, 3 |
| Matched flags added | 1 | 0 | 1 | 1 |
| Matched flags cleared | 1 | 1 | 0 | 0 |
| Flags on unmatched rows | 4, 2 | 2, 2 | 5, 3 | 5, 3 |
| none → none, review, strong review | 30, 1, 0 | 13, 0, 0 | 30, 1, 0 | 14, 1, 0 |
| review → none, review, strong review | 1, 4, 0 | 1, 4, 0 | 0, 5, 0 | 0, 4, 0 |
| strong_review → none, review, strong review | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| Ambiguous matched groups | 0 | 0 | 0 | 0 |
| Rows with unresolved claim classes | 0, 0 | 0, 0 | 0, 0 | 0, 0 |

| Diagnostic, full / sensitivity | R1 | R2 | Q1 | Q2 |
| --- | --- | --- | --- | --- |
| Leaf errors, designed layout | 4 / 0 | 3 / 0 | 4 / 0 | 4 / 0 |
| Leaf errors, main text | 0 / 0 | 1 / 1 | 1 / 1 | 1 / 1 |
| Leaf errors, pdf prose | 2 / 2 | 2 / 2 | 2 / 2 | 0 / 0 |
| Taxonomy no-match entries | 2 / 2 | 2 / 2 | 4 / 4 | 8 / 8 |
| Call evidence failures, recorded_reason | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 |
| Call evidence failures, stitched_markdown_table | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Conflict-marked candidates | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Multi-view groups | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 |
| Later-part attachments | 0 / 0 | 0 / 0 | 3 / 1 | 1 / 0 |
| Later attachments material, correct and action-faithful | 0 / 0 | 0 / 0 | 3 / 1 | 1 / 0 |

| Launches, full / sensitivity | R1 | R2 | Q1 | Q2 |
| --- | --- | --- | --- | --- |
| Extraction | 30 / 24 | 30 / 24 | 30 / 24 | 30 / 24 |
| Production checker | 5 / 4 | 5 / 4 | 5 / 4 | 6 / 5 |
| Arbitration | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 |
| Visual verification | 0 / 0 | 0 / 0 | 5 / 2 | 19 / 15 |
| Shared evidence | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| Exact leaf | 0 / 0 | 0 / 0 | 1 / 1 | 1 / 1 |
| Near leaf | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| Total | 37 / 30 | 37 / 30 | 43 / 33 | 59 / 48 |
| Of which batch-wide | 2 / 2 | 2 / 2 | 3 / 3 | 4 / 4 |

Sensitivity launch totals subtract the excluded document’s attributed requests and retain batch-wide launches.

### Visual verification cost

A proposal is one emitted qualifier occurrence. Repeated identical quotes count as separate occurrences when they trigger separate work. The private receipt lists every proposal, including those with zero launches, its page requests and judgments. A page batch is a hypothetical single successful call for each distinct document and physical page in the same arm.

| Sample and measure | Q1 | Q2 |
| --- | --- | --- |
| Full · Proposals | 29 | 46 |
| Full · Visual launches | 5 | 19 |
| Full · Verbatim confirmations | 5 | 9 |
| Full · Verified occurrences on shared pages | 4 | 5 |
| Full · Distinct strings on those pages | 3 | 3 |
| Full · Pages with multiple confirmed occurrences | 2 | 2 |
| Full · One call per probed page | 3 | 12 |
| Full · proposals using 0, 1, 2, 3, 4, 5 launches | 24, 5, 0, 0, 0, 0 | 34, 9, 1, 1, 0, 1 |
| Full · mean visual launches per emitted qualifier | 0.17 | 0.41 |
| Sensitivity · Proposals | 21 | 30 |
| Sensitivity · Visual launches | 2 | 15 |
| Sensitivity · Verbatim confirmations | 2 | 5 |
| Sensitivity · Verified occurrences on shared pages | 2 | 2 |
| Sensitivity · Distinct strings on those pages | 2 | 1 |
| Sensitivity · Pages with multiple confirmed occurrences | 1 | 1 |
| Sensitivity · One call per probed page | 1 | 10 |
| Sensitivity · proposals using 0, 1, 2, 3, 4, 5 launches | 19, 2, 0, 0, 0, 0 | 22, 5, 1, 1, 0, 1 |
| Sensitivity · mean visual launches per emitted qualifier | 0.10 | 0.50 |

| Document alias | Q1 proposals / launches / pages | Q2 proposals / launches / pages | Q1 / Q2 verified occurrences on shared pages |
| --- | --- | --- | --- |
| `596f8af8d4a442ee` | 6 / 0 / 0 | 1 / 0 / 0 | 0 / 0 |
| `a90d9caab3b3769b` | 6 / 0 / 0 | 23 / 14 / 9 | 0 / 2 |
| `8657c6efa730ef57` | 8 / 2 / 1 | 4 / 1 / 1 | 2 / 0 |
| `04d65cf366e6cb5e` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 |
| `fe1b3d8f5776a2c3` | 8 / 3 / 2 | 16 / 4 / 2 | 2 / 3 |
| `01b14d917d3145a7` | 1 / 0 / 0 | 2 / 0 / 0 | 0 / 0 |

Q1 had five verbatim confirmations in five attempts. Q2 had nine confirmations and ten absent judgments in 19 attempts. All 24 visual launches were for qualifier wording, with zero call-quote launches or repairs. One call per observed document/page would use 15 launches across the two Q arms versus 24 actual, or 11 versus 17 after excluding the dominant document. The counterfactual assumes a successful single response for every page batch.

### Later-part attachment examples

| Arm and source alias | Earlier call | Later evidence | Locked quality grade |
| --- | --- | --- | --- |
| Q1 · `596f8af8d4a442ee` | A modest positive emerging-market currency position in the second text part | PDF page 8 attached the monetary-policy and weaker-growth conditions on that position | Material, correctly attached, action preserved |
| Q1 · `fe1b3d8f5776a2c3` | Equity overweight in the first text part | The second text part attached the valuation risk from higher rates and slower earnings | Material, correctly attached, action preserved |
| Q1 · `fe1b3d8f5776a2c3` | The same equity position from the first text part and PDF page 5 | A separate PDF placement from the pages 13–16 part retained the same risk | Material, correctly attached, action preserved |
| Q2 · `fe1b3d8f5776a2c3` | Equity overweight from the first text part and PDF page 5 | The pages 13–16 part attached that risk to the equity call in the repeat | Material, correctly attached, action preserved |

All four observed later-part placements were correct. Three involved the same equity risk across representations or repeats. Both equity PDF placements resolved to physical page 13. Only the currency example remains in the sensitivity set. An independent reviewer recomputed both sets of gates from the locked witness and placement grades, traced the two distinct Q2 errors to their sources, and checked all four later placements against the final call lineage. The exact call and qualifier evidence, part IDs and placement IDs are in `scoring/coordinator/score.json` under `later_part_attachments`. The occurrence-level verification-cost report is `continuation-q2/verification-cost.json`. Per-placement rationales are in `scoring/quality-notes.md`.

### Skipped or unverified

- No requested arm, grade, table or acceptance check was skipped.
- The underlying cause of Q2's single `quote_not_found` call-evidence failure could not be determined more precisely. Both quoted fragments were present in the supplied source material. Neither reader attributed it to stitched Markdown.
- The providers did not report an independent dollar charge or which physical pages they opened internally. The subscription and paid-usage guards passed, and the journals identify the pages supplied to each visual request.
- Page-batched verification was estimated from observed physical pages. Its accuracy, runtime and billing effects were not tested.
