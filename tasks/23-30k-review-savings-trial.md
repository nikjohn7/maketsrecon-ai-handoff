# Task 23 - Held-out 30,000-character review-savings trial

Completed on 2026-12-02 AEDT. The treatment failed both the avoidable
review-savings and critical-anchor gates. Production retains fixed
8,000-character chunks under [Task 20](20-whole-document-extraction.md).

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

## Live execution

Fresh billing and concurrency checks passed under the dispatch lock. Both
first-party subscription routes verified disabled usage credits. The
approved incremental spend ceiling was US$0. Actual expenditure was
unreported. The one-use run finished in 53 minutes 13 seconds.

Each arm used 37 launches of its 72-launch ceiling, including 32 Codex and
five Claude launches. The pair used 74 of 144 allowed launches. Each arm
ran nine text analyses, 21 PDF analyses, five checker calls, one shared
evidence judgment and one near-leaf reconciliation judgment. All 74
requests returned, with zero parser repairs. The read-only terminal
verifier matched the sealed input geometry, both launch journals, recorder
indexes, attempt records and validated authoritative results.

## Blinded adjudication

Independent readers established 44 critical source anchors from the
frozen source material. The closed source-only seal preceded adjudication
of arm outputs. Phase A judged the support of 112 unique call versions.
Phase M considered 48 possible equivalent pairs. Phase B judged review
warrants for all 112 versions. Two independent receipts and a resolver
receipt were locked per phase, for nine adjudication receipts. The early
warrant packets qualified for use after byte-for-byte comparison with the
formal packets. The original and corrected offset receipts remain archived.

## Results

| Outcome | Control | Treatment |
| --- | ---: | ---: |
| Final rows | 56 | 56 |
| Supported rows | 49 | 52 |
| Supported rows from snapshots over 60,000 characters | 1 | 1 |
| Unsupported rows | 7 | 4 |
| Unflagged unsupported rows | 1 | 1 |
| Unresolved support judgments | 0 | 0 |
| Raw review flags | 28 | 25 |
| Captured critical anchors out of 44 | 30 | 33 |

The same unsupported claim was unflagged in both arms, giving zero newly
unflagged materially unsupported claims. The overall support, long-source
support and newly unflagged unsupported gates passed.

Of 39 aligned pairs, three raw flags cleared and four were added. Flagged
pairs went from 16 to 17. Each arm had 17 unmatched rows, and flags on
those rows fell from 12 to eight. Blind review found the three control
passages on the cleared paired rows substantively supported. Those
changes earned zero evidence-repair credits. There were zero redundant
row credits and zero givebacks. The net verified avoidable savings were
zero, below the required one.

Both arms captured 27 of the same critical anchors. The treatment added
six and lost three captured by the control, while both arms missed eight.
Two lost anchors involved material scope differences in the treatment.
The other had an equivalent supported treatment call whose shorter
evidence lacked required material grounding.

| Frozen input position | Final rows | Review flags | Supported | Unsupported |
| --- | ---: | ---: | ---: | ---: |
| 1 | 3 → 3 | 1 → 1 | 2 → 2 | 1 → 1 |
| 2 | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| 3 | 1 → 1 | 1 → 0 | 1 → 1 | 0 → 0 |
| 4 | 26 → 27 | 15 → 12 | 25 → 26 | 1 → 1 |
| 5 | 5 → 5 | 3 → 2 | 3 → 5 | 2 → 0 |
| 6 | 21 → 20 | 8 → 10 | 18 → 18 | 3 → 2 |

Position 3 supplied the supported row from a snapshot over 60,000
characters in each arm. All positions had zero unresolved support
judgments.

## Completion evidence

Independent review reproduced the aggregate decision and checked sealed
case attributions. The scorer at local commit `26126aa` has SHA-256
`349cdd1bf6753a906706b460113c8917742c3415ddac9a64fc16b31774d73654`.
The owner-only records under the approved destination bind the scorer,
source-only reference, terminal outcome and three phase locks.

| Owner-only artifact | SHA-256 |
| --- | --- |
| `billing-preflight.json` | `7108de2256ff6dfa852257665543bd80da2307d0d111efc07840af859838b7ed` |
| `mixed-provider-billing-preflight.json` | `22e60c28e74c92830964a3dfe4dfa48be53ab5bc6c0bd7a49e34a7c86b564ae8` |
| `live/runtime.json` | `3d8a56c6b745e51c0b32cc6e2767cbfe66e24ffd8fb7b76edc4cf61b389d884b` |
| `live/outcome.json` | `b2c898573f7adcff119cc56340669b0a7d5a141cf70e3688e12b63907f7f4dfa` |
| `critical-reference/seal.json` | `1e07accaefeb837fb3e93f5e82c573e152e9d659950be7e89e057a264cc3ff31` |
| `adjudication/coordinator/phase-a-lock.json` | `abf3166678d7ae34e931b2b7496049b7b940b405fe2877e45f5628efc9031281` |
| `adjudication/coordinator/phase-m-lock.json` | `27b0dcd5e029ccee2355ffdc6eb2eb52adcd582b64a238151ad8e831289b2879` |
| `adjudication/coordinator/phase-b-lock.json` | `3eb795eb652d283cf6ff7689732fcc4357a6cc0c5e6f450455c08e9521e2726a` |
| `adjudication/coordinator/score.json` | `4d8efd218b608d3784647658710b43b20023cbd455b0b8dfb801251308173c02` |

```sh
env PYTHONPATH=src .venv/bin/python -B scripts/run_task23_review_savings.py verify-result \
  --launcher-sha256 70fc99dfafbff319a53a1a2e1a4c283463456c21742825f320c0df9bd5668552 \
  --approval-sha256 91991d9a619c899d95e775d597351d624373eaf0b3326e1cd378e4e1714cc47f \
  --outcome-sha256 b2c898573f7adcff119cc56340669b0a7d5a141cf70e3688e12b63907f7f4dfa
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q \
  tests/unit/test_task23_review_savings_launch.py tests/unit/test_task23_review_savings_adjudication.py \
  tests/unit/test_task22_evidence_adjudication.py tests/unit/test_task22_evidence_launch.py \
  tests/unit/test_task22_evidence_comparison.py tests/unit/test_task22_analyze_prompt.py \
  tests/unit/test_task21_mixed_comparison.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONPATH=src MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

Read-only terminal verification passed. The 102 targeted tests and all 15
seed pins passed. The qv3 host check exited 0 after 1,330 unit tests,
588 subtests, 24 positive qv3 checks and two expected-negative fixture
checks. All 199 fixtures and 32 intake documents retained their pinned
hashes. Strict corrected-control replay matched 42 recorded requests,
configurations and judgments. These checks made zero model launches.
