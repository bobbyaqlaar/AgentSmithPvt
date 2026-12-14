---
status: active
scope:
  - agentsmith/runtime_server.py
  - agentsmith/test/test_compliance_runtime.py
  - agentsmith/test/test_reference_example.py
  - contract/runtime/v1/protocol.md
  - examples/oil-price-agent/**
  - .github/scratch-tenants/apps/python-dubai-gov/app/workflows.py
  - scripts/trace_graph.py
  - scripts/test/test_trace_graph.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/UserManual.md
  - CHANGELOG.md
---
# Article 50 marking in use, package imports in reference example, and trace graph surfacing (Phase A, A7)

## Problem

Phase A item A7 (burn-down row `s41`, `docs/PRODUCT_BACKLOG.md` › "The launch plan: Phase A, B and C", gap 8):

1. **`compliance.marking_headers()` is shipped and tested but unused by the templates and reference example.** Every gateway completion carries `result.provenance` (EU AI Act Article 50(2) machine-readable mark), and `agentsmith.compliance.marking_headers()` renders it as `X-AI-Generated` / `X-AI-Provenance` HTTP headers, yet:
   - `agentsmith/runtime_server.py` (`POST /v1/complete`, the HTTP sidecar for TS/React and Go tenant apps) returns `provenance` in the JSON body only and does not attach `marking_headers()` to the HTTP response headers.
   - `examples/oil-price-agent/workflows/activities.py` drops `result.provenance` from `run_prediction_activity` and never calls `marking_headers()`, and `decide_action_activity` drops any marking fields from the final workflow result.
   - `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py` (`summarise`) returns only `result.text`, dropping `result.provenance` and `marking_headers()`.
2. **The reference example still uses bare runtime imports.** `examples/oil-price-agent/` (`worker.py`, `trigger_workflow.py`, `workflows/activities.py`, `workflows/oil_price_workflow.py`) injects `agentsmith/` and `agentsmith/workflows/` onto `sys.path` and imports `llm_gateway`, `idempotency`, `dead_letter`, and `base_workflow` bare instead of `agentsmith.*`. Because of the bare imports, the knowledge graph (`scripts/map_codebase.py`) and traceability graph (`scripts/trace_graph.py`) cannot resolve `examples/oil-price-agent/`'s imports of `agentsmith/llm_gateway.py`, `agentsmith/compliance.py`, or `agentsmith/workflows/base_workflow.py`.
3. **Traceability graph does not surface `marking_headers` callers.** Per owner decision (2026-12-12), check whether `scripts/trace_graph.py` / `.agent-rfc/fixtures/trace_graph.json` can verify/surface marking coverage.

## Approach

1. **Runtime HTTP sidecar (`agentsmith/runtime_server.py`, `contract/runtime/v1/protocol.md`).**
   - Extend `Handler._json` with optional `headers: Optional[dict[str, str]] = None` and return `compliance.marking_headers(result.provenance)` on `POST /v1/complete` responses so every non-Python tenant app receives `X-AI-Generated: true` and `X-AI-Provenance` directly on the HTTP response alongside `provenance` in the JSON body.
   - Document the response headers in `contract/runtime/v1/protocol.md` and `docs/UserManual.md`.

2. **Reference example (`examples/oil-price-agent/`) — package imports + `marking_headers()`.**
   - Replace all bare runtime imports (`llm_gateway`, `idempotency`, `dead_letter`, `base_workflow`) with package imports (`agentsmith.llm_gateway`, `agentsmith.idempotency`, `agentsmith.dead_letter`, `agentsmith.workflows.base_workflow`, `agentsmith.compliance`).
   - Simplify `sys.path` setup in `worker.py`, `trigger_workflow.py`, and `workflows/activities.py` to add only the package parent (`AGENTSMITH_DIR`, framework root, or `~/.agent-framework`) when `agentsmith` is not already importable; set `ENV PYTHONPATH=/app` in `examples/oil-price-agent/Dockerfile`.
   - In `workflows/activities.py`: `run_prediction_activity` returns `"provenance": result.provenance` and `"marking_headers": marking_headers(result.provenance)` (derived from `result.provenance`); `decide_action_activity` preserves `"provenance"` and `"marking_headers"` in its return payload and excludes them from `bad_keys`.

3. **Compliance tenant app template (`.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`).**
   - Update `summarise(gateway, text)` to call `agentsmith.compliance.marking_headers(result.provenance)` and return `(result.text, marking_headers(result.provenance))` so the compliance-profile template passes Article 50 headers alongside the answer without adding new dependencies to `requirements.txt`.

4. **Traceability graph (`scripts/trace_graph.py`, `.agent-rfc/fixtures/trace_graph.json`).**
   - Moving `examples/oil-price-agent/` to package imports lets `scripts/map_codebase.py` and `scripts/trace_graph.py` resolve real `imports` edges into `agentsmith/llm_gateway.py`, `agentsmith/compliance.py`, and `agentsmith/workflows/base_workflow.py`.
   - Add a derived AST check in `scripts/trace_graph.py` over tracked non-test `.py` files that import `agentsmith/compliance.py` (from the existing KG `imports` edges): emit a `marks_output` derived edge (`file → agentsmith/compliance.py`, `symbol="marking_headers"`) for each file that calls `marking_headers(...)`, and record `summary["marking_callers"]` in `.agent-rfc/fixtures/trace_graph.json`.

5. **Backlog, Archive, Changelog.**
   - Update `docs/PRODUCT_BACKLOG.md` (A7 done, gap 8 updated to note marking in templates/example done while Article 19 declared retention gate remains post-launch), `docs/PRODUCT_ARCHIVE.md`, and `CHANGELOG.md` (`Unreleased`).

## Pillars

- P1 applies — this design (`.agent-rfc/designs/article50-marking.md`) written before source edits; Phase A item A7 (`s41`). Review record at `.agent-rfc/reviews/article50-marking.md`.
- P2 applies — reuses existing `agentsmith.compliance.marking_headers` (`agentsmith/compliance.py`) and KG import edges in `scripts/trace_graph.py`; deletes bare-import `sys.path` hacks in `examples/oil-price-agent/`; zero new third-party dependencies.
- P3 n/a — no new OTel span names or attributes added; existing `agent_span("prediction")` in `examples/oil-price-agent/workflows/activities.py` is preserved.
- P4 applies — behavioral tests in `agentsmith/test/test_compliance_runtime.py` (`POST /v1/complete` HTTP marking headers), `agentsmith/test/test_reference_example.py` (`marking_headers` + `provenance` propagation through `run_prediction_activity` and `decide_action_activity`, plus AST check that `examples/oil-price-agent/` uses zero bare runtime imports), and `scripts/test/test_trace_graph.py` (`summary["marking_callers"]` includes `agentsmith/runtime_server.py` and `examples/oil-price-agent/workflows/activities.py`, ignoring comment-only mentions).
- P7 applies — Python type annotations preserved and checked with `mypy` (1.14.1) and `ruff` (0.15.20); async activities remain async-safe with no blocking I/O added.
- P8 n/a — no OTLP wire attributes changed.
- P9 applies — `examples/oil-price-agent/workflows/oil_price_workflow.py` keeps Temporal workflow determinism intact (no `Path.resolve()` or I/O at workflow module import time; imports `agentsmith.workflows.base_workflow`).
- P10 n/a — no model routing or cost-router changes.
- P11 applies — `scripts/trace_graph.py` inspects tracked source files via `ast.parse` only (never executes them); `runtime_server.py` only emits headers derived from `CompletionResult.provenance`.
- P12 n/a — no credentials or secrets touched; `COMPLIANCE_RECORD_KEY` signing stays in `agentsmith/compliance.py`.
- P13 applies — `OB-AI-DISCLOSURE` remains `class: "attested"` in `fixtures/compliance/catalogue.json` (no gate weakened or relabeled); `scripts/trace_graph.py` reports `marking_callers` honestly as a derived report-only signal.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (restoring `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are regenerated and committed in the same change.
- P15 applies — `examples/oil-price-agent/workflows/activities.py` explicitly distinguishes `result.provenance` present vs `None` rather than fabricating a fake empty mark, and `scripts/trace_graph.py` parses AST calls rather than matching comments.
- P16 n/a — no multi-step recovery ladder modified.

## Deviations

none

## Dependencies

none

## Levers

- `prove-it-fails-first` — write failing tests for `/v1/complete` marking headers, `oil-price-agent` marking propagation + package-import enforcement, and `trace_graph.py` `marking_callers` before implementing.
- `delete-before-optimise` — remove bare-import `sys.path` boilerplate (`agentsmith/` and `agentsmith/workflows/` insertions) from `examples/oil-price-agent/` as it moves to `agentsmith.*` imports.
- `every-line-earns-its-place` — minimal optional `headers` parameter on `Handler._json` and a small AST helper in `scripts/trace_graph.py` reading only KG-resolved compliance importers.
- `use-existing-apis` — reuse `agentsmith.compliance.marking_headers` and `agentsmith.llm_gateway.CompletionResult` in production code and tests.
- `implemented-not-invoked` — wire `marking_headers()` into the actual HTTP sidecar, reference example, and compliance scratch template, and surface its callers in `trace_graph.json`.
