# Task 12 - Keep cited pages, add two client columns, write the output guide

Status: COMPLETE - 2026-11-27. The user approved the re-pinned D7 delta.
Milestone: preparation for the 105-source run.

**Working rule:** do the smallest change that meets "Done when". Do not add
options, flags, abstractions or files that this brief does not name. If
something is unclear or larger than described, stop and ask.

## Goal

1. The page check stops deleting the model's cited page.
2. The client output gains two columns, `Basis` and `Checker doubt`.
3. A short output guide explains every client column to the client (Kyle).

## Why

The review of Kyle's qv3 feedback found the following (private analysis in
`outputs/kyle-feedback-analysis/`):

- Correct cited pages were removed on rows 81, 89, 165, 221 and 226.
- Reviewers repeatedly asked to "flag it as inferred", which today appears
  only inside the notes text.
- The product has no client output guide; the POC's guide stayed in the POC.

## Decisions (user, 2026-11-19)

- **D6.** Add `Basis` and `Checker doubt` columns this round. Define them in
  the output guide.
- **D8.** Keep the cited page, marked "not text-verified", when the quote is
  not found word for word. Re-pin the qv3 D7 delta for review.

## Do

1. **Page check.**
   - In `pagecheck.check_segment`, when a quote that has a cited page is found
     on no PDF page, keep the cited page and mark it not text-verified, instead
     of calling `strip_page`.
   - Leave every other outcome unchanged.
   - In `source_producer.checked_passage`, retain a cited `not_found` passage
     in the authoritative results. Set `locator.pages` to `check.cited`,
     matching `locator.cited_pages`. Leave `locator.found_pages` empty and
     keep the original locator for display.
     Use match basis `unverified` and page outcome `not_found`. An uncited
     `not_found` passage keeps empty page fields, match basis `not_found`,
     and no page-check note.
   - Emit the informational reason `page_not_verified` for new cited
     `not_found` passages. Preserve read compatibility for existing results
     with the previous locator and `page_removed_not_found` reason.
   - Update `results.locator_problems`, `results_schema.json`,
     `docs/RESULTS_CONTRACT.md` and the note text, for example "p.12 not
     text-verified (quote not found word for word in the PDF text)". The
     validator still requires a paired PDF for a `not_found` outcome.
2. **qv3 D7.** Re-pin `tests/regression/test_qv3.py` D7 to the new behaviour.
   Every difference must be a kept cited page. List the changed rows in the
   completion evidence for the user's review.
3. **Columns.** Add `Basis` and `Checker doubt` after `review_flag` in
   `export.CLIENT_COLUMNS`. Fill them from the results file only:
   - `Basis`: the result's `basis`, shown as `Stated`, `Inferred` or
     `Forecast`.
   - `Checker doubt`: the unclear checker answers across the result's
     passages, in this order: `Direction` (supports_view), `Stance`
     (forward_looking), `Asset scope` (asset_match). Join with "; ". Omit
     `Stance` on `UNCERTAIN` rows. If no doubt is shown, use `Not checked`
     when a supporting passage's checker status is `missing`. Otherwise
     leave it blank.
   - Failure files are unchanged.
4. **Output guide.** Write `docs/OUTPUT_GUIDE.md` in plain language for an
   investment analyst, at most about two pages. Include:
   - one entry per client column (meaning and possible values);
   - view codes under the policy used to generate the output. Under Task 14's
     rules, `N` covers a stated neutral position, an asset at or near the
     house's target or with limited upside, or a relative preference within a
     neutral or effectively neutral broader stance. The reasoning identifies
     the relative tilt. `UNCERTAIN` covers two-sided, conditional or
     hypothetical commentary, forecasts and observations when they convey no
     supported stance.
   - `band`, `review_flag`, and the locator notes, including "not
     text-verified".

   Before merging, check the Markdown guide and PDF against the view policy
   on the integrated branch. If Task 14 has merged, use its adopted policy.
   Otherwise explain the current codes and label the Task 14 definitions as
   applying to future outputs under the updated policy. Recheck if the other
   branch merges after review.

   At delivery, ship a PDF copy made with any tool already available.

## Do not

- Change prompts, views, scores, bands or review flags.
- Make model calls.
- Change any other column.

## Done when

- Unit suite and mandatory qv3 checks pass, with the re-pinned D7 delta listed
  and approved by the user.
