# Task 28 - Replicated six-document qualifier trial

Q2 continuation authorized on 2026-12-03 AEDT after the first dispatch stopped at its per-provider guard. R1, R2 and Q1 published validated results. Branch `task/28-replicated-qualifier-trial` is stacked on Task 27 at `9976619`.

## Continuation authorization and decision amendment

The owner authorizes Q2 alone to continue after verifying and reusing all 46 successful responses. Q2 now has an 80-launch cumulative limit and a 40-launch cumulative Claude limit, including the original 46 and 20 respectively. The trial retains its 240-launch ceiling, first-party subscription checks and US$0 incremental spend ceiling. Stop and report if Q2 would exceed a limit. Reuse the Task 28 launcher, model matrix, inputs and treatments. Preserve all original receipts.

This amendment was recorded after the stop and before any blinded packet or grade existed. The full 35-anchor set determines the result. Repeat the analysis on the predeclared 17-anchor sensitivity set. Three gates decide the result:

1. Each Q run must exceed each R run in complete anchors.
2. Q mean unflagged unsupported rows must be at most R mean.
3. At least 90% of validated final-row qualifier placements must be material and correctly attached, with zero misstated actions.

Report the original stable-loss, support, review-work and conflict gates individually as diagnostics. Stable complete counts remain descriptive. A difference above three complete anchors between R repeats makes the result inconclusive. An unresolved grade that can change a deciding gate or the repeat veto also makes the result inconclusive. Publish every existing table and add visual-verification cost per document and per qualifier, repeated quotes on a physical page, and the counterfactual launch count for one call per document/page within each Q run.

## Design and authorization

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
| Completeness | Each Q run exceeds each R run in complete anchors and stable complete Q exceeds stable complete R by at least three. |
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

## Decision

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
