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

## Completion evidence

Pending. Record the saved-artifact trace, frozen plan and source-only seals,
execution and blinded scoring receipts, exact verification commands and
results, and any skipped or incomplete work.
