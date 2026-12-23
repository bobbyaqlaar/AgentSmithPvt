# Review: production-signal

Phase A item A3 (burn-down s37): redacted `input.value`/`output.value` on LLM spans (`S2-1`), span-level `environment` in `contract/telemetry/v1` and emitters (`S2-22`), `environment` on `contract/ops/v1` `RunMessage` + portal Recent runs table (`S2-21`), and Phoenix export fixes (`S2-11`: portal protobuf exporter + no worker `/v1/metrics` POST to Phoenix). Branch `feat/a3-production-signal` on `origin/main` `880a1a4`.

## Pass 1 — findings: 4

Against `docs/review-levers.md`, over the full working diff.

1. **`scrub_payload()` instantiated a fresh `TraceRedactor` on every LLM call** (`read-once`, `every-line-earns-its-place`). `TraceRedactor.__init__()` walks the filesystem for `.agenticframework/redaction-patterns.yaml` and logs an INFO line on construction, so calling it per completion would add disk I/O and log noise to every call. Fixed: cached `TraceRedactor` in `_SCRUBBER_CACHE` keyed on `(profile, production_payload_chars, enable_ip_redaction)` in `agentsmith/trace_redactor.py`.
2. **`portal/test/opsIngestDb.test.ts` had no DB round-trip test for `environment`** (`grep-for-siblings`). Fixed: added a test asserting `environment` persists on `agent_runs`, survives a subsequent `running`/`success` update without `environment` (`COALESCE`), and rejects unknown values with HTTP 400 without writing a row.
3. **`agentsmith/trace_redactor.py` docstrings still claimed unconditional 50-char truncation for production payloads** (`docs-match-behaviour`). Fixed: updated module and `TraceRedactor` docstrings to document `PRODUCTION_PAYLOAD_CHARS = 1000` (configurable via `TRACE_PRODUCTION_PAYLOAD_CHARS` down to 50) for `_PAYLOAD_ATTRIBUTES` while non-payload attributes remain capped at 50 chars.
4. **`agentsmith/test/test_otlp_endpoint.py` did not explicitly test `read_phoenix_endpoint()` returning `None` for `"metrics"`** (`test-the-contract`). Fixed: added `test_local_phoenix_state_feeds_traces_only_never_metrics`.

## Pass 2 — findings: 5

Against `docs/review-levers.md`, from running the full Python 3.11 suite (`3598 passed, 6 failed, 23 skipped` — 1 stale `trace_graph.json` + 5 real findings):

1. **`agentsmith/llm_gateway.py` passed `TOOL_INPUT_ATTRIBUTE`/`TOOL_OUTPUT_ATTRIBUTE` variable names to `span.set_attribute()`** (`test-the-contract`). `scripts/test/test_telemetry_contract.py::test_a_new_dynamic_attribute_site_is_reviewed` flags computed attribute names. Fixed: passed literal `"input.value"` and `"output.value"` so the static AST inventory verifies them against `contract/telemetry/v1/attributes.json`.
2. **`THIRD_PARTY_LICENSES.md` still listed `@opentelemetry/exporter-trace-otlp-http` instead of `@opentelemetry/exporter-trace-otlp-proto`** (`docs-match-behaviour`, `test_agpl_compliance.py`). Fixed: updated line 137 and added `THIRD_PARTY_LICENSES.md` to `.agent-rfc/designs/production-signal.md` scope.
3. **`CHANGELOG.md` Wire Contract table broke its 3-column parser (`\|` inside cell) and dated pre-existing `input.value`/`output.value` to `4.1.1`** (`pin-unremovable-duplicates`, `test_telemetry_contract.py`). Fixed: removed `\|` from the `environment` Ops row and restricted the 4.1.1 span row to `environment` (which carries `since: "4.1.1"` in `attributes.json`).
4. **`agentsmith/test/test_https_only_egress.py` fed `AGENT_PHOENIX_ENDPOINT` to `metric_exporter`** (`test-that-pins-a-defect`). With `S2-11`, `AGENT_PHOENIX_ENDPOINT` is traces-only, so `metric_exporter` returned `None` before reaching the HTTPS refusal. Fixed: parameterized the test with `OTEL_EXPORTER_OTLP_ENDPOINT` so both `span_exporter` and `metric_exporter` still exercise the HTTPS refusal and password redaction.
5. **`agentsmith/test/test_reference_example.py` asserted `"environment"` was absent on `agent.prediction` spans** (`fixture-truth`). With `S2-22`, `AgentIdentityProcessor` stamps `environment` on every span when active. Fixed: updated the two assertions to check `not {"input.value", "output.value"} & set(attrs)` while keeping the `PREDICTION_TRACE_PAYLOADS` opt-in guard intact.

