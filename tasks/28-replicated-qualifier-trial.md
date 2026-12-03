# Task 28 - Replicated six-document qualifier trial

In preparation on 2026-12-03 AEDT on `task/28-replicated-qualifier-trial`, stacked on Task 27 at `9976619`.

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
