# Task 03 - Persist model-call artifacts for future replay

Status: COMPLETE - 2026-10-27. Recording acceptance and independent review passed.
Tasks 01 and 02 are complete. No real control run was performed.
Milestone: M1 (recording verified). The control run that uses this recording
is a separate, explicitly authorized task and is excluded here.

## Objective

Before the first new control run, make every model call in the pipeline
leave a complete record on disk: request, raw response, parsed payload,
attempt and status, input hashes and configuration versions. Cover
extraction, checker, arbiter, visual verifier, shared-evidence gate,
reconcile scope and near-leaf gates, digests and firm pages. Capture
provider usage where the CLI exposes it; record "unknown" otherwise.

## Dependencies

- Task 01 (seeded package with `llm.py` and the common `engine_settings`).
- Agreement on the record location: under the run's work directory by
  default, with the same private-storage policy as fixtures when the run
  uses client documents.

## Scope

1. A call-record schema (JSON, one file per attempt, plus an index per run):
   batch/run id, source id, chunk id, stage, engine, model, effort, prompt
   file name and hash, template variables hash, inputs hash, full prompt
   text, raw stdout, raw stderr, exit code, parsed payload or parse error,
   attempt number, start and end timestamps, duration, status, usage block
   (reported tokens or `null` with reason), implementation hash.
2. Add a recording context (run or batch id, source id, chunk id, stage,
   record destination, upstream lineage) that callers pass explicitly into
   `llm.call` / `call_parsed`; the adapter writes the record. Every retained
   caller is updated: analyze, checker, arbiter, group resolver, visual
   verifier, shared-evidence gate, preflight content check, reconcile scope
   and near-leaf gates, digest and firm pages. A call without context is a
   test-time error, not a silent unrecorded call.
3. Persist extractor candidates as returned (before validation) and checker
   verdict JSON per source, alongside the existing `memory.md` ledger.
4. Write stage provenance for reconcile, export and summarize outputs
   (today only `run` writes `## Provenance`).
5. Usage: parse whatever `claude -p` and `codex exec` emit (JSON output
   modes if available); distinguish reported usage from estimates; never
   write zero for missing data.
6. Record destination: under the run's work directory by default, which is
   git-ignored. Recordings from client documents inherit the client-document
   storage and retention policy once the client answers section 14; until
   then they stay on this machine only.
7. Tests with fake runners, per stage and independently for reconcile and
   summarize: a record is written for every attempt including repairs,
   parse failures and runner exceptions (non-zero exit, timeout); records
   are complete; a missing usage block is `null`; records are never
   partially written (write to temp, rename); a multi-source fake run with
   grouping and the shared-evidence gate enabled yields one record per
   runner invocation with correct attribution.

## Acceptance checks

- Unit tests pass; the multi-source fake run above produces a record index
  whose count and per-stage attribution equal the runner invocations.
- A record can be replayed through the parser to reproduce the parsed
  payload exactly.
- Manifest for a fake run lists the record directory and record count.
- Reconcile and summarize outputs gain a provenance section.
- Independent review of the schema against plan section 8 (usage fields) and
  section 10 (recording list).

## Excluded

- Running any real model, including a smoke test against the CLIs.
- The API adapter (M3) and job-state model (M3).
- Chunk-level resume.
- Cost estimation tables.

## Completion evidence

Completed 2026-10-27 (Australia/Melbourne) on
`task/03-model-artifact-recording`. This completes recording verification only;
M1's authorized recorded control baseline remains outstanding.

### Dependencies and implementation

- Read repository guidance, plan, state, brief and both inventories. Confirmed
  task 01's completed seed/common settings and task 02's completed regression
  gate. Implemented the agreed private work-directory destination; POC stayed
  read-only.
- Added explicit recording contexts, complete per-attempt JSON and an atomic,
  locked run index. All 11 retained stage callers pass attribution. Records
  include requests, raw streams, original domain JSON, parsed payload/error,
  repairs, status, timing, input/configuration/implementation hashes and usage.
  Missing context/documents and recording I/O failures error visibly rather
  than degrading to unrecorded judgments.
- CLI JSON modes capture available reported tokens and raw usage metadata.
  Missing usage stays null with a reason; provider-reported cost remains
  separate from unknown estimates and actual expenditure. No cost tables,
  prompt, taxonomy, default model or interpretation changes were introduced.
- Persisted per-source candidate sidecars before source/chunk rebinding and
  evidence validation, with raw returned JSON and attempt paths, and checker
  verdict JSON alongside `memory.md`.
