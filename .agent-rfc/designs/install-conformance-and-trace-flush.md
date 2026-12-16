---
status: active
scope:
  - scripts/build_release_assets.sh
  - scripts/check_release_install.sh
  - scripts/test/test_fresh_install.py
  - scripts/test/test_release_artifact_contract.py
  - agentsmith/tracing.py
  - agentsmith/test/test_tracing.py
  - agentsmith/cli.py
  - scripts/security_port.py
  - scripts/test/test_security_port_agentic.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Install Conformance, Trace Flush, and Security Open-Pipe Fix (P1, 4.1.2)

## Problem

Three launch demo gaps (owner decision D7, targeting `4.1.2` before `s26` / launch post):

1. **Release install `contract/` & `conformance` verification:** `install-ai-stack.sh` copies `contract/` into `~/.agent-framework/contract/`, and `scripts/build_release_assets.sh` archives tracked files via `git archive`, but neither `scripts/build_release_assets.sh` nor `scripts/check_release_install.sh` nor `scripts/test/test_fresh_install.py` / `scripts/test/test_release_artifact_contract.py` pins `contract/` or exercises `agentsmith conformance --port gate` on a fresh release install without `AGENTSMITH_DIR`.
2. **Short-lived script trace flush:** `agentsmith/tracing.py::configure_tracing()` wires a `BatchSpanProcessor` onto the global `TracerProvider`, so short-lived scripts can exit before buffered spans are exported to Phoenix. No public `flush_tracing()` helper exists to flush the active provider safely.
3. **Open-pipe stdin hang on security checks:** `scripts/security_port.py` reads `sys.stdin.read()` whenever stdin is not a TTY, blocking indefinitely if a scripted caller leaves stdin as an open pipe without EOF; `agentsmith/cli.py::_cmd_security()` passes `input="{}"` even when no payload was supplied instead of `stdin=subprocess.DEVNULL`, and `_stdin_request()` assumes `sys.stdin.fileno()` always succeeds.

## Approach

1. **Pin `contract/` and gate conformance in release checks:**
   - Add `contract/gate/v1/cases.json` to the required-entry check in `scripts/build_release_assets.sh` and `scripts/test/test_release_artifact_contract.py`.
   - Assert `$HOME/.agent-framework/contract/gate/v1/cases.json` exists and run `agentsmith conformance --port gate --provider "agentsmith gate"` in `scripts/check_release_install.sh` (with `AGENTSMITH_DIR` unset).
   - Pin installer `contract/` copy, archive verification, and release-check conformance assertion in `scripts/test/test_fresh_install.py`.
2. **Export `flush_tracing(timeout_millis: int = 5000) -> bool` in `agentsmith/tracing.py`:**
   - Delegate safely to `opentelemetry.trace.get_tracer_provider().force_flush(timeout_millis)` when the active provider exposes a callable `force_flush`.
   - Fail open returning `False` when OpenTelemetry is absent, when the provider is a proxy/non-flushable provider, or when `force_flush` raises.
   - Document `flush_tracing()` in `configure_tracing()`'s docstring for short-lived scripts.
   - Test real flushable `TracerProvider`, proxy/non-flushable provider, and raising `force_flush` in `agentsmith/test/test_tracing.py`.
3. **Eliminate open-pipe stdin hang for `agentsmith security check` and `scripts/security_port.py`:**
   - In `agentsmith/cli.py::_cmd_security()`, pass `stdin=sp.DEVNULL` to `scripts/security_port.py` when no stdin payload or flag-built JSON body is present (keep `input=request` when a payload is present).
   - In `agentsmith/cli.py::_stdin_request()`, guard `sys.stdin.fileno()` against `io.UnsupportedOperation`/`OSError` for non-fd streams.
   - In `scripts/security_port.py::main()`, reuse `agentsmith.cli._stdin_request()` (with `sys.stdin.read()` fallback only if `agentsmith.cli` is unavailable) so direct `security_port.py` invocations never block forever on an open pipe.
   - Add open-pipe regression tests in `scripts/test/test_security_port_agentic.py` covering both `agentsmith security check` and direct `scripts/security_port.py check`.
