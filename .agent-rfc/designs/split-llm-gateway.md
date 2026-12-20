---
status: active
scope:
  - agentsmith/llm_gateway.py
  - agentsmith/gateway_registry.py
  - agentsmith/gateway_budget.py
  - agentsmith/gateway_telemetry.py
  - agentsmith/gateway_provider.py
  - agentsmith/test/test_framework_version.py
  - scripts/mutation_catalogue.py
  - scripts/test/test_telemetry_contract.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Split `agentsmith/llm_gateway.py` into Cohesive Sibling Modules (Phase B, Slice 3c — 4.2.0)

## Problem

`agentsmith/llm_gateway.py` is 2,332 lines because model-registry loading/flattening, budget ledger backends (memory/Redis/Postgres), OTel span/metric/run-status telemetry, provider endpoint/retry/invocation logic, and the `LLMGateway` orchestration class all sit in one file. It carries 13 Ruff complexity findings (`C901`, `PLR0912`, `PLR0913`, `PLR0915`) across `_span_input_text`, `_report_run_status`, `_record_span_attributes`, `_emit_call_metrics`, `_stamp_llm_span`, `complete_stream`, and `complete`.

## Approach

Decompose `agentsmith/llm_gateway.py` into four acyclic, single-responsibility sibling modules under `agentsmith/`, while keeping `agentsmith/llm_gateway.py` as the thin facade and entrypoint owning `CompletionResult`, `_CachedCompletion`, `LLMGateway`, and all existing re-exports:

1. **`agentsmith/gateway_registry.py`** — `_FRAMEWORK_MODELS_YAML`, `_load_yaml`, `_active_profile_name`, `_roles_from_doc`, `degrade_chain`, `load_model_registry`.
2. **`agentsmith/gateway_budget.py`** — `_current_period`, `_resolve_period` (honoring `monkeypatch.setattr(llm_gateway, "_current_period", ...)`), `BudgetStatus`, `BudgetExceededError`, `_BudgetBackend`, `_MemoryBudgetBackend`, `_RedisBudgetBackend`, `_BUDGET_DDL`, `_PostgresBudgetBackend`, `_make_budget_backend`.
3. **`agentsmith/gateway_telemetry.py`** — `SpanCallInfo`, `_extract_message_text`, `_span_input_text`, `record_guardrail_attributes`, `emit_call_metrics`, `stamp_llm_span`, `record_span_attributes`, `report_run_status`.
4. **`agentsmith/gateway_provider.py`** — `coerce_messages`, `retry_reason`, `is_retryable_provider_error`, `on_retry`, `lookup_api_key`, `resolve_endpoint`, `unset_key_envs`, `extract_error_message` (shared between streaming and non-streaming HTTP error parsing), `invoke_provider`.
5. **`agentsmith/llm_gateway.py` facade (~650 LOC)** — Re-exports all public and previously imported private symbols (`CompletionResult`, `CACHE_SCHEMA_VERSION`, `LEGACY_ROW_VERSION`, `_CachedCompletion`, `BudgetExceededError`, `BudgetStatus`, `_BudgetBackend`, `_MemoryBudgetBackend`, `_RedisBudgetBackend`, `_PostgresBudgetBackend`, `_BUDGET_DDL`, `_current_period`, `_make_budget_backend`, `_FRAMEWORK_MODELS_YAML`, `_load_yaml`, `_active_profile_name`, `_roles_from_doc`, `degrade_chain`, `load_model_registry`, `_span_input_text`, and all `agentsmith.moderation` re-exports). Decomposes `complete_stream()` and `complete()` into focused private helpers on `LLMGateway` (`_prepare_prompt_and_guardrails`, `_reserve_budget_and_tokens`, `_release_reservation`, `_new_run_id`, `_stream_sse_response`, `_attempt_degrade_chain`, `_reconcile_cost_and_tokens`, `_moderate_and_record`) so `agentsmith/llm_gateway.py` has **0** Ruff `C901`/`PLR091x` findings.
6. **Re-target `scripts/mutation_catalogue.py`:**
   - Move `"the per-worker spend cap stops announcing itself"` (`degraded_defaults`) target to `agentsmith/gateway_budget.py`.
   - Move `"the gateway keeps the shared-token route when it holds an Ops token"` (`ops_contract`) target to `agentsmith/gateway_telemetry.py`.
