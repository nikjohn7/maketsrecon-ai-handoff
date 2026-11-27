# Markets Recon

Python 3.11 engine package seeded from the verified qv3 baseline. The client
application, batch recovery and API adapter are later milestones. See
`PRODUCT_PLAN.md`, `STATE.md` and the active brief under `tasks/` before work.

## Development setup

Use an installed Python 3.11 interpreter, not macOS's system Python 3.9:

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
git config core.hooksPath .githooks
.venv/bin/python -m pytest
```

On this machine the Python 3.11 interpreter is
`/Users/nikhil/.local/share/uv/python/cpython-3.11-macos-aarch64-none/bin/python3.11`.
The product owns its venv. `requirements.txt` pins runtime dependencies from
`requirements.remote-lock.txt`; the dev extra adds the pinned test and
Playwright packages. URL-ingestion dependencies remain installed because the
seed imports them eagerly. Playwright browser downloads are unnecessary for
unit tests.

The unit suite uses synthetic inputs and fake model runners. It needs no POC,
network, model CLI, browser, OCR or PDF rendering binaries. Agent hook settings
require venv Python commands; the local Git `commit-msg` hook checks message
content, including messages supplied with `--file`, for model identifiers and
AI self-attribution. Hook setup requires the venv first. Codex may require trust
review before enabling repository hooks; see the
[official hook documentation](https://learn.chatgpt.com/docs/hooks).

Model calls require explicit recording context and persist every attempt,
including repairs and failures, under a private work directory. See
[Model-call recording](docs/MODEL_RECORDING.md) for the schema, usage semantics,
stage provenance and parser replay boundary. Real model execution remains a
separately authorized task.

Source processing writes an internal `source_records.json` beside `output.csv`.
Keep these files together: reconciliation checks their correspondence and fails
if a new run's records are missing. Reconciliation writes and validates
`<batch>/reconciled/results.json` before publishing final CSVs. Output, source
and reconciliation failures, page and reconciliation audits, coverage and the
client CSV/XLSX twins are projections of those authoritative records. The source
run's files remain intermediate diagnostics. Standalone saved-CSV compatibility
does not invent a results file when candidates and checker verdicts are absent.
See [the results contract](docs/RESULTS_CONTRACT.md). Use the same results
file for export, digests and firm pages.

## Package and resources

The installable package is `src/marketsrecon/`. Prompts and the locked taxonomy
ship as package data; `resources.py` supplies their paths without depending on
a checkout. Relative source-file paths and fallback work paths resolve from
the invocation directory; use absolute paths when invoking elsewhere.
`SEED_PROVENANCE.md` lists source hashes and deliberate exclusions. Product
implementation hashes cover the new package paths and file set, so they are
not comparable to the POC implementation hash.

Client CSV exports escape formula-leading text and their XLSX counterparts
write it as text. The CSV encoding also prefixes a leading apostrophe with
another apostrophe so reading the known format restores the original value.
The pipeline's internal `output.csv` and reconciliation
audits preserve raw evidence for machine interchange; do not open those files
in a spreadsheet. Use the client exports for spreadsheet review. When
`marketsrecon.pagecheck` re-exports a `failures-client.csv` written in the
current spreadsheet-safe format, pass `--failures-spreadsheet-escaped` to
restore the original cell text before writing the new CSV and XLSX. Leave the
flag off for legacy or raw failures CSVs, where leading apostrophes are literal.

```sh
.venv/bin/python -m marketsrecon.export --results <results.json> --out-dir <client>
.venv/bin/python -m marketsrecon.summarize digest --run <run-dir> --results <results.json> --out-dir <digests>
.venv/bin/python -m marketsrecon.summarize firmpages --digests <digests> --results <results.json> --out-dir <pages>
```

Digests read native documents and rolling memory for themes. If a batch
contains several versions of one source, run `digest` against each captured
run with that `--sources` ID and the same digest output directory. Then run
`firmpages` to read each document version's digest. Each firm page has a
`.results.json` sidecar with its results content version and page hash.

Read-only CLI discovery, without invoking a model:

```sh
.venv/bin/python -m marketsrecon.run --help
.venv/bin/python -m marketsrecon.reconcile --help
.venv/bin/python -m marketsrecon.export --help
.venv/bin/python -m marketsrecon.pagecheck --help
.venv/bin/python -m marketsrecon.pdfinventory --help
.venv/bin/python -m marketsrecon.preflight --help
.venv/bin/python -m marketsrecon.summarize --help
.venv/bin/python scripts/check_seed_assets.py
```

`run` requires an explicit `--sources` CSV. Built-in source-list aliases were
removed. Extraction settings and safeguards retain qv3 behavior. Real model
execution requires explicit authorization in a task brief. The development
adapter uses the external model CLIs; OCR uses `tesseract` and `pdftoppm`, and
HTML printing uses a Playwright browser. Install those tools only when their
features are needed and authorized.

## Explicit regression suite

Default pytest discovery runs `tests/unit` only. The explicit regression suite
implements the bounded deterministic qv3 checks described in
`REPLAY_COVERAGE.md`. D4 checks both the CSV encoding and its logical cell
values: only newly generated client CSVs
are decoded with the explicit current-format reader, and their raw escaping
is separately checked. Legacy references remain literal. With the
variable unset, every check errors with `qv3 reference unavailable`:

```sh
env -u MR_POC_ROOT .venv/bin/python -B -m pytest -p no:cacheprovider tests/regression
```

Set `MR_POC_ROOT` to the unchanged POC checkout and run from this repository:

```sh
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B -m pytest -p no:cacheprovider tests/regression
```

The private reference stays in the POC and must pass its recorded hashes before
regression checks read it. Missing references error visibly. Do not copy client
inputs, POC run artifacts or private fixtures into this repository.
`-B` and `-p no:cacheprovider` prevent test bytecode/cache writes in the
checkout. Ingest/export/binder writes use external temporary directories,
removed after each test, including failures.

Run all task 02 acceptance checks, including unset/tampered-reference errors,
unit tests without the POC variable, directory/file metadata comparisons and
a second full integrity check:

```sh
MR_POC_ROOT=/Users/nikhil/Documents/nik-coding/marketsRecon/poc .venv/bin/python -B scripts/check_qv3_acceptance.py
```

Run this with no other agent or editor writing to either repository. The
product's top-level `.git` is excluded from the listing because the suite
never writes there; ignored working-tree files remain included.

The tampered-reference case uses synthetic corrupt text in external scratch;
it never modifies or copies a real reference file. The runner exits nonzero
while any required positive regression check fails.

## Installed-package acceptance

Build a wheel and install it in a fresh venv outside the checkout; invoke
`scripts/check_installed_package.py` from outside the checkout using that
venv's Python. It checks all seven help entry points, packaged assets, 396
leaves, provenance hashes and absence of deferred modules. Task 01 records the
exact verified commands and output in its completion evidence.
