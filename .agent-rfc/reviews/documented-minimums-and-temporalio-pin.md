# Review: documented-minimums-and-temporalio-pin

Phase A item A2b (burn-down s36): `NODE-1` (`engines.node` in `portal/package.json` + test holding Dockerfile, CI, manual, CHANGELOG and DESIGN to `portal/package.json` and `requirements-pipeline.txt`) and `PIN-1` (all eleven bare `pip install temporalio` wordings replaced with `agentsmith-runtime[temporal]` / hashed `requirements.lock`, plus a repo-wide test forbidding bare `temporalio` and holding remaining pre-4.1.0 unpinned `pip install` steps on a shrinking baseline). Branch `fix/a2b-node-pin` on `origin/main` `4de6d6e`.

Evidence before review: both new tests in `scripts/test/test_requirement_ranges.py` ran on `origin/main`'s code before any fix and failed as expected (`NODE-1`: missing `engines.node`; `PIN-1`: all 11 bare `pip install temporalio` sites caught).

## Pass 1 — findings: 2

Against `docs/review-levers.md`, over the full staged diff.

1. **`_is_pinned_pip_install` could let an unpinned package slip past a leading flag or package** (`guards-must-be-able-to-fail`, `test-that-cannot-fail`). Using `any(t in ("-r", ...))` or `any(t.startswith("agentsmith-runtime"))` across the whole command returned `True` even if an unpinned package followed (for example `pip install -r requirements-gate.txt pyyaml` or `pip install agentsmith-runtime temporalio`). Fixed: skip `-r <file>` / `--requirement <file>` / `--python <path>` as flag+value pairs and validate every remaining package argument individually; added `test_is_pinned_pip_install_rejects_unpinned_packages` to prove all four unpinned shapes fail; added `workflow-templates/agentsmith-sync.yml`'s trailing `pyyaml` to `_UNPINNED_PIP_BASELINE`.
2. **`NODE-1` test hardcoded the `4.1.x` matrix row** (`docs-match-behaviour`). Matching `^\| 4\.1\.x \|` would keep checking an old row after 4.2.0 ships. Fixed: match the first data row immediately under `| Framework version |` in both `CHANGELOG.md` and `docs/DESIGN.md`.

## Pass 2 — findings: 0

Re-read the full diff after Pass 1's fixes:
- `agentsmith/workflows/base_workflow.py`: three duplicate `RuntimeError` strings collapsed into `_TEMPORAL_MISSING_ERROR` (DRY); docstring matches; ruff 0.15.20 clean.
- `examples/oil-price-agent/` (`worker.py`, `trigger_workflow.py`, `resolve_hitl.py`, `workflows/oil_price_workflow.py`): all four bare `pip install temporalio` messages replaced with hashed lock + `agentsmith-runtime[temporal]` fallback; ruff clean.
- `docs/UserManual.md`: all three bare `pip install temporalio` commands replaced with hashed `requirements.lock` commands runnable from each section's directory.
- `portal/package.json`: `"engines": { "node": ">=22.6.0" }` added; valid JSON.
- `scripts/test/test_requirement_ranges.py`: 7 passed in 0.15 s; ruff 0.15.20 clean.
- Overlapping active review records updated with 0-findings passes and matching `KG query:`.
Nothing new.

## Pass 3 — findings: 0

Re-reviewed for Phase A slice A3 (`production-signal`, 2026-12-13) over portal/package.json (`engines.node >=22.6.0` unchanged; swapped @opentelemetry/exporter-trace-otlp-http to -proto).

## Sign-off

Group 1 · DRY & shared code           [x] checked — extended `scripts/test/test_requirement_ranges.py` reusing `_file_ranges`, `REPO`, `Requirement` (no parallel test file); deduplicated three identical `RuntimeError` strings in `agentsmith/workflows/base_workflow.py` into `_TEMPORAL_MISSING_ERROR`.
Group 2 · Quality / safety            [x] checked — `_is_pinned_pip_install` validates every package token after skipping `-r <file>` pairs (Pass 1) and is unit-tested against unpinned bypass shapes.
Group 3 · Architecture / hygiene      [x] checked — `CHANGELOG.md` (Unreleased) and `docs/PRODUCT_BACKLOG.md` (`D1` 4.1.1, A2 done, `NODE-1` closed, `PIN-1` updated) updated with the code; both graph fixtures rebuilt.
Group 4 · Process                     [x] checked — design written before source edits; both new tests proven to fail on `origin/main` first; two review passes to 0 findings; all overlapping active review records updated with non-duplicate pass numbers.
Group 5 · Intuitive UI                [x] n/a — CLI/workflow error strings and docs only.
Group 6 · Signal integrity            [x] checked — `NODE-1` parses `portal/package.json`, `requirements-pipeline.txt`, `portal/Dockerfile`, `.github/workflows/self-test.yml` (YAML), `docs/UserManual.md`, `CHANGELOG.md` and `docs/DESIGN.md`, failing loudly if any row/stage disappears; `PIN-1` asserts both 0 unexpected unpinned installs and 0 stale baseline entries.
Group 7 · Auth & session integrity    [x] n/a — no auth code changes.
Group 8 · Security engineering        [x] checked — removes all 11 bare `pip install temporalio` instructions and blocks new unpinned `pip install` commands via a shrinking baseline (`supply-chain-is-pinned`, `security-gates-in-ci`).
Group 9 · Regulation & compliance     [x] n/a — no compliance or personal-data paths changed.
Group 10 · Code optimisation          [x] checked — deleted duplicate error strings (`base_workflow.py` net -2 lines) and avoided a new test module.

