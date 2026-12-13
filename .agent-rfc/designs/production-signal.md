---
status: active
scope:
  - agentsmith/llm_gateway.py
  - agentsmith/trace_redactor.py
  - agentsmith/tracing.py
  - agentsmith/otlp.py
  - agentsmith/ops_contract.py
  - agentsmith/test/**
  - scripts/shadow-eval.py
  - scripts/test/**
  - contract/telemetry/v1/attributes.json
  - contract/ops/v1/**
  - portal/instrumentation.node.ts
  - portal/package.json
  - portal/package-lock.json
  - portal/db/schema.sql
  - portal/lib/opsIngest.ts
  - portal/lib/runStatus.ts
  - portal/lib/wireContract.ts
  - portal/lib/promotions.ts
  - portal/app/ops/apps/[id]/page.tsx
  - portal/test/**
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/UserManual.md
  - CHANGELOG.md
  - THIRD_PARTY_LICENSES.md
---
# Production signal: redacted LLM span payloads, span & Ops environment, and Phoenix export fixes (Phase A, A3)

## Problem

Phase A item A3 (burn-down row `s37`) closes four Stage 2 findings (`docs/PRODUCT_BACKLOG.md` › Stage 2):

1. **`S2-1` (shadow evals and suggested promotions cannot judge production traces).** `agentsmith/llm_gateway.py` writes tokens, model, and cost onto LLM spans, but never writes `input.value` or `output.value`. Meanwhile `agentsmith/trace_redactor.py`'s production profile truncates every string attribute (including `input.value`/`output.value`) to 50 characters, leaving nothing judgeable for `scripts/shadow-eval.py` or `portal/lib/promotions.ts`.
2. **`S2-22` (`environment` on the Resource only, not on the span).** `contract/telemetry/v1/attributes.json` catalogues `environment` on the Resource only, while `scripts/shadow-eval.py` selects spans by span-level `environment` and `portal/lib/promotions.ts` is held to the catalogue by `portal/test/telemetryContract.test.ts`.
3. **`S2-21` (Ops wire and Recent runs table carry no `environment`).** `contract/ops/v1` (`RunMessage`) and `portal/app/ops/apps/[id]/page.tsx`'s Recent runs table carry no `environment`, so staging runs and production runs for the same app look identical.
4. **`S2-11` (Phoenix export errors).**
   - `portal/instrumentation.node.ts` uses `@opentelemetry/exporter-trace-otlp-http` (`Content-Type: application/json`), which Arize Phoenix's `/v1/traces` rejects with HTTP 415 `"Unsupported Media Type"` (Phoenix accepts OTLP/HTTP protobuf only).
   - `agentsmith/otlp.py` resolves `signal="metrics"` from `AGENT_PHOENIX_ENDPOINT`, `read_phoenix_endpoint()`, and `/v1/traces`-suffixed `OTEL_EXPORTER_OTLP_ENDPOINT` values, causing `agentsmith/tracing.py`'s `configure_telemetry()` to POST `/v1/metrics` to Phoenix, which answers HTTP 405 in every worker log (Phoenix takes traces only).

## Approach

1. **`S2-1` — Redacted `input.value` / `output.value` on LLM spans (Pillar 3 content policy).**
   - In `agentsmith/trace_redactor.py`:
     - Introduce `PRODUCTION_PAYLOAD_CHARS = 1000` (default bounded ceiling for scrubbed `_PAYLOAD_ATTRIBUTES` in production, configurable via `security.production_payload_chars` / `TRACE_PRODUCTION_PAYLOAD_CHARS`, clamped to `[50, 4000]`). Non-payload string attributes in production remain capped at 50 characters; `_UNTRUNCATED_ATTRIBUTES` (`prompt.system.sha256`) remains untruncated; encrypted `HITLBlobStore` backup still triggers for `_PAYLOAD_ATTRIBUTES` > 50 characters so compliance retention is unchanged.
     - Export a single shared `scrub_payload(text: str, *, profile: Optional[str] = None) -> str` helper using `TraceRedactor`'s pattern library: full in `development` (capped at 4000 chars), hashed PII/secret scrubbing `[REDACTED:<hash8>]` in `staging` (capped at 4000 chars), flat `[REDACTED]` PII/secret scrubbing bounded to `production_payload_chars` in `production`.
   - In `agentsmith/llm_gateway.py`:
     - Extract non-system message text (`_span_input_text(messages)`) — system prompts never reach a span (`prompt.system.sha256` contract).
     - Pass `output_text` from both `complete()` and `complete_stream()` into `_record_span_attributes()` / `_stamp_llm_span()`.
     - Stamp `input.value` and `output.value` through `scrub_payload()` (defense-in-depth even when a caller uses a custom TracerProvider without `TraceRedactor`).
   - Update `scripts/shadow-eval.py` docstring to reflect that production gateway spans now carry judgeable redacted payloads.

2. **`S2-22` — Span-level `environment` in telemetry contract, emitters, and portal.**
   - Add an optional span-level `environment` entry (`values: ["development", "staging", "production"]`, `since: "4.1.1"`) to `contract/telemetry/v1/attributes.json`.
   - Stamp `environment` = `get_environment()` in `agentsmith/tracing.py` (`AgentIdentityProcessor.on_start`) and in `agentsmith/llm_gateway.py` (`_stamp_llm_span`).
   - In `portal/lib/promotions.ts`: read `environment` from `ann.metadata?.environment`, falling back to `attrs["environment"]` on the span (validated against the catalogue by `portal/test/telemetryContract.test.ts`).

3. **`S2-21` — `environment` on the Ops wire (`RunMessage`), schema, storage, wire contract, and Recent runs table.**
   - `agentsmith/ops_contract.py`: add `RUN_ENVIRONMENTS = ("development", "staging", "production")`, `RunEnvironment`, and `environment: Optional[RunEnvironment] = None` on `RunMessage`.
   - `agentsmith/llm_gateway.py`: pass `environment=get_environment()` in `_report_run_status()`.
   - `contract/ops/v1/`: regenerate `message.schema.json` from `ops_contract.MESSAGE`, update `fixture.json`, `cases.json` (valid + invalid environment cases), and `protocol.md`.
   - `portal/db/schema.sql`: add nullable `environment TEXT` column to `agent_runs` + idempotent `ALTER TABLE agent_runs ADD COLUMN IF NOT EXISTS environment TEXT;`.
   - `portal/lib/opsIngest.ts` & `portal/lib/runStatus.ts`: validate optional `environment` against `RUN_ENVIRONMENTS` (400 on unknown value), persist with `COALESCE(EXCLUDED.environment, agent_runs.environment)`, return `environment` and `frameworkVersion` in `listRecentRuns()`.
   - `portal/lib/wireContract.ts`: add `"environment"` to `WireField` with `EMITS_SINCE.environment = "4.1.1"`.
   - `portal/app/ops/apps/[id]/page.tsx`: add an **Environment** column to the Recent runs table using `<Badge>` (matching Suggested promotions) and `explainAbsent(run.frameworkVersion, "environment")` when `null` so pre-4.1.1 runs are distinguished from missing reports.

4. **`S2-11` — Portal protobuf trace exporter + no worker metrics POST to Phoenix.**
   - `portal/package.json` & `portal/instrumentation.node.ts`: replace `@opentelemetry/exporter-trace-otlp-http` with `@opentelemetry/exporter-trace-otlp-proto` (`application/x-protobuf` over HTTP, accepted by both Phoenix and standard OTLP collectors).
   - `agentsmith/otlp.py`: for `signal != "traces"`, do not fall back to `AGENT_PHOENIX_ENDPOINT`, `read_phoenix_endpoint()`, or an `OTEL_EXPORTER_OTLP_ENDPOINT` that explicitly names `/v1/traces` (Phoenix is traces-only). Standard OTLP collector base URLs (`OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318`) and explicit `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` continue to export metrics unchanged. `agentsmith/tracing.py` `configure_telemetry()` still installs a real SDK `MeterProvider` when `metric_exporter()` returns `None`.

5. **Docs & backlog.** Update `CHANGELOG.md` (Unreleased + Wire Contract table for `4.1.1`), `docs/PRODUCT_BACKLOG.md` (close `S2-1`, `S2-11`, `S2-21`, `S2-22`, update Phase A A3 status), and `docs/PRODUCT_ARCHIVE.md` (record fixed Stage 2 findings).

## Pillars

- P1 applies — this design (`.agent-rfc/designs/production-signal.md`), written before any source edit; Phase A item A3 (`s37`). Review record at `.agent-rfc/reviews/production-signal.md`.
- P2 applies — reuses `agentsmith/trace_redactor.py` (`TraceRedactor._scrub`, `HITLBlobStore`), `agentsmith/tracing.py` (`_serialise_payload`, `AgentIdentityProcessor`), `agentsmith/environment.py` (`get_environment`), `portal/lib/wireContract.ts` (`explainAbsent`), and `portal/components/Badge.tsx`. Adds one direct official OpenTelemetry package (`@opentelemetry/exporter-trace-otlp-proto`) replacing `@opentelemetry/exporter-trace-otlp-http` in `portal/package.json`.
- P3 applies — LLM spans in `agentsmith/llm_gateway.py` carry `environment`, `input.value`, and `output.value` obeying the dev/staging/production content policy (`agentsmith/trace_redactor.py`); `agentsmith/tracing.py` stamps `environment` on all spans; `portal/instrumentation.node.ts` exports protobuf OTLP traces.
- P4 applies — unit and contract tests in `agentsmith/test/test_gateway_span_usage.py`, `agentsmith/test/test_trace_redactor.py`, `agentsmith/test/test_otlp_endpoint.py`, `scripts/test/test_ops_contract.py`, `scripts/test/test_telemetry_contract.py`, `scripts/test/test_shadow_eval.py`, `portal/test/tracing.test.ts`, `portal/test/opsContract.test.ts`, `portal/test/wireContract.test.ts`, `portal/test/promotions.test.ts`, `portal/test/telemetryContract.test.ts`, and `portal/test/opsIngestDb.test.ts`.
- P7 applies — Python uses Pydantic V2 (`agentsmith/ops_contract.py`), async-safe gateway paths, ruff 0.15.20-clean; TypeScript uses strict types with no `any` (`npx tsc --noEmit`).
- P8 applies — `contract/telemetry/v1/attributes.json` adds span-level `environment` (optional, `since: "4.1.1"`); `contract/ops/v1/` adds optional `environment` on `RunMessage`; `agentsmith/otlp.py` stops sending `/v1/metrics` to traces-only Phoenix endpoints; `portal/instrumentation.node.ts` exports OTLP/HTTP protobuf.
- P9 n/a — no change to Temporal/Celery orchestration or checkpointers.
- P10 applies — `agentsmith/llm_gateway.py` remains the sole production call path; only span attributes and `RunMessage` metadata change.
- P11 applies — `input.value` and `output.value` are untrusted user/model text; system prompts are excluded, PII/secrets are scrubbed by `agentsmith/trace_redactor.py` in staging and production, and `portal/lib/opsIngest.ts` validates `environment` against an explicit allow-list (`RUN_ENVIRONMENTS`).
- P12 applies — no credentials added; secret patterns (`sk-ant-`, `sk-`, `Bearer`, cards, Emirates IDs, phones, emails) are stripped by `scrub_payload()` before span export in staging/production (`agentsmith/test/test_gateway_span_usage.py`, `agentsmith/test/test_trace_redactor.py`).
- P13 applies — no threshold lowered or guard weakened; non-payload production attributes remain capped at 50 chars, HITL encrypted blob stashing remains active above 50 chars, and invalid `environment` values are rejected with HTTP 400 (`contract/ops/v1/cases.json`).
- P14 applies — deliberate contract updates to `agentsmith/test/test_trace_redactor.py` (production payload ceiling), `agentsmith/test/test_otlp_endpoint.py` (traces-only Phoenix endpoints return `None` for metrics), `contract/ops/v1/message.schema.json`, `.agent-rfc/fixtures/knowledge_graph.json`, and `.agent-rfc/fixtures/trace_graph.json` are updated in the same commit.
- P15 applies — `portal/lib/wireContract.ts` and `portal/app/ops/apps/[id]/page.tsx` distinguish pre-4.1.1 runs (`not reported by AgentSmith <v>`) from missing values on 4.1.1+ runs (`not reported`); `portal/lib/promotions.ts` distinguishes `null` from a recorded environment.
- P16 applies — span attribute writes and run-status reporting remain fail-open (`agentsmith/llm_gateway.py`, `agentsmith/tracing.py`); a missing metrics collector degrades cleanly to an in-process `MeterProvider` without 405 spam (`agentsmith/otlp.py`, `agentsmith/tracing.py`).

## Deviations

none

## Dependencies

- Direct (portal): `@opentelemetry/exporter-trace-otlp-proto@^0.221.0` (replaces `@opentelemetry/exporter-trace-otlp-http@^0.221.0` in `portal/package.json`).
- Transitive (portal): none added (verified from `git diff portal/package-lock.json`: only `node_modules/@opentelemetry/exporter-trace-otlp-proto` replaces `node_modules/@opentelemetry/exporter-trace-otlp-http`; `@opentelemetry/otlp-exporter-base` and `@opentelemetry/otlp-transformer` were already present).
- Python: none.

## Levers

- `single-source-of-truth` / `no-copy-paste` — one `scrub_payload()` helper in `agentsmith/trace_redactor.py` shared by `llm_gateway.py` and `TraceRedactor`; `RUN_ENVIRONMENTS` pinned across `contract/ops/v1/message.schema.json`, `agentsmith/ops_contract.py`, and `portal/lib/opsIngest.ts`.
- `two-owners-two-cadences` / `ambiguous-signals` — `environment` on `RunMessage` is optional and versioned in `portal/lib/wireContract.ts` (`since: "4.1.1"`) and `CHANGELOG.md` Wire Contract table.
- `pin-unremovable-duplicates` — `portal/test/opsContract.test.ts` and `portal/test/telemetryContract.test.ts` parse the contract JSON files directly.
- `classify-and-minimise` — system prompts never reach `input.value`; production payloads are flat-redacted and bounded.
- `prove-it-fails-first` — tests for all four findings fail on `origin/main` before edits and pass after.
- `every-line-earns-its-place` / `delete-before-optimise` — remove unused `@opentelemetry/exporter-trace-otlp-http` when switching to `-proto`.
