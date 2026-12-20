# Review — Split `agentsmith/llm_gateway.py` into Cohesive Sibling Modules (Phase B, Slice 3c)

Design: `.agent-rfc/designs/split-llm-gateway.md`. Phase B (`4.2.0`) Slice 3c (`split-llm-gateway`), branched from `origin/main` (`1ec02da`).

## Pass 1 — findings: 2

1. `every-line-earns-its-place` — **Ruff `S101` (`assert outcome.text is not None`)** introduced in `agentsmith/llm_gateway.py::complete()` after extracting `_raise_attempt_failure()`. **Fix:** replaced with an explicit `if outcome.last_exc is not None or outcome.text is None:` guard that calls `_raise_attempt_failure()` and raises `RuntimeError` if unreachable; `ruff check .` → 0 errors.
2. `gate-integrity` — **Full `pytest` caught `scripts/test/test_telemetry_contract.py::test_a_new_dynamic_attribute_site_is_reviewed`** expecting `("agentsmith/llm_gateway.py", "key")` after `stamp_llm_span` moved the dynamic `prompt_attributes()` loop into `agentsmith/gateway_telemetry.py`. **Fix:** updated `REVIEWED_DYNAMIC` in `scripts/test/test_telemetry_contract.py` to `("agentsmith/gateway_telemetry.py", "key")` (and added it to design scope); re-ran test → passed.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `docs-match-behaviour`, `security-gates-in-ci`):

- **Cohesive acyclic split:** `agentsmith/llm_gateway.py` (2,332 → 1,092 LOC facade) delegates to four single-responsibility sibling modules: `gateway_registry.py` (169 LOC), `gateway_budget.py` (239 LOC), `gateway_telemetry.py` (320 LOC), and `gateway_provider.py` (239 LOC). Total LOC dropped 2,332 → 2,059 with shared `extract_error_message()`.
- **Complexity reduction:** Ruff `C901`/`PLR0912`/`PLR0915` reduced to **0** across all 5 files (down from 13 total findings in `llm_gateway.py`). Only `PLR0913` remains on the public `complete()` signature and `_moderate_and_record()`.
- **Public surface & monkeypatch compatibility:** All public symbols, private test-imported symbols, `agentsmith.moderation` re-exports, and monkeypatch targets (`_current_period`, `load_model_registry`, `apply_output_moderation`, `LLMGateway`) are preserved unchanged.
- **Mutation & telemetry parity:** Re-targeted `scripts/mutation_catalogue.py` (`degraded_defaults` → `gateway_budget.py`, `ops_contract` → `gateway_telemetry.py`), verified 19/19 caught. Updated `REVIEWED_DYNAMIC` in `scripts/test/test_telemetry_contract.py`.
- **Fixtures & docs:** `docs/DESIGN.md` updated (module table + directory tree), `CHANGELOG.md` updated under `## [Unreleased]`, `.agent-rfc/fixtures/knowledge_graph.json` (unchanged `last_modified` timestamps preserved) and `.agent-rfc/fixtures/trace_graph.json` rebuilt.

## Pass 3 — findings: 1

1. `environment-parity` — **PR #168 CI (`Curated mutations shard 1/4`, `telemetry_contract`) failed baseline** with `TypeError: LLMGateway._record_span_attributes() takes 6 positional arguments but 7 were given` from `scripts/test/telemetry_emitter.py`. The facade wrapper had converted `ttft_ms: Optional[float] = None` into `**extra`. **Fix:** restored `ttft_ms: Optional[float] = None` as the 6th positional parameter on `LLMGateway._record_span_attributes()` and verified all 37/37 tests in `scripts/test/test_telemetry_contract.py` pass.

## Pass 4 — findings: 0

Verified `scripts/test/test_telemetry_contract.py` (`37 passed in 8.72s`) and grepped all external callers of `_record_span_attributes`, `_emit_call_metrics`, `_stamp_llm_span`, and `_report_run_status` across `agentsmith/` and `scripts/` — no other positional-argument mismatch exists.

## Pass 5 — findings: 1

1. `grep-for-siblings` — **PR #168 CI (`Python runtime behaviour tests (Postgres-backed)`) failed two source-reading assertions in `agentsmith/test/test_framework_version.py`** (`test_the_ingest_payload_carries_the_version`, `test_the_two_sides_agree_on_the_field_name`) that still read `agentsmith/llm_gateway.py` for `"frameworkVersion": framework_version(),` after `report_run_status` moved to `agentsmith/gateway_telemetry.py`. **Fix:** updated both reads in `agentsmith/test/test_framework_version.py` to `agentsmith/gateway_telemetry.py` (and added it to design scope).

