# Task 14 - Apply the client's rules and compare on six documents

Status: READY once Task 12 is complete (so outputs show the new columns). Does
not need Task 13.
Milestone: preparation for the 105-source run.

**Working rule:**
- Change only what the rules below need.
- Edit or replace the conflicting text and examples. Do not add sections,
  options, code or tuning for individual rows.
- If something is unclear, or the launch limit would be exceeded, stop and
  ask.

## Goal

1. Change the extraction and checker prompts to the client's rules.
2. Confirm on six qv3 documents that the results match Kyle's decisions
   without losing good calls.

## Decisions (user, 2026-11-19)

**D1–D4.** Kyle's feedback is the client's final decision. His "master
rules" are in the cell comment on V1 of
`pre-build/output-client.xlsx PC version.xlsx`. His per-row "Final Decision"
column holds the row decisions. Both replace the current conventions where
they differ. The rules:

a. **Relative preference** ("prefer X over Y", "higher conviction in X")
   creates no O/U. Record `N` on the leaf, with the tilt in the reasoning.
   Exceptions:
   - An absolute view backs the preference. Example: preferring credit risk
     to duration risk, together with a stated view that long-term rates are
     too low, gives Duration `U`.
   - Explicit portfolio actions (bought, added, exited, rotated holdings)
     remain calls.
   - On quality-tier leaves (High/Low Quality Issuers), the relative
     preference is the call.
b. **Two-sided, conditional or hypothetical text** gives `UNCERTAIN`. `N`
   needs a stated neutral. Explicit "no strong conviction" counts as stated.
c. **Observation, forecast or market structure** is not a call. Where the old
   rules made a call from one, record `UNCERTAIN`. A house statement that an
   asset is at or near its target, or has limited upside, gives `N`. A
   forecast may back a stated preference (rule a).
d. **A weak hedge** ("may", "could", "could potentially") gives no O/U on its
   own. A governing heading that states conviction (for example "Asset class
   convictions") can supply the stance.
e. **Map to the leaf the statement applies to.**
   - A section, geography or instrument qualifier selects the qualified leaf
     when one exists. Examples: "financing" or "senior debt" goes to a debt
     leaf such as `Infra Debt`; US Treasuries go to a US leaf.
   - A within-sector preference stays in that sector.
   - The most granular explicit rating wins.
f. **The reasoning** states the evidence's scope and conditions and never goes
   beyond them.
g. **Stance hierarchy:** printed grid, score or stated stance, then explicit
   favour/prefer, then inferred commentary. Caveats change conviction, not
   direction.

## Do

1. **One policy commit, prompts only.**
   - Edit `conventions.md`, `brain.md`, `analyze_chunk.md` and
     `check_candidates.md`. Edit `arbitrate_conflict.md` only if it
     contradicts the rules.
   - Replace these specifically:
     - "Explicit cross-market rankings cut both ways";
     - "A two-sided path nets to N", the ECB example, and the checker's N
       definition;
     - the forecast and implied-call rules and examples. Stop asking for
       `forecast_delta`; leave its code alone.
   - Bump versions in `prompts/REGISTRY.md`.
   - Update `CURRENT_ASSET_HASHES.json` with `scripts/check_seed_assets.py`.
2. **Live comparison (authorised 2026-11-19).**
   - Run the new prompts with the existing `--checker-context` option on, once,
     on the exact qv3 Markdown+PDF copies of six documents, read in place
     from the POC:
     - NB Asset Allocation Outlook;
     - MetLife Relative Value & TAA;
     - Amova GISC Outlook;
     - State Street EM debt outlook;
     - Tikehau CIO Outlook 2027;
     - BlackRock Equity Market Outlook.
   - Working copies and records go in `../private-controls/task14/<date>/`.
   - Use the saved qv3 rows as the baseline; do not re-run the old prompts.
   - Limits:
     - at most 100 model launches, including repairs, with at most two
       repairs per logical call;
     - the Task 04 model matrix, except extraction uses `codex/gpt-6.2-sol/high`
       (the pipeline default from 2026-11-19);
     - subscription-authenticated CLIs only, after a fresh billing preflight;
       no paid API or account changes;
     - a plan-only pass first;
     - record every attempt;
     - a no-model replay afterwards.
3. **Private report.**
   - Each of Kyle's Final Decisions on these documents: matched or not, with
     the reason for any miss (model variance or rule gap).
   - Every qv3 stated call missing from the new run, with a source-checked
     reason.
   - `UNCERTAIN` count and review-flag rate, before and after.
   - Launches, usage and duration.

## Do not

- Change code, scoring, thresholds or the taxonomy.
- Tune wording to particular rows.
- Run any other documents.

## Done when

- Kyle's Final Decisions on these documents are reproduced, or each miss is
  explained.
- These calls are unchanged: NB TIPS `N` (qv3 row 51), MetLife agency MBS `N`
  (108), MetLife private equity `N` (111), Tikehau Duration `U` (194), Amova
  Quality `UNCERTAIN` (149).
- No stated call is lost without a source-checked reason.
- The forecast-only qv3 rows (101, 113, 114, 133–141) are now `UNCERTAIN`, or
  not emitted, as rule c predicts.
- Unit and qv3 gates pass.
- The output guide's view definitions (Task 12) still match.
- Independent review passes.
- The user approves the result before the 105 run.
- `STATE.md` and this brief are updated.
