# Task 24 - Qualifier slot pilot and same-prompt noise check

Completed 2026-12-03 AEDT. The four-arm pilot and blinded scoring passed
terminal verification. [Task 22](22-30k-evidence-selection.md) supplies the
revised evidence rule and [Task 23](23-30k-review-savings-trial.md) supplies
the saved comparison and execution controls. Task 23 gained six critical
anchors and lost three. This task traces the losses and tests whether a
dedicated qualifier field preserves material limits across extraction parts
and merges, alongside a repeatability check on each prompt.

## Authorization and boundary

The user approved one live comparison on two held-out documents from two
firms, with four arms, at most 100 launches combined and US$0 incremental
spend. Use Task 23's billing, concurrency, payload, attempt and one-use
launcher guards. Require the original first-party subscriptions with usage
credits disabled and fresh billing and concurrency checks under the dispatch
lock. Keep the approval, frozen inputs, launch journals, source excerpts and
judgments in the private external controls area. If the exact frozen scope
would exceed the authorization, stop before dispatch and ask the user.

Task 24 live approval SHA-256 `869602049641943d49e046350039d574c6dd2170faf018bbbccb1c686593bd29`.

| Stage | Model and effort |
| --- | --- |
| Extraction | GPT-6.2 Sol high |
| Production checker | Claude Opus 5.5 high |
| Arbitration | Claude Sonnet 5.5 high |
| Visual quote verification | Claude Haiku 5.5 high |
| Shared-evidence check | GPT-6.1 Terra high |
| Exact-leaf and near-leaf reconciliation | GPT-6.2 Sol medium |

Use the same ordered documents and Task 23 settings in all four arms, with
the 30,000-character target and 40,000-character ceiling. R1 and R2 use the
exact Task 23 revised prompt. Q1 and Q2 use the experimental qualifier
prompt. Keep the production prompt, fixed 8,000-character default and
production model defaults. Keep the POC read-only and commit locally.

## Work and acceptance

1. Read saved Task 23 raw candidates, checker verdicts, failure reasons,
   assembly decisions and result lineage to locate the earliest missing
   element for each of the three anchors. Read the shared-evidence and
   near-leaf judgments in both arms. Record one client-text-free line per
   anchor and the relevance of the four judgments. Launch no models for
   this trace and use no traced rows to tune the treatment.
2. Make the qualifier prompt selectable. Keep the first Task 23 added
   bullet and replace its repetition bullet with the stance identity and
   qualifier instructions. Add optional candidate `scope`, `horizon` and
   `qualifiers: [{kind, quote}]` and top-level `qualifier_only`. Preserve
   historical and default behavior when these fields are absent.
3. Validate each qualifier verbatim against eligible current material. Emit
   explicit failures for rejected quotes and preserve the grounded call.
   Exclude qualifiers from checker inputs. Attach later qualifiers by source,
   leaf and view, attach to every match, and flag only ambiguous attachment.
   Carry qualifier unions through all merges with existing winner selection.
   Route different scopes or horizons to the existing same-claim/distinct
   judgment before collapsing same-leaf same-view members. Results validation
   must account for each validated qualifier on a final row or failure row.
   Show scope, horizon and qualifier count in the extraction ledger, and
   preserve the checker ledger byte for byte.
4. Run fake-runner regression cases using invented text for a parent and
   sleeve, two horizons, a later qualifier, a duplicate, a conflict, weak
   commentary and validation of a dropped qualifier. Run the full unit set,
   seed asset checks, the qv3 positive and expected-negative gates and
   strict corrected-control replay. Record commands, results and independent
   integration review. Keep prompt and contract work in a separate commit
   from structural refactoring.
5. Use a deterministic draw from archived metadata, excluding firms and
   documents used in Tasks 18 and 20 through 23. Prefer multipart text or
   paired PDF documents. Freeze source identity, layout, prompt and runtime
   pins, launch scope, routing and scoring rules. Before any arm output
   exists, seal the source-only list of critical anchors with asset scope,
   direction, horizon and each material limit recorded separately.
6. Verify the completed arms and blind the support, exact claim match and
   element-retention judgments before revealing arm roles and flags. Report
   paired matched and unmatched rows, anchors captured by either repeat
   alone and flag changes for R1/R2 and Q1/Q2. Report anchors common to R1/R2
   and missed by both Q runs, complete anchors, unflagged rows missing a
   sealed element, supported and unsupported rows, flags, and material
   qualifiers correctly attached. Compare repeat variability with the
   treatment difference and state what this implies for the ability of a
   six-document trial to resolve the effect. Assess the feature's behavior
   without making an adoption decision.

