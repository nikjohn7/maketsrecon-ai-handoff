# Task 13 - Visual evidence for HTML-original sources

Status: COMPLETE. All Task 13 acceptance checks passed on 2026-11-19.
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

## Completion evidence (2026-11-19)

Added the `saved_html` parameter to `ingest.print_url_to_pdf`. It uses the saved
source URL as the HTML base, allows Chromium's image requests, and reports
unloaded image URLs. The saved-capture print styles address observed consent
overlays, oversized figures and the horizontally scrolling allocation matrix.
The synthetic test exercises relative URL resolution, image printing and failure
reporting, and consent overlay suppression without network.

The approved readiness CSV was read in place from the main checkout with
the user's read-only authorization. It identifies 51 HTML and 54 PDF
first-pass sources. All 210 original and Markdown input files matched their
manifest SHA-256 values. The actual source URL came from each saved HTML
header. For HSBC the manifest URL was a tracking wrapper, so its rendered
base uses the publisher URL recorded in the capture.

The private deliverables are in `../pre-build/Q4_2026_rendered/` relative to
the Task 13 worktree. `render-audit.json` records the render timestamp,
elapsed time, SHA-256, page count and unloaded image URLs per HTML source
and the inventory result for every pair. `sources.csv` pairs the 105 supplied
Markdown files with the original or rendered PDFs. HTML notes record the
Melbourne render date and the possibility of changes since the capture.
All 51 PDFs rendered. The audit logs 86 unloaded image references across
23 of them.

| Original format | Markdown+PDF pairs | PDF pages | Flagged pages |
| --- | ---: | ---: | ---: |
| HTML | 51 | 784 | 371 |
| PDF | 54 | 766 | 300 |
| Total | 105 | 1,550 | 671 |

Opened the HSBC PDF and verified that the full Figure 2 house grid is
visible on flagged physical page 16. Five additional PDFs were compared
with their saved HTML and opened for inspection. Content figures and tables
were visible without covering overlays in the reviewed sections.

| Source | Reviewed visual evidence and saved panels |
| --- | --- |
| AllianceBernstein | All five chart displays fit on flagged pages 3, 4, 6 and 7. No article tabs. |
| Allspring | The electricity-demand chart is complete on flagged page 22. The saved collapsed FAQ answers print on pages 23–25. |
| Amova | The previously clipped charts fit on pages 6, 11 and 14–16. Visible items on pages 11, 14, 19 and 22–23 are outside the existing shortlist. No article tabs. |
| Columbia Threadneedle | All three article tabs print, including the two marked inactive in the saved HTML. All seven rating columns and the trend markers are visible on flagged pages 9–10. |
| Invesco | The USD/JPY chart and axes are unobscured on flagged page 3. The three audited image failures were related-article thumbnails. No article tabs. |

### Commands and results

- The repository's Python hook rejected the interpreter bootstrap command.
  `uv --offline venv --python /Users/nikhil/.local/share/uv/python/cpython-3.11-macos-aarch64-none/bin/python3.11 --seed .venv`
  created the worktree environment with Python 3.11.15. The editable package
  and dev dependencies were installed from local caches with
  `uv --offline pip install --python .venv/bin/python -e '.[dev]'` and the
  cached OpenPyXL and et-xmlfile wheels. The final
  `PIP_NO_INDEX=1 .venv/bin/python -m pip install --no-build-isolation -e '.[dev]'`
  succeeded. `.venv/bin/python -m pip check` reported no broken requirements.
  `.venv/bin/python -m playwright install --list` confirmed cached Chromium
  build 1228, which ran the synthetic and private renders.
- `.venv/bin/python /private/tmp/marketsrecon-task13-wheels.jHOYhY/render.py`
  invoked `print_url_to_pdf` on all 51 saved HTML files and
  `pdfinventory.flagged_pages` on all 105 pairs. A final run of the same
  command with argument `33` regenerated the Columbia Threadneedle PDF and
  inventory after the matrix fit fix. The matrix selector appears only in
  that capture. Both final invocations loaded all 105 rows with
  `ingest.load_sources` and reported zero PDF or inventory failures.
- `.venv/bin/python /private/tmp/marketsrecon-task13-wheels.jHOYhY/verify.py`
  loaded the CSV with `marketsrecon.run.load_sources`, verified all 105
  pairings and PDF hashes against the private audit, and checked the
  recorded page counts and render-date notes. Visual inspection used
  `pdftotext -layout`, `pdftoppm`, pypdfium2 and opened page images.
- `.venv/bin/python -m pytest` passed 1,032 tests with no skips. The
  synthetic saved HTML render test passed with Chromium.
- Independent review identified base-tag placement after leading comments
  and image failure timing before print. Both were fixed. The Chromium skip
  now checks for the missing executable at launch. Final integrated review
  and `git diff --check` passed.

Completion evidence is recorded in this brief under the user's parallel
work rule. No product model calls were made.
