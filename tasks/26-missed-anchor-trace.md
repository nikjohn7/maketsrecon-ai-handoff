# Task 26 - Trace the anchors missed by every pilot run

Completed offline on 2026-12-03 AEDT on `task/26-missed-anchor-trace`, based on
`task/25-pilot-noise-and-qualifier-gaps` at `c2ff7b9`. The carry-through fix
is in `fe3486c`.

## Objective and inputs

[Task 25](25-pilot-noise-and-qualifier-gaps.md) found that all four pilot
runs missed 20 of the 41 agreed anchors. Fourteen have primary wording on
selected PDF pages. Trace the misses to their first observable loss and
measure whether the PDF wrapping issue also affected call evidence. Use the
frozen [Task 24](24-qualifier-slot-pilot.md) artifacts and Task 25 receipts.
Keep source wording and per-candidate review receipts in private controls.

## Work and acceptance

1. Trace each of the 20 anchors in R1, R2, Q1 and Q2 through raw extraction,
   taxonomy mapping, evidence checks, checker verdicts, assembly and
   reconciliation. Report the first loss by the anchor's primary wording
   site and retain the supporting path and any competing candidates.
2. Account for every saved call candidate that failed evidence validation.
   Classify line wrapping or hyphenation, scrambled text layer, wrong page,
   non-verbatim wording or absent wording. Replay PDF failures through the
   existing Task 25 normalization and have an independent reader confirm
   each newly matching quote on the frozen image. Report saved checker
   verdicts and which recoveries concern the 20 missed anchors.
3. Trace the `superseded_by_reconcile` path and carry qualifiers from a
   replaced row to its surviving same-view row when the saved reconciliation
   judgment equates the claims. Gate the carry-through on
   `--qualifier-experiment`. Replay the saved Q runs and cover the behavior
   with fake-runner tests using invented text.
4. Count raw `conflict` markers, multi-view leaf groups, arbitrations and
   unresolved conflicts per arm. Use the locked grades for supported and
   unsupported opposing candidates, with missing grades counted separately.
5. Review the fix independently. Run the full unit suite, seed asset checks,
   qv3 positive and expected-negative gates, and strict corrected-control
   replay. Record the checks, tables and unverified items here. Update
   `STATE.md` and commit the fix separately from the report. Keep commits local.

## Boundaries

Zero product model launches. Record the launch count for any skipped live
work. Steps 1, 2 and 4 are analysis only. Use Task 25's existing PDF
normalization without tuning. Preserve production evidence validation, the
production prompt, all defaults and model settings, and the read-only POC.

## Verified inputs and checks

The audit recomputed the 20 missed anchors from the two sealed reader lists,
the resolver's 41 agreed pairs and the locked Task 24 grades. It verified
all 63 recorded attempts and four authoritative result hashes. Across the
80 anchor/run cells it checked 338 candidate paths through raw response
slots, checker indexes, failures, assembly membership, decision roles and
result lineage. The opaque receipts retain the selected paths and alternate
candidates. The verifier reused the Task 24 source geometry and frozen page
images and read the pilot and Task 25 archives in place.

Owner-only receipts are in
`../private-controls/task26/20261203-missed-anchor-trace-v1`.

| File | SHA-256 |
| --- | --- |
| `main-text-anchors.json` | `6a4c16871a3202f7ed7680b524564ab7c2e860e7faf2d66a8e43fc2aab6057d5` |
| `pdf-anchors.json` | `1cfb54e8bb9d658fefdf6263cb859d9799d57878b5fdb68b4fef8f3aa6b9759a` |
| `call-evidence.json` | `a4d8459c42095a0631c8e2f2e9d884989b58f7551d483e2f8632aee9f281ded7` |
| `reconciliation-replay.json` | `7f7f21ec7351d4a9ebaff7ca586d94777a40daea95df2b50abffb78f85d6ec5f` |
| `conflicts.json` | `d3f0b1d63fa71164a62194de31f628d135da9c3eddec93dbcdada75817507fc6` |
| `task26_saved_audit.py` | `c0723c57a44213044d423b91e4a248a27583a71c888d4c70b7d7974aac02055c` |
| `task26_verify_traces.py` | `25f5f626115f61c32bb7fb88db874ea56bc6fc2181cd5c4dabe92b477fbcd28a` |