## Pass 6 — findings: 0

Verified `agentsmith/test/test_framework_version.py` (`25 passed in 0.12s`), `agentsmith/test/test_pg_pool_coverage.py` (`5 passed in 0.04s`), and grepped all remaining `llm_gateway\.py` references across `agentsmith/test/` and `scripts/test/` — no other stale source-reading test exists.

## Pass 7 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — each concern lives in one sibling module (`gateway_{registry,budget,telemetry,provider}.py`) and `extract_error_message()` eliminates duplicated HTTP error-body parsing (`single-source-of-truth`, `no-redundant-artifacts`).
Group 2 · Quality / safety — [x] checked — reservation release, degrade-chain fallback, streaming fallback to `complete()`, compliance kill switch, prompt guard, PII scrub, output moderation ordering, and https-or-loopback egress validation are preserved verbatim (`when-the-fallback-fails`, `environment-parity`).
Group 3 · Architecture / hygiene — [x] checked — zero new dependencies; `docs/DESIGN.md` and `CHANGELOG.md` match shipped files (`docs-match-behaviour`).
Group 4 · Process — [x] checked — `.agent-rfc/designs/split-llm-gateway.md` authored with all pillars before editing gated files; Pass 1 fixed `S101` and `REVIEWED_DYNAMIC` before Pass 2 (0 findings); overlapping active reviews updated; `scripts/process_gate.py ci --base origin/main --head HEAD` passes.
Group 5 · Intuitive UI — [x] n/a — no UI screens or controls changed.
Group 6 · Signal integrity — [x] checked — `input_tokens`/`output_tokens=None` vs `0`, `cost_estimated`, `llm.usage.reported`, `outcome="blocked"`, and unreadable-row vs cache-miss vs store-error distinctions preserved; `degraded_defaults` (12/12) and `ops_contract` (7/7) mutations caught (`gate-integrity`, `ambiguous-signals`).
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — `ruff check .` (0 errors), `mypy --python-version 3.12` (0 issues/5 files), `test_bare_except_tree.py`, and `test_https_only_egress.py` passed (`security-gates-in-ci`).
Group 9 · Regulation & compliance — [x] checked — `compliance.require_running`, `guard_model_call`, `guard_output`, and `ai_marking` provenance preserved in exact execution order.
Group 10 · Code optimisation — [x] checked — `agentsmith/llm_gateway.py` reduced from 2,332 LOC to 1,092 LOC (total across 5 files: 2,059 LOC), Ruff `C901`/`PLR0912`/`PLR0915` reduced to 0.

Tests added: none required for structural decomposition; updated `scripts/test/test_telemetry_contract.py` (`REVIEWED_DYNAMIC`).
Mutation-checked: yes — `scripts/mutation_check.py --allow-dirty degraded_defaults ops_contract` caught 19/19 mutations (12/12 `degraded_defaults`, 7/7 `ops_contract`), including both re-targeted mutations (`gateway_budget.py`, `gateway_telemetry.py`).
Defect kind and siblings checked: monolithic module combining registry, budget, telemetry, and provider concerns plus duplicated HTTP error-body parsing; grepped all `llm_gateway` imports and monkeypatches across `agentsmith/` and `scripts/`.
Reproduced before fixing: yes — Ruff baseline reported 13 `C901`/`PLR091x` findings; Pass 1 reproduced `S101` and `test_a_new_dynamic_attribute_site_is_reviewed`.
Performance measured: n/a — structural decomposition preserving runtime call graph.
Security gates: `ruff check .` passed (0 errors); `mypy --python-version 3.12` passed (0 issues/5 files); `test_bare_except_tree.py` passed; `test_https_only_egress.py` passed.
Compliance evidence: n/a — no compliance obligation or provider-evidence control changed.
Manual-only levers: `small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `docs-match-behaviour`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (unchanged `last_modified` timestamps preserved); `.agent-rfc/fixtures/trace_graph.json` rebuilt via `scripts/trace_graph.py`.
Levers reviewed: `small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `docs-match-behaviour`, `security-gates-in-ci`.

Gates run on the branch tree: 337/337 targeted pytest passed; `test_a_new_dynamic_attribute_site_is_reviewed` passed; `ruff check .` (0 errors); `mypy --python-version 3.12` (0 issues/5 files); `degraded_defaults` + `ops_contract` mutations (19/19 caught); `scripts/verify_system.py --check-kg` (passed); `scripts/trace_graph.py --check` (passed); `scripts/process_gate.py ci --base origin/main --head HEAD` (passed).

KG query: kg:a98d188fa971
