# Task 24 - Qualifier slot pilot and same-prompt noise check

Started 2026-12-03 AEDT. [Task 22](22-30k-evidence-selection.md) supplies the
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

Pending. Record the saved-artifact trace, frozen plan and source-only seals,
execution and blinded scoring receipts, exact verification commands and
results, and any skipped or incomplete work.
