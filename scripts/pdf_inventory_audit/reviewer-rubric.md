# Task 16 page audit reviewer rubric v1

## Independent reference labels

Assign each sampled physical PDF page to two reviewers. Supply the frozen
PDF, paired Markdown, adjacent pages and full source context, including
same-firm and companion documents when needed. Give each reviewer the page
to label. Hide inventory and shadow status, strata and weights, delivery
telemetry, model artifacts, final results and the other reviewer's labels.
Give reviewers read-only access to a source-only index of the full frozen
population with source order and firm or companion grouping. Hide sample
membership for all alternate evidence pages. Keep targeted investigations
out of the representative sample and its estimates.

Each reviewer records their own labels, page identity, evidence locations,
and concise reasons. A third reviewer adjudicates disagreements using the
same source materials and records the disposition. Retain both original
labels and each adjudication. Record unresolved judgments and unreadability
separately for each endpoint. Lock the adjudicated reference labels before
any reviewer sees the shortlist, delivery telemetry or authoritative output.

## Chart and other visual evidence

A chart is a substantive data graphic that encodes a quantity, relationship
or change through visual marks or geometry. Examples include line, bar,
scatter, area, distribution and allocation charts. Use titles, captions,
legends and surrounding pages to interpret the visible marks. Mark each
page with one endpoint outcome of `present`, `absent` or `unknown`.
A visible substantive chart qualifies whenever its content is identifiable,
including charts repeated in the paired Markdown and charts unrelated to
investment stances. A continuation qualifies when the focal page itself
contains substantive chart content. A page with only a title, caption or
legend for a chart elsewhere is chart-absent.

Record tables, allocation or stance grids, and other data-bearing visuals
as separate tags, with the focal page evidence for each. A plain text or
numeric table belongs under tables. A discrete house view grid or stance
scorecard gets the dedicated tag. If a visual also encodes quantities
graphically, apply the chart tag as well. Keep ordinary prose, decorative
photographs, logos, marketing graphics and backgrounds outside the visual
endpoint unless they encode substantive data. Count a page at most once
in each category and once in the union of visual categories.

Record an unreadable region, blank image, cropped plot, obscured legend or
other render defect separately, with the affected endpoint and location.
Where the evidence establishes a visible chart, record presence. Where a
defect prevents a decision, use `unknown` for that endpoint. A chart visible
only in the saved HTML is a render defect to record separately. Presence
in the audited PDF depends on its visible content.

## Eligible investment calls

Use the frozen v1.6 house conventions and the frozen 396-leaf taxonomy.
For each candidate record firm and group, document and PDF version, 1-based
physical evidence page, printed page label if useful, figure or section,
precise quote or visible marks and their legend, exact leaf, view, stated
or inferred basis, date or horizon, instrument, geography and portfolio
scope, and material qualifiers. Specify what the focal PDF page itself
supports and which contextual evidence establishes attribution or meaning.
Record equivalent evidence in Markdown as present, absent or unresolved,
with a location and a reason. Record other corroborating PDF evidence
separately from equivalent Markdown evidence.

- An adopted allocation, recommendation, portfolio action, or explicit
  position supports `O`, `N` or `U` according to the source. Use the
  stated end position for trims and closures. An adopted model position
  counts when the source makes its adoption clear. A current allocation
  can establish direction when the source defines the neutral, benchmark,
  or strategic reference weight.
- Explicit neutral, marketweight, non-conviction, a house near-target or
  limited-upside statement, and a relative tilt within an effectively
  neutral stance can support `N`. A relative preference can support a
  direction with an absolute view, qualifying portfolio action or the
  conventions' issuer-quality-tier exception.
- Market performance, forecasts, valuation, model inputs or unadopted
  signals, raw holdings and scenario probabilities are analytical evidence.
  Review the governing heading, legend and the house's own explanation
  before inferring positioning. A material caveat on a current stance
  qualifies it. A hypothetical, two-sided interpretation or adoption
  contingent on a future trigger is `UNCERTAIN`. Record convention-permitted
  `UNCERTAIN` rows separately from adopted or expressly neutral calls.
- Apply the most specific source-supported taxonomy leaf. Review broader
  and narrower positions at their own scopes. Preserve material competing
  positions and horizons. Record a same-firm supersession only when the
  source context establishes that it replaces a position on the same scope.
  Escalate unresolved attribution, scope or stance to adjudication.

Mark eligible-call support on every focal page as `present`, `absent`
or `unknown`. Support is present when the page makes a substantive
contribution to evidence for an adopted or explicitly neutral call,
including calls with equivalent evidence in Markdown or another document.
Mark a fully interpretable page without such evidence as absent. Pages
supplying only background, a chart title, or an out-of-scope position do
not qualify. Use unknown when unreadability or unresolved interpretation
prevents the decision. Record other permissible rows separately. A readable
chart with no eligible call and a text page supporting an eligible call
are both valid reference outcomes.

### Canonical reference calls

For unique firm-level calls, group equivalent reference evidence using firm
or defined group, exact leaf, view, scope and horizon, and material
qualifiers. Across the full frozen source set, identify all qualifying PDF
evidence pages for that call, including same-firm and companion documents.
Order the sources by their ordinal in the frozen approved source list,
then order the qualifying evidence by ascending 1-based physical page.
Fix the earliest qualifying page as the canonical anchor and record why it
qualifies. Pick anchors using the source context with alternate pages'
sample membership hidden. Use the full page set for anchoring even when
only one of the equivalent pages was sampled.

