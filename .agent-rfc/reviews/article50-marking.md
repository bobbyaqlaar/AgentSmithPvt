# Review: article50-marking

Phase A item A7 (burn-down `s41`, gap 8): wire `agentsmith.compliance.marking_headers()` (`X-AI-Generated`, `X-AI-Provenance`) into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (`run_prediction_activity` and `decide_action_activity`), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py` (`summarise`); move `examples/oil-price-agent/` from bare runtime imports (`llm_gateway`, `idempotency`, `dead_letter`, `base_workflow`) to `agentsmith.*` package imports; and surface `marking_callers` + `marks_output` derived edges in `scripts/trace_graph.py` / `.agent-rfc/fixtures/trace_graph.json`. Branch `feat/a7-article50-marking` on `origin/main` `6587fcc`.

## Pass 1 — findings: 2

Against `docs/review-levers.md`, over the full diff:

1. **`.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py::summarise` passed `result.provenance` directly to `marking_headers()` without guarding against `None`** (`ambiguous-signals`, `validate-on-the-receiving-side`): `marking_headers(None)` would serialize `"null"` into `X-AI-Provenance: null` rather than omitting headers. Fixed: guarded `marking_headers(result.provenance) if isinstance(result.provenance, dict) else {}`, matching `agentsmith/runtime_server.py` and `examples/oil-price-agent/workflows/activities.py`.
2. **`scripts/test/test_trace_graph.py::test_marking_callers_surfaces_ast_call_sites_only` only exercised direct `marking_headers(m)` (`ast.Name`), not attribute calls `compliance.marking_headers(m)` (`ast.Attribute`) as used by `agentsmith/runtime_server.py`** (`guards-must-be-able-to-fail`). Fixed: added `app/attr_marked.py` calling `compliance.marking_headers(m)` so both AST call shapes and the comment/docstring-only negative case are proven.

## Pass 2 — findings: 0

Re-read the full diff after Pass 1's fixes:
- `agentsmith/runtime_server.py` + `contract/runtime/v1/protocol.md`: `Handler._json` accepts optional `headers`; `POST /v1/complete` emits `compliance.marking_headers(provenance)` (`X-AI-Generated: true`, `X-AI-Provenance`) alongside `provenance` in the JSON body when `isinstance(provenance, dict)`.
- `examples/oil-price-agent/`: all bare runtime imports (`llm_gateway`, `idempotency`, `dead_letter`, `base_workflow`) replaced with `agentsmith.*` package imports; bare-import `sys.path` insertions removed from `worker.py`, `trigger_workflow.py`, and `workflows/activities.py`; `Dockerfile` sets `ENV PYTHONPATH=/app`; `run_prediction_activity` returns `provenance` and `marking_headers`, and `decide_action_activity` preserves both in its result and excludes them from `bad_keys`.
- `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`: `summarise()` returns `(result.text, headers)` via lazy `agentsmith.compliance.marking_headers` (no new dependencies in `requirements.txt`).
- `scripts/trace_graph.py`: `_calls_symbol()` parses KG-indexed non-test compliance importers with `ast.parse`, emits derived `marks_output` edges (`file → agentsmith/compliance.py`, `symbol="marking_headers"`), and records `summary["marking_callers"]` (including `agentsmith/runtime_server.py` and `examples/oil-price-agent/workflows/activities.py`).
- `docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`, `docs/UserManual.md`, `CHANGELOG.md`, `.agent-rfc/fixtures/knowledge_graph.json`, and `.agent-rfc/fixtures/trace_graph.json` updated.
- `ruff check .` (0.15.20), `mypy` (1.14.1, 52 source files), and targeted tests all pass.
Nothing new.

## Sign-off

Group 1 · DRY & shared code           [x] checked — reuses `agentsmith.compliance.marking_headers` and `CompletionResult` everywhere; `scripts/trace_graph.py` reuses KG `imports` edges with zero second resolver; bare-import `sys.path` hacks deleted from `examples/oil-price-agent/`.
Group 2 · Quality / safety            [x] checked — all three call sites guard `isinstance(provenance, dict)` before calling `marking_headers()`; `scripts/trace_graph.py` uses `ast.parse` only (never executes tracked files).
Group 3 · Architecture / hygiene      [x] checked — `docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`, `docs/UserManual.md`, `contract/runtime/v1/protocol.md`, `CHANGELOG.md` (Unreleased), and both graphs updated in the same commit.
Group 4 · Process                     [x] checked — design written before source edits; two review passes to 0 findings; all 16 overlapping active review records updated with non-duplicate pass numbers and matching `KG query:`.
Group 5 · Intuitive UI                [x] n/a — no portal UI or widget changes.
Group 6 · Signal integrity            [x] checked — `marking_callers` parses AST call expressions (never comments/docstrings); `OB-AI-DISCLOSURE` stays `class: "attested"` honestly in `fixtures/compliance/catalogue.json`.
Group 7 · Auth & session integrity    [x] checked — `runtime_server.py` Bearer token check unchanged; marking headers emitted only on authenticated `200` `/v1/complete` responses.
Group 8 · Security engineering        [x] checked — `ruff 0.15.20` and `mypy 1.14.1` clean; zero new dependencies.
Group 9 · Regulation & compliance     [x] checked — EU AI Act Article 50(2) `X-AI-Generated` and `X-AI-Provenance` headers emitted by sidecar, reference example, and `dubai-gov` scratch template, verified with `compliance.verify_marking()`.
Group 10 · Code optimisation          [x] checked — `_calls_symbol()` inspects only KG-indexed compliance importers; bare-import path boilerplate removed (`delete-before-optimise`).

Defect kind and siblings checked: Article 50 `marking_headers()` propagation across all three completion surfaces (`agentsmith/runtime_server.py`, `examples/oil-price-agent/`, `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`) and bare runtime imports across all Python files under `examples/oil-price-agent/`. What the fix does NOT cover: EU AI Act Article 19 declared retention period gate (post-launch, gap 8).
Tests added/updated:       `agentsmith/test/test_compliance_runtime.py`, `agentsmith/test/test_reference_example.py`, `scripts/test/test_trace_graph.py`.
Reproduced before fixing:  yes — new tests in `test_compliance_runtime.py` (`KeyError: 'x-ai-generated'`), `test_reference_example.py` (5 failed, 2 errors), and `test_trace_graph.py` (`KeyError: 'marking_callers'`) all failed before implementation (`prove-it-fails-first`).
Mutation-checked:          yes, by hand — omitting `headers` in `runtime_server.py`, dropping `marking_headers` in `activities.py` / `workflows.py`, reintroducing a bare import in `examples/oil-price-agent/`, or matching comments in `_calls_symbol()` each fail the new tests.
Fixtures re-pinned:        `.agent-rfc/fixtures/knowledge_graph.json` (`origin/main` timestamps restored on unchanged nodes), `.agent-rfc/fixtures/trace_graph.json`.
Performance measured:      n/a (`_calls_symbol()` parses only KG-indexed compliance importers, <5ms).
Security gates:            `ruff 0.15.20` clean; `mypy 1.14.1` clean (52 files).
Compliance evidence:       `OB-AI-DISCLOSURE` remains `attested`; `summary.marking_callers` in `.agent-rfc/fixtures/trace_graph.json` surfaces verified callers (`agentsmith/runtime_server.py`, `examples/oil-price-agent/workflows/activities.py`).
Manual-only levers:        none
Gates run locally:         Python 3.11 venv (`requirements.lock` + `requirements-lint.txt`, `NO_PROXY=127.0.0.1,localhost`), `mypy 1.14.1` (`Success: no issues found in 52 source files`), `ruff check .` (0.15.20, clean), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, `scripts/process_gate.py ci --base origin/main --head HEAD`.

Levers reviewed: `prove-it-fails-first`, `delete-before-optimise`, `every-line-earns-its-place`, `use-existing-apis`, `implemented-not-invoked`, `ambiguous-signals`, `validate-on-the-receiving-side`, `guards-must-be-able-to-fail`, `gate-integrity`

KG query: kg:503a434f46e9

## Pass 3 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): agentsmith/runtime_server.py::Handler._json delegates JSON response writing to agentsmith/_stdlib.py::send_json_response; X-AI-Generated / X-AI-Provenance headers unchanged. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.
