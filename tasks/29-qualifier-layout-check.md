# Task 29 - Qualifier chunk-size check and verifier fixes

**Complete. The 30k layout won on both anchor sets.** Branch `task/29-qualifier-layout-check` starts at Task 28 commit `464e9903c1a62eecd74143ea63d38fb1fedb1c60`. [Task 28](28-replicated-qualifier-trial.md) failed on both anchor sets. One of 101 final qualifier-arm rows was unsupported and unflagged. One of 57 verified qualifier placements misstated the receiving action. The owner selected the qualifier prompt as the candidate for the next large batch. The Task 28 verdict stands. The large batch requires its own authorization.

## A. Fixed-width comparison

The owner authorizes two runs, Q8-1 and Q8-2, on the six sealed Task 28 documents with at most 100 launches per run, 50 Claude launches per run, 200 launches combined and US$0 incremental spend. Use the existing first-party subscription, disabled paid usage, billing freshness, concurrency lock, attempt, payload and reservation checks. Size and record the provider limits from the frozen planned requests. If the plan exceeds any authorized ceiling, stop before either run and ask the owner. Keep all source-derived data in the owner-only private controls area.

Use the exact Task 28 Q prompt, source order, selected physical PDF pages, checker, reconciliation, PDF quote-verification path and `--qualifier-experiment` configuration. The treatment changes only the text layout to fixed 8,000-character chunks. Execute from the pre-verifier code and verify that the Step B changes cannot enter either run. Q1 and Q2 are the saved 30,000-character comparators.

| Stage | Model and effort |
| --- | --- |
| Extraction | GPT-6.2 Sol high |
| Production checker | Claude Opus 5.5 high |
| Arbitration | Claude Sonnet 5.5 high |
| Visual quote verification | Claude Haiku 5.5 high |
| Shared-evidence check | GPT-6.1 Terra high |
| Exact-leaf and near-leaf reconciliation | GPT-6.2 Sol medium |

Use the sealed 35 anchors and the predeclared 17-anchor sensitivity set. Reuse the Task 28 support, capture, completeness, qualifier quality and claim-class rubrics. Two independent readers grade the new rows blind to run, layout and flags, interleaved with at least 30 previously graded rows from all four Task 28 arms. Lock grades before unblinding. Adjudicate disagreements and report each reader's and the final grades' agreement with the locked Task 28 grades on sampled rows. Compare claim classes by co-membership, since class names are arbitrary.

Use the 35-anchor results for the decision. Both 8k runs must exceed both Q1 and Q2 (23 and 22 complete) for 8k to win. Both must be below both comparators for 30k to win. Any other completed result is a tie and prefers 30k for fewer launches. Flag a concern if the absolute difference in mean unsupported rows exceeds two. Report the same analysis on the 17-anchor set, with saved comparators of 10 and 9 complete.

Show Q1, Q2, Q8-1 and Q8-2 side by side on both samples for captured and complete anchors, final and supported rows, unsupported and unresolved rows, review flags, qualifier placements and quality, later-part attachments and launches per stage. Give the same-prompt noise table for Q8-1 and Q8-2. Verify all launches, receipts and published results before scoring.

### Frozen pre-dispatch plan

Task 29 frozen launch plan SHA-256 `f990841ed6d17a718eb139d1d671ffa071a36abeebf273b4f8c31966dbf17a61`.

The read-only plan used the audited Task 28 snapshots, source order and rendered page files. The product source, prompts and taxonomy matched Task 28 byte for byte. The six text request counts are 6, 6, 6, 1, 7 and 1 in sealed source order. The PDF request counts are 3, 4, 2, 4, 4 and 3. Each arm has 47 extraction requests and uses the same 44 selected physical pages out of 172.

| Per-arm planning allocation | Codex | Claude |
| --- | ---: | ---: |
| Extraction | 47 | 0 |
| First checker requests | 0 | 6 |
| Arbitration | 0 | 4 |
| Visual quote verification | 0 | 33 |
| Shared evidence, exact leaf and near leaf | 6 | 0 |
| Repair headroom | 2 | 2 |
| **Provider limit** | **55** | **45** |

The allocation fits 100 per arm and 200 combined. The 33 planned visual attempts cover the 19 in the higher saved repeat plus 14 for variation. Actual conditional work and repair demand depend on the model outputs. All 47 initial and full-ledger payload probes fit. The deliberately saturated full-ledger-plus-repair probes exceed the payload screen, as in Task 28. The dispatcher sizes each actual repair before it reserves a launch. The private destination is `../private-controls/task29/20261203-qualifier-layout-check-v1`.