```sh
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B -m pytest \
  -p no:cacheprovider -q --tb=short tests/unit/test_task24_qualifiers.py \
  tests/unit/test_result_producer.py tests/unit/test_stage_recording.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
  MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
TASK26_PRIVATE=../private-controls/task26/20261203-missed-anchor-trace-v1
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:scripts .venv/bin/python -B \
  "$TASK26_PRIVATE/task26_verify_traces.py" "$TASK26_PRIVATE"
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:scripts .venv/bin/python -B \
  "$TASK26_PRIVATE/task26_saved_audit.py" replay
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:scripts .venv/bin/python -B \
  "$TASK26_PRIVATE/task26_saved_audit.py" conflicts
```

- The independent review passed 101 focused tests. The synthetic fixtures
  exercised recency using dates in the invented source text. The final tests
  cover the default-off path, same-claim carry, distinct claims, opposing
  views, later same-view and changed-view outcomes, and rejection of orphaned
  or incorrectly attached qualifiers after rehashing. The reconcile CLI
  exposes the switch and records it in the opt-in summary.
- All 15 seed pins passed. The host Chromium wrapper passed 1,370 unit tests
  and 589 subtests, all 24 positive qv3 checks and both expected-negative
  checks for missing and altered references. It reverified 199 qv3 artifacts
  and 32 intake documents and reported zero directory or file changes in
  both checkouts during the gate.
- Strict corrected-control replay matched 42 recorded requests, configurations
  and judgments, checked 19 upstream files and nine projections, and
  validated 101 results and 99 failures. The replay and pilot audit launched
  zero product models.

## Results

### 1. First loss for the anchors missed by every run

The wording site is the resolver's sealed primary site. Each cell checks
all saved Markdown and PDF responses for that source. An emitted stance must
express the adopted direction and substantive scope. Capture also requires
the sealed locked leaf. For an emitted stance with several paths, the cell
records the first stage at which its last qualifying path was lost. A
qualifying path can pass through a same-view merge before a later decision
displaces it. Wrong leaf or scope records a different valid mapping or an
emission that covered a different scope. `Taxonomy` records an explicit
`taxonomy_no_match` on the scoped stance. The locked grades cover final row
versions.

| Primary wording site | Anchor ID prefix | R1 | R2 | Q1 | Q2 |
| --- | --- | --- | --- | --- | --- |
| Main text | `2d855f0155e6` | Never emitted | Never emitted | Never emitted | Never emitted |
| Main text | `2f113e6c30cf` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |
| Main text | `adadfabf9039` | Taxonomy | Taxonomy | Leaf or scope | Leaf or scope |
| Main text | `be8249bc776f` | Never emitted | Never emitted | Never emitted | Never emitted |
| Main text | `ce96dba0b1af` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |
| Main text | `da654113aff1` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |
| Selected PDF prose | `0eab6139593a` | Taxonomy | Taxonomy | Taxonomy | Taxonomy |
| Selected PDF prose | `313d7681d4b6` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |
| Selected PDF prose | `6cda75b1b7bd` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |
| Selected PDF prose | `7168e59e812b` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |
| Selected PDF prose | `e6bef33c79ed` | Assembly | Leaf or scope | Assembly | Assembly |
| Selected PDF prose | `f3d9fa471b57` | Taxonomy | Taxonomy | Taxonomy | Taxonomy |
| Designed layout | `2599403802dc` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |
| Designed layout | `347477cbce43` | Taxonomy | Taxonomy | Reconciliation | Reconciliation |
| Designed layout | `39e0dda32cd4` | Taxonomy | Taxonomy | Reconciliation | Reconciliation |
| Designed layout | `64fe41ab7f45` | Taxonomy | Leaf or scope | Leaf or scope | Leaf or scope |
| Designed layout | `6b49a1160354` | Taxonomy | Leaf or scope | Leaf or scope | Leaf or scope |
| Designed layout | `75fa6129d32d` | Taxonomy | Taxonomy | Taxonomy | Taxonomy |
| Designed layout | `cf3e0148e423` | Taxonomy | Leaf or scope | Leaf or scope | Leaf or scope |
| Designed layout | `eb78a29fa856` | Leaf or scope | Leaf or scope | Leaf or scope | Leaf or scope |