- The corrected-control no-model replay validates its authoritative
  `results.json`. Its client CSV/XLSX differ from before only by the two new
  columns, the kept pages and their corresponding locator notes.
- A producer-side unit test with synthetic input carries a cited `not_found`
  check through source records into validated `results.json`. Assert the
  retained display locator, cited `pages`, empty `found_pages`, `unverified`
  match basis, `not_found` outcome, and informational `page_not_verified`
  reason. Verify that an uncited `not_found` stays unpaged, that a `not_found`
  outcome without a PDF is rejected even with match basis `unverified`, and
  that other outcomes and previously written results remain valid.
- The D7 replay shows qv3 rows 81 and 89 keeping p.12, 165 p.1, 221 p.7 and
  226 p.11.
- An export unit test confirms that `UNCERTAIN` rows omit `Stance` and
  preserve other checker doubts. Every client column is defined in the guide.
- Independent review passes.
- `STATE.md` and this brief are updated.

## Completion evidence

Based on fetched `origin/main` at `abb8545`, with Task 09 already merged.
The review confirmed that prior results remain readable. Re-running the
page check on the same row preserves its note exactly once. The replay
compares serialized CSV cells, typed workbook cells and all recorded requests.
Independent review confirmed the two follow-up changes requested with D7
approval on 2026-11-27. The guide uses Task 14 v1.6 and the export omits
`Stance` on `UNCERTAIN` rows.

| Check | Result |
| --- | --- |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | Passed. 1,029 unit tests, 588 subtests, and 24 qv3 checks. Unset and tampered references failed visibly as expected. The worktree and POC had zero changed entries during the gate. The 199 artifacts and 32 intake files were reverified. |
| `.venv/bin/python -B scripts/check_authoritative_replay.py --root /Users/nikhil/Documents/nik-coding/marketsRecon/private-controls/task04/20261028-corrected01 --poc-root /Users/nikhil/Documents/nik-coding/marketsRecon/poc` | Passed. All 42 recorded upstream requests, configurations and judgments matched, with zero model calls. The named source CSV changed only in its audited display fields. The authoritative results passed contract and JSON Schema validation with 101 results, 99 failures and nine verified projections. All 19 comparable upstream files were checked. |
| `.venv/bin/python -B scripts/check_seed_assets.py` and `git diff --check` | Passed. Prompt and taxonomy hashes matched. |
| `pdfinfo docs/OUTPUT_GUIDE.pdf` and `pdftotext -layout docs/OUTPUT_GUIDE.pdf -` | The PDF is two A4 pages. The Markdown and PDF define all 18 client columns. Rechecked after Task 14 merged: the view codes follow the adopted conventions v1.6, and the flag section states that `UNCERTAIN` alone is not flagged. |

The corrected-control client CSV and XLSX added `Basis` and `Checker doubt`
after `review_flag`. Only three existing rows changed, each in `Locator` and
`Reviewer Notes`. Spreadsheet row 25 kept p.21, row 71 kept p.14, and row 91
kept p.21. All three got the corresponding not text-verified note. The
failure files matched the saved control.

### Approved qv3 D7 delta

With the normal column fallback, 41 split-audit entries retain cited pages
marked not text-verified. They map to these 30 combined client spreadsheet
rows, numbered with the header included.

- Row 25 p.21, row 80 pp.12 and 6, row 81 p.12, row 84 pp.12 and 3,
  row 85 p.7, row 86 pp.12 and 3, rows 88–93 p.12 each.
- Row 150 p.8, rows 164–166 p.1 each, row 168 p.8, row 195 p.14.
- Row 215 p.21, row 216 pp.3 and 6, row 217 pp.11, 3 and 7,
  row 218 pp.3, 7 and 11, row 219 p.7, row 220 pp.11 and 7,
  rows 221–223 p.7 each, row 224 p.8, row 225 pp.10 and 11,
  row 226 p.11 in two passages.

The whole-page-only check retains 20 more citations that the normal column
fallback verifies. The split-audit data row numbers below exclude the header.

- In split 1, row 3 p.15 and rows 32, 42, 45, 47, 48 and 50 p.21.
- In split 2, rows 65, 68 and 69 p.4.
- In split 3, row 38 p.16, row 48 p.18, row 57 p.11, row 62 p.20, row 63 p.21,
  rows 65–68 p.20 and row 85 p.9.

Every Task 12 D7 difference is a retained citation. The Task 06
column-fallback delta still matches its existing pin.
