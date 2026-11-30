# qv3 deterministic replay coverage

Task 02 reads the hash-pinned reference in place through `MR_POC_ROOT`.
It compares the current product against saved qv3 behavior; qv3 is a
regression reference, not ground truth. No model stage is rerun.

## Coverage and comparisons

| Stage / check | Available inputs | Exercised | Comparison / gap |
| --- | --- | --- | --- |
| D1 integrity | Pinned manifest, 199 artifacts and 32 intake documents | Yes, once before the regression suite | Byte length and SHA-256 for every file; intake manifest must name exactly the 32 pinned documents. Missing, altered or unset reference errors every test. |
| D2 combine | Three split outputs, internal failures and client failures | Yes, in memory | Header-keyed row multisets, including duplicates: 238 pre-reconcile calls, 269 internal failures, 75 split client failures. |
| D3 failure folding | 75 split and 13 reconciliation client failure rows | Yes | Product fold/deduplication and canonical label sort reproduce all 88 saved rows in order. |
| D4 export | Saved 225 final calls, 88 client failures and near-leaf audit | Yes | Product writes external scratch CSV/XLSX. Counts reproduce 225 calls, 45 review rows, 88 failures. Raw generated CSVs must use canonical spreadsheet escaping; decoded logical values match the literal legacy CSVs and native XLSX cells. Both XLSX files match the reference cell by cell. |
| D5 selective PDF inventory | 15 original Markdown/PDF pairs, 242-page inventory and source metadata | Yes | Every page measure and flag, original input paths and each source's flagged-page list. No threshold changes. |
| D6 Markdown/paired-PDF ingestion | Same 15 pairs; saved snapshots, chunks, ingest metadata | Yes | Regenerated Markdown and PDF snapshot text, all chunk fields in order, and all metadata using qv3's fixed-width text chunks. Only known generated work prefixes in `source_path`/`pdf_file` are replaced; filenames and remaining fields stay significant. |
| D7 page checks | Split output rows, original PDFs and 403 saved segment audits | Yes | With the whole-page rule alone, saved post-check rows remain identical after the normal CSV write serialization and all before-locator audits reproduce outcome, cited/found pages and after-locator. Task 06's column-ordered fallback changes exactly the pinned, reviewed delta: 62 saved `not_found` audits gain a unique page (20 confirm the cited page, 42 add one; none corrected or ambiguous) and 54 re-checked rows change only Locator/commentary/notes. Any other difference fails. |
| D8 structure | Split/combined outputs and failures, manifests, work directories, taxonomy, client twins | Yes | Candidate/kept/failure accounting, required fields, exact hierarchy, source membership/date, origin/locator consistency, own-source flagged PDF pages, chunk/memory coverage and saved CSV/XLSX cells. |
| D9 confidence rescoring | Saved scores, checker strength, quote match, call language, basis and read-quality metadata | Unavailable | Zero of 238 split/pre-reconcile rows (225 final rows) have all original rubric inputs. See boundary below; boundary tests do not count as rescoring. |
| D10 exact and near-leaf deterministic reconciliation | 238 pre-reconcile rows, 24 exact-leaf audit entries, 35 near-leaf audit entries and 13 reconcile failure rows | Yes, with recorded decisions | Recorded scope decisions yield 226 rows. Bijective audit mapping yields 12 near-leaf clusters/35 members and 225 final rows. All audit actions, serialized final row fields and ordered failure rows match. See constrained reconstruction below. |
| D11 Word binder | 13 saved firm-page Markdown files and saved binder | Yes | Ordered paragraph/section text including hyperlinks and PDF-read markers; ZIP bytes, timestamps and layout metadata are not compared. |
| Task 08 saved contract fields | 225 saved final rows and 403 page-audit records | Partial, in memory | Typed saved-result projections contain only available fields. Locator rules, saved flags and bands are checked; no authoritative IDs, candidates, checker verdicts or lineage are invented. Enumeration uses pinned paths only. |
| Analyze / candidate extraction | Kept/failed CSV rows, snapshots, chunk/memory ledgers | No | Original requests, raw responses and full candidate JSON absent; assembly cannot be reconstructed from final rows and called extraction replay. |
| Evidence validation and assembly (deduplication, sibling tripwire) | Final kept/failed rows, snapshots and memory ledgers | No | Full original candidate/evidence-span sets and categorical checker verdicts absent. D8 audits saved structure; it does not replay validation or assembly decisions. |
| Checker | Kept strength column and failure messages | No | Original categorical verdicts/raw responses absent. |
| Arbiter | Failure reason codes and counts | No | Original verdicts/raw responses absent. |
| Visual verifier | Configuration; zero reference calls | No | No recorded behavior or response to replay. |
| Shared-evidence gate | Failure rows/flags | No | Group requests and model verdicts absent. |
| Scope gate judgment | Categorical scope decisions and reasons in audit | No | D10 reuses the saved decisions; it does not recompute the judgment. |
| Near-leaf judgment | Per-row relationship/mapping decisions in audit | No | D10 reconstructs effective recorded decisions only, not original verdict JSON or judgment. |
| Digest generation | 15 saved parsed digest JSON files | No | Model prompts/raw responses absent; D1 verifies these files only. |
| Firm-page generation | 13 saved Markdown pages | No | Model prompts/raw responses absent; D11 consumes the pages without regenerating them. |
| Group resolver / scout / preflight content check / datefill | Not used in qv3 | No | No exercised reference behavior; deferred modules are not imported. |

