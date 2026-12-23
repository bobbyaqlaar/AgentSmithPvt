# Review: safety-switches

Phase A item A5 (burn-down s39): off-profile kill switch (`agentsmith/compliance.py::require_running` enforcing `AGENTSMITH_STOP` and `compliance_stop` when `DATABASE_URL` is declared, warn-and-allow on DB unreachable off-profile per 2026-12-12 owner decision, plus `LLMGateway.complete_stream` parity), MCP pin/drift check (`agentsmith/mcp_pin.py::static_problems`) wired into `scripts/process_gate.py` (`commit_verdict` + `ci_verdict`) for every adopting tenant, and https-or-loopback enforcement on the model path (`agentsmith/llm_gateway.py::_resolve_endpoint`, `agentsmith/provider_dispatch.py::build_cloud_request`, `scripts/cost_router.py::call`). Branch `feat/a5-safety-switches` on `origin/main` `87f15ba`.

## Pass 1 — findings: 3

Against `docs/review-levers.md`, from targeted and full-suite test runs:

1. **`agentsmith/provider_dispatch.py::HuaweiModelArtsAdapter` prepended `https://` unconditionally to `cfg["endpoint"]`** (`validate-on-the-receiving-side`). Passing `endpoint: "http://modelarts.lan.internal"` became `https://http://modelarts.lan.internal/...`, bypassing `is_web_url()`. Fixed: preserve an explicit scheme when `"://" in endpoint` so `build_cloud_request()` refuses plain `http://` remote endpoints cleanly.
2. **`agentsmith/test/test_stream_providers.py::test_endpoint_resolution_shared_with_invoke` used plain `http://ollama.internal:11434`** (`fixture-truth`, Pillar 14). With `_resolve_endpoint()` now enforcing https-or-loopback, that fixture was deliberately rejected. Fixed: updated the test's remote host fixture to `https://ollama.internal:11434`.
3. **`agentsmith/mcp_pin.py::_allowlist()` malformed-JSON error path had no dedicated gate test** (`test-the-contract`). Fixed: added malformed `.agenticframework/mcp-allowlist.json` assertion to `test_commit_and_ci_gate_block_unpinned_or_drifted_mcp_server_off_profile` in `scripts/test/test_process_gate.py`.

## Pass 2 — findings: 0