- Run manifests list record directory/index/count. Reconcile and export reports
  have provenance sections. Digest, firm-page and binder reports use nested
  `provenance/` directories, outside downstream content globs. Stage input
  hashes are captured before processing. Schema and storage/replay semantics
  are documented in `docs/MODEL_RECORDING.md`.

### Commands and results

All commands ran from the primary product worktree using its venv.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -q` | PASS: 574 tests and 464 subtests, zero skips; independently repeated by reviewer. |
| `.venv/bin/python -m pytest tests/unit/test_recording.py tests/unit/test_stage_recording.py -q` | PASS: 62 tests, including each retained stage, parser replay, independent reconcile/summarize, atomic/index behavior and error propagation. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 qv3 regressions; expected visible errors for unset and synthetic-tampered references; unit gate without POC passes 574 tests/464 subtests; product and POC metadata gates each report 0 changed entries; final D1 verifies 199 artifacts and 32 intake documents unchanged. Final local log: `/private/tmp/marketsrecon-task03-acceptance.log`. |
| `.venv/bin/python -B scripts/check_seed_assets.py` | PASS: current prompt/taxonomy hashes match; no asset changes. |
| `git diff --check` and `git diff --cached --check` | PASS. |
| Corrected staged-blob secret scan and repository commit-message hook | PASS; no private artifacts or unrelated work staged. |
| `git -C ../poc status --short --branch` and `git -C ../poc rev-parse HEAD` | Clean POC on `oct2026-qv3-deliverable`, HEAD `b4194044e9045a61265def9fe49661f130ef6416`; reference hashes and metadata unchanged. |
| `git worktree list` and `git branch --show-current` | Integration/commit from primary product worktree on the new task branch; unrelated worktree untouched. Temporary adapter worktree retained as described below. |

The two-source fake pipeline enables grouping and shared evidence. Its six
runner invocations produce six index entries: one resolver, two analyze, two
checker and one shared-evidence batch. Tests compare counts, stage/source/chunk
attribution, both sources' sidecars and the manifest directory/count. All 11
stages are exercised independently with repairs, nonzero exits and timeouts;
each successful record reproduces its JSON-normalized payload through the
recorded parser. Independent summarize tests verify digest, firm-page and
binder provenance while preserving downstream content file counts.

An initial regression guard needed the new explicit context; it now supplies
one and stubs only Git provenance collection, while subprocess dispatch stays
forbidden. Independent review confirmed the guard remains effective. A
preliminary directory-check run overlapped reviewer pytest cache writes; the
final single-writer acceptance run above passed both metadata gates.

### Review, integration and remaining issues

One bounded worker owned only `recording.py`, `llm.py` and their adapter tests
in a separate worktree. The lead integrated its files and implemented callers,
source artifacts, provenance and integration tests. A separate read-only agent
reviewed the integrated schema against plan sections 8 and 10, all callers and
safeguards. It found two issues: assembly could suppress recording errors and
missing supplied documents could evade hashing. Both were fixed with tests;
final review, including the regression guard and malformed transport changes,
passed with no remaining blocking findings. The lead reviewed the integrated
diff and staged file list. No real model/API execution, remote action,
publishing or deployment occurred.

No required recording check is failing or unavailable. Actual provider
execution and a new replayable control baseline remain unverified by design.
Recommended next: `tasks/04-recorded-control-baseline.md`, BLOCKED until the
user agrees scope, critical cases and execution authorization.

Automatic approval rejected deleting the task's temporary adapter worktree
because it contains uncommitted files. It is preserved at
`/private/tmp/marketsrecon-task03-adapter` on `task/03-recording-adapter`; its
four adapter files are integrated in the primary worktree. Cleanup awaits
explicit approval and does not affect acceptance results or the task commit.

### Review fixes (2026-10-28)

Restored the main-branch shared-evidence and preflight input key sets in a
separate commit. The standalone shared-evidence command attributes records to
its composite `firm::title::url` document key, not pipeline source IDs.
Recording errors now propagate without repair; invocations have separate IDs
and counts; Python reconcile has a separate default destination; checker
verdicts follow source memory; and indexing reads only unindexed attempts.
Synthetic tests cover each fix, recovery, non-finite parser payloads and raw
domain JSON. An independent reviewer rechecked the changes and found no
remaining blocker to the six findings. The reviewer noted a separate edge:
non-finite usage or cost in malformed provider envelopes can still prevent an
attempt from being published. Actual CLI output formats remain unverified
until an authorized run.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest -q` | PASS: 581 tests and 464 subtests, no skips. |
| `.venv/bin/python -m pytest tests/unit/test_recording.py tests/unit/test_stage_recording.py -q` | PASS: 69 tests. |
| `.venv/bin/python -m pytest tests/unit/test_sharedevidence.py tests/unit/test_preflight.py -q` | PASS: 29 tests. |
| `.venv/bin/python -B scripts/check_seed_assets.py` | PASS: prompt and taxonomy hashes match. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS: 23 positive regressions; missing and synthetic-tampered references fail as expected; 581 tests and 464 subtests pass without POC; product and POC metadata each have 0 changed entries; 199 artifacts and 32 documents unchanged. |
| `git diff main -- src/marketsrecon/sharedevidence.py src/marketsrecon/preflight.py` | PASS: no model input key changes. |
| `git diff --check` | PASS. |