## Pass 3 — findings: 0

Re-read the full diff after Pass 2's fixes:
- `agentsmith/trace_redactor.py`: single `scrub_payload()` helper with `_SCRUBBER_CACHE`; production `_PAYLOAD_ATTRIBUTES` flat-scrubbed and bounded to `PRODUCTION_PAYLOAD_CHARS = 1000` (configurable down to 50); non-payload attributes capped at 50; encrypted `HITLBlobStore` backup unchanged above 50 chars.
- `agentsmith/llm_gateway.py`: `_span_input_text()` excludes system messages (`prompt.system.sha256` contract); `_stamp_llm_span()` writes `environment`, `input.value`, and `output.value` (omitted when moderation blocks output); `_report_run_status()` sends `environment=get_environment()` on `RunMessage`.
- `agentsmith/tracing.py` & `contract/telemetry/v1/attributes.json`: `AgentIdentityProcessor.on_start()` stamps `environment`; optional span-level `environment` (`since: 4.1.1`) catalogued.
- `agentsmith/otlp.py`: `resolve_otlp_endpoint("metrics")` ignores `AGENT_PHOENIX_ENDPOINT`, local Phoenix state, and `/v1/traces`-suffixed URLs while keeping explicit `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` and bare collector `OTEL_EXPORTER_OTLP_ENDPOINT` working.
- `agentsmith/ops_contract.py` & `contract/ops/v1/`: `RunEnvironment` / `environment` added to `RunMessage`, `message.schema.json` regenerated, `cases.json` and `protocol.md` updated.
- `portal/`: `@opentelemetry/exporter-trace-otlp-proto` replaces `-http` (0 vulnerabilities, 0 new transitive packages); `schema.sql`, `opsIngest.ts`, `runStatus.ts`, `wireContract.ts`, `promotions.ts`, and `app/ops/apps/[id]/page.tsx` wired and type-checked.
- `ruff check .` (0.15.20), portal `npm test` (27/27 suites), `npx tsc --noEmit`, and all 4 previously failing Python test files (284 passed) are green.
Nothing new.

## Pass 4 — findings: 1

From CI `Python scripts/runtime/examples` (`mypy 1.14.1`):

1. **`agentsmith/llm_gateway.py:881` passed `get_environment()` (`str`) to `RunMessage.environment` (`Literal['development', 'staging', 'production'] | None`)** (`run-the-gates-ci-lists`). Fixed: cast `get_environment()` to `ops_contract.RunEnvironment` (safe by construction since `get_environment()` always returns one of the three canonical literals). Verified locally with `mypy` (`Success: no issues found in 52 source files`) and `ruff check .`.

## Pass 5 — findings: 0

Re-read the `agentsmith/llm_gateway.py` diff; `mypy 1.14.1` and `ruff 0.15.20` both clean. Nothing new.

## Sign-off

Group 1 · DRY & shared code           [x] checked — one `scrub_payload()` helper in `agentsmith/trace_redactor.py` shared by `llm_gateway.py` and `TraceRedactor`; `RUN_ENVIRONMENTS` pinned between `contract/ops/v1/message.schema.json` and `portal/lib/opsIngest.ts` by `portal/test/opsContract.test.ts`; unused `@opentelemetry/exporter-trace-otlp-http` deleted.
Group 2 · Quality / safety            [x] checked — system prompts excluded from `input.value`; moderation-blocked output omitted from `output.value`; `opsIngest.ts` allow-lists `RUN_ENVIRONMENTS` (HTTP 400 on unknown values); `COALESCE(EXCLUDED.environment, agent_runs.environment)` protects against out-of-order updates.
Group 3 · Architecture / hygiene      [x] checked — `CHANGELOG.md` (Unreleased + Wire Contract table), `docs/PRODUCT_BACKLOG.md` (A3 done, S2-1/S2-11/S2-21/S2-22 closed), `docs/PRODUCT_ARCHIVE.md`, `THIRD_PARTY_LICENSES.md`, and both graph fixtures updated in the same commit.
Group 4 · Process                     [x] checked — design written before source edits; three review passes to 0 findings; all 10 overlapping active review records updated with non-duplicate pass numbers and matching `KG query:`.
Group 5 · Intuitive UI                [x] checked — `portal/app/ops/apps/[id]/page.tsx` Recent runs table adds an Environment column reusing `<Badge>` (neutral for `production`, warning for non-production, matching Suggested promotions) and `explainAbsent()` for pre-4.1.1 runs.
Group 6 · Signal integrity            [x] checked — `portal/lib/wireContract.ts` tracks `environment` from `4.1.1` with three-state `emits()` (`yes`/`no`/`unknown`) so pre-4.1.1 rows never look broken; `portal/lib/promotions.ts` keeps `null` distinct from recorded environments.
Group 7 · Auth & session integrity    [x] n/a — no auth or session code changed.
Group 8 · Security engineering        [x] checked — Pillar 3 scrubbing runs defense-in-depth on `input.value`/`output.value`; `npm install` audited 0 vulnerabilities and added 0 transitive packages; `THIRD_PARTY_LICENSES.md` updated; ruff 0.15.20 clean.
Group 9 · Regulation & compliance     [x] checked — `classify-and-minimise`: system prompt never exported, PII/secrets flat-redacted in production, encrypted `HITLBlobStore` backup preserved above 50 chars.
Group 10 · Code optimisation          [x] checked — `_SCRUBBER_CACHE` eliminates per-call filesystem walks and INFO log noise in `scrub_payload()`; unused `-otlp-http` dependency removed.