## Conditional boundaries

D9 cannot recover `taxonomy_match`, `conflict`, `evidence_kind`, original
`evidence_spans`, or the checker's `supports_view`, `forward_looking` and
`asset_match` answers from the saved 22 columns or `ingest_meta.json`.
The rubric in `confidence.score_candidate` consumes these fields. Read-quality
inputs alone are insufficient. Neither saved confidence, a final retained
row nor commentary is used to supply a missing input. No row is rescored.

D10's original audit omits `member_row_ids` and `primary_row_id`. For this
fixed dataset a canonical effective decision can nevertheless be recovered
without consulting final output:

1. Match every scope member by firm, leaf, source, view and date; require
   unique matches and identical recorded verdict/reason within each group.
2. After exact reconciliation, build candidates/clusters with product code.
   Match each near-leaf member uniquely by firm, original leaf, source,
   view and date; require bijective coverage of all 35 audit entries.
3. The audit contains 33 `distinct`/`kept` singleton groups and exactly one
   two-member `same_claim` merge, with one `winner`, one `merged`, identical
   views, canonical leaf and reason. This uniquely partitions each cluster.
4. The merge's winner supplies its local primary ID. For identical views
   product code independently chooses the primary by confidence/input order;
   no model-selected conflicting-view primary is needed here. Singleton
   primary IDs and original group order are immaterial and not recoverable.
5. Apply these recorded decisions; require identical audit rows and all 225
   final serialized rows. Ambiguous mappings, unconsumed audit entries, new
   merge shapes or conflicting-view merges fail visibly.

This reuses judgments, rather than recovering their original raw JSON.
The replay uses the product taxonomy and engine functions, with only the two
judgment functions replaced. `csvio.clean_row`, used by the actual internal
CSV writers, is applied to in-memory results before comparison. This models
the existing serialization step; the comparison helper does not strip
internal spaces or otherwise conceal evidence differences.

## Normalization and write boundary

CSV readers accept UTF-8 with/without BOM. Comparisons fold CRLF to LF and
strip trailing whitespace per line. Row dictionary keys are column names;
unordered comparisons use multisets so duplicate counts remain significant.
Internal spaces, case and punctuation remain significant. Default CSV
comparisons also preserve escape characters literally. Only D4's known
newly generated client CSVs opt into the current spreadsheet encoding:
`csvio.read_csv(spreadsheet_escaped=True)` removes exactly one transport
escape, and each original raw cell must equal `spreadsheet_cell(decoded)`.
Missing required escapes fail even when their unsafe values would otherwise
match the reference; additional escapes remain content differences after
decoding once. Legacy qv3 cells are never decoded or auto-detected.
D3, XLSX and saved twins retain row/column order. XLSX comparisons check
normalized cell values and formula positions, and reject formulas in generated
workbooks; CSV/XLSX twins compare values only. `None` represents an empty
cell. qv3 has no cells beginning with `=`, `+`, `-` or `@`, and has three
apostrophe-leading text cells. Formula protection is covered by
`tests/unit/test_csvio.py` and `tests/unit/test_export.py`, not D4.
DOCX comparisons use document text, never binary equality.

Integrity verifies every pinned file but does not reject unpinned additions;
the checks read only pinned paths.