### Additional review fixes (2026-10-28)

All nine supplied P2 findings were valid and fixed on the existing task branch:

| Finding | Root cause and correction |
| --- | --- |
| PDF fixture leaked into `/tmp` | One test passed the shared temporary root into a helper that now writes a native PDF. Its fixture now lives inside `TemporaryDirectory`. |
| Stage input hashes exposed machine paths | Both hash-generation paths used absolute path keys. Reports now use numbered sanitized basenames, preserve every digest and distinguish duplicate filenames. |
| Preflight rejected `--out-dir .` | `Path('.').name` is empty. Recording uses the resolved directory name with a nonempty fallback. |
| Shared-evidence rejected `--out-dir .` even with `--no-llm` | Context validation ran before the deterministic gate. Its run ID now uses the resolved directory name with a nonempty fallback. |
| Non-finite provider usage/cost prevented attempt publication | Numeric checks admitted non-finite floats and nested raw usage reached strict JSON serialization. Invalid counts/costs become unknown, structured metadata replaces non-finite numbers with null, and original stdout is retained. |
| Arbitration misattributed multi-source calls | Context copied the first candidate's IDs. Source/chunk IDs are now null; lineage keeps all contributing source IDs. |
| Recording documentation overstated report coverage | Binder/export reports do not receive a recording context. The documentation now limits destination/index/count coverage to model-stage reports with context. |
| Supplied reconcile context omitted required inputs | Only the default context added stage paths. Required file hashes and lineage are now merged with supplied context values, preserving additional inputs. |
| Digest provenance omitted source artifacts | Stage capture listed only the run CSV. It now also hashes each selected source's memory ledger, chunk manifest and native document before model dispatch. |

Independent review found the same empty-name cause in reconcile's CLI, digest
`--run .` and firm-page `--out-dir .`. These adjacent entry points were fixed
within the recording scope; regression tests cover their resolved destinations.
The execution/model/prompt/interpretation policy is unchanged.

Two isolated workers implemented the adapter and provenance groups; the lead
integrated all seven worker files with matching SHA-256 before follow-up
edits. Cross-review of the integrated changes and the adjacent-path follow-up
found no remaining blocking issue. Both task worktrees were removed after
checking that they contained only integrated edits and no other untracked
nonignored files; the unrelated worktree was preserved. All supplied findings
were fixed, so no invalid/deferred finding required a thread reply or resolution.

| Command | Result |
| --- | --- |
| `.venv/bin/python -m pytest tests/unit/test_recording.py tests/unit/test_stage_recording.py tests/unit/test_preflight.py tests/unit/test_sharedevidence.py tests/unit/test_run.py -q` | PASS: 164 tests and 2 subtests. |
| `MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py` | PASS, exit 0: 23 positive regressions; unset and synthetic-tampered negative gates fail visibly as expected; unit gate without POC passes 610 tests and 464 subtests, no skips; product and POC metadata each have 0 changed entries; 199 artifacts and 32 documents unchanged. Log: `/private/tmp/marketsrecon-review-acceptance.log`. |
| `.venv/bin/python -B scripts/check_seed_assets.py` | PASS: prompt and taxonomy hashes match. |
| `git diff --check` | PASS. |
| `git worktree list` | PASS: primary and unrelated existing worktree only; both task worktrees removed. The older adapter path is also absent, so its stale state-file cleanup note was removed. |

No real product model/API run, push, PR creation, deployment or private-fixture
copy occurred. Task 04 remains blocked on control scope and execution approval.
