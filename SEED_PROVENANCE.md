# Seed provenance

Seeded 2026-10-27 (Australia/Melbourne) from the read-only POC.

- Source commit: `5eb569955efe7890b2b42d47b932c4f2bee6e76f`.
- Source implementation SHA-256: `43120761b0b181ad94dcf2e0fde239ff0de554975dbd814252b5b9a42104a1f2`.
- Verified current POC tracked implementation equals that commit; no uncommitted contributions.
- qv3 reference integrity was verified in place; no client document or run artifact was copied.
- Runtime/test pins come from `requirements.remote-lock.txt` at that commit.

The following hashes are the full SHA-256 of each POC source file before
the allowed import/resource changes, reductions or synthetic test rewrites.
At seeding the 13 runtime prompts, taxonomy and synthetic PDF were byte-identical.
Subsequent product prompt revisions are tracked by `CURRENT_ASSET_HASHES.json`;
the original source hashes below remain unchanged. On 2026-10-27 the user
authorized correcting the `RE - Canada` category to `Alts - Real Estate - North
America`. The resulting locked taxonomy SHA-256 is
`473634db23795abbab6d8ed5424aa0d5bfdfe087795b3964054eb8a3d8b6b865`.
The registry catalog has a product seed note and replaces one historical local
run link with a descriptive reference to satisfy the required source-path scan.
This catalog-only adjustment changes no runtime prompt or policy.
Product registry SHA-256: `0be4de285f022783f1809389d573ec517cb4edd99e2b5106759f5975587d3100`.
New helpers and configuration have no copied whole-file source. Product implementation hashes use different paths and a
different file set and must not be compared with the source implementation hash.