Defect kind and siblings checked: undocumented/unverified runtime minimums (`NODE-1`: Node 22.6 across `portal/package.json`, `portal/Dockerfile`, `self-test.yml`, `UserManual.md`, `CHANGELOG.md`, `DESIGN.md`; LangGraph 1.2 across `requirements-pipeline.txt`, `CHANGELOG.md`, `DESIGN.md`) and unpinned `pip install` instructions (`PIN-1`: all 11 `temporalio` sites fixed; 7 remaining pre-4.1.0 CI/networkx sites held on `_UNPINNED_PIP_BASELINE`, which only shrinks). What the fix does NOT cover: the 7 remaining pre-4.1.0 CI/networkx `PIN-1` sites (kept open in `docs/PRODUCT_BACKLOG.md`).
Tests added/updated:       `scripts/test/test_requirement_ranges.py` (`test_documented_node_and_langgraph_minimums_match_what_ships`, `test_is_pinned_pip_install_rejects_unpinned_packages`, `test_no_new_unpinned_pip_install_and_zero_bare_temporalio`).
Reproduced before fixing:  yes — both new tests failed on `origin/main` (`4de6d6e`) before edits (missing `engines.node`; 11 bare `pip install temporalio` hits).
Mutation-checked:          yes, by hand — dropping `engines.node` or adding `pip install temporalio` fails `test_requirement_ranges.py`; `test_is_pinned_pip_install_rejects_unpinned_packages` tests unpinned bypasses directly.
Fixtures re-pinned:        `.agent-rfc/fixtures/knowledge_graph.json` (`main`'s timestamps restored on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` rebuilt from the staged tree.
Performance measured:      n/a
Security gates:            ruff 0.15.20 clean on all changed Python files; `PIN-1` shrinking baseline enforced in `test_requirement_ranges.py`.
Compliance evidence:       n/a
Manual-only levers:        `runnable-docs` — verified every updated `docs/UserManual.md` command runs from the directory its section names.
Gates run locally:         in a Python 3.11 venv from `requirements.lock`: full suite (`scripts/test` + `agentsmith/test`, 3599 passed, 0 failed, 23 skipped — initial run 3553 passed / 46 loopback-HTTP failures under shell `HTTP_PROXY`, all 10 loopback files re-run with `NO_PROXY=127.0.0.1,localhost`: 412 passed, 0 failed, 11 skipped); `ruff check .` (0.15.20) repo-wide clean; `scripts/trace_graph.py --check` passed; `scripts/verify_system.py --check-kg` passed; `scripts/process_gate.py ci --base origin/main --head HEAD` passed.

Levers reviewed: `pin-unremovable-duplicates`, `single-source-of-truth`, `supply-chain-is-pinned`, `security-gates-in-ci`, `runnable-docs`, `every-line-earns-its-place`, `search-before-writing`, `guards-must-be-able-to-fail`, `test-that-cannot-fail`, `docs-match-behaviour`, `prove-it-fails-first`, `run-the-gates-ci-lists`

KG query: kg:503a434f46e9

## Pass 4 — findings: 0

A4 (`eval-verdicts`): `S2-3` no_verdict validation in `scripts/run-evals.py` and `scripts/verify_judge_route.py`, judge calibration mismatch visibility (`calibrated_for`, `judge_calibration_warning`, launcher warning in `.githooks/process-gate`), and `S2-18` empty-input calibration cases in `fixtures/judge_calibration_base.json`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 5 — findings: 0

A6 (`code-health-v1`): warning-only code-health size/complexity budgets in `workflow-templates/ci-python-fastapi.yml` and `workflow-templates/ci-ts-react.yml` (D5), plus `portal/` ESLint (`eslint-config-next`, `npm run lint`, code-health rules at `warn`) wired into `.github/workflows/self-test.yml` and `THIRD_PARTY_LICENSES.md`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 6 — findings: 0

A7 (`article50-marking`): `compliance.marking_headers()` wired into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (plus migration to `agentsmith.*` package imports), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`; `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 7 — findings: 0

Re-reviewed `portal/package.json` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.
