# Task 14 - Apply the client's rules and compare on six documents

Status: READY. Independent of Tasks 09, 12 and 13, so it may run in parallel
with them.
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

a. **Relative preference** alone establishes no O/U. When the source supports
   a neutral or effectively neutral broader stance, record `N` on the leaf and
   describe the relative tilt in the reasoning. The following cases can still
   support directional calls.
   - An absolute view backs the preference. Example: preferring credit risk
     to duration risk, together with a stated view that long-term rates are
     too low, gives Duration `U`.
   - Explicit portfolio actions (bought, added, exited, rotated holdings)
     remain calls.
   - On quality-tier leaves (High/Low Quality Issuers), the relative
     preference is the call.

   Confirm the view code with the user if a relative-only case has no neutral
   broader context, no applicable exception and no client Final Decision.
b. **Scenarios without an adopted stance** give `UNCERTAIN`. This includes
   two-sided scenarios, hypothetical views and a stance the author would
   take only if a trigger occurs. A stated neutral, including explicit
   non-conviction, gives `N`. Rules a and c specify the other `N` cases.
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
g. **Stance hierarchy.** Use the printed grid, score or stated stance first,
   then explicit favour/prefer, then inferred commentary. When the evidence
   establishes a current stance, retain its direction and reflect any risk
   or implementation caveat in the reasoning and its description of
   conviction. Apply rule b when the author would adopt the stance only if
   a trigger occurs.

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
   - Run the new prompts once on the exact qv3 Markdown+PDF copies of six
     documents, read in place from the POC:
     - NB Asset Allocation Outlook;
     - MetLife Relative Value & TAA;
     - Amova GISC Outlook;
     - State Street EM debt outlook;
     - Tikehau CIO Outlook 2027;
     - BlackRock Equity Market Outlook.
   - Working copies and records go in `../private-controls/task14/<date>/`.
   - During the plan-only pass, freeze the six-source list and each pair's
     Markdown and PDF SHA-256 values. Verify them against the qv3 pins and
     keep the list and hashes with the completed private run records.
   - Use the saved qv3 rows as the baseline; do not re-run the old prompts.
   - Leave checker context off by omitting `--checker-context`. All three qv3
     split manifests record `checker context: off` (see `FIXTURE_INVENTORY.md`
     §1). Verify the effective setting in the plan-only pass and record it in
     the private report. A checker-context A/B requires separate authorisation.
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
     the source-checked explanation for each miss and which causes the
     available evidence supports. Flag any cause that cannot be determined.
   - Record the effective model settings and material differences from qv3.
     The extraction model changes from `codex/gpt-6.1-sol/high` to
     `codex/gpt-6.2-sol/high`, the comparison uses six documents from the
     original 15-document batch, and the current engine includes later page
     checking and reconciliation changes (see Task 06). Interpret the results
     as a behavioural comparison subject to those differences and model
     variability. The saved rows cannot isolate the effect of the new prompts.
   - Every qv3 stated call missing from the new run, with a source-checked
     reason.
   - `UNCERTAIN` count and review-flag rate, before and after.
   - Launches, usage and duration.
4. **Output guide.** Check the view rules against Task 12's guide requirements
   before editing prompts. Before merging, if Task 12 has landed, check the
   integrated `docs/OUTPUT_GUIDE.md` and delivery PDF against the adopted
   policy and refresh both as needed in a separate documentation commit.
   Recheck if the other branch merges after review.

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
- Check the extraction and checker guidance with a generic pair. A house that
  would overweight only after a trigger gives `UNCERTAIN`. A house that is
  already overweight and flags a downside scenario keeps `O` and records
  the risk in the reasoning.
- The forecast-only qv3 rows (101, 113, 114, 133–141) are now `UNCERTAIN`, or
  not emitted, as rule c predicts.
- Unit and qv3 gates pass.
- The completed run records include the verified source list and input hashes.
- The adopted view definitions agree across the prompts and the guide, or
  the guide requirements in Task 12 if it has yet to land.
- Independent review passes.
- The user approves the result before the 105 run.
- `STATE.md` and this brief are updated.