## Saved Task 23 loss trace

Verified both authoritative results, both recorder indexes and all 74 attempt
records against the terminal pins. The saved blinded score identifies the
three losses below. Positions are one-based and final ordinals are zero-based.

- `37dbe0da4cff…` (source 4, final 6 → 7). Assembly first lost the separate stance. Both original Markdown calls passed the checker and kept identical evidence as secondary passages. `assembly_same_view` decision `dec_69d85c3206d6…` chose a distinct, higher-confidence visual stance as primary and logged the other calls as `duplicate_same_view` with evidence retained.
- `94aba3d4c913…` (source 5, final 30 → 31). Extraction first lost the material grounding at snapshot `[22701,22850)`. The equivalent treatment stance passed the checker with its shorter evidence and reached a single-call result. The omitted span appeared under another leaf and view.
- `89b7fd2ebb8e…` (source 6, final 52 → 53). Extraction first lost the narrower implementation scope and its grounding at `[21016,21172)`. The broader treatment candidate passed the checker and reached a single-call result. The omitted span appeared under another leaf.

The control shared-evidence judgment dropped one member in one group. The
treatment judgment dropped four members across five groups. The control
near-leaf judgment kept all members in three clusters separate. The treatment
judgment covered four clusters and merged one other pair. No shared-evidence
or near-leaf decision touched the traced call lineages. This trace used zero
model launches.

## Held-out draw and source-only reference

The pinned Task 21 sizing archive and the Task 18 and 20–23 selected-source
metadata leave 75 eligible documents after exclusions. The draw excludes
21 normalized firms. Among 2,243 eligible two-firm pairs that fit the
launch screen, it prefers multipart documents, then documents with selected
PDF pages, then uses the seeded pair hash. The original source-list order
determines run order. Opaque source `962a6b25621c82aa` supplies two text parts
and two PDF analyses. `819be42fda1c8f46` supplies two text parts and three
PDF analyses. The identical scope in each arm uses 11 of 32 physical pages.

Nine extraction requests and up to two initial checker calls give 11
initial calls per arm. The planning screen allows 12 conditional calls and
two repairs per arm. The dispatch ceilings are 25 per arm and 100 total.
The Task 23 per-provider, per-stage and per-request repair guards also apply.
Both prompts pass all nine initial and capped-ledger payload probes. The
maximal synthetic escaped-repair probes exceed the inherited context limit.
The launcher screens the actual repair payload before reserving a launch.

The owner-only destination is
`/Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task24/20261203-qualifier-slot-pilot-v1`.
Before any live marker or result directory existed, a source-only reader
closed 56 anchors, 34 on the first document and 22 on the second. The
reference records 72 material limits and 269 evidence entries. Verification
checked the pinned snapshots and page images, the locked taxonomy, the
required anchor elements, all cited Markdown offsets and allowed physical
page scope. The reference remains private.

| Owner-only artifact | SHA-256 |
| --- | --- |
| `reference/source-inputs.json` | `4ea1f0930c7e7a3ee1bbe826157a2f231277d5b874c673ad79831e761055ffb3` |
| `reference/source-only-anchors.json` | `16d2c7d5b842506b22f967567a94eca1e767a02e00829478d7b8cb93a2c1f3ca` |
| `scope.json` | `fff03c8535b4e80df8ade1926a234eb2e557cf07cee8ea24202d471630f727c8` |
| `sources.csv` | `af57a85109ab616d19ea99b3eddee11bdf9fb042e212ef09a5d9d93bab1c7b72` |

Launcher SHA-256 `dc219dd8d962666d4d41f69a2287c89506c798b949c570d092272c320d4ec582`.
Scorer SHA-256 `a467846794ff63988c537eb67d579a0bf9768967963e11359f392d3ccd7c689d`.
The launch plan pins both prompts, the product implementation, the scorer,
the stage matrix and the original guard scripts. Live page images must match
the sealed review images byte for byte.