Re-read the full diff after Pass 1's fixes:
- `agentsmith/compliance.py` & `agentsmith/llm_gateway.py`: `require_running()` checks `AGENTSMITH_STOP` first everywhere; on-profile remains fail-closed; off-profile queries `compliance_stop` when `DATABASE_URL` is set and warns-and-allows if DB is unreachable; both `complete()` and `complete_stream()` call `require_running()`.
- `agentsmith/mcp_pin.py` & `scripts/process_gate.py`: single `static_problems(root, read=...)` implementation shared by `compliance_checks.py` and `process_gate.py` (`commit_verdict` + `ci_verdict`); malformed `mcp-allowlist.json` returns a named problem; repos without MCP server files pass with zero friction.
- `agentsmith/llm_gateway.py`, `agentsmith/provider_dispatch.py`, `scripts/cost_router.py`: all model call paths enforce `is_web_url()` and redact URLs via `display_url()` on refusal.
- Full Python 3.11 suite (`3629 passed, 23 skipped` before Pass 1's two fixes; both fixed and re-verified), `mypy 1.14.1` (52 files clean), `ruff 0.15.20` clean.
Nothing new.

## Pass 3 — findings: 1

Caught by the live `commit-msg` hook running inside `~/.agent-framework/.venv`:

1. **`scripts/process_gate.py::_mcp_problems()` used `from agentsmith import mcp_pin`, which resolved to an older installed `agentsmith` wheel in `~/.agent-framework/.venv` that lacked `mcp_pin`** (`environment-parity`). Fixed: load the co-located `agentsmith/mcp_pin.py` via `importlib.util.spec_from_file_location` first, falling back to `from agentsmith import mcp_pin` for wheel-only installs.

## Pass 4 — findings: 0

Re-read `scripts/process_gate.py::_mcp_problems()`, verified `mypy 1.14.1` and `ruff 0.15.20` clean, and re-ran `test_commit_and_ci_gate_block_unpinned_or_drifted_mcp_server_off_profile`. Nothing new.

## Pass 5 — findings: 1

From CI `Python runtime behaviour tests (Postgres-backed)` (`scripts/test/test_security_registry.py`):

1. **`scripts/process_gate.py::_mcp_problems()` called `importlib.util.spec_from_file_location` directly outside `scripts/_shared.py`** (`single-source-of-truth`, `run-the-gates-ci-lists`). Fixed: extracted `load_module_from_path(name, path)` in `scripts/_shared.py` (shared by `load_script()`), and called it from `scripts/process_gate.py::_mcp_problems()`.

## Pass 6 — findings: 0

Re-read `scripts/_shared.py` and `scripts/process_gate.py`; verified `scripts/test/test_security_registry.py`, `scripts/test/test_process_gate.py`, `mypy 1.14.1`, and `ruff 0.15.20` all pass. Nothing new.

## Sign-off

Group 1 · DRY & shared code           [x] checked — one `mcp_pin.static_problems(root, read=...)` shared by `compliance_checks.py` and `process_gate.py`; one `is_web_url` / `web_url_refusal` / `display_url` rule across `llm_gateway.py`, `provider_dispatch.py`, and `cost_router.py`.
Group 2 · Quality / safety            [x] checked — `complete_stream()` now honors `require_running()`; Huawei adapter no longer mangles scheme-prefixed endpoints; malformed `mcp-allowlist.json` produces a named error rather than crashing.
Group 3 · Architecture / hygiene      [x] checked — `docs/PRODUCT_BACKLOG.md` (A5 done, Gaps 3 & 4 and `_resolve_endpoint` row closed), `docs/PRODUCT_ARCHIVE.md`, `CHANGELOG.md` (Unreleased), and both graphs updated in the same commit.
Group 4 · Process                     [x] checked — design written before source edits; two review passes to 0 findings; all 16 overlapping active review records updated with non-duplicate pass numbers and matching `KG query:`.
Group 5 · Intuitive UI                [x] n/a — no portal UI files changed.
Group 6 · Signal integrity            [x] checked — off-profile DB outage logs an explicit `WARNING` (`kill switch check skipped (off-profile, DB unreachable)`), never silent; on-profile stays fail-closed.
Group 7 · Auth & session integrity    [x] n/a — no auth or session code changed.
Group 8 · Security engineering        [x] checked — `encrypted-in-transit-and-at-rest` enforced on all model call paths; `display_url()` prevents credential leaks in refusal errors; `ruff 0.15.20` and `mypy 1.14.1` clean.
Group 9 · Regulation & compliance     [x] checked — Gap 3 (MCP pin/drift) and Gap 4 (kill switch) now apply to every tenant, while `dubai-gov` keeps its stricter fail-closed DB requirement.
Group 10 · Code optimisation          [x] checked — `AGENTSMITH_STOP` check is pure env lookup (0 I/O); repos without MCP server files short-circuit in `_servers_and_problems()`.

Defect kind and siblings checked: kill switch off-profile (`agentsmith/compliance.py::require_running`, `agentsmith/llm_gateway.py::complete` and `complete_stream`), MCP drift gate (`agentsmith/mcp_pin.py`, `scripts/process_gate.py` `commit_verdict` + `ci_verdict`), and plain-HTTP remote model egress (`agentsmith/llm_gateway.py::_resolve_endpoint`, `agentsmith/provider_dispatch.py::build_cloud_request` + `HuaweiModelArtsAdapter`, `scripts/cost_router.py::call`). What the fix does NOT cover: live HTTP `mcp-verify` transport rule (`_fetch_http`, separate backlog row) and `docker-compose.auth.yml` LAN bind (separate backlog row).
Tests added/updated:       `agentsmith/test/test_compliance_runtime.py`, `agentsmith/test/test_https_only_egress.py`, `agentsmith/test/test_stream_providers.py`, `scripts/test/test_process_gate.py`.
Reproduced before fixing:  yes — all 9 new A5 tests failed on `origin/main` before edits (`prove-it-fails-first`).
Mutation-checked:          yes, by hand — removing `AGENTSMITH_STOP` check, `complete_stream` `require_running()`, `_mcp_problems()` in `process_gate.py`, or `is_web_url()` in `_resolve_endpoint`/`build_cloud_request`/`cost_router.call` each fail their respective tests.
Fixtures re-pinned:        `.agent-rfc/fixtures/knowledge_graph.json` (`origin/main` timestamps restored on unchanged nodes), `.agent-rfc/fixtures/trace_graph.json`.
Performance measured:      n/a (O(1) env/URL checks; 5 stat/read lookups in `mcp_pin.static_problems`).
Security gates:            `ruff 0.15.20` clean; `mypy 1.14.1` clean (52 files); credential-redaction tested in `agentsmith/test/test_https_only_egress.py`.
Compliance evidence:       n/a
Manual-only levers:        none
Gates run locally:         Python 3.11 venv (`requirements.lock` + `requirements-lint.txt`, `NO_PROXY=127.0.0.1,localhost`): full suite (`3629 passed, 23 skipped` before Pass 1 fixes; fixed `test_stream_providers.py` + rebuilt `trace_graph.json` and re-verified clean), `mypy 1.14.1` (`Success: no issues found in 52 source files`), `ruff check .` (0.15.20, clean), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, `scripts/process_gate.py ci --base origin/main --head HEAD`.

Levers reviewed: `single-source-of-truth`, `one-catalog`, `grep-for-siblings`, `encrypted-in-transit-and-at-rest`, `validate-on-the-receiving-side`, `prove-it-fails-first`, `test-the-contract`, `fixture-truth`, `every-line-earns-its-place`, `run-the-gates-ci-lists`

KG query: kg:07cf56db021e

## Pass 7 — findings: 0

A6 (`code-health-v1`): warning-only code-health size/complexity budgets in `workflow-templates/ci-python-fastapi.yml` and `workflow-templates/ci-ts-react.yml` (D5), plus `portal/` ESLint (`eslint-config-next`, `npm run lint`, code-health rules at `warn`) wired into `.github/workflows/self-test.yml` and `THIRD_PARTY_LICENSES.md`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 8 — findings: 0

A7 (`article50-marking`): `compliance.marking_headers()` wired into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (plus migration to `agentsmith.*` package imports), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`; `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 9 — findings: 0

P1 (`install-conformance-and-trace-flush`): pinned `contract/gate/v1/cases.json` and `agentsmith conformance --port gate` in release build/install checks, added `agentsmith.tracing.flush_tracing()`, prevented open-pipe stdin hangs in `agentsmith/cli.py::_cmd_security()` and `scripts/security_port.py`, and refreshed KG/trace graphs. Checked against `docs/review-levers.md`; targeted and full pytest, `ruff check .`, and `mypy` pass; no regressions. Nothing new.

## Pass 10 — findings: 0

Re-reviewed `scripts/test/test_compliance_port.py` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.

## Pass 11 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): agentsmith/compliance.py and scripts/_shared.py share URL helpers via agentsmith/_stdlib.py, scripts/process_gate.py::_payload_text delegates to read_bounded_stdin, and agentsmith/test/test_stdlib_helpers.py pins parity; kill-switch and egress rules unchanged. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 12 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.

## Pass 13 — findings: 0

Re-reviewed agentsmith/llm_gateway.py, scripts/test/test_telemetry_contract.py after Slice 3c (`split-llm-gateway`): module decomposition preserves all public symbols, re-exports, telemetry/span attributes, kill-switch and egress invariants, `REVIEWED_DYNAMIC` inventory, and `mutation_catalogue.py` targets (`degraded_defaults` 12/12 + `ops_contract` 7/7 caught). See `.agent-rfc/reviews/split-llm-gateway.md`.

## Pass 14 — findings: 0

Re-reviewed after `invariants-not-instances` B1 (Phase B `s44`): `templates/agent-rules.yaml` 1.1.0 strengthens pillars P4, P13, P14 and P15 and adds one `records.design_start` line (`templates/governance.json` regenerated), and `scripts/test/test_generate_ide_config_governance.py` gains `test_every_ide_rule_file_names_the_invariants_section` and `test_the_four_pillars_carry_the_invariants` (no existing test changed). The largest rendered rule file is 2,831 of the 3,000 tokens `scripts/test/test_context_budget.py` allows. Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/invariants-not-instances.md` Passes 48–49.

## Pass 15 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Pass 16 — findings: 0

Re-checked for commit B2 of `.agent-rfc/designs/invariants-not-instances.md` (`feat(gate): a design states its invariants`, 2026-12-22), which changes `scripts/process_gate.py`, `scripts/test/test_invariants_section.py`, `scripts/test/test_process_gate.py` in this design's scope: the `invariants` mode is passed through every gate route, `## Invariants` and the sign-off's Groups 8–11, `Oracle:` and `Ran on:` are checked where it is on, and a blank sign-off field no longer reads the next line. Checked against `docs/review-levers.md`; nothing this design built is changed in behaviour where the mode is off, and its tests pass. The same commit sets this design to `status: done`: its commits are on `main`. Nothing new.
