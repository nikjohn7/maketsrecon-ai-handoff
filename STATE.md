# Markets Recon product - State

_Last updated: 2026-10-26_

## What exists

- Planning only. No engine code has been migrated; no model has been run; no
  remote repository, hosting or deployment exists.
- `PRODUCT_PLAN.md` is the approved planning baseline (M0 through M6).
- `MIGRATION_INVENTORY.md`: one disposition per POC file (22 modules, 17
  prompt files, taxonomy, 24 test files, 3 fixtures, scripts, docs, data).
  Core engine modules are COPY or COPY-REDUCE; `eval`/`crosscheck` helpers
  are EXTRACT into common `normalize`, `rows` and `engine_settings` modules;
  `scout`, `datefill`, the crosscheck report and the evaluation CLI are DEFER;
  run history, client material and launcher scripts REMAIN in the POC.
- `FIXTURE_INVENTORY.md`: the qv3 baseline is verified at POC commit
  `5eb5699`, clean tree, implementation hash `43120761b0b1...` (recomputed
  from the current POC tree, exact match with all three split manifests).
  Reference files are listed with SHA-256. Eleven deterministic checks
  (D1 to D11) are identified; extraction, checker, arbiter, gate and summary
  model stages have no replayable record in qv3.
- `AGENTS.md` and `CLAUDE.md`: shared development rules.
- `tasks/01` to `tasks/03`: the next implementation chunks (see below).
- Local Git repository with the planning files committed on `main`.

## Verified facts worth remembering

- POC `HEAD` `b419404` differs from `5eb5699` only in docs; seeding from
  either gives identical code, prompts and taxonomy.
- The qv3 run outputs, work dirs, digests and client package are not in POC
  git. They live only under `../poc/client-runs/runs-23102026-16rows/` on this
  machine.
- The POC persists no raw model requests, responses, candidate JSON or
  checker verdicts. `memory.md` ledgers, output/failure CSVs and reconcile
  audit CSVs are the only traces.
- The POC CLI adapter captures no token usage and reads no env vars.
- Three POC test fixtures look client-derived (two word-box JSON files and a
  Janus Henderson excerpt in `test_confidence.py`).

## Decisions needed from the user (blocking)

1. Approve `MIGRATION_INVENTORY.md` dispositions (or amend).
2. Private fixture storage and access arrangement (`FIXTURE_INVENTORY.md`
   section 5), including the treatment of the three POC test fixtures.
3. Confirm the critical acceptance cases proposed in `FIXTURE_INVENTORY.md`
   section 4 before any control run is authorized.
4. Client questions in `PRODUCT_PLAN.md` section 14 remain open; none has
   been assumed.

## Next work

| Task | Status | Blocked on |
| --- | --- | --- |
| `tasks/01-seed-engine-package.md` | ready once inventory is approved | decision 1; decision 2 only for the three fixtures (seed excludes them until decided) |
| `tasks/02-deterministic-regression-checks.md` | BLOCKED | decision 2, task 01 |
| `tasks/03-model-artifact-recording.md` | ready after task 01 | task 01; the control run itself is excluded and needs separate authorization |

## Limitations

- Counts and hashes in the inventories were computed on 2026-10-26 from the
  local POC tree; re-verify (D1) before copying anything.
- No POC test suite was run during M0 (POC `STATE.md` reports 565 tests,
  1 skip, at `5eb5699`).