The blinded reader groups equivalent claims by exact leaf, view and
substantive scope, horizon and limits. Match rows one to one within each
repeat pair. An anchor is captured when a supported row retains its asset
scope and direction. A complete capture retains its required horizon and
every separately sealed limit on the same row. Count unflagged rows that a
reader links to an anchor but finds missing a required element. Lock row
labels and matching groups before revealing arms or counting flags.

## Runtime behavior

The qualifier prompt is available through `--qualifier-experiment`. A
same-view group with explicit scope or horizon differences reaches the
existing exact-scope judgment. A distinct verdict preserves the rows and
their existing review status. The shared-evidence and cross-leaf gates still
apply. Qualifiers follow retained evidence through reconciliation. The
checker still sees its original ledger rendering, and the authoritative
results file holds the structured qualifier evidence and locations.

PDF qualifier verification searches the text layer of eligible physical
pages. It prefers a candidate's cited page when the exact wording repeats.
Image-only wording, visual line wrapping and scrambled text can prevent an
exact match and produce a qualifier failure without changing the call.
Eight selected pages have an archived scrambled-text flag. This affects
the interpretation of PDF qualifier rejection counts.

## Completion evidence

### Live execution

All four arms completed in 1 hour, 37 minutes and 6 seconds from creation
of the live marker. The terminal verifier matched the frozen source
geometry, the attached image hashes and all 63 recorded attempts. Fresh
first-party subscription checks verified disabled Claude extra usage and a
zero Codex paid-credit balance. Actual monetary expenditure was unreported.
Neither parser repairs nor visual quote-verifier launches were needed.

| Stage or count | R1 | R2 | Q1 | Q2 | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Extraction | 9 | 9 | 9 | 9 | 36 |
| Production checker | 2 | 2 | 2 | 2 | 8 |
| Arbitration | 2 | 3 | 2 | 2 | 9 |
| Shared-evidence judgment | 1 | 1 | 1 | 1 | 4 |
| Exact-leaf judgment | 0 | 0 | 1 | 1 | 2 |
| Near-leaf judgment | 1 | 1 | 1 | 1 | 4 |
| All launches | 15 | 16 | 16 | 16 | 63 |

The 63 launches included 46 Codex and 17 Claude attempts. The initial app
request stalled before producing a billing receipt or reservation. A
direct invocation under the same dispatch lock consumed the one-use marker.

| Qualifier accounting before materiality review | Q1 | Q2 |
| --- | ---: | ---: |
| Raw qualifier proposals | 45 | 50 |
| Of those, `qualifier_only` proposals | 2 | 2 |
| Validated Markdown quotes | 32 | 36 |
| Validated PDF quotes | 3 | 5 |
| Rejected PDF quotes | 10 | 9 |
| Validated qualifiers on final rows | 27 | 27 |
| Validated qualifiers accounted for only by failures | 8 | 14 |
| Final rows with qualifiers | 18 | 19 |
| Exact-scope groups that remained distinct | 4 | 3 |

All 76 validated quotes rechecked against the frozen Markdown offsets or
selected physical pages. The checker requests kept the original ledger
and excluded the dedicated qualifier fields. All four `qualifier_only`
proposals failed literal verification. The later-part attachment and
ambiguous-match paths therefore have synthetic coverage for this task and
zero validated live examples.

| Owner-only artifact | SHA-256 |
| --- | --- |
| `billing-preflight.json` | `2211a938d234bc069a90174507955b7c18fde2b5520111e3138c34da2d5ca2e9` |
| `mixed-provider-billing-preflight.json` | `bce853119183fa996f8397605164ee47e5b2b83445a1f956637b788bf5e2f302` |
| `live/runtime.json` | `f864f205057bf80c3bde11a8e564355d032aaf3aaeb586680353660a22307e44` |
| `live/outcome.json` | `bf4761cacfc639c1f275f4a0cee19978e29a59e4f24e1bed474966cc97dbed5e` |
| R1 authoritative results | `fbe66a65dc6eecb406643ee717f36532b178dc50a309e3e97e106011de2ecffd` |
| R2 authoritative results | `1b0b4b1815791eaa504bd3ed7ae719ce9b5f6b79e5885b22928975abe05f12c6` |
| Q1 authoritative results | `2db1aeedd98814b113279cdbede73d319b79ce26106799d8c53da9eceebcaea2` |
| Q2 authoritative results | `73cf0538490a522957da57402af3e4484fa2a84ee2bc789ea6cbb96555d8c948` |

### Acceptance commands and results

