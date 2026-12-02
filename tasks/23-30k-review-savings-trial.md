# Task 23 - Held-out 30,000-character review-savings trial

Prepared on 2026-12-02 AEDT on `task/23-30k-review-savings-trial`, stacked
on Task 22 commit `dccf43c`. The user approved the exact scope below for
one live comparison. The general live direction was “no dry run straight
live”.

Task 23 live approval SHA-256 `91991d9a619c899d95e775d597351d624373eaf0b3326e1cd378e4e1714cc47f`.

The user replied “approved” to the exact packet and confirmed that “usage credits are disabled on both ChatGPT and Claude”.
The receipt binds the reviewed launcher SHA-256
`70fc99dfafbff319a53a1a2e1a4c283463456c21742825f320c0df9bd5668552`
from local commit `5c9ae1d`. Five synthetic guard tests and the local
scope-pin verification passed before dispatch.

## Frozen comparison

Both arms use the same six ordered Markdown/PDF pairs, Task 22's
30,000-character target and 40,000-character ceiling, provider and effort
matrix, checker, review policy and reconciliation. The control uses the
original analyze prompt. The treatment uses the same revised evidence
selection prompt as Task 22.

The sealed Task 21 all-105 sizing record and Task 22 v3 comparison scope
supply the source geometry and exclusions. The deterministic draw excludes
26 earlier matches and the six Task 22 documents, leaving 73 eligible. It
selects six held-out documents from six distinct firms, including two in
the 30,001–40,000 band and one in the 60,001–80,000 band. The archive records
nine text analyses, 21 PDF analyses, 46 selected physical pages out of 99,
and a maximum text part of 32,728 characters. Up to six initial checker
calls bring the per-arm estimate to 36 initial calls. Scope preparation used
only archived metadata.

The combined ceiling is 144 launches. Each arm has 72 launches with up to
52 Codex and 20 Claude. The per-arm stage ceilings are 90 analyze attempts,
18 checker attempts and the inherited conditional stage limits. At most
two parser repairs are allowed per logical request, subject to the frozen
payload and context guards. Incremental spend is capped at US$0 on the
original first-party subscriptions with usage credits disabled. Dispatch
requires fresh billing and concurrency checks under the dispatch lock.

| Owner-only artifact | SHA-256 |
| --- | --- |
| [Scope manifest](/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task23/20261202-30k-review-savings-v1/scope.json) | `dddd811b1b535074a475a7d738de43577c082124fc8be2fd668a33d8cc079eab` |
| [Ordered source list](/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task23/20261202-30k-review-savings-v1/sources.csv) | `64b78cb139a2f3525efaf2274400a71faea8a1de3a9c0dc066f40d1ce4f35539` |
| [Approval packet](/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task23/20261202-30k-review-savings-v1/approval-packet.md) | `62e8d769b0ae3fa0e2b8f494857f4b2b632a577df98e4f9abe032b39017949ec` |

## Decision rules

- Require at least one net independently verified avoidable review saved.
  Credit an evidence repair on an exactly matched supported claim or removal
  of an avoidably flagged redundant row whose equivalent call and supporting
  material are independently confirmed to remain. Require equivalent leaf,
  view, scope, conditions, horizon and other material qualifiers. Subtract
  new avoidable flags symmetrically. Losing a valid distinct claim earns
  zero savings.
- Allow at most one fewer supported final call overall and at most one
  fewer among calls with retained support from snapshots longer than 60,000
  characters. Report the two nested counts without adding the losses.
- Require zero newly unflagged materially unsupported claims and retain each
  confirmed critical anchor captured with support by the control. Two
  independent readers use the frozen sources alone to identify clearly
  emphasized actionable current house stances whose exact asset scope,
  horizon or condition is material. An independent resolver closes any
  disagreements before adjudicators see arm results.
- Judge support, equivalent claims, redundancy and review warrant while
  blinded. Lock those judgments before revealing arms or machine flags.
  Report other outcome counts without additional hard gates. An incomplete
  arm or an unresolved judgment that could change the decision is inconclusive.

Before a quality decision, verify both complete arm receipts and the pinned
inputs, launch counts, result files and adjudication locks. Report exact
launches, spend evidence, paired savings and givebacks, supported calls,
newly unflagged unsupported claims, critical-anchor outcomes and per-source
counts.
