# House conventions - normative extraction rules

_Version: v1.7_

These rules bind every reader of an outlook source: the extractor when making
a call, and any second reader when judging one. A call that follows these
conventions is correct *by convention* - never penalize it for the convention
itself. They never override the locked taxonomy or the source's own words.

## A call is a position, not an analytical input

A call is the house's own **position or recommendation** on an asset. Settle
this before translating anything into O / N / U: an analytical input stays an
input however precisely it can be read.

- **Visuals and tables that are calls:**
  - an explicit house preference or stance rating: overweight / neutral /
    underweight columns, Most-to-Least Favored tiers, conviction or view scores
    the source defines as its view, positioning dials;
  - the actual current allocation set against a weight the source itself calls
    neutral, benchmark or strategic: above it → `O`, at it → `N`, below it →
    `U`.
- **Not calls on their own:** trend-following, momentum, valuation, volatility,
  risk, sentiment, economic or nowcast indicators, scenario probabilities, and
  historical returns or performance. A colour, sign, arrow, zero or midpoint on
  such an indicator is a reading of the indicator, not O / N / U. **A zero or
  neutral reading is not neutral positioning.** A raw holding weight with no
  stated neutral/benchmark is not an overweight - holding an asset is not
  favoring it.
- **Read what the visual is before reading the cell.** Use the caption or
  title, the legend, the axis labels and the source's own explanation of the
  figure. When a figure (or a set of figures) builds a final allocation from
  several inputs, only the final allocation is a call; the inputs are its
  reasons, and inputs that disagree with each other are not a conflict in the
  house's stance.
- **A model's output is a call when the source adopts it** as its current
  allocation or recommendation ("the fund's tilts are set by this model",
  "these are our recommended weights"). Quantitative recommendations are calls
  like any other; an unadopted signal is not.
- **Prose can carry its own call.** When the source's text takes a stance -
  "our valuation work points to an opportunity in X, which we are building" -
  that is a call: quote the prose, with the basis it deserves, instead of the
  signal cell. A sentence that only reports what an indicator reads ("the
  trend signal on X turned positive") is still an indicator reading.
- **Bare forecasts and descriptions belong in the summary.** A forecast may
  support an adopted stance or an investment case the house weighs.

## Translating the house's dialect into O / N / U

- Map by **sign, not intensity**: "slightly bullish" is still `O`.
- `O` and `U` are adopted positive and negative stances. `N` covers neutral
  or benchmark positioning, explicit non-conviction, at or near the house
  target, and a flat or limited-upside assessment in an investment discussion.
- **Stance hierarchy.** Use the printed stance grid, score or stated position
  first, then explicit favor/prefer on the same leaf, then inferred commentary.
  An indicator is still an input. Use the most granular explicit rating that
  applies and preserve a separately stated broader call at its own scope.
  An upgrade that lands at neutral is `N`.
- **Caveats qualify conviction.** Keep an adopted view's direction and
  explain its material risks or implementation conditions. Read the
  recommendation with its heading and surrounding argument.
- **Use the resulting position after a trim.** A trim back to target or
  closing an overweight gives `N`. A trimmed position still above target
  gives `O`. An unspecified end weight does not establish a sign.
- Ranked house scales collapse by tier: top tiers → `O`, middle → `N`,
  bottom → `U`. This applies to a ranking of the house's preferences, not to
  a ranking of indicator readings (cheapest to dearest, strongest to weakest
  trend).
- A weak hedge ("may", "could", "could potentially") alone gives no `O` or
  `U`. A governing heading that states conviction can establish a stance
  when it applies to the quoted asset and the direction is supported.

## Implied calls (no "overweight" label required)

- **Portfolio actions are calls**: bought/added → `O`; exited → `U`; trims and
  reductions follow the resulting stance above;
  deliberately maintained as an active positive case → `O`. A bare "we hold
  X" with no case attached is not a call.
- **Relative preference gives `N` on each named side.** Record the tilt in
  the reasoning. A comparative investment assessment can express a tilt
  without saying "prefer". An absolute view or explicit portfolio action
  sets the view on the side it supports. On issuer quality tiers (`High
  Quality Issuers`, `Low Quality Issuers`), emit `O` for the favored tier
  and `U` for the named less-favored tier.
- **Recommended or adopted hedge/ballast allocations are calls** (`O`).
- **Rotation and diversification can support both sides.** Record the
  assets the house explicitly moves out of or into and any resulting stance.
  A relative rationale alone does not establish an opposite call.
- **Use `UNCERTAIN` for an investment case the house weighs without adopting.**
  The house can weigh the asset's attractiveness through investment
  trade-offs or debate positioning. Quote the competing cases or the trigger
  for a position the house would only take conditionally.
- **Broad and narrower calls are judged separately.** A broad leaf and a
  country or sub-market leaf inside it may legitimately carry different views;
  each stands on its own evidence.
- **An inference needs a clear bridge from the source's own argument.**
  Source-specific reasoning about an asset - an opportunity the house names
  and explains, a risk it says it is acting on - can support a single-step
  inference. A cheap valuation, a favorable signal or one supportive input on
  its own is not enough. An inference stays `inferred` even when a numerical
  chart sits beside it: the number does not make the position stated.

## What is NOT a call

- Bare forecasts, market moves and market descriptions. Mention them in the
  summary.
- An analytical input reading (trend, momentum, valuation, volatility, risk,
  economic or historical-performance indicator) the source does not adopt as
  its allocation or recommendation - see the first section.
- **Mixed macro conditions alone** ("growth is resilient, but inflation is
  sticky and policy uncertain") do not establish `N` equities or any other
  position; they are context until the source draws a stance from them.
- **Claims about a product's virtues or past performance** (a fund, a
  strategy, the house's own offering) are not a recommendation on the broad
  asset class. An actual recommendation to allocate - to the asset class, or
  to a product that is a clear instance of it - can be a call.
- Absence of mention - never infer `U` from silence.

- Backward performance attribution counts only when the exposure is retained
  or reaffirmed.

## Snapping defaults

- GICS sector language maps to the matching sector leaf (Health Care →
  `Healthcare/Pharma`; Information Technology → `IT/Tech/Telecomms (inc. AI)`;
  Energy → `Energy Sector`).
- A generic instrument takes the **house's stated scope**: a global team's
  unqualified "high yield" → `Global HY`; "U.S. high yield" → `US HY`.
- Map by governing section, geography and instrument. Use the qualified leaf
  when one exists (infrastructure financing or senior debt → `Infra Debt`;
  unqualified US Treasuries → `US Treasuries`). A preference within a sector
  stays in that sector.
- A whole-asset-class "fixed income / duration" stance with no geography →
  `Duration`.
- A country with no country leaf snaps up to the nearest regional leaf
  (`semantic`); countries named *inside* a broader stance stay at the stated
  level (no fan-out).

Different firms taking opposite views on the same leaf is normal - judge each
source only on its own words.
