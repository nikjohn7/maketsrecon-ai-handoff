# Markets Recon output guide

The CSV and Excel workbook show the same investment views. A row connects a firm's view on a sub-asset class to the source wording and the place to find it.

## Client columns

| Column | What it means |
| --- | --- |
| Firm | The investment firm whose view is shown. |
| Date | Publication date in day/month/year format. Multiple dates can be separated by a vertical bar. Blank when unavailable. |
| Source | Document title. A vertical bar separates titles when a row draws on multiple documents. |
| URL | Link to the source when available. Multiple links can be separated by a vertical bar. |
| Sub-Asset Class | The most specific asset label assigned from the fixed asset list. |
| Asset Class Category | The category associated with that sub-asset in the asset list. |
| Canva Groupings | The display grouping assigned to that sub-asset in the asset list. |
| Asset Class | The broad asset class associated with the sub-asset. |
| View | `O`, `N`, `U` or `UNCERTAIN`. See View codes below. |
| Reasoning | Why the source wording supports the view. |
| Verbatim Evidence | Quoted source wording. An ellipsis can join separate excerpts. Four vertical bars separate multiple passages. |
| Locator | Where to find the evidence. It can show a PDF page, heading, chart or table name, or be blank. |
| Reviewer Notes | Details from the checker, reconciliation or page check that help you assess the row. Blank when there are no notes. |
| confidence | A score from 0 to 100 calculated using fixed rules for the evidence, clarity of the view, asset match and other checks. |
| band | `High` (75–100), `Medium` (50–74) or `Low` (below 50). |
| review_flag | `strong_review` for low confidence, `review` for a judgment to inspect, or `none` when no review judgment is flagged. |
| Basis | `Stated` for a direct position or preference, `Inferred` for a view drawn from the firm's argument, or `Forecast` for a view derived from a numerical forecast change. |
| Checker doubt | `Direction` when the checker is unsure the evidence supports the view, `Stance` when it is unsure the passage expresses a forward-looking position, and `Asset scope` when it is unsure the passage applies to the asset. A row can list several doubts. On `UNCERTAIN` rows, the stance is already unresolved, so `Stance` is omitted. `Not checked` indicates a missing check when no specific doubt is shown. Otherwise the cell is blank. |

## View codes

**Current output policy**

- **O (Overweight).** The firm favors the asset or holds a positive stance.
- **U (Underweight).** The firm is cautious or holds a negative stance. An explicit ranking can produce `O` for the preferred market and `U` for the other.
- **N (Neutral).** The firm is neutral, at market weight, balanced or explicitly without a strong directional view. A supported two-sided path can also resolve to `N`.
- **UNCERTAIN (Unresolved stance).** The source contradicts itself or discusses a stance without adopting it, such as a downside scenario without a change in positioning.

**Task 14 policy for future outputs. Recheck this section once Task 14 merges.**

- **O and U** describe adopted positive and negative stances. A relative preference can support a directional call when backed by an absolute view, an explicit portfolio action or a preference on an issuer quality tier. Each side needs its own supporting evidence. Caveats qualify conviction.
- **N** covers neutral or benchmark positioning, explicit non-conviction, and the firm's assessment that an asset is at or near its target or has limited upside. A relative preference within a neutral or effectively neutral broader stance also gives `N` on the applicable asset, with the tilt explained in the reasoning. Other unsupported relative preferences go in the summary for review.
- **UNCERTAIN** covers two-sided, conditional or hypothetical commentary where the firm adopts no stance. If a forecast, observation or market description on its own appears as a row, it receives `UNCERTAIN` when it conveys no supported stance.

## Reading the review flags and locators

Start with `strong_review`, then read `review` rows for issues such as a checker doubt, an unresolved stance or a conflict between documents. A `Medium` band can reflect an inference or evidence limitation on a row with `review_flag` set to `none`.

When the PDF text matches on one page, the page check can confirm, add or correct that page. A match on several pages can remove an ambiguous citation. **Not text-verified** means the cited page was kept because the quote could not be matched word for word in the PDF text. Open the cited page to check the wording in context, especially for charts and tables. Page-check notes are informational and carry no review flag of their own.
