# Task 12 - Keep cited pages, add two client columns, write the output guide

Status: READY once Task 09 is complete.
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
     (forward_looking), `Asset scope` (asset_match). Join with "; ". Show
     `Not checked` when the checker status is `missing`. Leave it blank
     otherwise.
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
- Every client column is defined in the guide.
- Independent review passes.
- `STATE.md` and this brief are updated.
