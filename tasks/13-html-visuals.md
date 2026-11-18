# Task 13 - Visual evidence for HTML-original sources

Status: READY. Independent of Tasks 09 and 12. Needs network access to the
firms' web pages for images.
Milestone: preparation for the 105-source run.

**Working rule:** do the smallest change that meets "Done when". Reuse
existing code. No new framework, options or files beyond those named. If
something is unclear or larger than described, stop and ask.

## Goal

Give each HTML-original source in the 105 a PDF, so its charts and tables
reach the existing Markdown+PDF visual reading. Then produce the 105-source
list.

## Why

51 of the 105 first-pass sources are HTML originals with no PDF.
- Their Markdown contains no image content.
- Their saved HTML links images instead of embedding them.
- Example: HSBC's "Figure 2: Views per asset class" house grid exists only as
  an image.

Without a PDF, such grids are silently lost.

## Decision (user, 2026-11-19)

**D5.** No PDF exists for these sources. Start by rendering the saved HTML
with a headless browser.

## Do

1. **Render function.**
   - Reuse the steps of `ingest.print_url_to_pdf` for a local file: open the
     saved HTML with a `<base href>` set to its source URL so relative images
     load, scroll, and print to PDF.
   - Add only one small function, or one parameter on the existing function.
   - Unit-test it with a synthetic local HTML file. Tests use no network.
2. **Render the 51 sources.**
   - Render every `HTML` row with status `FIRST_PASS_CANDIDATE` in
     `outputs/prebuild-intake-2026-11-14/source-readiness.csv`.
   - Write the PDFs to `../pre-build/Q4_2026_rendered/` (private; never
     committed).
   - Record per source: render time, PDF SHA-256, page count, and images that
     failed to load.
3. **105 source list.**
   - Write a private CSV beside the PDFs. Each row gets `local_file` = the
     supplied Markdown, `pdf_file` = the original PDF or the rendered PDF.
   - Write no group notes unless the user names a review+outlook pair. Firm
     reconciliation already combines a firm's documents.
4. **Visual-page check.** Run `pdfinventory.flagged_pages` (deterministic, no
   model) on every Markdown+PDF pair. Report the flagged page counts.

## Do not

- Make model calls.
- Change extraction or prompts.
- Fetch anything beyond what the saved pages load.

## Done when

- All 51 PDFs are rendered, or each failure is listed with its reason.
- HSBC's Figure 2 is visible in its PDF and lies on a flagged page (checked by
  opening it).
- Five other rendered PDFs are spot-checked against their saved HTML: content
  figures present, no overlay covering content, any tab-hidden sections noted.
- The 105-row CSV loads with the product's source loader (no run).
- The CSV notes say images were loaded on the render date and may differ from
  the original capture.
- Unit tests pass.
- Independent review passes.
- `STATE.md` and this brief are updated.