```sh
env PYTHONPATH=src .venv/bin/python -B -m pytest -p no:cacheprovider -q --tb=short \
  tests/unit/test_task24_qualifiers.py tests/unit/test_task24_qualifier_pilot_launch.py \
  tests/unit/test_task24_scoring.py tests/unit/test_task23_review_savings_launch.py \
  tests/unit/test_task22_evidence_launch.py tests/unit/test_model_matrix.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_seed_assets.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src \
  MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc \
  .venv/bin/python -B scripts/check_qv3_acceptance.py
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/check_authoritative_replay.py \
  --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 \
  --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
env PYTHONPATH=src .venv/bin/python -B scripts/run_task24_qualifier_pilot.py verify-scope \
  --scope-sha256 fff03c8535b4e80df8ade1926a234eb2e557cf07cee8ea24202d471630f727c8
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/run_task24_qualifier_pilot.py verify-result \
  --scope-sha256 fff03c8535b4e80df8ade1926a234eb2e557cf07cee8ea24202d471630f727c8 \
  --launcher-sha256 dc219dd8d962666d4d41f69a2287c89506c798b949c570d092272c320d4ec582 \
  --approval-sha256 869602049641943d49e046350039d574c6dd2170faf018bbbccb1c686593bd29 \
  --outcome-sha256 bf4761cacfc639c1f275f4a0cee19978e29a59e4f24e1bed474966cc97dbed5e
```

- All 36 focused tests and all 15 seed pins passed. The nine qualifier
  cases include historical checker ledger equality and dropped qualifier
  validation after recomputing the result hashes.
- The final qv3 host wrapper passed 1,346 unit tests and 589 subtests, 24
  positive regression checks and two expected-negative fixture checks. It
  reverified 199 reference artifacts and 32 intake documents with zero
  changed entries in either checkout. An earlier isolated run hit Chromium's
  sandbox restriction. A first host run passed the tests but found five
  changed local bytecode files. The settled-checkout rerun passed the file
  metadata gate.
- Strict corrected-control replay matched 42 recorded requests,
  configurations and judgments. It checked 19 upstream files and nine
  projections and validated 101 results and 99 failures with zero model
  calls.
- Independent review reproduced the archive draw and checked the
  source-only seal, prompt routes, caps, scope handling, PDF location and
  scorer. The integrated patch routes same-view scope variants around
  unrelated conflicts, prefers the cited PDF page for repeated literal
  wording, and binds the live renders to the sealed review images.

### Blinded review

The terminal verifier gated publication of 176 unique row versions. The
blinded packets contain 92 versions for `962a6b25621c82aa` and 84 for
`819be42fda1c8f46`.

| Owner-only artifact | SHA-256 |
| --- | --- |
| `scoring/primary/962a6b25621c82aa.json` | `7cfcd7491a9ffea64868de0fc3fde1dbaffdacc900bd7c1bfe282564a814c3cb` |
| `scoring/primary/819be42fda1c8f46.json` | `934c14d5b8a7905228e603cb5d7837bff0499f657ac74564d82043090722339d` |
| `scoring/coordinator/primary.json` | `e62b1f5b1682e8b0b7c0babc994ad256800035b5c5d67db7bef73ed120ba51cd` |
| `scoring/coordinator/primary-lock.json` | `de58ab5ea8a347b3ff5d9a13d11361a6680bbf43eb46c96faf09b01485c98227` |
| `scoring/qualifiers/962a6b25621c82aa.json` | `1f3d0a6df69eb887c7d587c999f6023771e56c2bd38f33313b1ef0069361354c` |
| `scoring/qualifiers/819be42fda1c8f46.json` | `6dc1d92169969f929b099d466c4b7d31f3600943896a56a4e13e8abf46d832ee` |

Two independent readers graded every version. They disagreed on support
for eight versions, claim-class membership for 28, and anchor-element
retention for 15. These sets overlap. An adjudicator resolved the disputed
labels before the arm key was used. The locked primary receipts have no
unresolved support grades or ambiguous claim classes. The owner-only
`scoring/readers/` directory retains the six original receipts.

## Same-prompt noise

| Repeat comparison | Matched rows | Unmatched rows, first / second | Captured anchors only in first / second | Matched flags added / cleared | Flags on unmatched rows, first / second |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 / R2 | 24 | 14 / 17 | 2 / 2 | 3 / 0 | 3 / 11 |
| Q1 / Q2 | 30 | 16 / 21 | 4 / 5 | 2 / 2 | 13 / 12 |

