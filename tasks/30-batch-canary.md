# Task 30 - Parallel batch canary

Status: frozen for dispatch. Branch `task/30-batch-canary` starts at `9bb8307`.

Run the first four documents in the frozen 105-source list through the
[Task 29 candidate](29-qualifier-layout-check.md). Use the Task 28 qualifier
prompt and experiment, the page-batched verifier with five attempts per
document, the 30,000-character target and 40,000-character ceiling, and the
frozen PDF selections. Use the Task 29 stage matrix and subscription checks.

The owner authorizes two concurrent processes, two sources per process, at
most 40 launches and 20 Claude launches per process, at most 80 launches
combined, and US$0 incremental spend. Keep companion documents together.
Use separate owner-private output paths and retain the source and reconciled
artifacts for the full batch. The canary includes no blinded grading or
quality reader. The full batch requires separate authorization.

## Preflight

The Task 16 manifest and source CSV matched their frozen hashes. The first
four Markdown and PDF pairs matched their recorded hashes. Sources 1–3 are
the same publisher's three regional editions of one outlook. Source 4 is from
another publisher. The owner confirmed that the regional editions should be
treated independently. Run A takes positions 1–2 and run B takes positions
3–4, in frozen order.

Each source has one 30k text request and two PDF requests. Each run screens at
14 Codex and 18 Claude launches, including conditional work and repair
headroom. The projected total is 64 launches across both runs. The hard
reservation ceilings are 40 per run, 20 Claude launches per run, and 80
combined. All 12 initial and full-ledger payload probes fit offline. The
operator-private destination is
`../private-controls/task30/20261203-batch-canary-v1`.

Task 30 frozen launch plan SHA-256 `3e357f6a812268bebd4efee8509332bbc2663e5b7b8e8c7a65ff8c203912adb6`.

The Task 29 launcher normally holds the shared dispatch lock for a sequential
pair. The canary coordinator holds that same lock and releases two worker
processes together after billing checks. Each worker has its own journal,
working directory and publication path. The per-attempt concurrency check
admits only same-user provider children of those workers and still checks for
unrelated headless processes. The guarded verifier accepts the pinned page-batch
prompt at its selected physical page and enforces one attempt per page, up to
five per document. Optional verifier failures with matching reservation and
recorder entries can publish with unverified qualifiers.
