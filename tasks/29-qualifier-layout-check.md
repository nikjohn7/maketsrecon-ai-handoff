# Task 29 - Qualifier chunk-size check and verifier fixes

**In progress.** Branch `task/29-qualifier-layout-check` starts at Task 28 commit `464e9903c1a62eecd74143ea63d38fb1fedb1c60`. [Task 28](28-replicated-qualifier-trial.md) failed on both anchor sets. One of 101 final qualifier-arm rows was unsupported and unflagged. One of 57 verified qualifier placements misstated the receiving action. The owner selected the qualifier prompt as the candidate for the next large batch. The Task 28 verdict stands. The large batch requires its own authorization.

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

## Acceptance

Obtain an independent review and resolve findings. Run the full unit suite, seed asset check, qv3 positive and expected-negative gates and strict corrected-control replay. Record exact commands, results, the layout decision and checks skipped or unverified. Update `STATE.md`. Commit locally with the verifier changes isolated in their own commit. Keep run artifacts, client evidence and grades out of Git.