4. **Changelog & governance:**
   - Record all three fixes under `## [Unreleased]` in `CHANGELOG.md`.
   - Update `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and rebuild `.agent-rfc/fixtures/trace_graph.json`.

## Pillars

- P1 applies — `.agent-rfc/designs/install-conformance-and-trace-flush.md` specifies the three P1 fixes and test plan before editing any gated file.
- P2 applies — no new dependency or file is added; `scripts/security_port.py` reuses `agentsmith/cli.py::_stdin_request()` rather than duplicating a pipe reader, and `agentsmith/tracing.py::flush_tracing()` uses the already-optional `opentelemetry.trace` API.
- P3 applies — `agentsmith/tracing.py::flush_tracing()` lets short-lived scripts flush `BatchSpanProcessor` spans to `$AGENT_PHOENIX_ENDPOINT/v1/traces` before exit without changing span attributes or raising into business code; verified by `agentsmith/test/test_tracing.py`.
- P4 applies — prove-it-fails-first regression tests added in `agentsmith/test/test_tracing.py`, `scripts/test/test_security_port_agentic.py`, `scripts/test/test_fresh_install.py`, and `scripts/test/test_release_artifact_contract.py`; full `pytest`, `mypy`, and `ruff check .` run before sign-off.
- P7 applies — Python/FastAPI stack rules respected: typed signatures (`timeout_millis: int = 5000 -> bool`), no blocking infinite waits on open pipes, and no `any` / unvalidated input introduced.
- P8 n/a — no OTLP wire attribute, instrument, or `contract/telemetry/v1` schema changes; `flush_tracing()` flushes the configured provider over the existing OTLP exporter.
- P9 n/a — no multi-agent workflow or Temporal/Celery orchestration changes.
- P10 n/a — no LLM routing, cost router, or `agentsmith/llm_gateway.py` changes.
- P11 n/a — no untrusted-document parsing or `agentsmith/prompt_guard.py` changes; stdin payloads continue to be validated by Pydantic models in `scripts/security_port.py`.
- P12 n/a — no secrets, credentials, or environment-key handling added or modified.
- P13 applies — `scripts/build_release_assets.sh`, `scripts/check_release_install.sh`, and `scripts/test/test_fresh_install.py` strengthen release gate checks rather than weakening thresholds; verified by `scripts/process_gate.py ci --base origin/main --head HEAD`.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` gains the P1 RFC nodes while preserving `origin/main` timestamps on unchanged nodes (`scripts/verify_system.py --check-kg`), and `.agent-rfc/fixtures/trace_graph.json` is rebuilt via `scripts/trace_graph.py` (`scripts/trace_graph.py --check`).
- P15 applies — `agentsmith/tracing.py::flush_tracing()` returns `True` only when a flushable provider actually reports flush success and `False` when no flushable provider is installed or flush fails, never silently reporting `True` on a no-op.
- P16 applies — `agentsmith/tracing.py::flush_tracing()` and `agentsmith/cli.py::_stdin_request()` fail safely (returning `False` / falling back cleanly) rather than crashing business code or hanging forever when the fallback/pipe path misbehaves.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `prove-it-fails-first` — open-pipe hang on `scripts/security_port.py`, missing `flush_tracing()`, and missing `contract/` verification in release checks are reproduced/tested before the fixes land.
- `every-line-earns-its-place` — minimal surgical changes; `scripts/security_port.py` reuses `agentsmith/cli.py::_stdin_request()` (DRY).
- `ambiguous-signals` — `flush_tracing()` returns `False` (never `True`) when no flushable provider is installed or `force_flush()` raises.
- `subprocess-gets-nothing` — `_cmd_security()` passes `stdin=sp.DEVNULL` when no payload is given so the child never inherits an open pipe.