| POC source | Product destination | POC SHA-256 |
| --- | --- | --- |
| `excel-file/Asset Class List - Locked.csv` | `src/marketsrecon/taxonomy/Asset Class List - Locked.csv` | `96d04db61b7d4ae4c42629ffaf881921925c650ecfc636202765fa9d886eca15` |
| `prompts/REGISTRY.md` | `src/marketsrecon/prompts/REGISTRY.md` | `503837b95212e7b6ab5757a6c84a3f8bc9a8c4caf7c68d9f36e86e2aa4bfc1ae` |
| `prompts/analyze_chunk.md` | `src/marketsrecon/prompts/analyze_chunk.md` | `1faffe062f0778995f52d934ed4316cfcd7055e86addb6236f1a065e7f5c7108` |
| `prompts/arbitrate_conflict.md` | `src/marketsrecon/prompts/arbitrate_conflict.md` | `b02afcd431abdd21aae809bc1a229d1109cc93bd7c154e208fecaeec3d3983f3` |
| `prompts/brain.md` | `src/marketsrecon/prompts/brain.md` | `5876c7fbc94bb8c313611993a321c098f8fe149251005e1513c564a0a53da792` |
| `prompts/check_candidates.md` | `src/marketsrecon/prompts/check_candidates.md` | `6d42503db516a36f2ad4527ca2609d1427ed8e8aaab4c81318bf78a76a908dea` |
| `prompts/conventions.md` | `src/marketsrecon/prompts/conventions.md` | `fc69767516a968ce50c1b42bd4f53407b6695b89bf44e8c6e5545a0a72eef2d2` |
| `prompts/preflight_content_check.md` | `src/marketsrecon/prompts/preflight_content_check.md` | `62fac276451c9003b1ef1b0f0263d4e9e58531037c8d64dd2a8a6eb7f2cb0c18` |
| `prompts/reconcile_nearleaf.md` | `src/marketsrecon/prompts/reconcile_nearleaf.md` | `e02a39930cf206c6fc96bebe5f14b277cf2172d041132fe82a3d3022297f1efb` |
| `prompts/reconcile_scope.md` | `src/marketsrecon/prompts/reconcile_scope.md` | `c61cfb85b3460c022700d00f1f9ff4b9f5e9d6e1a0d5dac12361408d91219609` |
| `prompts/resolve_groups.md` | `src/marketsrecon/prompts/resolve_groups.md` | `ca2268a008b4f665397beb2f0b00c43e56b683eab34bc0eaf5b558928a2cc691` |
| `prompts/select_evidence_leaf.md` | `src/marketsrecon/prompts/select_evidence_leaf.md` | `c0b3c2fdfccb9660ddf77d893a9b30b734229ab7ae28538bfc2ce11a2d08d155` |
| `prompts/summarize_digest.md` | `src/marketsrecon/prompts/summarize_digest.md` | `dea12d5371235619ba0ea05dd64279892ea395e73f757edc22cff44879759464` |
| `prompts/summarize_firm_page.md` | `src/marketsrecon/prompts/summarize_firm_page.md` | `3e9ddaf808531405930bc304ca444f07b30f39b6fab1c7de8368e28751673d4d` |
| `prompts/verify_quote_visual.md` | `src/marketsrecon/prompts/verify_quote_visual.md` | `688f250aab09847364cd1065d94ef61c7dc6acfbf40a09f3f5a0f038478f4fa5` |
| `requirements.remote-lock.txt` | `requirements.remote-lock.txt` | `8dc5833377f24f3ab9f1c34ee133f054c8a760ac947a55a1a239e73e6ea57833` |
| `src/__init__.py` | `src/marketsrecon/__init__.py` | `ca980bfbb3f8a6fc7073a9adf8a0ef67704fc805f38dff13694ce3a1db9210a8` |
| `src/assemble.py` | `src/marketsrecon/assemble.py` | `abac526ac65c82e9603a59fbae497ee0ad0af8b34d0ec3affd1391fb6297ae7e` |
| `src/commentary.py` | `src/marketsrecon/commentary.py` | `7edcb5c9193f4b2e8a729c3f168173291720aaf9276417d870928d90f1db88c8` |
| `src/confidence.py` | `src/marketsrecon/confidence.py` | `c4c9d71a50b896b47030ddb0e30c1d4c1130867ef71ca917b0ebe566738a0c15` |
| `src/csvio.py` | `src/marketsrecon/csvio.py` | `b2e797daed2903fb749c0b445421aba6b21da191377834a8969ed1667e04b5a8` |
| `src/export.py` | `src/marketsrecon/export.py` | `474b083932c285418620e0685562547f100c52e3b392796bdefe754970085b26` |
| `src/ingest.py` | `src/marketsrecon/ingest.py` | `bb4d18dd75a4cf412281a0c634e565837ca5054f15812d746633ccc4d8a12f71` |
| `src/llm.py` | `src/marketsrecon/llm.py` | `f6e6e854bb8b728f393a8576087fd1475bacfbb11e5d95d0b18d98189a02fcaa` |
| `src/pagecheck.py` | `src/marketsrecon/pagecheck.py` | `fc624265027e9527f85e357df7f7abea0e30896812954ae8bcdf94ad0c34a8a8` |
| `src/pdfinventory.py` | `src/marketsrecon/pdfinventory.py` | `601c41e49aa5e061307a23e2e333b448edb911867bef939421b992915cf0b9c1` |
| `src/preflight.py` | `src/marketsrecon/preflight.py` | `ed0cddc1939fcd21b3b51284c8112648e8cb500adb8f637fb286a62bee35b9e9` |
| `src/provenance.py` | `src/marketsrecon/provenance.py` | `ad7caa9bb35a772d6cd6a1343aaafc928b419ebb7103b08f280efacb3dcb9ee3` |
| `src/reconcile.py` | `src/marketsrecon/reconcile.py` | `10f671969fafe0c10ce4b115ba91060446f780d92b2001e74c8611d0c955ed47` |
| `src/run.py` | `src/marketsrecon/run.py` | `061ac9cf595b5923dbea4001b8c59130ab06acc8be2ca5f7e5cbdab66fe87567` |
| `src/schemas.py` | `src/marketsrecon/schemas.py` | `3a83b202aaac431367cd13a64c0fbe59a19b4427c062cece775cb81a143be36e` |
| `src/sharedevidence.py` | `src/marketsrecon/sharedevidence.py` | `e892cc84b3e027f8cfb7abea7af0889ff4f0c0b00cbf64c55c76b72082f6f3e5` |
| `src/summarize.py` | `src/marketsrecon/summarize.py` | `95f476b4a23e15808f93ba79cfc2201ef6f05626735182638950ee48016f57e3` |
| `src/taxonomy.py` | `src/marketsrecon/taxonomy.py` | `9fcb4cc00afcefba28a9c8dd4e7e0e564fbb373df51607761b99af5f52872efa` |
| `tests/fixtures/printed_page.pdf` | `tests/fixtures/printed_page.pdf` | `c2dfa635c5f8c42fe2523e45a44877de6a1ffd8ffefa2f9a14d41407526017aa` |
| `tests/test_allocation_eligibility.py` | `tests/unit/test_allocation_eligibility.py` | `b41c07bc1dd6e7f4b9edbfc51e1e0992bbf24c2e8d42d751c050e3e895616cd2` |
| `tests/test_assemble.py` | `tests/unit/test_assemble.py` | `e824e94d9ef188b21511e92c44ee6d11d8bd98561bd6fd548677e4c15861a4f8` |
| `tests/test_commentary.py` | `tests/unit/test_commentary.py` | `51d6913867c68098b8dd174e2b068d6c76a96fccc64d8cc170f70eba180c8d7f` |
| `tests/test_confidence.py` | `tests/unit/test_confidence.py` | `f388f9fa39bbabe3ea8c8b7889d2df3644a4972f959c5ee5195bc1bed72532b8` |
| `tests/test_csvio.py` | `tests/unit/test_csvio.py` | `7172b29f6a539b4dd274288bec6a0eb7cccd46d714b22b79306cb6da8696320d` |
| `tests/test_export.py` | `tests/unit/test_export.py` | `2e654d903ad48a36592497bbbe45b60896431fef99336ee4f753fd59cb1693b1` |
| `tests/test_ingest.py` | `tests/unit/test_ingest.py` | `2e978fb5cef48fd13ff6ed8da22399b7e7a21d32d89ac76efbe3ecd5b20eac35` |
| `tests/test_llm.py` | `tests/unit/test_llm.py` | `72b647f874628894ef0f6fa29c13dc2741dad814bb55d814382e86f61a665fa2` |
| `tests/test_model_matrix.py` | `tests/unit/test_model_matrix.py` | `e7b4f3cb72922d981b3988e438fa995b5ef1b629457c35e75abe3b0f4873bbd9` |
| `tests/test_pagecheck.py` | `tests/unit/test_pagecheck.py` | `6a9b24bbf2d4609e72d283b96ab1ce4847e2b8533d24da9fee75a2aab5083443` |
| `tests/test_pdfinventory.py` | `tests/unit/test_pdfinventory.py` | `7dfad8a8d9c8931b20118bd3d653249a44eb8a5f91e1445b893ff8b1c3fd2a70` |
| `tests/test_preflight.py` | `tests/unit/test_preflight.py` | `29edec916bffd6e64e1bc6b644c229bad6148d4c7ca29300625f0719dc035954` |
| `tests/test_provenance.py` | `tests/unit/test_provenance.py` | `20cc1ba3820317bc431080aaff315ac316b04d9dcf231161d4f330656362c295` |
| `tests/test_reconcile.py` | `tests/unit/test_reconcile.py` | `1b07e359efe5c7183e1ecdea00b13e282f2304392a0babd311fa217ffa04ac61` |
| `tests/test_run.py` | `tests/unit/test_run.py` | `5de59ee58f2a7006484672348f64280d6266afa8d45072bbc9db5fada551cc33` |
| `tests/test_schemas.py` | `tests/unit/test_schemas.py` | `60c0ef0fc83d9091c498e6e1d9b42252ef51dab739e93ff83f19534b3aa6e4ab` |
| `tests/test_sharedevidence.py` | `tests/unit/test_sharedevidence.py` | `61aa5c89423ca108bab20a1f59c12cbecb289a25c8b3fbd4eeeb3ba0f028cf97` |
| `tests/test_summarize.py` | `tests/unit/test_summarize.py` | `0b4cf6e0b6ca313b27b95033d311476acfaacc90d921d98f83c9dadf7f59d0c2` |
| `tests/test_taxonomy.py` | `tests/unit/test_taxonomy.py` | `69f2e7aa6da2fe046b875eaceb0ddbeeb2aef0ebfb772bbf29982efa8ac13b8f` |