After the reference lock, count a unique call in the representative
estimate only when its canonical page was sampled, using that page's
inclusion probability. Keep the page-level endpoint regardless of anchor
availability. Withhold the unique-call estimate if consistent anchoring
cannot be established across the frozen scope.

## Matching after reference lock

Use validated `reconciled/results.json` and bind the batch's source records
and document versions to the frozen inputs before matching. Compare firm
or group, exact leaf, view, portfolio scope, horizon and qualifications.
Inspect passages, lineage and reconciliation decisions. Record result IDs
and the supporting evidence for each disposition.

- `equivalent` includes preserved support on the focal page and equivalent
  final support elsewhere. In the latter case, indicate whether local PDF
  support is absent. Record review flags independently of semantic match.
- `merged_equivalent` requires evidence in the final result that preserves
  the reference position and material qualifications.
- `legitimately_superseded` requires a traceable change covering the same
  firm, leaf, scope and applicable horizon.
- `material_mismatch` records wrong leaf, view, scope, horizon or discarded
  qualification where a related row is present and obscures the reference
  position. Distinguish the reason for the mismatch.
- `absent` means no equivalent, legitimately superseding or materially
  mismatched result explains the eligible reference position. A related
  position at a different scope can coexist with absence of the reference
  position. `unresolved` covers ambiguous matches, unreadable or unbound
  source versions, and insufficient evidence of disposition.

For the primary missed-call endpoint, mark the page positive when it
supports at least one otherwise absent eligible call. Track pages with
material mismatches separately. Keep pages with unresolved matches in the
unknown category unless a different eligible reference already establishes
a positive for that endpoint. Keep local support omissions separate from
firm-level absence. Use inventory and joined ledger evidence to trace
outcomes through scheduling, requesting, supply, open events, analyze,
evidence validation and reconciliation. Preserve unavailable telemetry and
failed attempts. A successful response records completion of the attempt.
Confirmed page supply or opening needs its own evidence.

## Sampling and reporting

This design samples physical pages directly within input origin and
inventory-risk strata. A production flag assigns the flagged stratum.
For inventory-negative pages, assign the fixed shadow addition first
(raster area at least 25%, with the boilerplate override), then remaining
production exclusions, then raster area 10% to below 25%, positive raster
area below 10%, and zero raster area. The shadow stratum can include sparse
pages. Preserve the original PDF and saved HTML render origin split.

Census strata of up to 10 pages. Draw the other strata by independent
simple random sampling without replacement. Compute the master seed as the
big-endian integer from the first six SHA-256 digest bytes of the ASCII label
`marketsrecon-task16-page-audit-v1`. Use each stratum name from the sampling
plan, serialized as `origin:risk`. Compute SHA-256 of the ASCII string
`seed:origin:risk` with `seed` in decimal. Pass the 32 raw digest bytes to
`random.Random`.
Use the Python version recorded in `sampling.json`. Call
`.sample(sorted_page_ids, n)` on that generator with the stratum's page IDs
in ascending order and its recorded sample size `n`. Each page's inclusion
probability is its stratum sample size divided by its stratum population.
Reuse these pages for the paired comparisons. Flagged allocation targets
a nominal 95% planning margin of 10 percentage points per origin using
variance at 50% and the finite-population correction. Report achieved intervals.

Size the inventory-negative sample against at least a 95% chance of
observing a positive page if at least 1% of known inventory-negative pages
are positive. Use the ceiling of 1% of their total. For non-census negative
strata, use the minimum common fraction on the integer grid of the
negative population size that meets this target. Round draws up and
double the fraction for shadow additions, capped at census. Maximize the
product of stratum hypergeometric probabilities of zero observed positives
over every placement of that fixed count. This covers concentrated and
dispersed positives. Report actual sample sizes, worst-case detection at
the target and for one positive, and scope by origin and stratum. Sensitivity
describes the sampling design for known physical pages and assumes those
drawn can be evaluated. Report source exceptions and assessment limits
separately.

Use inverse inclusion weights for totals and ratios of weighted totals
for rates. Report chart prevalence among readable inventory-negative
pages, flagged chart prevalence, chart shortlist recall and wider visual
categories. Report readable inventory-negative page prevalence of absent
eligible calls and the corresponding materially mismatched endpoint.
Report page supply, openings and attempt completion independently, with
their failures and unknowns. Count completed delivery only when supply
evidence links to a successful attempt. Name the numerator and denominator for each
estimate and split by origin, visual type, Markdown availability and
delivery scope when the observed support permits.

For binary page totals, use 95% finite-population intervals by inverting
hypergeometric tails within strata. Allocate the family error probability
across non-census strata and binary components by Bonferroni, and combine
component count bounds to bound totals and ratios. Census stratum bounds
are exact counts. For ratios, use jointly bounded numerator and denominator,
respect their ordering and report when the feasible denominator includes
zero. Pages are sampled directly, with no first-stage cluster selection.
Within-source similarity is part of the fixed finite population. For
canonical call counts, which can exceed one per page, use the within-stratum
sample variance of page-level canonical counts with the finite-population
correction. Report imprecision or withhold interval claims when the observed
support is too sparse for that approximation.

For a fully resolved negative sample with zero positives, give the
one-sided 95% bound as the largest fixed population count whose worst-case
probability of yielding zero exceeds 5%, and divide by the frozen negative
page count for its prevalence limit. A conditional readable-page rate
requires its own denominator. Report the weighted amount of unreadable
or unresolved observations and bound results by treating their unknown
binary outcomes as all negative and all positive. Avoid a zero-miss claim
for unresolved observations. Quantify render exceptions and any sources
with no verified page count outside the page estimate.