Both R runs captured the same 19 anchors, and both Q runs also shared 19.
The R runs each fully retained 15 anchors and agreed on 13 of those. The
Q runs each fully retained 20 and agreed on 15. Thus the number of fully
retained anchors repeated within each prompt, while the identities varied.

## Qualifier prompt versus revised prompt

| Outcome | R1 | R2 | Q1 | Q2 |
| --- | ---: | ---: | ---: | ---: |
| Final rows | 38 | 41 | 46 | 51 |
| Supported | 37 | 35 | 39 | 45 |
| Unsupported | 1 | 6 | 7 | 6 |
| Unresolved support judgments | 0 | 0 | 0 | 0 |
| Review flags | 14 | 25 | 26 | 25 |
| Captured anchors out of 56 | 21 | 21 | 23 | 24 |
| Anchors with every element retained | 15 | 15 | 20 | 20 |
| Unflagged rows missing a sealed element | 5 | 3 | 0 | 4 |

Two anchors captured by both R runs were missing from both Q runs
(`81f6b2caa062…` and `c7a6c73bc84a…`). No anchor was captured by both Q
runs and absent from both R runs. Two anchors were fully retained by both
Q runs and fully retained by neither R run.

The repeat differences in which anchors appeared were larger than the
two- to three-anchor gain in total capture. R1 and R2 also differed by
11 review flags. A six-document comparison with one run per prompt would
still be vulnerable to this variability. The repeatable five-anchor gain
in fully retained elements is a narrower signal. This pilot leaves overall
capture and review effects unresolved.

## Qualifier quality

| Outcome | Q1 | Q2 |
| --- | ---: | ---: |
| Emitted qualifiers | 45 | 50 |
| Validated and material | 35 | 41 |
| Material and correctly attached to a final row | 27 | 27 |
| Material qualifiers recorded on failures only | 8 | 14 |
| Quotes rejected before attachment | 10 | 9 |

The blinded reviewer judged 54 distinct validated units across the two
Q runs and verified all 54 listed attachments to final rows or an explicit
contributing stance. This accounts for 27 of 45 emissions in Q1 and 27 of
50 in Q2. Every validated qualifier reached a final row or an explicit
failure. All 19 rejected quotes came from PDF requests. Both revised runs
emitted zero qualifiers.

The inline slot, union through retained merges and final accounting behaved
as designed. The exact-scope gate kept seven same-view groups separate in
the two Q runs. All four later-part proposals failed the PDF literal check,
so live evidence for later-part attachment remains open. Synthetic tests
cover successful later-part and ambiguous attachment.

| Owner-only artifact | SHA-256 |
| --- | --- |
| `scoring/readers/qualifier-quality/962a6b25621c82aa.json` | `0b1c8021149cd3e5179f8bce28f2930df6437fd115bbf92675ce2434cfa0241e` |
| `scoring/readers/qualifier-quality/819be42fda1c8f46.json` | `a366463e18e0fbcc0e0a7500d7e7e5ceea1701fe36d01db1116afaca37e469fd` |
| `scoring/coordinator/score.json` | `ea3daf62772ad8629e5b937913bd50e4e42dd0f0b566e33ec9c1e1f5791abfc5` |

Publication of the blinded packets used `blind` on the pinned scorer
with the terminal, scope, approval, launcher, reference and scorer
digests above. The read-only verification and private receipt closure
allowed scoring without any additional model launches. The scorer receipt
and independent aggregate recomputation matched the counts above.

```sh
env PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src .venv/bin/python -B scripts/score_task24_qualifier_pilot.py score \
  --primary-receipt-sha256 e62b1f5b1682e8b0b7c0babc994ad256800035b5c5d67db7bef73ed120ba51cd \
  --primary-lock-sha256 de58ab5ea8a347b3ff5d9a13d11361a6680bbf43eb46c96faf09b01485c98227 \
  --qualifier-labels /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task24/20261203-qualifier-slot-pilot-v1/scoring/readers/qualifier-quality
```

A final read-only check reverified the 199 qv3 files and 32 intake
documents after the live pilot. The three task-created worker worktrees
and their temporary branch refs were removed after integration. The four
pilot outputs and all sealed references and grades remain in the private
control directory. The results record the pilot only.