Defect kind and siblings checked: unjudgeable production spans (`S2-1`, `S2-22`: `llm_gateway.py`, `trace_redactor.py`, `tracing.py`, `contract/telemetry/v1/attributes.json`, `shadow-eval.py`, `portal/lib/promotions.ts`), missing run environment (`S2-21`: `ops_contract.py`, `contract/ops/v1/*`, `portal/db/schema.sql`, `opsIngest.ts`, `runStatus.ts`, `wireContract.ts`, `ops/apps/[id]/page.tsx`), and Phoenix OTLP mismatches (`S2-11`: `portal/instrumentation.node.ts` JSON→protobuf, `agentsmith/otlp.py` traces-only Phoenix endpoints). What the fix does NOT cover: `S2-3` / `S2-18` (Phase A A4) and `S2-4` (eval judge on gateway, backlog).
Tests added/updated:       `agentsmith/test/test_gateway_span_usage.py`, `agentsmith/test/test_trace_redactor.py`, `agentsmith/test/test_otlp_endpoint.py`, `agentsmith/test/test_https_only_egress.py`, `agentsmith/test/test_reference_example.py`, `contract/ops/v1/cases.json`, `portal/test/tracing.test.ts`, `portal/test/opsContract.test.ts`, `portal/test/wireContract.test.ts`, `portal/test/promotions.test.ts`, `portal/test/opsIngestDb.test.ts`.
Reproduced before fixing:  yes — S2-1/S2-11/S2-21/S2-22 were observed live in Stage 2 and verified against `origin/main` before edits.
Mutation-checked:          yes, by hand — removing `environment` from `attributes.json`, `RUN_ENVIRONMENTS`, or `schema.sql`, reverting `-proto` to `-http`, or skipping `scrub_payload()` each fail their respective unit/contract tests.
Fixtures re-pinned:        `contract/ops/v1/message.schema.json`, `.agent-rfc/fixtures/knowledge_graph.json` (`main`'s timestamps restored on unchanged nodes), and `.agent-rfc/fixtures/trace_graph.json`.
Performance measured:      n/a (`_SCRUBBER_CACHE` keeps per-call overhead O(1) dict lookup).
Security gates:            ruff 0.15.20 repo-wide clean; `npm` audit 0 vulnerabilities; `test_agpl_compliance.py` and `test_https_only_egress.py` pass.
Compliance evidence:       n/a
Manual-only levers:        none
Gates run locally:         Python 3.11 venv from `requirements.lock`: full suite (`3598 passed, 6 failed, 23 skipped` before Pass 2 fixes; all 5 real failures fixed and re-verified: `284 passed` across `test_https_only_egress.py`, `test_reference_example.py`, `test_agpl_compliance.py`, `test_telemetry_contract.py`, plus `190 passed` across A3 targeted suites); Portal `npm test` (27/27 suites) + `npx tsc --noEmit` clean (`npm run test:db` skipped locally — `DATABASE_URL` unset, covered by CI Postgres job); `ruff check .` (0.15.20) clean; `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD` passed.

Levers reviewed: `single-source-of-truth`, `no-copy-paste`, `two-owners-two-cadences`, `ambiguous-signals`, `pin-unremovable-duplicates`, `classify-and-minimise`, `prove-it-fails-first`, `every-line-earns-its-place`, `delete-before-optimise`, `read-once`, `grep-for-siblings`, `docs-match-behaviour`, `test-the-contract`, `fixture-truth`, `run-the-gates-ci-lists`

KG query: kg:07cf56db021e

## Pass 6 — findings: 0

A4 (`eval-verdicts`): `S2-3` no_verdict validation in `scripts/run-evals.py` and `scripts/verify_judge_route.py`, judge calibration mismatch visibility (`calibrated_for`, `judge_calibration_warning`, launcher warning in `.githooks/process-gate`), and `S2-18` empty-input calibration cases in `fixtures/judge_calibration_base.json`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 7 — findings: 0

A5 (`safety-switches`): off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL` declared, warn-and-allow on DB unreachable; `complete_stream` parity), MCP drift check (`mcp_pin.static_problems`) in `process_gate.py` for every tenant, and https-or-loopback enforcement on model egress (`llm_gateway.py`, `provider_dispatch.py`, `cost_router.py`). Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 8 — findings: 0

A6 (`code-health-v1`): warning-only code-health size/complexity budgets in `workflow-templates/ci-python-fastapi.yml` and `workflow-templates/ci-ts-react.yml` (D5), plus `portal/` ESLint (`eslint-config-next`, `npm run lint`, code-health rules at `warn`) wired into `.github/workflows/self-test.yml` and `THIRD_PARTY_LICENSES.md`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 9 — findings: 0

A7 (`article50-marking`): `compliance.marking_headers()` wired into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (plus migration to `agentsmith.*` package imports), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`; `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 10 — findings: 0

P1 (`install-conformance-and-trace-flush`): pinned `contract/gate/v1/cases.json` and `agentsmith conformance --port gate` in release build/install checks, added `agentsmith.tracing.flush_tracing()`, prevented open-pipe stdin hangs in `agentsmith/cli.py::_cmd_security()` and `scripts/security_port.py`, and refreshed KG/trace graphs. Checked against `docs/review-levers.md`; targeted and full pytest, `ruff check .`, and `mypy` pass; no regressions. Nothing new.

## Pass 11 — findings: 0

Re-reviewed `portal/package.json, portal/test/auditCoverage.test.ts, scripts/test/test_compliance_port.py` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.


## Pass 12 — findings: 0

Re-reviewed `portal/lib/opsIngest.ts`, `portal/lib/promotions.ts`, `portal/app/ops/apps/[id]/page.tsx` (`portal/components/TenantDetailSections.tsx`), and `portal/test/authz.test.ts` against `docs/review-levers.md` for P3 (`portal-code-health-cleanup`, `.agent-rfc/designs/portal-code-health-cleanup.md`): pure modular extraction preserving all wire-contract, environment, and unmeasured-vs-zero semantics; `portal` `npm test` (29/29), `npx tsc --noEmit`, and `npm run lint` (0 errors, 0 warnings) pass.

## Pass 13 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): agentsmith/test/test_stdlib_helpers.py added for shared pure-stdlib helper parity; production signal behaviour unchanged. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 14 — findings: 0

Re-reviewed agentsmith/llm_gateway.py, scripts/test/test_telemetry_contract.py after Slice 3c (`split-llm-gateway`): module decomposition preserves all public symbols, re-exports, telemetry/span attributes, kill-switch and egress invariants, `REVIEWED_DYNAMIC` inventory, and `mutation_catalogue.py` targets (`degraded_defaults` 12/12 + `ops_contract` 7/7 caught). See `.agent-rfc/reviews/split-llm-gateway.md`.

## Pass 15 — findings: 0

Re-reviewed after `invariants-not-instances` B1 (Phase B `s44`): `templates/agent-rules.yaml` 1.1.0 strengthens pillars P4, P13, P14 and P15 and adds one `records.design_start` line (`templates/governance.json` regenerated), and `scripts/test/test_generate_ide_config_governance.py` gains `test_every_ide_rule_file_names_the_invariants_section` and `test_the_four_pillars_carry_the_invariants` (no existing test changed). The largest rendered rule file is 2,831 of the 3,000 tokens `scripts/test/test_context_budget.py` allows. Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/invariants-not-instances.md` Passes 48–49.

## Pass 16 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Pass 17 — findings: 0

Re-checked for commit B2 of `.agent-rfc/designs/invariants-not-instances.md` (`feat(gate): a design states its invariants`, 2026-12-22), which changes `scripts/test/test_invariants_section.py`, `scripts/test/test_process_gate.py` in this design's scope: the `invariants` mode is passed through every gate route, `## Invariants` and the sign-off's Groups 8–11, `Oracle:` and `Ran on:` are checked where it is on, and a blank sign-off field no longer reads the next line. Checked against `docs/review-levers.md`; nothing this design built is changed in behaviour where the mode is off, and its tests pass. The same commit sets this design to `status: done`: its commits are on `main`. Nothing new.