For `e6bef33c79ed`, the correctly mapped candidate expresses the narrower
selection within its grounded reasoning or validated qualifier in R1, Q1
and Q2. The shared-evidence decisions `dec_39189ea5…`, `dec_5c296963…` and
`dec_42f7a47e…` displace those paths. A definition requiring a dedicated
candidate asset slot would move these three cells from assembly to leaf or
scope. The two Q2 Markdown attempts for `347477cbce43` and `39e0dda32cd4`
fail evidence. Their separate PDF paths reach reconciliation. All paths
with a qualifying direction, scope and leaf were gone by publication.

| First loss | Main text | Selected PDF prose | Designed layout | Total |
| --- | ---: | ---: | ---: | ---: |
| Never emitted | 8 | 0 | 0 | 8 |
| Wrong leaf or scope | 14 | 13 | 17 | 44 |
| `taxonomy_no_match` | 2 | 8 | 11 | 21 |
| Evidence validation failed | 0 | 0 | 0 | 0 |
| Checker rejected | 0 | 0 | 0 | 0 |
| Displaced in assembly | 0 | 3 | 0 | 3 |
| Displaced in reconciliation | 0 | 0 | 4 | 4 |
| **Total** | **24** | **24** | **32** | **80** |

Seventy-three of 80 cases lost the stance by extraction or taxonomy
mapping, including 49 of 56 cases whose primary site was on a PDF page.

### 2. Call evidence failures and normalization replay

The source and final ledgers contain the same 24 hard call-evidence failures.
All 24 reproduced using the saved spans and their current Markdown chunks.
The four arms emitted 172 candidates from PDF requests with zero hard
call-evidence failures. A supplemental check ran the Task 25 normalization
on all 24 Markdown spans against the saved PDF copies, first on the cited
page and then on every page to check for a page-placement error. An
independent reader and the lead inspected the two cited frozen page images.
The three Q1 spans join a strategy cell to separately placed prose. The
21 Q2 spans concatenate table headings or ranking rows with the separate
legend, including translations of symbols into words.

| Cause | R1 | R2 | Q1 | Q2 | Total | Full span matched after PDF normalization |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Line wrapping or hyphenation | 0 | 0 | 0 | 0 | 0 | 0 |
| Scrambled text layer | 0 | 0 | 0 | 0 | 0 | 0 |
| Wrong page | 0 | 0 | 0 | 0 | 0 | 0 |
| Non-verbatim wording | 0 | 0 | 3 | 21 | 24 | 0 |
| Wording absent | 0 | 0 | 0 | 0 | 0 | 0 |
| **Total** | **0** | **0** | **3** | **21** | **24** | **0** |

The saved checker answered pass on all three questions for 20 failed
candidates (Q1 2, Q2 18), with 16 decisive and four adequate strength
ratings. Four candidates had at least one unclear answer (Q1 1, Q2 3).
None had a saved fail answer. There were zero new matches, so there were
zero recovered quotes with a checker verdict, zero recovered missed anchors
and zero newly matching quotes requiring a page-image verdict. The
evidence failures include the two same-scope Q2 attempts described above.
`6b49a1160354` and `eb78a29fa856` had alternative scope or view leads in
the failed spans. The receipts identify the candidates and checker indexes.

### 3. Reconciliation carry-through

The exact-scope gate groups existing rows by firm and leaf. A mixed-view
group enters deterministic precedence. The winner can supersede rows
sharing its view when another view is also present. `Tracker.exact` records
`reconcile_exact_precedence`, writes `superseded_by_reconcile` and links
the losing calls as displaced lineage. The saved failures below held the
qualifiers. Each ID is shown by its prefix. The Q1 and Q2 same-view
failures each held the two units `a83db1ca46cc…` and `d075ab62a50e…`.

| Arm | Displaced qualifier source calls | Precedence decision | Failure | Winning call and result |
| --- | --- | --- | --- | --- |
| Q1 same view | `cal_09d796cf…`, `cal_1bfc1f96…` | `dec_dd8dc5e5…` | `fai_f08cf663…` | `cal_4a66f6e8…` → `res_93bc7150…` |
| Q2 same view | `cal_b603b99a…`, `cal_1bfc1f96…` | `dec_f61bd41b…` | `fai_b18d9624…` | `cal_59a240ef…` → `res_5a928439…` |
| Q1 different view | `cal_1c41d2c8…` | `dec_40a07ea0…` | `fai_4fd56c19…` | `cal_f665d883…` → `res_56441152…` |

All three decisions used confidence precedence and carried the recorded
`distinct_claims` judgment. Task 25's reader identified equivalent
same-view receivers for four emissions. The experimental carry uses the
recorded `same_claim` judgment for the precedence group as its authority.

