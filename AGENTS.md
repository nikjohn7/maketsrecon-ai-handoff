# AGENTS.md - shared development rules for Markets Recon (product)

These rules bind every coding agent (Claude, Codex) and every human working in
this repository. They are derived from `PRODUCT_PLAN.md` sections 3, 4, 10, 12
and 13. When this file and the plan disagree, the plan wins; fix this file.

## 1. Read first, in this order

1. `PRODUCT_PLAN.md` - scope, architecture, milestones, acceptance gates.
2. `STATE.md` - what exists, what is verified, what remains.
3. The task brief you were given under `tasks/NN-description.md`.
4. `MIGRATION_INVENTORY.md` and `FIXTURE_INVENTORY.md` when a task touches
   seeding, regression fixtures or the POC boundary.

Do not re-derive decisions already recorded in those files. Do not copy chat
transcripts or POC run history into current-state documentation.

## 2. Repository boundary

- The POC at `../poc/` is read-only reference material. Never edit, run
  batches in, or commit to it from product work.
- All product fixes land here. Never maintain the same fix in both trees.
- Seeded code must come from the verified baseline recorded in
  `FIXTURE_INVENTORY.md` (POC commit `5eb5699`, implementation hash
  `43120761b0b1...`). Record seed provenance in the commit that seeds.
- Do not copy POC run history, deliverables, pilot material, launcher or
  combine scripts, or client-derived documents into this source tree.
- Client-derived fixtures are never committed to Git. The qv3 reference stays
  in place in the read-only POC (see `FIXTURE_INVENTORY.md` section 5). Missing
  or altered private references must error visibly in the required regression
  suite, never skip silently or pass.

## 3. Safeguards that must survive every change

- Locked taxonomy: 396 leaves, exact labels, no remapping, no invented labels.
- Deterministic confidence: the rubric in code, never a model self-score.
- Evidence validation with separate Markdown and PDF provenance.
- Second-reader (checker) verdicts and explicit unresolved judgments.
- Explicit failure rows instead of silently missing results.
- Selective PDF reading (inventory-flagged pages only).
- Firm-level reconciliation with a traceable audit.
- Reconciliation owns final calls; export and summaries consume authoritative
  results and never re-select winners or recompute review flags.

Keep structural refactors in separate commits (and usually separate tasks)
from changes to prompts, model choices, thresholds or interpretation policy.
A refactor commit must not change `prompts/*.md` or the taxonomy.

## 4. Model execution rules

- No model run, paid control run or API call without explicit authorization
  recorded in the task brief. Unit tests use injected fake runners only.
- Coding-agent model choice is unrelated to the product's extraction-model
  matrix. Never change engine/model defaults as a side effect.
- Job state, usage and checkpointing sit above the provider adapter. Do not
  build job management around subprocess stdout.
- Missing usage data is "unknown", never zero.

## 5. Workflow for a task

1. Read the guidance above and the brief. Confirm its dependencies are met;
   if the brief is marked BLOCKED, stop and report rather than improvise.
2. Implement within the brief's scope. Do not widen or narrow it silently.
   Record a scope problem in the brief and continue with the unaffected parts.
3. Run the brief's acceptance checks and record the exact commands and output
   summary in the brief's completion evidence.
4. Substantive changes get an independent review by the other tool (Claude
   reviews Codex, Codex reviews Claude) or a second agent. Review agreement
   is not a substitute for tests.
5. Resolve findings, validate integration, commit with a reviewable message.
6. Update `STATE.md` (short, current, no history dump) and the brief's status.
   Write the next brief or amend the following one if dependencies changed.

## 6. Delegation

- One lead agent per active task. Start with at most two sub-agents; use three
  or four only when absolutely necessary. Allow at most four sub-agents under
  one lead, one level of delegation, and clear file ownership.
- Parallel writers use separate branches or worktrees. The lead owns
  integration and final validation.
- No concurrent redesign of shared contracts (schemas, result contract,
  job-state model).
- Sub-agent findings are checked by the lead before they are recorded.

## 7. Git practice

- Small, reviewable commits. Message states what changed and which checks ran.
- Never commit: `.venv/`, run outputs, work directories, client documents,
  private fixtures, secrets, logs.
- Do not create a remote repository, push, deploy or create a PR unless the
  task brief or the user explicitly asks for that specific action.
- Do not include model identifiers or AI self-attribution lines in commit
  messages (the POC enforces this with a hook; the product follows the same
  rule).

## 8. Python and tooling

- Use the project virtual environment (`.venv/bin/python`); the POC targets
  Python 3.11 and the product starts from the same version until changed by a
  recorded decision.
- Tests run with `python -m pytest` (or unittest discovery) from the repo
  root. No test may need network, a model CLI, or files outside the repo
  unless it skips visibly when they are absent and is not part of the
  required regression gate. The mandatory qv3 regression suite is the explicit
  exception: it reads the in-place POC reference and must fail visibly when the
  reference is missing or altered.

## 9. Unresolved client questions

The list in `PRODUCT_PLAN.md` section 14 is authoritative. Do not let an
unresolved question become an implementation assumption. If a task needs an
answer, mark the task blocked on that question and name it.