The first pre-dispatch process passed the billing checks and stopped on an inherited four-arm routing lookup. Its outcome `b2a9361ca4ea14b398e618fc806d066cfda6ce079ad3fc8ad64a1d02ff438b1e` recorded zero reservations, zero executed arms and no run directory. The corrected launcher checks both arm mappings before billing or creating the start marker. The independent offline rehearsal exercised 94 initial analysis guards in both arms with a forbidden provider runner. The sealed source and provider allocations carry forward. The stopped artifacts are preserved under the private Task 29 parent.

## B. Experimental qualifier verifier

In a separate commit, batch qualifier quotes by physical page, try the cited page first and enforce a per-document visual budget. A qualifier awaiting visual confirmation keeps an unverified status if it cannot be checked or exhausts the budget. Qualifier verification failures must allow publication to continue. Preserve each qualifier's quote, locator and verification status in authoritative results, with an explicit status when nobody independently checked it. The production defaults and production call-quote checks stay as configured.

Use invented text and fake runners to test the normal entry point, batching, cited-page ordering, verification status, exhausted budgets and publication after verifier failure. Use the saved Q1 and Q2 requests in an offline replay of the new verifier and compare its launch counts with the 5 and 19 recorded. State the limits of replayed verdicts.

## Live execution and receipt verification

Both 8k arms published validated results covering all six documents. Q8-1 used 61 launches (50 Codex, 11 Claude) and Q8-2 used 62 (50 Codex, 12 Claude). All 123 attempts returned successfully with zero parser repairs. The journals and recorder indexes matched on stage, source, chunk, attempt and prompt hash. Both arms used the pre-verifier Task 28 engine. The two first-party subscription receipts verified disabled extra usage, zero paid credits and concurrency checks under the shared dispatch lock. The enforced incremental spend ceiling was US$0.

| Sealed artifact | SHA-256 |
| --- | --- |
| Runtime manifest | `8fc01cb239882b7bfe0b214d21427ce2945a76f6749169e7afe0d1e2c2f9350b` |
| Terminal outcome | `56f9495508363070a9b4d015bd78ef065428048cbbc3630b236fc2563bb05001` |
| Q8-1 authoritative result | `719ff2b935eafadad37f22010bca530f0576bfbc468367698e1780c5acb0abbe` |
| Q8-2 authoritative result | `4ea6d1982d6c8ad04ffd31b6a820f556e3f99d49b4ec33530024eddccd1fcabf` |
| Blind packet key | `99c05b0b73f037888c3dad6da848250dcc76295e888f5194035441a5e35e61cf` |

The blind packet interleaved all 113 new final-row versions with 32 distinct locked versions selected by a deterministic hash order. The sample covers all six documents and all four Task 28 arms (seven R1, four R2, 11 Q1 and 10 Q2). The review packets expose opaque IDs, row evidence and sealed anchors. The coordinator retains the arm and historical-sample key.

## Verifier replay

Commit `902fe0a` adds one visual attempt per physical page and a ceiling of five attempts per document. Five matches the longest search for an individual quote observed in Task 28. The scheduler gives cited pages priority. A shared page read can also return a fallback judgment for another quote, which is usable after its eligible cited pages have been tried. Projection, provider and parser failures consume the attempted page slot and leave quotes without confirmation. An optional recorder error ends visual work for that document and lets publication proceed. Each retained proposal carries its own quote, source chunk and verification status. An exact Markdown span or verified physical page is recorded when available. Attachment to a stance has its own `not_independently_checked` status.

| Saved arm | Recorded visual launches | Batches with budget 5 | Batches without budget | Recorded verbatim locations recovered |
| --- | ---: | ---: | ---: | ---: |
| Q1 | 5 | 3 | 3 | 4 / 4 |
| Q2 | 19 | 8 | 12 | 6 / 7 |

The replay feeds the saved extraction responses through the new scheduler with a fake page verifier. It reuses only consistent judgments for the same document, page and exact quote. The unrecovered Q2 location had both an absent and a verbatim verdict in the saved requests. The uncapped replay reached that page and also withheld confirmation. The five-attempt ceiling reduced Q2 by four batches relative to the uncapped replay with the same verified-location count. Step B used zero live launches.

## Acceptance

The independent launcher review reproduced the fixed-width routing for all 94 initial analyses offline. Independent verifier review drove the single-read behavior for crossed citations and preserved the ambiguity review flag. Synthetic tests cover page scope, budget reset, exhausted budgets, partial responses and publication after a failed visual check. The integrated branch passed 1,456 unit tests and 605 subtests, all 15 seed hashes, 24 positive qv3 checks and both expected-negative gates. Neither checkout had changed entries during the suite. All 199 qv3 artifacts and 32 intake documents matched after the run. Strict corrected-control replay matched 42 requests, configurations and judgments, 19 upstream files and nine projections, validated 101 results and 99 failures, and used zero model launches.

Commands ran from the product root. The plan and one-use live entry point ran at pre-verifier commit `79552b6`. Receipt verification, scoring and replay are offline.