## Extracted sources

These whole files were not copied; only the approved shared definitions moved.

| POC source | Product destination | POC SHA-256 |
| --- | --- | --- |
| `src/eval.py` | `src/marketsrecon/normalize.py` | `f5431f71fad9cb64429b79165d45af16fbf130a7a98435b92847c4cb27e12f18` |
| `src/crosscheck.py` | `src/marketsrecon/rows.py` | `4d09772ed54f588d68e04af83ca06639d749ecc1c4227c609e64003d0abc5f56` |
| `src/run.py` | `src/marketsrecon/engine_settings.py` | `061ac9cf595b5923dbea4001b8c59130ab06acc8be2ca5f7e5cbdab66fe87567` |
| `src/llm.py` | `src/marketsrecon/engine_settings.py` | `f6e6e854bb8b728f393a8576087fd1475bacfbb11e5d95d0b18d98189a02fcaa` |
| `tests/test_eval.py` | `tests/unit/test_normalize.py` | `89fe9539b4b0035076985c9ee626c116f26fb8bf968246b0bc7bdb13437929f6` |
| `tests/test_crosscheck.py` | `tests/unit/test_rows.py` | `f1765e91837e722df88958842b11a1ea68d616e3ec84644b9092621ff351c731` |

Stage-specific model defaults remain in their callers. `resolve_engine_settings`
and JSON fence extraction moved without policy changes; stage model wrappers
delegate to `resolve_model` with their original defaults. The source CSV loader
requires an explicit path, and the runner no longer has built-in source aliases.
Relative operational paths use the invocation directory; package assets and
provenance inputs use the installed package directory.

## Deliberate exclusions

The approved file-by-file disposition remains in `MIGRATION_INVENTORY.md`.
The following were deliberately not seeded:

- EXTRACT then DEFER: the evaluation CLI and crosscheck report (`src/eval.py`, `src/crosscheck.py`); only the named helpers and corresponding helper tests moved.
- DEFER: `src/scout.py`, `src/datefill.py`, their tests, and `prompts/scout_groups.md`, `prompts/find_date.md`, `prompts/crosscheck_conflicts.md`.
- EXCLUDE: the two document-derived word-box JSON fixtures; tests now generate synthetic word boxes.
- EXCLUDE: document excerpt and saved-run rescore cases in `test_confidence.py`; replaced with synthetic quote and forecast cases.
- REMAIN: POC venv, root test-path shim, source-list workbooks, client documents, run artifacts, ground truth, pilot inputs, historical scripts, run records and deliverables.
- REMAIN: POC project documentation and agent settings. Fresh product documentation and hooks recreate the approved rules.

New tests cover installed resource roots; no private fixture is needed for the
unit suite. Default pytest discovery is unit-only, and explicit regression
collection errors when `MR_POC_ROOT` is unavailable. The deterministic replay
suite and replay coverage inventory belong to task 02.