7. **Update `docs/DESIGN.md`, `CHANGELOG.md`, and graph fixtures:**
   - List all four new `agentsmith/gateway_*.py` modules in `docs/DESIGN.md`'s directory tree (`test_design_tree_drift.py`) and module table.
   - Ensure every `except ...: pass` in moved code carries `# fail-open: <reason>` (`test_bare_except_tree.py`).
   - Rebuild `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` `last_modified` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` after writing design and review records.

## Pillars

- P1 applies — `.agent-rfc/designs/split-llm-gateway.md` specifies the module split, re-exports, monkeypatch compatibility, and mutation re-targets before any gated file is edited.
- P2 applies — Ponytail 5-step analysis: (1) follows the `scripts/gate_*.py` and `scripts/mutation_catalogue.py` split pattern from Slices 3a/3b; (2) pure Python stdlib + existing runtime deps only, zero new third-party dependencies; (3) four acyclic cohesive sibling modules plus one thin facade; (4) preserves all public symbols, private test-imported symbols, monkeypatch targets (`_current_period`, `load_model_registry`, `apply_output_moderation`, `LLMGateway`), telemetry attributes, kill-switch ordering, and https-or-loopback egress enforcement; (5) verified via KG impact and traceability graph checks.
- P3 applies — all OpenTelemetry span names, attributes (`tenant.id`, `environment`, `llm.model_name`, `llm.gateway.*`, `gen_ai.*`, `llm.usage.*`, `workflow.id`, `input.value`, `output.value`), metrics, and fail-open semantics move verbatim into `agentsmith/gateway_telemetry.py` and remain wired through `LLMGateway`.
- P4 applies — verified by full `pytest` (after `git add` so tracked-file sweeps cover the new modules), `ruff check .`, `ruff check --select C901,PLR091x agentsmith/llm_gateway.py`, `mypy --python-version 3.12`, `scripts/mutation_check.py --suite degraded_defaults` and `--suite ops_contract`, `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD`.
- P5 n/a — no operational history log format changes.
- P6 n/a — no user-facing wording or CLI message changes; all log/error strings move verbatim.
- P7 applies — Python 3.11+ typed signatures with Pydantic V2 (`_CachedCompletion`) and async-safe `complete()` / `complete_stream()` / `invoke_provider()`.
- P8 applies — no OTLP wire attribute names, instruments, or `contract/telemetry/v1` schema changes; `gateway_telemetry.py` preserves the exact attribute set.
- P9 n/a — no multi-agent workflow or Temporal/Celery orchestration changes.
- P10 applies — `agentsmith/llm_gateway.py` remains the sole production LLM routing facade; `degrade_chain` and `load_model_registry` move to `gateway_registry.py` and are re-exported unchanged.
- P11 applies — prompt guard (`apply_prompt_guard`), input PII guardrail (`scrub_messages`), output moderation (`apply_output_moderation`), compliance kill switch (`compliance.require_running`), compliance guard/output, and https-or-loopback egress validation (`compliance.is_web_url`) are all preserved in the exact same execution order.
- P12 applies — no credentials or secrets added, logged, or changed; `lookup_api_key` and `unset_key_envs` preserve per-role `api_key_env` resolution unchanged.
- P13 applies — `scripts/mutation_catalogue.py` entries for `degraded_defaults` and `ops_contract` are re-targeted to `gateway_budget.py` and `gateway_telemetry.py` with zero mutations removed or weakened, verified 100% caught.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are regenerated and committed with the change.
- P15 applies — `input_tokens=None`/`output_tokens=None` vs `0`, `cost_estimated`, `llm.usage.reported`, `outcome="blocked"`, and unreadable-row vs cache-miss vs store-error distinctions are preserved verbatim.
- P16 applies — reservation release (`_release_reservation`), streaming fallback to `complete()` on provider exhaustion, degrade-chain walk on exhaustion, fail-open telemetry/run-status reporting, and moderation-after-recording ordering are preserved verbatim.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `small-verified-slices` — Slice 3c decomposes only `agentsmith/llm_gateway.py`, leaving `agentsmith/cli.py` for Slice 3d.
- `no-redundant-artifacts` — each moved helper lives in one sibling module and is re-exported cleanly from `llm_gateway.py`; shared `extract_error_message` removes the duplicated HTTP error parsing block between streaming and non-streaming paths.
- `single-source-of-truth` — registry, budget, telemetry, and provider helpers each have one owning module.
- `gate-integrity` — `degraded_defaults` and `ops_contract` mutation entries are re-targeted (never weakened or dropped) and verified caught.
- `every-line-earns-its-place` — eliminates all 13 Ruff `C901`/`PLR091x` findings in `agentsmith/llm_gateway.py`.