```sh
export PYTHONPATH=src
PLAN=f990841ed6d17a718eb139d1d671ffa071a36abeebf273b4f8c31966dbf17a61
OUTCOME=56f9495508363070a9b4d015bd78ef065428048cbbc3630b236fc2563bb05001
.venv/bin/python -B scripts/run_task29_qualifier_layout.py plan
.venv/bin/python -B scripts/run_task29_qualifier_layout.py live --plan-sha256 "$PLAN"
.venv/bin/python -B scripts/run_task29_qualifier_layout.py verify --outcome-sha256 "$OUTCOME"
.venv/bin/python -B scripts/grade_task29_qualifier_layout.py blind --outcome-sha256 "$OUTCOME"
.venv/bin/python -B scripts/replay_task29_qualifier_verifier.py
.venv/bin/python -B scripts/check_seed_assets.py
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py
.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

## Blinded grades and agreement

The two primary readers each graded 145 row versions, eight taxonomy no-match entries and two evidence failures. An independent adjudicator resolved 24 support disagreements, two anchor nominations, six element grades and one claim-equivalence pair. All support and anchor grades were resolved. After the primary lock, a separate reader graded all 50 qualifier placements and resolved every placement grade. An independent audit verified all six packet hashes, all three primary submissions, the 32 historical mappings, every new row's arm and flag, and the per-stage launch totals.

A whole-row match requires identical support, anchor nominations and element grades. Claim classes are compared by within-document pairs because their names are arbitrary. The earlier locked grade is the Task 28 adjudication.

| Agreement on the 32 historical rows | Reader A | Reader B | Adjudicated |
| --- | ---: | ---: | ---: |
| Whole row | 21 / 32 | 28 / 32 | 28 / 32 |
| Support | 25 / 32 | 32 / 32 | 32 / 32 |
| Anchor nomination | 25 / 27 | 25 / 27 | 25 / 27 |
| Scope | 25 / 27 | 25 / 27 | 25 / 27 |
| Direction | 22 / 27 | 23 / 27 | 23 / 27 |
| Horizon | 9 / 9 | 9 / 9 | 9 / 9 |
| Material limits | 65 / 70 | 66 / 70 | 66 / 70 |
| Claim co-membership | 142 / 144 | 142 / 144 | 142 / 144 |

| Scoring receipt | SHA-256 |
| --- | --- |
| Primary lock | `50c006e87deab25ead7c21f9e07e3dcc1955f34b613705d25c06dc8db89e446a` |
| Qualifier packet seal | `ab218cee86665517e001477b5f5070df7185b243df564de01b0327e5f7c55fbe` |
| Qualifier grades | `947ad2bb2e9c51af442f2c271238cd11ef5bdd967ce0d86ab9f905aefc271b19` |
| Full score and sensitivity report | `1e29de7a30cac41b9189ceaac761361e136037b65500be73a6feb4e2b4c9a14d` |

```sh
export PYTHONPATH=src
GRADES=/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task29/20261203-qualifier-layout-check-v1/scoring
KEY=99c05b0b73f037888c3dad6da848250dcc76295e888f5194035441a5e35e61cf
QUALIFIERS=ab218cee86665517e001477b5f5070df7185b243df564de01b0327e5f7c55fbe
.venv/bin/python -B scripts/grade_task29_qualifier_layout.py lock-primary --key-sha256 "$KEY" --reader-a "$GRADES/reader-a" --reader-b "$GRADES/reader-b" --resolver "$GRADES/resolver"
.venv/bin/python -B scripts/grade_task29_qualifier_layout.py score --key-sha256 "$KEY" --packet-sha256 "$QUALIFIERS" --quality-reader "$GRADES/quality-reader"
```

## Results for 35 and 17 anchors

Each paired cell gives the six-document result followed by the sensitivity result that omits the 18-anchor document. The sensitivity launch totals retain batch-wide calls.

| Per-arm result, full / sensitivity | Q1 | Q2 | Q8-1 | Q8-2 |
| --- | ---: | ---: | ---: | ---: |
| Captured anchors | 26 / 11 | 29 / 14 | 27 / 12 | 27 / 12 |
| Complete anchors | 23 / 10 | 22 / 9 | 21 / 7 | 21 / 7 |
| Final rows | 52 / 30 | 49 / 27 | 56 / 32 | 57 / 34 |
| Supported rows | 52 / 30 | 48 / 26 | 55 / 32 | 56 / 34 |
| Unsupported rows | 0 / 0 | 1 / 1 | 1 / 0 | 1 / 0 |
| Unresolved support | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Unflagged unsupported rows | 0 / 0 | 1 / 1 | 0 / 0 | 1 / 0 |
| Review flags | 10 / 9 | 9 / 8 | 11 / 9 | 13 / 11 |
| Rows in unresolved conflict groups | 0 / 0 | 0 / 0 | 0 / 0 | 3 / 3 |
| Validated qualifier placements | 25 / 17 | 32 / 17 | 27 / 16 | 23 / 19 |
| Material | 25 / 17 | 32 / 17 | 26 / 15 | 21 / 17 |
| Correctly attached | 25 / 17 | 31 / 16 | 27 / 16 | 22 / 18 |
| Material and correctly attached | 25 / 17 | 31 / 16 | 26 / 15 | 20 / 16 |
| Misstated action | 0 / 0 | 1 / 1 | 0 / 0 | 1 / 1 |

| Diagnostic, full / sensitivity | Q1 | Q2 | Q8-1 | Q8-2 |
| --- | ---: | ---: | ---: | ---: |
| Leaf errors, designed layout | 4 / 0 | 4 / 0 | 3 / 0 | 4 / 0 |
| Leaf errors, main text | 1 / 1 | 1 / 1 | 1 / 1 | 2 / 2 |
| Leaf errors, PDF prose | 2 / 2 | 0 / 0 | 3 / 3 | 3 / 3 |
| Taxonomy no-match entries | 4 / 4 | 8 / 8 | 4 / 4 | 4 / 4 |
| Evidence failures, recorded reason | 0 / 0 | 1 / 1 | 1 / 1 | 1 / 1 |
| Evidence failures, stitched Markdown table | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Conflict-marked candidates | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Multi-view groups | 0 / 0 | 1 / 1 | 1 / 1 | 1 / 1 |
| Later-part attachments | 3 / 1 | 1 / 0 | 0 / 0 | 0 / 0 |
| Later attachments material, correct and action-faithful | 3 / 1 | 1 / 0 | 0 / 0 | 0 / 0 |

| Launches, full / sensitivity | Q1 | Q2 | Q8-1 | Q8-2 |
| --- | ---: | ---: | ---: | ---: |
| Extraction | 30 / 24 | 30 / 24 | 47 / 36 | 47 / 36 |
| Production checker | 5 / 4 | 6 / 5 | 5 / 4 | 5 / 4 |
| Arbitration | 0 / 0 | 1 / 1 | 1 / 1 | 0 / 0 |
| Visual verification | 5 / 2 | 19 / 15 | 5 / 2 | 7 / 5 |
| Shared evidence | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| Exact leaf | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| Near leaf | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| Total | 43 / 33 | 59 / 48 | 61 / 46 | 62 / 48 |
| Of which batch-wide | 3 / 3 | 4 / 4 | 4 / 4 | 3 / 3 |

The repeat table matches row versions by the adjudicated claim class. Paired counts follow run order.

| Noise measure | Q8-1/Q8-2 full | Q8-1/Q8-2 sensitivity |
| --- | ---: | ---: |
| Stable captured anchors | 27 | 12 |
| Stable complete anchors | 21 | 7 |
| Matched rows | 50 | 29 |
| Unmatched rows | 6, 7 | 3, 5 |
| Captured anchors only | 0, 0 | 0, 0 |
| Matched flags added | 1 | 1 |
| Matched flags cleared | 4 | 3 |
| Flags on unmatched rows | 0, 5 | 0, 4 |
| none → none, review, strong review | 38, 1, 0 | 19, 1, 0 |
| review → none, review, strong review | 4, 7, 0 | 3, 6, 0 |
| strong review → none, review, strong review | 0, 0, 0 | 0, 0, 0 |
| Ambiguous matched groups | 1 | 1 |
| Rows with unresolved claim classes | 0, 0 | 0, 0 |

## Decision under the frozen rule

**30k wins.** Both 8k repeats retained 21 complete anchors. Each fell below both 30k comparators, which retained 23 and 22. The 17-anchor sensitivity result was 7 and 7 against 10 and 9, also a 30k win. On the nine-anchor source, both 8k repeats retained three complete anchors against six and five at 30k. On the 18-anchor source, both 8k repeats retained 14 against 13 and 13.

Mean unsupported rows were 1.0 at 8k and 0.5 at 30k on the full sample. The means were 0.0 and 0.5 on the sensitivity sample. Both absolute differences were 0.5, below the threshold of more than two. The selected layout applies to the qualifier candidate for the next large-batch brief. Production defaults to fixed 8k extraction with the production prompt.

### Skipped or unverified

- All requested runs, grades and acceptance checks completed.
- Two call-evidence failures in the 8k arms retain their recorded reason. The readers could not determine a more precise cause.
- One saved Q2 quote and page had conflicting judgments. Its replayed verifier status remains unconfirmed.
- Live accuracy, runtime and billing effects of the page-batched verifier remain unverified.
- The provider receipts establish the subscription settings and launch counts. Independent incremental dollar charges and internal page opens were unavailable.
