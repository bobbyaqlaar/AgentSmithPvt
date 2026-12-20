---
status: active
scope:
  - scripts/mutation_check.py
  - scripts/mutation_catalogue.py
  - scripts/test/test_mutation_check_scope.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Split `scripts/mutation_check.py` Catalogue and Reduce Complexity (Phase B, Slice 3b — 4.2.0)

## Problem

`scripts/mutation_check.py` is 2,731 lines because 2,090 lines of declarative `Suite`/`Mutation` catalogue data sit inline with the runner, crash-recovery journal, scope selector, sharding logic, and CLI entrypoint. It carries 5 Ruff complexity findings (`PLR0911` in `_recover_journal`, and `C901`/`PLR0911`/`PLR0912`/`PLR0915` in `main`).

## Approach

1. **Extract declarative catalogue into `scripts/mutation_catalogue.py`:**
   - Move `Mutation`, `Suite`, and `CATALOGUE` verbatim into `scripts/mutation_catalogue.py` (stdlib-only dataclass definitions plus the exact declarative catalogue tuple — zero behavioural or target changes).
   - Re-export `Mutation`, `Suite`, and `CATALOGUE` from `scripts/mutation_check.py` so every existing import (`import mutation_check as mc`) remains unchanged.
2. **Decompose complexity hotspots in `scripts/mutation_check.py` (2,731 → ~640 LOC):**
   - Decompose `_recover_journal` and `main` into focused private helpers (`_restore_journal_entry`, `_build_parser`, `_select_run_suites`, `_run_selected_suites`) so `scripts/mutation_check.py` has **0** Ruff `C901`/`PLR091x` findings.
   - Keep `REPO`, `_pytest`, `subprocess`, `changed_files`, `triggers`, `select_suites`, `shard`, `run_suite`, and all journal helpers directly in `scripts/mutation_check.py` so all existing monkeypatch targets (`mc.REPO`, `mc._pytest`, `mc.subprocess.run`) remain intact.
3. **Update standalone test harness, `docs/DESIGN.md`, and graph fixtures:**
   - Update `scripts/test/test_mutation_check_scope.py::test_the_cli_names_a_skipped_suite_and_does_not_count_it_as_caught` to copy `scripts/mutation_catalogue.py` alongside `scripts/mutation_check.py` in the isolated temp repo.
   - Add `scripts/mutation_catalogue.py` to `docs/DESIGN.md`'s directory tree (`test_design_tree_drift.py`).
   - Check `SHARED_TRIGGERS` in `scripts/mutation_check.py` (add `"scripts/mutation_catalogue.py"`? No — `SHARED_TRIGGERS` lists files that invalidate every suite; `mutation_catalogue.py` changes only affect the suites whose mutations changed, or keep `SHARED_TRIGGERS` exact and verify `test_mutation_check_scope.py`).
   - Update `CHANGELOG.md` (`## [Unreleased]`), `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes), and `.agent-rfc/fixtures/trace_graph.json`.

## Pillars

- P1 applies — `.agent-rfc/designs/split-mutation-check.md` specifies the catalogue extraction and complexity decomposition before any gated file is edited.
- P2 applies — Ponytail 5-step analysis: (1) matches the `scripts/gate_*.py` split convention established in Slice 3a; (2) pure Python stdlib dataclasses only, zero new third-party dependencies; (3) one new pure-data module `scripts/mutation_catalogue.py` plus small private helper extractions in `mutation_check.py`; (4) preserves all public symbols, CLI flags, exit codes, and monkeypatch targets; (5) verified via KG impact and traceability graph checks.
- P3 n/a — `mutation_check.py` is a local/CI test harness that emits no OpenTelemetry spans.
- P4 applies — verified by `test_mutation_check_journal.py`, `test_mutation_check_scope.py`, `test_design_tree_drift.py`, `test_bare_except_tree.py`, `mutation_check.py --list`, `ruff check .`, `ruff check --select C901,PLR091x`, `mypy --python-version 3.12`, `trace_graph.py --check`, `verify_system.py --check-kg`, and `process_gate.py ci`.
- P5 n/a — no operational history log format changes.
- P6 n/a — no user-facing wording changes; all CLI messages preserved verbatim.
- P7 applies — Python 3.11+ typed signatures across `mutation_catalogue.py` and extracted helpers in `mutation_check.py`.
- P8 n/a — no OTLP wire attributes, instruments, or `contract/telemetry/v1` schema changes.
- P9 n/a — no multi-agent workflow or Temporal/Celery orchestration changes.
- P10 n/a — no LLM routing, cost router, or `agentsmith/llm_gateway.py` changes.
- P11 n/a — no untrusted external input parser or security boundary changed; existing journal/file recovery semantics preserved verbatim.
- P12 n/a — no credentials or secrets added, logged, or changed.
- P13 applies — `CATALOGUE` moves verbatim with zero mutations removed, weakened, or renamed; verified with `--list` count parity before/after.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are regenerated and committed with the change.
- P15 applies — existing `--changed-since` skipped-suite reporting and journal recovery exit codes remain distinct and unchanged.
- P16 applies — crash-recovery journal (`_write_journal`, `_recover_journal`, `_clear_journal`) and signal-restore handlers remain intact inside `scripts/mutation_check.py`.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `small-verified-slices` — Slice 3b decomposes only `scripts/mutation_check.py`, leaving `llm_gateway.py` and `cli.py` for subsequent slices.
- `no-redundant-artifacts` — `CATALOGUE` moves once to `scripts/mutation_catalogue.py` and is re-exported without duplication.
- `single-source-of-truth` — `scripts/mutation_catalogue.py` owns `Mutation`, `Suite`, and `CATALOGUE`.
- `gate-integrity` — suite and mutation counts verified identical before and after the move.
- `every-line-earns-its-place` — removes all 5 Ruff `C901`/`PLR091x` findings from `scripts/mutation_check.py`.
