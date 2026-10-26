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
- `tasks/01` to `tasks/03`: the next implementation chunks, amended after an
  independent review on 2026-10-26.
- `reference/qv3_reference.json`: complete hash gate for the qv3 reference
  (199 files plus 32 intake documents), read in place under the POC root.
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

## Decisions recorded 2026-10-26

1. `MIGRATION_INVENTORY.md` dispositions approved.
2. Fixtures: no POC artifact or client document is copied anywhere. The
   regression suite reads the qv3 reference in place under the POC root via
   an environment variable, after a hash check; absent means error, not pass.
   The three client-derived POC test fixtures are not copied.
3. Delivery: one packaged container image (backend, worker, dashboard,
   embedded database, `.env` for API keys); run location decided with the
   client. CLI is development-only. Client release depends on the M3 API
   adapter. See `PRODUCT_PLAN.md` section 5.
4. Content boundary: tests derived from documents or run outputs
   (including `Pilot05RescoreTest`) are synthesized or skipped; `brain.md`
   is an approved engine asset copied hash-identical.
5. Git identity for this repo: Nikhil John <nikhiljohn.ai@gmail.com>. No AI
   attribution in commit messages.

## Still open

- Critical acceptance cases for the first control run (proposals in
  `FIXTURE_INVENTORY.md` section 4) await confirmation before any run is
  authorized.
- Client questions in `PRODUCT_PLAN.md` section 14, including whether the
  packaged image runs on their machine or hosted for them.

## Next work

| Task | Status | Blocked on |
| --- | --- | --- |
| `tasks/01-seed-engine-package.md` | READY | nothing |
| `tasks/02-deterministic-regression-checks.md` | not started | task 01 |
| `tasks/03-model-artifact-recording.md` | ready after task 01 | task 01; the control run itself is excluded and needs separate authorization |

## Limitations

- Counts and hashes in the inventories were computed on 2026-10-26 from the
  local POC tree; re-verify (D1) before copying anything.
- No POC test suite was run during M0 (POC `STATE.md` reports 565 tests,
  1 skip, at `5eb5699`).
