# Task 03 - Persist model-call artifacts for future replay

Status: NOT STARTED. Depends on task 01. Not blocked by the fixture decision.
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
2. Implement recording in `llm.call` / `call_parsed` through the existing
   runner seam so every caller is covered without per-caller edits; add a
   recorder to reconcile and summarize if they bypass those entry points.
3. Persist extractor candidates as returned (before validation) and checker
   verdict JSON per source, alongside the existing `memory.md` ledger.
4. Write stage provenance for reconcile, export and summarize outputs
   (today only `run` writes `## Provenance`).
5. Usage: parse whatever `claude -p` and `codex exec` emit (JSON output
   modes if available); distinguish reported usage from estimates; never
   write zero for missing data.
6. Tests with fake runners proving: a record is written for every attempt
   including repairs and failures; records are complete; a missing usage
   block is `null`; records are never partially written (write to temp,
   rename).

## Acceptance checks

- Unit tests pass; a fake-runner run of one synthetic source produces a
  record index whose count equals the number of runner invocations.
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

(to be filled)