Already checked segments need not all be `confirmed` or `pdf_read`: the
reference also has 128 `not_found` and two `ambiguous` outcomes, with page
references removed as appropriate. D7 preserves those unresolved outcomes
and replays every saved before-locator audit instead of inventing confirmation.

The documented command disables Python bytecode and pytest's cache provider.
Replay outputs use per-test `TemporaryDirectory` under `/private/tmp` when
available, otherwise the system temporary directory, with
cleanup even when tests fail; pytest's retained `tmp_path` is not used for
private content. The acceptance runner compares directory listings and file
metadata in both repositories, excluding only the product's top-level `.git`,
and rechecks all reference hashes.
No fixture is copied to durable storage. No engine, prompt, threshold,
model default, taxonomy or reference hash changes are part of task 02.

## CSV compatibility decision

D4's three raw CSV differences follow the existing product spreadsheet-escaping
behavior: output CSV logical records 81 and 89
(`Locator`) and failure CSV logical record 28 (`Evidence / notes`), counting
the header as record 1. Each originally starts with an apostrophe; current
writing adds one transport escape. The 2026-10-27 compatibility decision
preserves that encoding and compares decoded logical values while separately
enforcing canonical raw encoding. Synthetic tests cover formula prefixes,
literal apostrophes, missing and extra escapes; ordinary CSV comparisons stay
literal. The reference, engine and exported content remain unchanged.
Task 03 recording is complete. Task 04 supplies recorded downstream replay for
its exercised control stages; its semantic acceptance remains incomplete.

## Task 04 recorded control and continuation (2026-10-28)

The original control stopped after 12 successful extraction attempts and one
checker CLI argument error. The separately authorized continuation reused those
12 responses only after exact input/request verification, then completed 37 new
calls. Its 49 logical records cover extraction, checker, arbiter, shared-evidence,
exact-scope and near-leaf judgments, digests and firm pages. No conditional
visual-verifier call occurred. The original 13 launches still count toward the
same ceiling: 50 actual launches total, with reused usage reported separately.

The first full replay stopped at invocation 40 because shared-evidence requests
use process-local Python object IDs. Both replay attempts remain private and
intact. `scripts/replay_recorded_control.py` binds the regenerated groups to the
saved request by exact ordered content, excluding only the five IDs. It checks
a per-group bijection, supplies original IDs to the ordinary recorded call, and
translates the saved verdict's IDs back for unchanged deterministic application.
It rejects semantic/order drift, duplicate IDs and verdict IDs outside their
groups. No verdict is inferred from final rows or altered in the parser record.
This is a bounded replay adapter, not a production stable-ID or resume contract.

The fresh `replay-02` consumes all 49 saved responses without model calls.
All 27 supported files and all 49 semantic attempt records match: CSV/XLSX
results and explicit failures, reconciliation audits, digests, firm pages and
Word document content, plus requests, parser outputs and input/configuration
provenance. The private mapping audit records two groups and five IDs. Unknown
usage/spend stays unknown; the original failed checker has no invented verdict.

Behavioral acceptance remains INCOMPLETE. All 42 AAO grid stances retain
source-bound PDF evidence, including 19 independently verified duplicate-page
citations; 11 overlapping grid merges and the State Street date pass. A retained
Global IG grid passage loses its unclear checker qualification during duplicate
merging. Tikehau does not produce the required reviewed Duration merge and its
long-bond inference lacks a final locator. The historical AI merge differs for
source-supported scope reasons and is reported separately. Replay equality does
not resolve these findings. See task 04 for exact commands and private evidence;
Task 05's source-stage remediation is verified below; no automatic model rerun.

## Task 05 remediation boundary (2026-10-28)

`scripts/check_control_findings.py` verifies the original private inputs,
recordings and findings, then reuses 40 source-stage responses with exact
requests/configuration, regenerated input-file hashes and matching parser
outputs. The existing shared-evidence adapter maps the same five IDs. In
external temporary storage, all 113 ordered source calls preserve their
evidence, locators and confidence; Global IG Credit retains its unclear
checker field, passage-specific reason and review flag. Two Tikehau duplicate
rows gain informational checker notes without new flags. Client projection
preserves the correction; synthetic reconciliation and legacy-parsing tests
verify later deterministic note/flag propagation. No model is launched.