Use `--qualifier-experiment` on both the extraction and separate reconcile
commands to exercise the feature from source to result. The materialized
final row can receive the displaced qualifier when the exact decision says
`same_claim`, the views match and the exact winner still contributes that
view after near-leaf reconciliation. The qualifier keeps its source
location and candidate identity. The replaced call stays in displaced
lineage and retains its failure record. The validator accounts for each
qualifier on an eligible result or explicit failure.

The replay took the saved Q source-stage outputs and fed the two recorded
reconciliation responses per arm through their original parsers. Both
switch settings matched the saved requests, prompts and configurations.
The comparison matched result IDs, versions, displays and lineage and every
failure record. It excluded the new processing references and run timestamp.

| Saved reconciliation replay | Q1 | Q2 |
| --- | ---: | ---: |
| Requests matched per switch setting | 2 | 2 |
| Exact precedence groups | 2 | 2 |
| Exact precedence groups judged `same_claim` | 0 | 0 |
| Qualifier emissions still on supersession failures | 3 | 2 |
| Qualifier emissions carried by the fix | 0 | 0 |
| Qualifier placements on final rows | 27 | 27 |
| Final rows matching the saved version | 46 | 51 |
| Identical failure records | 86 | 91 |

### 4. Conflict candidates and saved grades

Multi-view leaf counts use the same source and locked leaf with at least two
views. The validated count uses the validated calls before assembly splits
some groups by scope and horizon. Arbitration counts come from pinned
attempt records and the resolved or unresolved assembly decisions. The
locked grades attach to published versions. The candidate counts below join
a grade only when the candidate was the primary call of that version.

| Count | R1 | R2 | Q1 | Q2 |
| --- | ---: | ---: | ---: | ---: |
| Raw candidates marked `conflict` | 0 | 0 | 5 | 5 |
| Marked candidates passing validation | 0 | 0 | 2 | 1 |
| Raw mapped source/leaf groups with multiple views | 5 | 6 | 8 | 10 |
| Validated source/leaf groups with multiple views | 3 | 6 | 7 | 9 |
| Multi-view groups acted on in assembly | 3 | 6 | 4 | 5 |
| Arbitration attempts | 2 | 3 | 2 | 2 |
| Arbitrations selecting a winner | 2 | 3 | 1 | 2 |
| Unresolved assembly conflict groups | 0 | 0 | 1 | 0 |
| Unresolved multi-view reconciliation groups | 0 | 0 | 1 | 2 |
| Rows in the final unresolved groups | 0 | 0 | 5 | 6 |
| `conflict`-marked candidates on unsupported versions | 0 | 0 | 1 | 1 |
| `conflict`-marked candidates without a primary grade | 0 | 0 | 4 | 4 |
| Candidates in multi-view groups on unsupported versions | 0 | 0 | 2 | 1 |
| Candidates in multi-view groups without a primary grade | 14 | 13 | 28 | 33 |
| Candidates opposing the only supported published view in their group | 7 | 7 | 6 | 13 |
| Of those opposing candidates, unsupported in locked grades | 0 | 0 | 0 | 0 |
| Of those opposing candidates, without a primary grade | 7 | 7 | 6 | 13 |

For `81f6b2caa062…`, each Q arm emitted two opposing candidates. Q1 dropped
both in an unresolved conflict. Q2's arbiter selected one and its published
version was supported for its own scope. The three other opposing instances
have no primary grade. For `c7a6c73bc84a…`, the unsupported published version
in each Q arm contained the added prior-view claim in its same-direction
reasoning. The two R arms published supported versions. Thus the two known
losses include two unsupported prior-view versions and one supported
opposing version. The zero on the group-relative opposition row comes from
the lack of published grades for those 33 candidates.

### Skipped and unverified

- Zero product model launches. All four steps used the saved artifacts or
  invented fake-runner inputs.
- The saved Q runs had zero `same_claim` precedence groups. Positive carry
  through exact precedence and the later near-leaf pass has synthetic coverage.
- Dropped, secondary and unpublished opposing candidates lack standalone
  locked support grades. The narrower-selection interpretation affects three
  cells in the anchor trace.
- The six Task 25 scrambled qualifier quotes are outside the call-evidence
  replay. Their visual verifier would take six targeted launches on the
  confirmed physical pages.
