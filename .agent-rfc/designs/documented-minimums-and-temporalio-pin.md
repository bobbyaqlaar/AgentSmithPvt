---
status: active
scope:
  - portal/package.json
  - agentsmith/workflows/base_workflow.py
  - examples/oil-price-agent/**
  - scripts/test/test_requirement_ranges.py
  - docs/UserManual.md
  - docs/PRODUCT_BACKLOG.md
  - CHANGELOG.md
---
# Documented minimums held to what ships, and bare temporalio installs pinned (Phase A, A2b)

## Problem

Phase A item A2b (burn-down row s36, second half of A2 after A2a landed in PR #146):

1. `NODE-1`: `portal/package.json` declares no `engines`, and no test ties the portal's Node floor (`>=22.6.0`, required by `node --experimental-strip-types` in `db:migrate` and `test`) or `requirements-pipeline.txt`'s `langgraph` floor (`>=1.2,<2.0`) to `portal/Dockerfile`, `.github/workflows/self-test.yml`, `docs/UserManual.md`, `CHANGELOG.md`, and `docs/DESIGN.md`. Stale Node 20 and LangGraph 0.2 figures survived into the 4.1.0 release review three times.
2. `PIN-1` (`temporalio` wording): eleven places still tell users to run bare unpinned `pip install temporalio`: `agentsmith/workflows/base_workflow.py` (docstring + three duplicated `RuntimeError` messages), `examples/oil-price-agent/` (`worker.py`, `trigger_workflow.py`, `resolve_hitl.py`, `workflows/oil_price_workflow.py`), and `docs/UserManual.md` (three walkthrough commands). No test stops new bare `pip install <pkg>` commands from entering the repo.

## Approach

1. **`NODE-1`.** Add `"engines": { "node": ">=22.6.0" }` to `portal/package.json`. Extend `scripts/test/test_requirement_ranges.py` (reusing `_file_ranges`, `REPO`, and `packaging.requirements.Requirement` — no parallel helper) with a test that parses `portal/package.json`'s `engines.node` and `requirements-pipeline.txt`'s `langgraph` floor and asserts agreement across:
   - every `FROM node:<major>-alpine` stage in `portal/Dockerfile`;
   - the `portal` job's `node-version` in `.github/workflows/self-test.yml`;
   - the Ops Portal row in `docs/UserManual.md`'s prerequisites table;
   - the 4.1.x compatibility matrix row in `CHANGELOG.md` and `docs/DESIGN.md` (both Node `major.minor` and LangGraph `major.minor`).
2. **`PIN-1` (`temporalio` wording + repo-wide guard).**
   - In `agentsmith/workflows/base_workflow.py`: deduplicate the three repeated `RuntimeError` messages into one module constant `_TEMPORAL_INSTALL_ERROR` naming `pip install 'agentsmith-runtime[temporal]'` (and `pip install --require-hashes -r requirements.lock` from a checkout), and update the module docstring to match.
   - In `examples/oil-price-agent/` (`worker.py`, `trigger_workflow.py`, `resolve_hitl.py`, `workflows/oil_price_workflow.py`): update the four error messages to name `pip install --require-hashes -r requirements.lock` (from the checkout) or `pip install 'agentsmith-runtime[temporal]'`.
   - In `docs/UserManual.md`: update the three `pip install temporalio` lines (oil-price-demo walkthrough, recoverable-step test server, HITL-gate example) to `pip install --require-hashes -r "$AGENTSMITH_DIR/requirements.lock"` / `pip install --require-hashes -r requirements.lock`.
   - In `scripts/test/test_requirement_ranges.py`: add a test that scans all tracked `*.py`, `*.md`, `*.sh`, and `*.yml` files (excluding history files `CHANGELOG.md`, `docs/PRODUCT_ARCHIVE.md`, `docs/PRODUCT_BACKLOG.md`, `docs/REVIEW_LOG.md`, `.agent-rfc/**`, and test fixtures) for unpinned `pip install` package invocations (no `--require-hashes`, no `-r`, no `-e`, no `@ git+`, no bounded range `>=...,<...` or exact pin `==...`, no `[extra]` on `agentsmith-runtime`). Pre-existing `PIN-1` CI/networkx lines sit in an explicit shrinking baseline (`_UNPINNED_PIP_BASELINE`, same pattern as `IMG-1`'s `FLOATING`), and `temporalio` is forbidden everywhere (0 hits).
3. Update `CHANGELOG.md` (Unreleased) and `docs/PRODUCT_BACKLOG.md` (`NODE-1` closed; `PIN-1` updated to record the 11 `temporalio` fixes and the test, leaving the remaining CI/networkx items open).

## Pillars

- P1 applies — this design, written before any source edit; Phase A item A2b, burn-down s36. Review record at `.agent-rfc/reviews/documented-minimums-and-temporalio-pin.md`.
- P2 applies — reuses `scripts/test/test_requirement_ranges.py` (`_file_ranges`, `REPO`, `Requirement`) and deduplicates three identical error strings in `agentsmith/workflows/base_workflow.py` into one constant. Zero new modules, zero new dependencies. `agentsmith gate kg impact --staged` recorded in the review.
- P3 n/a — no new command, route, or LLM call.
- P4 applies — new tests in `scripts/test/test_requirement_ranges.py` for `NODE-1` and `PIN-1`, proven to fail on `origin/main` before the fix and pass after.
- P7 applies — Python is typed and ruff 0.15.20-clean; `portal/package.json` stays valid JSON.
- P8 n/a — no telemetry change.
- P9 n/a — only error messages and docs in Temporal workflow helpers change; no workflow or checkpointer behaviour changes.
- P10 n/a — no LLM call or routing change.
- P11 n/a — no untrusted input parsed at runtime.
- P12 n/a — no secrets or credentials touched.
- P13 applies — adds two new enforceable CI guards (`NODE-1` minimums and `PIN-1` unpinned `pip install` baseline that only shrinks); weakens nothing.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (main's timestamps restored on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` rebuilt from the staged tree.
- P15 applies — `test_documented_node_and_langgraph_minimums_match_what_ships` and `test_no_new_unpinned_pip_install_and_zero_bare_temporalio` in `scripts/test/test_requirement_ranges.py` assert explicit parsed values and fail loudly if a table row, Dockerfile stage, or baseline entry disappears (never silently pass on empty matches).
- P16 n/a — static config, error messages, docs, and tests only; no runtime recovery path changed.

## Deviations

none

## Dependencies

none

## Levers

- `pin-unremovable-duplicates` — Node and LangGraph minimums are repeated in docs/Docker/CI; a test parses `portal/package.json` and `requirements-pipeline.txt` against every copy.
- `single-source-of-truth` — `portal/package.json` `engines.node` and `requirements-pipeline.txt` are the single sources for minimums; `_TEMPORAL_INSTALL_ERROR` is the single error string in `base_workflow.py`.
- `supply-chain-is-pinned` / `security-gates-in-ci` — bare `pip install temporalio` removed; repo-wide scan holds remaining `PIN-1` items on a shrinking baseline.
- `runnable-docs` — manual commands install from the hashed lock in the directory the reader is in.
- `every-line-earns-its-place` / `search-before-writing` — extends `test_requirement_ranges.py` instead of creating a parallel test helper.
- `prove-it-fails-first` — both new tests fail on `origin/main` before the edits.