Replay stops conservatively before invocation 41 (`reconcile_scope`): its
request is identical but its recorded full `control/output.csv` dependency
changes. No downstream verdict is reused. Later reconciliation/summary requests
are not generated, approved or declared valid, and no corrected downstream
baseline is claimed. The historical Task 04 27-file/49-attempt replay remains
unchanged; it describes the original implementation. Temporary private outputs
are removed, POC/control metadata and pinned references remain unchanged.

Task 05 is complete with the explicitly allowed named Tikehau blocker; Task 06
below supplies the corrected downstream baseline.

## Task 06 corrected control and replay (2026-10-28)

`scripts/correct_recorded_control.py` builds the private sibling
`20261028-corrected01` from the unchanged continuation. A `--plan-only` pass
reuses responses up to the first changed request and stops without launching.
The live pass then replays the 40 source responses under the Task 05 rule
(exact request, configuration and regenerated input hashes) and treats each
downstream request as follows:

- **Reused:** full prompt and configuration byte-identical, and every recorded
  input file the prompt names unchanged. Recorded inputs the prompt does not
  name (lineage such as an upstream CSV) may differ; each such file is listed
  per invocation in the private `request-validity.json`.
- **Live:** any other request, through the bounded subscription runner
  (cap 15 launches).

Result: 49 logical attempts. 40 source and 2 downstream responses (State Street
digest, one firm page) were reused; 7 launched live (exact scope, near-leaf,
three digests, two firm pages), all successful with no repair. All 7 have
provider usage; actual expenditure stays unknown. `verify_correction`
reconciles every reuse link, response stream and launch against both journals.

A fresh `replay-01` consumed all 49 responses with zero model calls; all 27
supported files and 49 semantic attempt records match. The critical screen
passes with no findings:

- 42/42 grid endpoints, using the prior root's reviewed duplicate-page map,
  bound by hash to the recorded findings.
- 11/12 historical merges, plus the AI case as a verified reviewed scope
  difference: both scopes' evidence survives, review is kept, no merge is
  forced.
- Global IG Credit keeps its `asset_match=unclear` qualification and review
  flag.
- The State Street date passes.
- Tikehau: one reviewed Duration U row from a recorded `same_claim` near-leaf
  verdict, with both passages on original PDF p.5.

The historical continuation's screen still reports its two original findings.
The visual verifier remains unexercised. Original controls, the continuation
and the POC are unchanged.

## Task 08 authoritative producer replay (2026-10-31)

Run from the product root:

```sh
.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc
```

The source and reconciliation producers regenerate the corrected control from
all 49 recorded responses without a model launch. Every request/configuration,
parser payload and named input matches, allowing only relocated temporary paths
and the existing audited process-local shared-evidence ID mapping. Attempt
UUIDs/times and processing-version identities are run-scoped; each non-null
contract attempt reference must resolve to its actual stage/source. Shared
evidence uses the primary call's source, including rows retaining a companion's
passage. Original model-visible keys and object IDs remain unchanged.

All 27 named legacy outputs match, including ordered CSV cells, logical XLSX
cells and Word content. The added results file strictly validates against both
the model and JSON schema: 101 results, 99 failures (87 source/12 reconciliation)
and 30 client failures. Its 11 exact merges and the Tikehau Duration U near-leaf
merge retain contributing calls, passages and decisions. Nine ordered
projections independently match output/failure/audit/coverage files. Source
records and new final failure/page-audit projections are additions.

Publication validates and compares legacy projections before final CSVs;
results JSON uses an atomic write. New-run manifests mark the required
`source_records.json`, so deleting it cannot silently downgrade a run to legacy
CSV processing. Source-stage CSVs remain diagnostics. Final failure twins and
folded failures come from authoritative records. Exports and summaries keep
their existing CSV inputs until Task 09, as confirmed by the user.

The approved locator/date swaps cause no saved-output delta. The user's
additional approved page-audit change uses the cited document's firm; neither
reference contains an affected case. Grouping, failed-ingest metadata, missing
checker judgments, absent assembly decision shapes and supersede/unresolved
lineage have synthetic coverage. Internal `group_date_iso` preserves a failed
companion's date input; the final record retains the precedence decision.

Temporary private outputs are removed on success and failure. Replay checks
unchanged control/POC metadata and revalidates all 199 qv3 artifacts and 32
original documents. qv3 remains saved-output compatibility with partial typed
fields, never a complete authoritative file. The D9 and unexercised real
visual-verifier boundaries remain unchanged.
