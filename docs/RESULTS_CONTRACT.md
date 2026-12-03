# Authoritative results contract

Status: APPROVED by the user on 2026-10-31 (Task 07 gate). Version `1.0`.
Model: `src/marketsrecon/results.py`. Schema: `src/marketsrecon/results_schema.json`.
Evidence: `docs/RESULTS_FEASIBILITY.md`.

This is the one official record of each final call. Source processing writes
structured inputs to `source_records.json`. Reconciliation consumes those
inputs, publishes `<batch>/reconciled/results.json` and projects final CSV/XLSX
files from it.
Task 09 moves exports and summaries to direct consumption; analyst decisions
follow in Task 10. The gate decisions are recorded in
[section 13](#13-decisions-at-the-gate).

## 1. Rules

1. **Reconciliation owns final calls.** Exports and summaries read results. They never
   pick a winner, recompute a review flag or resolve a conflict.
2. **Every fact is recorded where it is decided.** Review status, evidence origin and
   pages are structured fields, never read back from wording.
3. **Display strings are for people.** A field marked `display` only reproduces today's
   cells. No logic may read it. A unit test checks that `results.py` never does.
4. **Absence is explicit.** Required fields use `null` for missing values. The
   optional validated-call policy marker and extraction layout can be omitted on historical records. Unknown
   fields are rejected.
5. **Failures stay visible.** Every candidate ends in a result or a failure row.
6. **Portable.** The file holds no machine paths. Hashes bind a cited page to its exact
   source version.
7. **No client text in errors.** Validation messages name fields and identifiers only.
8. **List order counts.** Projections must reproduce today's row order, so the order of
   each list is part of the contract (section 3).
9. **Full ids internally, labels for people.** Records and references store whole
   identifiers. People see readable labels, which are never stored or used as keys
   (section 9).

Progression: `candidate -> validated call -> authoritative result -> analyst-reviewed
result -> exported version`. The analyst step is Task 10's overlay and never edits a
machine result.

## 2. Reading the field tables

- **Stage**: the pipeline stage that produces the value.
- **Authority**: `auth` is authoritative and may drive logic. `display` is display-only.
  `run` is run-scoped: it says when or by what the record was made, and it is left out of
  every identifier, version and content hash.
- **Projects to**: today's column that the field fills. `-` means it is new.

## 3. Results file and batch

### `ResultsFile`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `schema_version` | `"1.0"` | writer | Constant for this contract version | auth | - |
| `id_scheme` | `"content-sha256-v1"` | writer | Names the identifier rules | auth | - |
| `content_sha256` | sha256 | writer | Hash of the machine content. Summaries record it as the results-file version. It leaves out `batch`, `processing`, every processing reference, attempt records and `decision_ref`, so a code commit or a new run label that changes no output does not mark a summary stale | auth | - |
| `batch` | `Batch` | batch start | Below | auth | - |
| `processing` | list of `ProcessingRef` | each stage | Below | auth | - |
| `documents` | list of `DocumentVersion` | ingestion | Below | auth | - |
| `candidates` | list of `Candidate` | extraction | Below | auth | - |
| `validated_calls` | list of `ValidatedCall` | validation | Below | auth | - |
| `passages` | list of `Passage` | validation, page check | Below | auth | - |
| `decisions` | list of `Decision` | assembly, reconciliation | Below | auth | - |
| `results` | list of `AuthoritativeResult` | reconciliation | Below | auth | `output.csv` rows |
| `failures` | list of `Failure` | the failing stage | Below | auth | Failure rows |

### `Batch`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `batch_id` | id `bat_` | batch start | Section 9 | auth | - |
| `label` | string | batch start | The run name | auth | - |
| `generated_at` | UTC time | writer | When the file was written | run | - |

List order: `results` by `output_ordinal`; `failures` hold source failures in today's file
order, then reconcile failures; `passages` hold page-checked passages in today's audit order
(source row, then passage), then the rest; `decisions` keep their stage's audit order, with
members in today's row order; `candidates` keep pipeline order.

### `ProcessingRef`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `processing_id` | id `prc_` | each stage | Hash of the fields below | run | - |
| `stage` | stage name | each stage | The stage it describes | run | - |
| `code_commit` | string | each stage | `provenance.collect`; may be `unknown` | run | Manifest |
| `working_tree_clean` | boolean or null | each stage | `provenance.collect`; null is unknown | run | Manifest |
| `implementation_sha256` | sha256 | each stage | `provenance.implementation_hash` | run | Manifest |
| `taxonomy_sha256` | sha256 | each stage | Hash of the locked taxonomy file | run | Manifest |
| `prompt_sha256` | map of name to sha256 | each stage | Hash of each prompt the stage used | run | Manifest |
| `model_settings` | list of `ModelSetting` | each stage | Below | run | Manifest |
| `text_layout` | text layout or omitted | extraction | Effective text layout; omitted on historical records and other stages | run | Manifest |

`ModelSetting`: `stage`, `engine`, `model` (or null), `effort` (or null). An omitted
provider setting is null, never guessed.

## 4. Document version

### `DocumentVersion`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `document_version_id` | id `doc_` | ingestion | Section 9 | auth | - |
| `source_id` | string | ingestion | `SourceRecord.source_id` | auth | `source_id` |
| `firm` | string | ingestion | Source list | auth | `Firm` |
| `firm_key` | string | ingestion | `normalize_firm(firm)` | auth | - |
| `title` | string | ingestion | Source list | auth | `Source` |
| `url` | string | ingestion | Source list | auth | `URL` |
| `source_type` | `md`, `txt`, `pdf`, `html` | ingestion | `SourceRecord.source_type` | auth | - |
| `date_text` | string | ingestion | The document date as shown | display | `Date` |
| `date_iso` | date or null | ingestion | Parsed once from the date as day, month, year. Null if that date does not exist. Recency reads this, not a cell | auth | - |
| `date_from` | `md_text`, `txt_text`, `pdf_text`, `html` or empty | ingestion | `date_provenance` | auth | - |
| `group_id` | string or null | batch start | Analyst source group, when one exists | auth | - |
| `source_sha256` | sha256 | ingestion | Hash of the submitted primary file | auth | - |
| `pdf_sha256` | sha256 or null | ingestion | Hash of the PDF. For PDF-only input it equals `source_sha256`; for HTML printed to PDF it hashes the printed file. Null means no PDF | auth | - |
| `pdf_page_count` | integer or null | ingestion | Physical pages in the PDF | auth | - |
| `flagged_pages` | list of pages | ingestion | Pages selected for a visual read | auth | - |
| `scrambled_pages` | list of pages | ingestion | PDF pages with interleaved columns | auth | - |
| `ocr_pages` | list of pages | ingestion | PDF pages read by OCR | auth | - |

## 5. Candidate and validated call

### `Candidate`

One model-proposed call before validation.

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `candidate_id` | id `can_` | extraction | Section 9 | auth | - |
| `document_version_id` | id `doc_` | extraction | The document actually read, never the id the model echoed | auth | - |
| `chunk` | `ChunkRef` | ingestion | Below | auth | - |
| `occurrence` | integer | extraction | Position among identical calls in one chunk | auth | - |
| `sub_asset_raw` | string | extraction | The source's own wording | auth | `sub_asset_raw` |
| `sub_asset_class` | string | extraction | Model's leaf. A failed candidate may hold an invalid label | auth | `sub_asset_class` |
| `taxonomy_match` | `exact`, `semantic`, `none` | extraction | Model | auth | `taxonomy_match` |
| `view` | `O`, `N`, `U`, `UNCERTAIN` | extraction | Model | auth | `view` |
| `call_language` | enumeration | extraction | Model, before any downgrade | auth | - |
| `evidence_kind` | `prose`, `table`, `visual` | extraction | Model | auth | `evidence_kind` |
| `evidence_spans` | list of strings | extraction | Model's verbatim spans | auth | `evidence_quote`, joined with ` ... ` |
| `locator_text` | string | extraction | The model's locator, verbatim | display | `locator` |
| `cited_pages` | list of pages | candidate intake | Section 6 | auth | - |
| `region_label` | string | candidate intake | Section 6 | auth | - |
| `region_specific` | boolean | candidate intake | Whether the locator names a page or character range and a specific region. Section 6 | auth | - |
| `reasoning` | string | extraction | Model | display | `reasoning` |
| `conflict` | boolean | extraction | Model | auth | - |
| `basis` | `stated`, `forecast_delta`, `inferred` | extraction | Model | auth | `basis` |
| `delta_value` | number or null | extraction | Model; forecast delta only | auth | - |
| `delta_unit` | `bp`, `pct` or null | extraction | Model; forecast delta only | auth | - |
| `processing_id` | id `prc_` | extraction | Stage reference | auth | - |
| `model_record` | `ModelRecordRef` or null | extraction | The recorded attempt | run | - |
| `visual_verifier_record` | `ModelRecordRef` or null | validation | The visual verifier's recorded attempt, whether it passed or failed the quote | run | - |

`ChunkRef` records what `chunk_id` encodes, so no one parses it: `chunk_id` (opaque; it
projects to the `chunk_id` column), `kind` (`text_chars`, `native_pdf_pages`,
`paired_pdf_pages`), `pages`, `char_start`, `char_end`.

`ModelRecordRef`: `call_id`, `attempt`. A pointer into `model-records`.

### `ValidatedCall`

A candidate that passed deterministic validation. A hard validation failure has none.

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `call_id` | id `cal_` | validation | Section 9 | auth | - |
| `candidate_id` | id `can_` | validation | Its candidate | auth | - |
| `passage_id` | id `pas_` | validation | Its passage | auth | - |
| `confidence` | 0 to 100 | validation | `confidence.score_candidate`, never a model score | auth | - |
| `band` | `High`, `Medium`, `Low` | validation | `score_band(confidence)` | auth | - |
| `review_status` | `none`, `review`, `strong_review` | validation | `derive_call_review_status` | auth | - |
| `review_policy` | optional `checker_doubt` | validation | New `UNCERTAIN` calls use this policy. Older calls omit it and retain their recorded rule. | auth | - |
| `effective_call_language` | enumeration | validation | After the prose downgrade | auth | `call_language` |
| `read_quality_ok` | boolean | validation | `snapshot_read_quality` | auth | - |
| `evidence_degraded` | boolean | validation | `EvidenceCheck.degraded` | auth | - |
| `visual_unverified_by_text` | boolean | validation | `EvidenceCheck` | auth | - |
| `score_caps` | list of `degraded_evidence`, `visual_unconfirmed`, `forecast_delta`, `inferred`, `checker_unconfirmed`, `checker_thin` | validation | Each rule that held the score below High | auth | - |
| `processing_id` | id `prc_` | validation | Stage reference | auth | - |

## 6. Supporting passages and locators

A passage belongs to one validated call. Two calls citing one text have two passages
that share an `evidence_key`, because the checker's answers belong to each call.

### `Passage`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `passage_id` | id `pas_` | validation | Section 9 | auth | - |
| `call_id` | id `cal_` | validation | Its call | auth | - |
| `document_version_id` | id `doc_` | validation | The source reference | auth | - |
| `source_title` | string | validation | The document's title | auth | `Source` (page audit) |
| `evidence_key` | id `evk_` | validation | Same files, same normalized text, whichever call cites it | auth | - |
| `evidence_kind` | enumeration | extraction | From the candidate | auth | - |
| `spans` | list of strings | extraction | From the candidate | auth | `Verbatim Evidence`, `evidence` |
| `reasoning` | string | extraction | From the candidate | display | `Reasoning` |
| `locator` | `Locator` | candidate intake, page check | Below | auth | - |
| `match_basis` | `whole_page`, `columns`, `pdf_read`, `unverified`, `ambiguous`, `not_found` | page check | Below | auth | - |
| `page_outcome` | `confirmed`, `corrected`, `added`, `ambiguous`, `not_found`, `pdf_read`, `no_pdf`, `not_checked` | page check | `pagecheck.SegmentCheck.outcome` | auth | `outcome` |
| `evidence_origin` | `markdown`, `pdf` | validation | `pdf` when the chunk kind is `paired_pdf_pages`, never from locator wording | auth | - |
| `quote_match` | `exact`, `normalized`, `subsequence`, `key_tokens`, `visual`, `none` | validation | `EvidenceCheck.quote_match`; `none` is today's empty cell | auth | - |
| `checker` | `CheckerFields` | checker | Below | auth | - |

### `Locator`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `cited_pages` | list of pages | candidate intake | The model's claim, parsed once. Printed or physical is unknown | auth | `cited_pages` |
| `pages` | list of pages | page check | Verified pages or retained citations, as specified below | auth | - |
| `found_pages` | list of pages | page check | 1-indexed physical PDF pages holding the quote | auth | `found_pages` |
| `region_label` | string | candidate intake | Table, figure or heading name, with page tokens removed | auth | - |
| `char_span` | `CharSpan` or null | validation | `start` and `end` in the raw snapshot of the passage's origin. Null unless exact offsets exist: a normalized match has offsets only in normalized text | auth | - |
| `display_before_check` | string | page check | Reader-facing locator before the check | display | `locator_before` |
| `display` | string | page check | Reader-facing locator after the check | display | `Locator`, `locator_after` |

### Match basis

| `match_basis` | `page_outcome` | `pages` | `found_pages` | Page verified? |
| --- | --- | --- | --- | --- |
| `whole_page` | `confirmed`, `corrected`, `added` | The one found page | That page | Yes |
| `columns` | `confirmed`, `corrected`, `added` | The one found page, found only by reading columns in order | That page | Yes |
| `pdf_read` | `pdf_read` | The cited pages, inside its chunk and the flagged pages | Empty | Yes |
| `unverified` | `no_pdf`, `not_checked` | The cited pages, an unchecked claim | Empty | No |
| `unverified` | `not_found` | The cited pages, retained after no PDF text match | Empty | No |
| `ambiguous` | `ambiguous` | Empty | Two or more | No |
| `not_found` | `not_found` | Empty, with no page cited or a citation removed by an older writer | Empty | No |

`not_checked` covers a validated call that lost before page check, such as an
arbitrated-out call. It has no page-audit row. A `pdf_read` passage is always `pdf` origin.
A `pdf` origin passage is `pdf_read`, or `not_checked` if it lost before the check (12 such
calls exist in qv3); either way its pages stay inside its chunk and the flagged pages.

A `not_found` outcome requires a PDF. When the check finds no text match and the model
cited a page, the original display locator stays and the Reviewer Notes mark the page
as not text-verified. Uncited passages with this outcome have no page-check note.
Previously written results with a removed citation and the `page_removed_not_found`
reason remain readable.

`pages` are physical PDF pages when the page is verified. `cited_pages` keep the
model's claim, so the physical and printed distinction survives. A printed page label
is not recorded today.

### Pages come from fields, not wording

The model returns one `locator` string, and prompts cannot change in M2. That string is the
only place a cited page can come from, so wording is read **exactly once**, at candidate
intake, and stored:

- `cited_pages` comes from the quote-aware `pagecheck.cited_pages`. A page below 1 is dropped.
- `region_label` is `pagecheck.strip_page(commentary.display_locator(locator))`.
- `region_specific` requires a cited page or character range plus a visual
  region keyword as a whole term or a region separator (` - `, en dash, or
  em dash). For example, `p.5 Table` qualifies and `p.5 Stable` fails.

Nothing downstream reads `locator_text` or any display string again. Every later page comes
from the fields, or from the PDF itself in `found_pages`.

`S&P 500 table` shows why this matters. `confidence._cited_page` reads it as page 500.
`pagecheck.cited_pages` reads no page and `strip_page` keeps the whole string as the region
label. In the contract that candidate has `cited_pages` empty, `region_label` of
`S&P 500 table` and `region_specific` false.

The structured producers and consumers use the fields below. Saved-CSV
adapters retain wording parsing for the documented compatibility boundary.

| Today's read | Replacement |
| --- | --- |
| `confidence.evidence_passes`: `_cited_page(locator)` for scrambled and OCR routing | First of `cited_pages` |
| `confidence.evidence_context`: `_cited_page(locator)` | First of `cited_pages` |
| `confidence._table_or_visual_evidence_passes`: `_cited_page(locator)` | First of `cited_pages` |
| `confidence._has_specific_visual_locator`: page and keyword wording | `region_specific` |
| `assemble._sibling_conflict_notes`: its own `_cited_page` copy | First of `cited_pages` |
| `assemble.assemble_candidates`: `cited_pages(locator)` chunk guard | `cited_pages` and `chunk.pages` |
| `assemble.pdf_chunk_pages`, `chunk_id.startswith("pdf:")` | `chunk.kind` and `chunk.pages` |
| `pagecheck.check_segment`: `PDF_READ_MARKER in locator`, `cited_pages(locator)` | `evidence_origin`, `cited_pages` |
| `pagecheck.verified_page_count`: `cited_pages(locator_after)` | `pages` and `match_basis` |
| `commentary.evidence_origin`: `PDF_READ_MARKER` | `derive_row_origin` over passages |
| Dates in a joined cell | `date_iso` |
| Note markers for near-leaf annotation and review | Recorded `review_reasons`, `review_status` and display notes |
| `pagecheck.check_row`, `rows_with_pdf`, `pdf_map_from_infos`: source title to PDF | `document_version_id` |
| `reconcile.generate_candidates`, `sharedevidence.entries_from_rows`: splitting joined `Source` and `URL` cells | `document_version_id` |
| `commentary._take_label`, `_split_notes`, `parse_full_commentary`, `_align_locators_by_title`: reading cells back into passages | `Passage` fields |

The producer reader swaps are a behaviour change approved for Task 08. Its validation rule
that table and visual evidence has `region_specific` goes live in the same commit as the gate swap,
or today's gate could pass a call that validation then rejects. Known differences:

- **Stricter:** table or visual evidence whose locator names no real page passes
  `visual_locator_missing` today only because of a misread page, and fails with `region_specific`:
  `S&P 500 table`, `Top 10 holdings table`, `Group 5 chart`, `p 4 - Rankings table`, `p.0 - Rankings
  table`, `'p.4' - Rankings table`. The gate's own rule asks for a page, so this delivers its intent.
- **Looser:** `page 12 - Rankings table` fails today, because the loose reader finds no page in
  `page 12`, and passes with `region_specific`.
- Prose evidence with such a locator is not gated. It stops routing on the misread page, and reads
  as no page at intake (`p 4` and a quoted `"p.4"` read as page 4 today).
- A cited `p.0` is dropped at intake, so a found page is `added` rather than `corrected`, and that
  note's wording changes. Page check must use the intake pages.
- `_row_date` accepts `3/13/2026` with month 13, which beats any real date. `date_iso` is null.
- A model locator containing `(read from PDF)` on a Markdown chunk reads as PDF origin today.

The feasibility report found that the page readers agreed on the first page of
every locator in qv3 (1,075) and in the raw control candidates (200). It also
found agreement for the table and visual locators in both datasets. Task 08
confirmed that the producer changes preserved the saved outputs.

A further internal-audit change was
approved by the user on 2026-10-31: when companion documents have different firm
spellings, each page-audit row uses its cited `DocumentVersion.firm`, matching
the projection below. Grouped final output rows keep their existing firm.
Neither qv3 nor the corrected control is affected.

### `CheckerFields`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `status` | `off`, `confirmed`, `unclear`, `missing` | validation | `ConfidenceResult.checker_status` | auth | - |
| `supports_view` | `pass`, `unclear` or null | checker | Verdict. `fail` cannot appear: it is a hard failure | auth | - |
| `forward_looking` | `pass`, `unclear` or null | checker | Verdict | auth | - |
| `asset_match` | `pass`, `unclear` or null | checker | Verdict | auth | - |
| `evidence_strength` | `decisive`, `adequate`, `thin` or null | checker | Effective strength, as `ConfidenceResult.checker_strength` | auth | `checker_strength` |
| `note` | string | checker | Verdict note | display | - |
| `model_record` | `ModelRecordRef` or null | checker | The recorded attempt | run | - |

## 7. Authoritative result

Each result is one output row and carries one view.

### `AuthoritativeResult`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `result_id` | id `res_` | reconciliation | Section 9 | auth | - |
| `result_version` | id `ver_` | reconciliation | Section 9 | auth | - |
| `output_ordinal` | integer | reconciliation | Row position, so projections keep today's order | auth | Row order |
| `firm` | string | reconciliation | The kept row's firm | auth | `Firm` |
| `firm_key` | string | reconciliation | `normalize_firm(firm)` | auth | - |
| `sub_asset_class` | locked leaf | reconciliation | The primary call's leaf, or the near-leaf canonical leaf | auth | `Sub-Asset Class` |
| `asset_class_category` | string | reconciliation | Locked taxonomy | auth | `Asset Class Category` |
| `canva_groupings` | string | reconciliation | Locked taxonomy | auth | `Canva Groupings` |
| `asset_class` | string | reconciliation | Locked taxonomy | auth | `Asset Class` |
| `view` | view | reconciliation | The primary call's view | auth | `View` |
| `confidence` | 0 to 100 | reconciliation | The primary call's score | auth | `confidence` |
| `band` | band | reconciliation | `score_band(confidence)` | auth | `band` |
| `basis` | basis | reconciliation | The primary call's | auth | `basis` |
| `checker_strength` | strength or null | reconciliation | The primary passage's | auth | `checker_strength` |
| `call_language` | enumeration | reconciliation | The primary call's effective language | auth | `call_language` |
| `quote_match` | tier | reconciliation | The primary passage's | auth | `quote_match` (`none` is empty) |
| `review_status` | `none`, `review`, `strong_review` | reconciliation | `derive_review_status`: strongest reason severity | auth | `review_flag` |
| `review_reasons` | list of `ReviewReason` | each deciding stage | Section 8. Merges carry forward what the kept rows hold, and a merged row's call reasons move to scope `passage`, bound to that call's passage. Each contributing call's facts and each decision in the lineage must leave their reason, so dropping one cannot unflag a row | auth | - |
| `resolution` | `Resolution` | reconciliation | Below | auth | - |
| `passage_ids` | list of ids | reconciliation | Primary first, then retained passages in row order | auth | - |
| `evidence_origin` | `markdown`, `pdf`, `both` | reconciliation | `derive_row_origin` over passages | auth | `evidence_origin` |
| `lineage` | `Lineage` | reconciliation | Below | auth | - |
| `decision_ref` | `DecisionRef` or null | Task 10 | Reserved; null when the machine writes the file | run | - |
| `display` | `ResultDisplay` | projection | Below | display | Below |

### `ResultDisplay`

Reproduces today's cells. Display-only. `date` projects to `Date`, `source` to `Source`,
`url` to `URL`, `reasoning` to `Reasoning`, `verbatim_evidence` to `Verbatim Evidence`,
`locator` to `Locator`, `reviewer_notes` to `Reviewer Notes`, `full_commentary` to
`Full Commentary`.

### `ReviewReason`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `code` | registered code | deciding stage | Section 8 | auth | - |
| `severity` | `info`, `review`, `strong_review` | deciding stage | From the registry | auth | - |
| `stage` | stage name | deciding stage | From the registry | auth | - |
| `scope` | `result`, `passage` | deciding stage | `passage` when it qualifies one retained passage | auth | - |
| `passage_id` | id or null | deciding stage | Set when scope is `passage` | auth | - |
| `decision_id` | id or null | deciding stage | The decision behind a judgment reason | auth | - |
| `display_text` | string | deciding stage | The note fragment. May be empty | display | `Reviewer Notes` |

### Resolution and multiple views

`Resolution`: `status` (`resolved`, `unresolved`) and `unresolved_decision_ids`.

An open judgment does not force one view per firm and asset. Each open view is its own
result. They are tied by the decision that left them open, and all stand. A result stays
unresolved if it holds any call an open decision left open, whatever a later step did to
that call. An unresolved result always carries a review reason, and every open view must stay
represented by a result.

The open decision kinds are `reconcile_exact_unresolved`,
`reconcile_near_leaf_needs_human` and `assembly_shared_evidence_failed`.

`assembly_unresolved` is different. Today's arbiter failure keeps neither call: both
become `unresolved_conflict` failure rows and no result exists. The contract records that
decision and links the failure rows, and does not change the policy.

### Lineage and decisions

`Lineage`:

| Field | Meaning |
| --- | --- |
| `primary_call_id` | The call that supplies the view, score and basis |
| `contributing_call_ids` | Every call whose passage the result keeps |
| `displaced_call_ids` | Calls that lost to it and left no passage, such as an exact-pass supersede or an arbitrated-out call |
| `decision_ids` | Decisions on the calls it keeps, plus any decision that displaced a row. A displaced row's own earlier decisions stay out: they describe evidence this result does not hold |
| `processing_ids` | The stages that produced it |

`DecisionMember` is one input row to a decision: `role`, `primary_call_id`, `call_ids`,
`sub_asset_class`, `view`, `confidence`, `band`, `basis`, plus display-only `firm_display`,
`source_display` and `date_display`. A member's leaf, view, basis and score must be its
primary call's. A firm's spelling in an audit can differ from its document's.

`Decision`:

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `decision_id` | id `dec_` | deciding stage | Section 9 | auth | - |
| `stage` | stage name | deciding stage | Must fit the kind | auth | - |
| `kind` | decision kind | deciding stage | Below | auth | - |
| `members` | list of `DecisionMember` | deciding stage | Input rows and their roles. These replace `id(row)` and `id(entry)` | auth | Audit rows; `role` projects to `action` and `mapping_action` |
| `verdict` | `same_claim`, `distinct_claims`, `distinct`, `needs_human` or empty | exact scope, near-leaf | The categorical verdict | auth | `scope_verdict`, `relationship_verdict` |
| `rule` | `same_view_merge`, `recency`, `basis`, `confidence`, `needs_human` or empty | exact scope | `resolve_conflict` | auth | `precedence_rule` |
| `rule_detail` | string | exact scope | The rule's detail text | display | Note text |
| `reason` | string | deciding stage | The model's sentence | display | `scope_reason`, `mapping_reason` |
| `canonical_leaf` | locked leaf or null | near-leaf | The validated canonical leaf. It may be a third leaf of the cluster, not one of the merged rows' | auth | `canonical_leaf` |
| `lanes` | list of strings | near-leaf | Candidate lanes | auth | `candidate_generation_rule` |
| `token_overlap` | string | near-leaf | Maximum overlap, as written today | display | `token_overlap` |
| `processing_id` | id `prc_` | deciding stage | Stage reference | auth | - |
| `model_record` | `ModelRecordRef` or null | deciding stage | The recorded attempt | run | - |

| `kind` | Roles | Effect |
| --- | --- | --- |
| `assembly_same_view` | `winner`, `merged` | Same view in one source or group; passages retained |
| `assembly_stated_over_implied` | `winner`, `merged`, `challenger` | Stated beats inferred; a challenge is recorded |
| `assembly_arbiter` | `winner`, `arbitrated_out` | The arbiter named a winner; losers displaced |
| `assembly_unresolved` | `dropped_unresolved` | The arbiter named no winner; all failure rows |
| `assembly_cross_leaf` | `kept`, `dropped` | One call fanned out across leaves on identical evidence |
| `assembly_shared_evidence` | `kept`, `dropped` | The gate ranked one passage's calls |
| `assembly_shared_evidence_failed` | `kept_unresolved` | The gate failed closed; every call kept, open |
| `assembly_sibling_tripwire` | `kept` | Opposite views on identical evidence; both flagged |
| `reconcile_exact_merge` | `winner`, `merged` | Same view on one firm and leaf; passages retained |
| `reconcile_exact_distinct` | `kept` | Same view on distinct claims identified by the experimental scope or horizon fields; rows stay separate |
| `reconcile_exact_precedence` | `winner`, `superseded` | The ladder picked a view; the loser's passage leaves the row |
| `reconcile_exact_unresolved` | `kept_unresolved` | Scope gate failed, or no unique winner; all stand, open |
| `reconcile_near_leaf_merge` | `winner`, `merged` | Same view on related leaves; canonical leaf named |
| `reconcile_near_leaf_supersede` | `winner`, `superseded` | Conflicting views on related leaves. The other view's passage stays in the row |
| `reconcile_near_leaf_distinct` | `kept` | The judge kept a row separate |
| `reconcile_near_leaf_needs_human` | `kept_unresolved` | The judge failed; all stand, open, with no note |

### `DecisionRef`

Reserved for Task 10: `decisions_file` and a full `dec_` `decision_id`. It defines no action, because
the client has not chosen the action set (`PRODUCT_PLAN.md` section 14). The machine writer
leaves it null and never edits a result. No identifier, version or content hash covers it,
so a decision can never change machine identity.

### `DecisionTarget`

What an analyst decision stores to point at a result. It is not part of the results file: Task 10's
separate decisions file holds it. Approved at the gate: every decision references all three parts,
each stored whole.

| Field | Type | Why it is required |
| --- | --- | --- |
| `batch_id` | id `bat_` | A content-derived result id can recur in another batch, so this says which run was reviewed |
| `result_id` | id `res_` | The call. It changes when the view, leaf or contributing calls change |
| `result_version` | id `ver_` | The exact content the analyst saw. It moves on a changed page, score or checker answer, and not on a code commit that changes no output |

`decision_target(results, result)` builds it. It defines no action. How a changed id or version
affects an earlier decision is Task 10's reconfirmation rule.

### `Failure`

| Field | Type | Stage | Derivation | Authority | Projects to |
| --- | --- | --- | --- | --- | --- |
| `failure_id` | id `fai_` | failing stage | Section 9 | auth | - |
| `reason_code` | registered code | failing stage | Below | auth | `reason_code`, `What happened`, `Explanation` |
| `stage` | stage name | failing stage | The failing stage | auth | - |
| `scope` | `candidate`, `chunk`, `document` | failing stage | Follows the code | auth | - |
| `occurrence` | integer | failing stage | Position among identical rows | auth | - |
| `source_ref` | string | failing stage | The source id. It identifies a failure that has no candidate, such as a failed ingest | auth | `source_id` |
| `firm` | string | failing stage | Firm of the source or row | display | `Firm` |
| `source_display` | string | failing stage | Source title or joined row source | display | `Source` |
| `sub_asset_class` | string | failing stage | The proposed leaf, or empty | display | `Sub-Asset Class`, `sub_asset_class` |
| `view` | view or null | failing stage | The proposed view | display | `View (proposed)`, `view` |
| `document_version_id` | id or null | failing stage | Null only for a failed ingest | auth | - |
| `chunk_id` | string | failing stage | The chunk, `ingest`, `checker` or empty | auth | `chunk_id` |
| `candidate_id` | id or null | failing stage | Candidate scope only | auth | - |
| `call_id` | id or null | failing stage | Set unless validation hard-failed | auth | - |
| `related_result_id` | id or null | failing stage | The result that kept its evidence or beat it | auth | - |
| `evidence_retained` | boolean | failing stage | True exactly when its call contributes to a result | auth | - |
| `decision_id` | id or null | failing stage | The decision behind it. Required for reconcile failures | auth | - |
| `message` | string | failing stage | Today's message | display | `message`, `Evidence / notes` |
| `checker_strength` | strength or null | failing stage | Today's cell: only some paths set it | display | `checker_strength` |

Failure reason codes equal `assemble.ALL_REASON_CODES`.

| Code | Scope | Stage | Validated call? | Evidence kept in a result? |
| --- | --- | --- | --- | --- |
| `ingest_error` | document | ingest | - | No |
| `engine_error` | chunk | extraction | - | No |
| `json_parse_error` | chunk | extraction | - | No |
| `checker_asset_mismatch` | candidate | validation | No | No |
| `checker_error` | document | validation | - | No |
| `checker_not_forward_looking` | candidate | validation | No | No |
| `checker_sign_mismatch` | candidate | validation | No | No |
| `delta_below_materiality` | candidate | validation | No | No |
| `evidence_check_failed` | candidate | validation | No | No |
| `quote_not_found` | candidate | validation | No | No |
| `quote_not_found_visual` | candidate | validation | No | No |
| `qualifier_quote_not_found` | chunk | validation | - | No |
| `taxonomy_no_match` | candidate | validation | No | No |
| `visual_locator_missing` | candidate | validation | No | No |
| `arbitrated_out` | candidate | assembly | Yes | No |
| `duplicate_cross_leaf` | candidate | assembly | Yes | No |
| `duplicate_same_view` | candidate | assembly | Yes | While its kept row survives |
| `implied_challenges_stated` | candidate | assembly | Yes | No |
| `source_metadata_missing` | candidate | assembly | Yes | No |
| `unresolved_conflict` | candidate | assembly | Yes | No |
| `qualifier_unattached` | chunk | assembly | - | No |
| `shared_evidence_weaker_fit` | candidate | shared_evidence | Yes | No |
| `merged_by_reconcile` | candidate | exact_scope | Yes | Yes |
| `superseded_by_reconcile` | candidate | exact_scope | Yes | No |
| `near_leaf_merged` | candidate | near_leaf | Yes | Yes |
| `near_leaf_superseded` | candidate | near_leaf | Yes | Yes |

### Experimental qualifier fields

Candidates can carry `scope`, `horizon` and `qualifiers`. Each qualifier
proposal contains `kind` and the verbatim `quote` proposed by the extractor.
The authoritative row carries its primary scope and horizon and the qualifier
records retained across contributing calls. Each qualifier has its own quote,
`document_version_id`, `chunk`, `evidence_origin`, proposed `sub_asset_class` and
`view`. Direct qualifier proposals name their `target_candidate_id`.
Qualifier-only proposals leave `target_candidate_id` unset.

`verification_status` records `text_verified`, `visual_verified`, `not_verified`
(the visual check did not confirm the wording), or `not_independently_checked`
(no usable visual judgment was available). Verified quotes have a
`physical_page` for PDF evidence or an exact `char_span` for Markdown. Unverified
PDF quotes retain their source chunk and may carry the direct candidate's
ordered in-chunk `candidate_cited_pages` as locator hints. `attachment_status`
records `not_independently_checked` when the attachment to the stance has no
independent judgment. Historical qualifiers omit these fields and retain their
verified locator.

The source and results files carry a `validated_qualifiers` ledger. A source row,
final row or failure records the relevant entries in `qualifiers`. Each entry
must appear on a final row or a failure. A rejected quote is
recorded as `rejected_qualifier` on a `qualifier_quote_not_found` chunk failure.
These fields are omitted when absent or empty.

## 8. Review reason registry

For new results, a review flag means the checker or a gate doubts the result.
Gates can require review for low confidence or a reconciliation judgment.
The `UNCERTAIN` view alone is informational. When the checker passes
`supports_view` and `asset_match` on an `UNCERTAIN` result, an unclear
`forward_looking` answer is expected and adds no review flag. An unclear
answer on either direction or scope raises a flag. For `O`, `N` and `U`,
any unclear checker answer still raises a flag.

The strongest severity among a result's reasons determines `review_status`. `info`
never raises it. A reason on a retained passage uses the same code at scope `passage`.
Page-check reasons stay information-only, as now. A confidence cap is not a review reason:
the band carries it.

Fact reasons state something about one call: `required_call_reasons` lists them. Each is present
exactly when the fact holds for a contributing call, whatever its severity, and never otherwise.
So a reason cannot contradict the facts, and dropping one cannot unflag a row. A decision in the
lineage must likewise leave its reason. `checker_strength_missing` has no stored fact, because the
effective strength is stored, so it is not bound this way.

Traced from every place that sets `review` or `strong_review` or appends a note:
`confidence.review_flag_for` and the checker rule in `score_candidate`;
`assemble._output_row` and `_retained_review_note`; `sharedevidence.apply_verdict`;
`reconcile._decide_key`, `_nearleaf_merge`, `apply_cluster` and `_keep_cluster`;
`pagecheck.segment_note`.

| Code | Severity | Stage | Trigger | Display text today | Decision |
| --- | --- | --- | --- | --- | --- |
| `low_confidence` | strong_review | validation | confidence below 50 | No note on a primary passage; retained: `Low confidence (<n>); review required.` | - |
| `within_source_conflict` | review | validation | the candidate's `conflict` is true | No note on a primary passage; retained: `Within-source conflict; review required.` | - |
| `uncertain_view` | info | validation | the view is UNCERTAIN | No note on a primary passage. Retained: `Uncertain view.` | - |
| `checker_unclear` | review | validation | direction or asset scope is unclear on UNCERTAIN. Any unclear answer flags other views. | `Checker: unconfirmed (<note>).`. Retained evidence also names the unclear fields. | - |
| `checker_missing` | review | validation | checker enabled but no verdict for this candidate, including a failed checker call | `Checker: not run.` | - |
| `checker_thin` | info | validation | all checker answers pass, evidence strength thin | `Checker: checker evidence_strength is thin; confidence capped below High.` and `Checker: evidence_strength thin - ...` | - |
| `checker_strength_missing` | info | validation | all checker answers pass, no evidence strength returned | `Checker: checker verdict missing evidence_strength; legacy all-pass treated as decisive.` | - |
| `basis_inferred` | info | validation | basis is inferred; score capped at 74 | `Basis: inferred - single-step analyst inference ...` | - |
| `basis_forecast_delta` | info | validation | basis is forecast_delta; score capped at 74 | `Basis: forecast_delta - a house forecast endpoint ...` | - |
| `evidence_degraded` | info | validation | the evidence check relaxed its verbatim guarantee (scrambled or OCR page, subsequence or visual tier) | `Evidence check: <message>.` | - |
| `visual_unverified_by_text` | info | validation | table or visual tokens absent from the snapshot on an eligible page | `Evidence check: snapshot text did not contain the table/visual tokens; checker verified the cited page image instead.` | - |
| `call_language_downgraded` | info | validation | explicit_dial on prose evidence scored as explicit_stance | `Call language: explicit_dial is accepted only for table/visual evidence; ...` | - |
| `arbiter_resolved` | review | assembly | the arbiter named a winner among conflicting views | `Arbiter: <reasoning>` | `assembly_arbiter` |
| `implied_challenge` | review | assembly | an inferred call disagrees with the kept stated call | `Implied-call challenge (recommendation only; stated call kept): ... Review recommended.` | `assembly_stated_over_implied` |
| `sibling_opposite_views` | review | assembly | same source, page and evidence gave O and U on leaves of one asset class | `Sibling consistency: same source/page/evidence produced opposite O/U views ...; review required.` | `assembly_sibling_tripwire` |
| `qualifier_attachment_ambiguous` | review | assembly | a qualifier-only proposal matched more than one stance in its source | `Qualifier attachment: more than one stance matches this qualifier; review required.` | - |
| `shared_evidence_unranked` | review | shared_evidence | the shared-evidence verdict failed or was invalid, so every call was kept | `Shared evidence: this passage also supports ...; the calls could not be ranked (...); all kept for review.` | `assembly_shared_evidence_failed` |
| `shared_evidence_kept_separate` | info | shared_evidence | a valid verdict kept this call and another on one passage | `Shared evidence: this passage equally supports ... (kept as separate calls).` | `assembly_shared_evidence` |
| `shared_evidence_most_compelling` | info | shared_evidence | a valid verdict kept this call and dropped another on the same passage | `Shared evidence: the same passage was also read as ...; this call was judged the most compelling fit (...).` | `assembly_shared_evidence` |
| `scope_needs_human` | review | exact_scope | the scope gate failed or returned no verdict, so every row was kept | `Also held by this firm: ... on the same asset; could not be reconciled automatically; a human should decide.` | `reconcile_exact_unresolved` |
| `conflict_unresolved` | review | exact_scope | same claim, conflicting views, and the precedence ladder found no unique winner | `Also held by this firm: ... on the same asset; could not be reconciled automatically; a human should decide.` | `reconcile_exact_unresolved` |
| `distinct_unresolved` | review | exact_scope | distinct claims, conflicting views, and the precedence ladder found no unique winner | `Also held by this firm: ... on the same asset; read as distinct claims (...) and no rule picks one; a human should decide.` | `reconcile_exact_unresolved` |
| `precedence_resolved` | review | exact_scope | conflicting views resolved by recency, basis or confidence | `Also held by this firm: ... on the same asset...; this row kept by <rule> (<detail>), the other view is listed in the failures file.` | `reconcile_exact_precedence` |
| `distinct_same_view_merged` | info | exact_scope | distinct claims with one view, merged to keep one row per firm and asset | `Also held by this firm: the same view in ... (read as distinct claims: ...); merged to keep one row per asset.` | `reconcile_exact_merge` |
| `near_leaf_merged` | review | near_leaf | same-view rows on related leaves read as one call | `Merged from related assets: ... (read as one call on '<leaf>'; review recommended).` | `reconcile_near_leaf_merge` |
| `near_leaf_superseded` | review | near_leaf | conflicting-view rows on related leaves read as one call | `Merged from related assets: ... (read as one call on '<leaf>'; review recommended).` | `reconcile_near_leaf_supersede` |
| `near_leaf_needs_human` | review | near_leaf | the near-leaf judge failed or its verdict was invalid, so every row was kept | No note: only the review flag is set. | `reconcile_near_leaf_needs_human` |
| `page_corrected` | info | page_check | the quote is on one PDF page other than the cited one | `Page check: p.<cited> corrected to p.<found> (quote found on that page of the PDF...).` | - |
| `page_added` | info | page_check | the quote is on one PDF page and none was cited | `Page check: p.<found> added (quote found on that page of the PDF...).` | - |
| `page_removed_ambiguous` | info | page_check | a cited quote is on several PDF pages | `Page check: page removed: the quote appears on <pages> of the PDF.` | - |
| `page_not_verified` | info | page_check | a cited quote did not match the PDF text and its page was kept | `Page check: p.<cited> not text-verified (quote not found word for word in the PDF text).` | - |
| `page_removed_not_found` | info | page_check | a cited quote was on no PDF page and its page was removed (legacy) | `Page check: page removed: the quote was not found word for word in the PDF text ...` | - |

Traps found while tracing, all recorded so Task 08 keeps behaviour identical:

- `near_leaf_needs_human` flags a row with no note. The exported review flag
  comes directly from the stored status.
- `within_source_conflict`, `low_confidence` and `uncertain_view` write no note on a primary
  passage.
- `visual_unverified_by_text` says the checker verified the page even when the checker was
  unclear or missing. It stays as wording; `checker.status` holds the fact.
- A retained passage's caps and degraded match write no note today. The contract still carries
  them at scope `passage`, with empty `display_text`.
- Comments in `confidence.py` and `assemble.py` that say a cap forces review are stale, as is
  the one saying several calls kept on a passage is a review item. The code does not flag
  those, and the registry follows the code.
- One notes cell can hold several reasons. `display_text` may therefore be empty on a reason
  whose words sit in another's text.

## 9. Identifiers

**Approved 2026-10-31: Scheme A.** Process-local values such as `id(entry)`, `id(row)` and the
local `row_id`, `group_id` and `cluster_id` in today's requests do not appear in the contract.
Identifiers are strings in a fixed format, so an integer is rejected.

### Stored ids and display labels

Records and references store the whole identifier: its prefix and all 32 hex characters. It is
never shortened for storage or used in shortened form as a key.

People see labels instead. A label is built when it is shown, is not stored in the file, and is
never compared or used as a key, because it can change between runs:

- A result reads `Firm / Leaf / View`, with the view as a word, from `result_labels`. Rows that
  would read alike, such as open rows sharing one view, are numbered in row order: `(1 of 2)`.
- A document reads `Firm / Title`, from `document_label`.
- A batch reads its `label`.

Other records are shown through their result or document.

### Scheme A: content-derived hashes (approved)

Each identifier is a prefix plus the first 32 hex characters of a SHA-256 over canonical JSON.

| Identifier | Hash input | Left out on purpose |
| --- | --- | --- |
| `document_version_id` | `source_id`, source hash, PDF hash | Title wording beyond the source id |
| `candidate_id` | Document, chunk, leaf, view, normalized spans, occurrence | Reasoning, locator wording, basis |
| `call_id`, `passage_id` | Candidate id | Checker answers, score, pages |
| `evidence_key` | Source hash, PDF hash, normalized spans | Which call cites it; the document id |
| `decision_id` | Stage, kind, members and roles, verdict, rule, canonical leaf | The model's reason, member order |
| `result_id` | Firm key, leaf, view, contributing calls | Score, pages, checker answers, display |
| `result_version` | All authoritative fields of the result, its passages and its contributing calls | Display strings, model wording, ordinal, `decision_ref`, processing references |
| `failure_id` | Code, stage, source, chunk, candidate, decision, occurrence | Message |
| `batch_id` | Run label, document versions | Time |

`result_id` changes exactly when the view, leaf or contributing calls change, the triggers
that require reconfirmation in `PRODUCT_PLAN.md` section 6. `result_version` also moves on a
changed raw passage text, page, score or checker answer, so Task 10 can tell the two
apart. A code commit moves neither when it changes no output.

Identity normalization folds spacing and typography and keeps every word and number. It is
deliberately not the quote matcher's normalization, which drops hyphens inside words and would
make `3-5%` and `35%` one identity.

### Scheme B: run-assigned ids (not chosen)

A sequence or UUID assigned when a record is created, with a stored mapping between runs.

### Comparison

| Case | Scheme A: content-derived | Scheme B: run-assigned |
| --- | --- | --- |
| No-model replay | Same ids, versions and content hash. Measured: 101 of 101. A replay changes nothing, so this shows stability only | UUIDs all change unless a registry is replayed. Sequences also match, because row order holds |
| Rerun, a known small change | Measured, corrected control against its predecessor: all 4 document and 200 candidate ids kept; result ids 100 kept, 1 new, 2 gone | Sequences shift. Measured: 66 of 101 positions still hold the same call, so one merge renumbered 35 rows. UUIDs need a matching step to carry forward |
| Merge | A new `result_id`. Contributing calls and `evidence_key` find its predecessors | A new id plus an explicit link |
| Unchanged evidence, reworded reasoning | Same id | New id unless matched |
| Changed page or checker answer | Same `result_id`, new `result_version`. Measured on the rerun: of 100 ids kept, 58 versions equal, and 42 moved because the column read found a page | A separate content hash is needed anyway |
| Code commit, no output change | Same ids and versions | Depends on what the registry keys on |
| Stored state | None. IDs are checkable from the file, so tampering is caught | A registry, which needs the database deferred to M3/M4 |
| Same document in two batches | Same document and candidate ids, which supports source-level reuse | Different ids unless mapped |
| Readability | Opaque, so people see display labels instead | Short ids are easy to read |
| Weakness | A changed `source_id` or chunk size makes new ids, though `evidence_key` still links the evidence. `load_target_sources` builds a blank `Id` from a row number, so reordering that input moves ids; Task 08 removes the row number | Identity depends on run order or on stored state |

These figures use the contract's own identifiers on the control. qv3 has no call ids, so only a
row-level stand-in applies there: 225 distinct ids across 225 results.

## 10. Results file name and location

**Approved 2026-10-31: Option A.** The storage decision of 2026-10-29 is one schema-versioned file
per batch, next to today's CSVs.

| Option | Path | For | Against |
| --- | --- | --- | --- |
| A (approved) | `<batch>/reconciled/results.json` | Beside the final `output.csv` and the audits it replaces. Internal diagnostics stay out of the client package | Client packaging must keep leaving it out |
| B | `<batch>/deliverables/results.json` | One folder for everything issued | Candidates, checker notes and failures would sit in the client folder |
| C | `<batch>/control/results.json`, rewritten after reconcile | Beside the source run | A half-finished file looks final, which `PRODUCT_PLAN.md` section 8 rules out |

The version lives inside the file (`schema_version`), so the name stays stable. The writer
validates with `validate_results`, writes atomically, and writes the file before the final CSVs.
Writer and reader run the same checks, so a file that passes also loads.

Reconcile reads only `output.csv` today, so Task 08 also needs an internal source-stage record to
carry candidates, calls and passages into reconcile. That record is not authoritative. Its name is
Task 08's choice.

## 11. Validation

`parse_results` decodes with no coercion and rejects unknown or missing fields, wrong types,
values outside an enumeration, malformed identifiers, duplicate JSON keys and non-finite numbers.

`validate_results` then reports every broken rule across records:

- **Identity:** each id matches its content; ids are unique; references resolve; `content_sha256` and
  `result_version` match.
- **Taxonomy:** result, canonical and validated-call labels are exact locked leaves, checked against
  the locked taxonomy by default; a result carries its leaf's locked fields; a validated call has a
  taxonomy match.
- **Scores:** band follows confidence; a capped score stays below High; `score_caps` equal the causes
  (`derive_score_caps`); a relaxed quote tier is marked degraded; the effective call language follows
  the candidate; table and visual evidence has `region_specific`.
- **Review:** status follows reasons; reasons match the registry; judgment reasons name their decision;
  each contributing call's facts leave their reasons and no others; each lineage decision leaves its
  reason.
- **Passages:** pages, match basis and outcome agree; PDF-read pages are inside the chunk and the
  flagged pages; origin matches the chunk; spans, kind and cited pages match the candidate.
- **Decisions:** roles, rule and verdict fit the kind; a merge has a winner and another member; a
  member's leaf, view, basis and score are its primary call's; a member that lost contributes to no
  result; canonical leaves are locked; a same-view winner has the highest score; a supersede has
  conflicting views; stated-over-implied has a stated winner and an inferred challenge.
- **Results:** the first passage is the primary's; view, confidence, basis and language come from the
  primary; the primary is the final merge's winner; row origin follows the passages; a passage comes
  from the same firm's document, or from an analyst group holding that firm; `decision_ref` is null.
- **Lineage:** contributing calls are exactly the passages' calls; merges have a decision; a relabelled
  leaf is the canonical leaf; another view needs a near-leaf supersede; a call contributes to one result.
- **Resolution:** unresolved status, its decisions and its reason agree; an open call keeps a result
  open; every open view stays represented, and only a shared-evidence row can be displaced afterwards.
- **Failures:** scope and stage fit the code; a hard failure has no call and its candidate has none;
  `evidence_retained` is true exactly when the call contributes; reconcile failures name their decision
  and result.
- **Accounting:** every candidate is in a result or a failure row; a candidate without a validated call
  has a hard failure; a candidate has at most one source-stage failure.

`region_specific`, the review rules and `score_caps` read stored facts. None reads wording.

`results_by_firm`, `results_by_document` and `results_by_call` group and order the same records.
Review by firm is provisional until the client confirms it; the contract does not depend on the
answer.

## 12. Projection of current columns

These rebuild today's files from the contract, in order. `docs/RESULTS_FEASIBILITY.md` reports
the position-by-position check on the corrected control and says which values are rebuilt rather
than stored. The field tables above give the reverse direction.

### `output.csv` and `output-client.csv`

`output-client.csv` is the same record with the structured columns and no internal diagnostics.

| Column | Contract field | Client file |
| --- | --- | --- |
| `Firm` | `AuthoritativeResult.firm` | Yes |
| `Date` | `display.date`, from `date_text` joined across members | Yes |
| `Source` | `display.source`, from `title` joined across members | Yes |
| `URL` | `display.url`, from `url` joined across members | Yes |
| `Sub-Asset Class` | `sub_asset_class` | Yes |
| `Asset Class Category` | `asset_class_category` | Yes |
| `Canva Groupings` | `canva_groupings` | Yes |
| `Asset Class` | `asset_class` | Yes |
| `View` | `view` | Yes |
| `Full Commentary` | Rendered from passages and `display.reviewer_notes`, by `commentary.row_columns` | No |
| `Reasoning` | Rendered from `Passage.reasoning` | Yes |
| `Verbatim Evidence` | Rendered from `Passage.spans` | Yes |
| `Locator` | Rendered from `Locator.display`; a passage with no locator contributes nothing | Yes |
| `Reviewer Notes` | `display.reviewer_notes` | Yes |
| `confidence` | `confidence` | Yes |
| `band` | `band` | Yes |
| `review_flag` | `review_status` | Yes |
| `Basis` | `basis`, displayed as Stated, Inferred or Forecast | Yes, authoritative export |
| `Checker doubt` | Unclear answers from `Passage.checker` across supporting passages, shown once each in the order Direction, Stance and Asset scope. Omit Stance when the result view is `UNCERTAIN`. Otherwise Not checked if any checker status is `missing`, or blank | Yes, authoritative export |
| `basis` | `basis` | No |
| `checker_strength` | `checker_strength`; null is empty | No |
| `call_language` | `call_language` | No |
| `quote_match` | `quote_match`; `none` is empty | No |
| `evidence_origin` | `evidence_origin` | No |

### `failures.csv`

One row per source-stage failure. Reconcile failures are not in this file today.

| Column | Contract field |
| --- | --- |
| `reason_code` | `Failure.reason_code` |
| `message` | `Failure.message` |
| `source_id` | `Failure.source_ref` |
| `chunk_id` | `Failure.chunk_id` |
| `sub_asset_raw` | `Candidate.sub_asset_raw` |
| `sub_asset_class` | `Candidate.sub_asset_class` |
| `view` | `Candidate.view` |
| `taxonomy_match` | `Candidate.taxonomy_match` |
| `evidence_kind` | `Candidate.evidence_kind` |
| `evidence_quote` | `Candidate.evidence_spans`, joined with ` ... ` |
| `locator` | `Candidate.locator_text` |
| `reasoning` | `Candidate.reasoning` |
| `basis` | `Candidate.basis` |
| `checker_strength` | `Failure.checker_strength` |
| `call_language` | `ValidatedCall.effective_call_language`, or the same rule over the candidate on a hard failure |

### `failures-client.csv`

Source and reconcile failures together, sorted by importance. `duplicate_same_view` is left out,
and exact repeats are listed once, so several failure records can make one client row. That
direction is many to one: a client row does not identify a single record.

| Column | Contract field |
| --- | --- |
| `Firm` | `Failure.firm` |
| `Source` | `Failure.source_display` |
| `Sub-Asset Class` | `Failure.sub_asset_class` |
| `View (proposed)` | `Failure.view` |
| `What happened` | `CLIENT_FAILURE_LABELS` for `reason_code` |
| `Explanation` | `CLIENT_FAILURE_LABELS` for `reason_code` |
| `Evidence / notes` | `message`, or else the candidate's reasoning, or else its quote |

`reconcile-failures-client.csv` holds the same columns for the reconcile failures alone, in list
order. `all-failures.csv` is the same rows as `failures-client.csv`.

### `pagecheck-audit.csv`

One row per page-checked passage, in list order. `not_checked` passages have none.

| Column | Contract field |
| --- | --- |
| `Firm` | `DocumentVersion.firm` |
| `Source` | `Passage.source_title` |
| `Sub-Asset Class` | `Candidate.sub_asset_class` |
| `View` | `Candidate.view` |
| `outcome` | `Passage.page_outcome` |
| `cited_pages` | `Locator.cited_pages`, written `p.3, p.4` |
| `found_pages` | `Locator.found_pages`, written `p.3, p.4` |
| `locator_before` | `Locator.display_before_check` |
| `locator_after` | `Locator.display` |
| `evidence` | `Passage.spans`, joined |

### `reconcile-audit.csv`

One row per member of a `reconcile_exact_*` decision, in firm key then leaf order.

| Column | Contract field |
| --- | --- |
| `Firm` | `DecisionMember.firm_display` |
| `Sub-Asset Class` | `DecisionMember.sub_asset_class` |
| `action` | `DecisionMember.role`: `kept_unresolved` is `kept_distinct` when the verdict is `distinct_claims`, otherwise `needs_human` |
| `scope_verdict` | `Decision.verdict` |
| `scope_reason` | `Decision.reason` |
| `precedence_rule` | `Decision.rule` |
| `row_view` | `DecisionMember.view` |
| `row_source` | `DecisionMember.source_display` |
| `row_date` | `DecisionMember.date_display` |
| `row_confidence` | `DecisionMember.confidence` |
| `row_band` | `DecisionMember.band` |
| `row_basis` | `DecisionMember.basis` |
| `surviving_row` | Joined member sources for a merge, the winner's source for a precedence, `(all rows kept)` when unresolved |

### `reconcile-nearleaf-audit.csv`

One row per member of a `reconcile_near_leaf_*` decision.

| Column | Contract field |
| --- | --- |
| `Firm` | `DecisionMember.firm_display`, the cluster's first spelling |
| `original_leaf` | `DecisionMember.sub_asset_class` |
| `canonical_leaf` | `Decision.canonical_leaf` |
| `row_view` | `DecisionMember.view` |
| `row_source` | `DecisionMember.source_display` |
| `row_date` | `DecisionMember.date_display` |
| `join_type` | The constant `near_leaf` |
| `candidate_generation_rule` | `Decision.lanes`, joined with ` + ` |
| `token_overlap` | `Decision.token_overlap` |
| `relationship_verdict` | `Decision.verdict` |
| `mapping_action` | `DecisionMember.role`; `kept_unresolved` is `needs_human` |
| `review_required` | `true` for every role except `kept` |
| `mapping_reason` | `Decision.reason` |

### `taxonomy-coverage-review.csv`

An advisory, not a decision. `reconcile.coverage_advisory` recomputes it from the rows before the
near-leaf pass, which results and near-leaf decisions rebuild. Volume never decides a mapping.

| Column | Source |
| --- | --- |
| `broad_leaf` | Leaf pairs in the locked taxonomy, among those rows |
| `specific_leaf` | Leaf pairs in the locked taxonomy, among those rows |
| `asset_class` | Locked taxonomy |
| `broad_firm_count` | Count over those rows |
| `specific_firm_count` | Count over those rows |
| `broad_row_count` | Count over those rows |
| `specific_row_count` | Count over those rows |
| `firms_with_both` | Count over those rows |
| `near_leaf_action` | Whether a near-leaf merge decision holds both leaves |
| `human_review_advisory` | Fixed text from `firms_with_both` |

### `shared-evidence-audit.csv`

Written only by the standalone gate over an existing `output.csv`. The in-run gate writes no audit
today; `assembly_shared_evidence` decisions now hold that record.

| Column | Contract field |
| --- | --- |
| `group_id` | `Decision.decision_id` |
| `Firm` | `DecisionMember.firm_display` |
| `Source` | `DecisionMember.source_display` |
| `Sub-Asset Class` | `DecisionMember.sub_asset_class` |
| `View` | `DecisionMember.view` |
| `action` | `DecisionMember.role`; `kept_unresolved` is `kept_needs_human` |
| `reason` | `Decision.reason` |
| `evidence` | The passage text, from `Passage.spans` |

## 13. Decisions at the gate

The user approved these on 2026-10-31:

1. **Identifier scheme** (section 9): Scheme A. Full ids are stored internally and people see readable
   labels. Analyst decisions reference the batch, result id and result version (`DecisionTarget`).
   Task 08 removes the row number from `load_target_sources`' fallback source id.
2. **Results file name and location** (section 10): `<batch>/reconciled/results.json`.
3. **Review reason registry** (section 8), including that page-check and confidence-cap reasons stay
   `info` and that a retained passage reuses the same codes at scope `passage`. This accepts the stricter
   gate in section 6: table or visual evidence whose locator names no real page fails
   `visual_locator_missing` after Task 08.

## 14. Known limits

- `evidence_origin` is `pdf` only for a paired-PDF passage. A PDF-only or HTML passage reads
  `markdown`, as today, and `source_type` holds the true format. PDF-only input outside the default
  workflow will need a new value and a schema version.
- `pagecheck.cited_pages` reads `p.3-5` and `p.4; p.7`. It reads `pp. 3, 4` and `pp. 3 and 5` as page 3
  only, `p 4` and a quoted `"p.4"` as no page, `p.3-5 year yields` as pages 3 to 5, and `page 2026` as a
  page. No locator in either dataset has the shortened list form. A claimed page past the end of a PDF
  is allowed in `cited_pages`, because it is only a claim; a verified page cannot be.
- A retained passage disappears with its kept row when cross-leaf dedup or the shared-evidence gate
  later drops that row, though its `duplicate_same_view` message says it was merged, and that code is
  left out of the client file. The contract keeps it visible through `evidence_retained`; the control
  has no such row. Changing this is a policy decision outside M2.
- One near-leaf verdict can leave two resolved results on one firm and leaf with different views, by
  merging onto a third leaf of the cluster. This matches today's behaviour and the contract represents
  it, but Task 09's firm pages would show both as resolved. See the gate decisions.
- The canonical leaf is checked as a locked leaf, not as a member of its cluster, because the cluster's
  leaves are not recorded.
- One batch is one file. Combining split runs is not part of the client workflow (`PRODUCT_PLAN.md`
  section 8) and the contract does not describe it. The same document in two splits would give duplicate
  candidate ids, which validation rejects.
- `source_metadata_missing` stays a registered code. `run.py` records every source before scoring, so a
  run cannot reach it today.
- List order on the control comes from the saved files, because no producer exists yet. Task 08's replay
  is the first real test that a producer creates that order.
- Assembly-level unresolved conflicts stay failure rows with no result, because changing that is a
  policy decision outside M2.
- Shared-evidence requests keep their process-local ids in the model-visible prompt. Task 08 maps them
  to call ids when it applies the verdict; changing the request needs its own decision and a recorded
  model call.
- Several record shapes do not occur in the real data. The synthetic test file holds one of every
  decision kind, review reason, failure code and chunk kind, which a test enforces, so those shapes have
  validator coverage but no real-data evidence. The feasibility report lists them.
