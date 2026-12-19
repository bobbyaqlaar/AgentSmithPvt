---
status: active
scope:
  - scripts/process_gate.py
  - scripts/gate_config.py
  - scripts/gate_artifacts.py
  - scripts/gate_records.py
  - scripts/gate_change.py
  - scripts/gate_sweep.py
  - scripts/gate_ci.py
  - scripts/mutation_check.py
  - scripts/test/test_process_gate.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Split `scripts/process_gate.py` into Cohesive Sibling Modules (Phase B, Slice 3a — 4.2.0)

## Problem

`scripts/process_gate.py` has grown to 2,392 lines carrying configuration parsing, git I/O helpers, glob matching, design/review record validation, single-artifact normalization, cross-reference checks, policy/declaration transitions, commit/CI verdict orchestration, bypass sweeping, IDE hook handlers, telemetry tracing, and CLI dispatch in a single file. It accounts for 20 Ruff complexity findings (`C901`, `PLR0911`, `PLR0912`, `PLR0913`, `PLR0915`) and is the second-largest Python monolith queued in Phase B (`python-monolith-splits`).

## Approach

Decompose `scripts/process_gate.py` into six cohesive, single-responsibility sibling modules under `scripts/` in a strictly acyclic dependency order, while keeping `scripts/process_gate.py` as a thin Python < 3.11-parseable facade, hook handler host, CLI entrypoint, and full public/tested-private re-export module:

1. `scripts/gate_config.py` — constants (`CONFIG`, `PROVIDERS_FILE`, `ALWAYS_GOVERNED`, `DESIGNS_DIR`, `REVIEWS_DIR`, `FRAMEWORK_PREFIX`, `PROVIDER_VALUE`, `PROVIDER_DOCUMENTS`, `SMALL_CHANGE_LINES`, `KG_FIXTURE`, `PRE_REGISTRY_SECTIONS`, `SCAFFOLD_MANIFEST`, `DESIGN_ARTIFACT`, `REVIEW_ARTIFACT`, `ACTIVE_CHANGE`, `ARTIFACT_MODES`, `_EMPTY_TREE`, `COMMIT_SUBJECT`, `Reader`), `framework_file(rel, root=...)`, `glob_match`/`_any`, `Config`, `parse_config`, `lever_slugs`, and git helpers (`git`, `repo_root`, `_reader_at`, `_worktree_reader`, `_added_lines`, `_gated_lines`, `_worktree_config`, `_git_dir`, `_now`).
2. `scripts/gate_artifacts.py` — single-record normalization (`_slug_sections`, `design_section`, `review_entries`, `split_record_ref`), artifact and cross-reference checks (`_glob_match`, `artifact_problems`, `_defined_names`, `_resolve_target`, `_append_only`, `cross_reference_problems`, `artifacts_report`), and `cmd_artifacts` / `cmd_pillars` (decomposed to remove `PLR0911`).
3. `scripts/gate_records.py` — record parsing and validation (`front_matter`, `_section`, `evidence_problems`, `check_design`, `design_scope`, `check_review`, `load_approvals`), trailer and KG resolution (`trailer`, `resolve_record`, `kg_problems`, `record_text`), scaffold/sync manifest checks (`_manifest_author`, `manifest_problems`, `scaffold_problems`, `vouched_note`), `repairs_claimed`, dev-record contract helpers (`DEV_RECORD_SCHEMA`, `DEV_VERDICTS`, `record_problem`, `design_summary`, `review_summary`, `describe_records`, `_commit_record`, `designs_at`, `_record_commit`, `_verdict`), and `active_designs`.
4. `scripts/gate_change.py` — policy/declaration transitions (`_declaration_change`, `policy_transitions`, `range_transitions`), `check_change` (decomposed into cohesive trailer/helper functions to remove `C901`/`PLR0912`/`PLR0915`), `_mcp_problems`, `_guardrail_errors`, `_log_declaration_change`, and `check_commits` (`Failures`).
5. `scripts/gate_sweep.py` — `VERIFIED_CAP`, `SWEEP_BATCH`, `VERIFIED_REL`, `load_verified`, `save_verified`, `local_commits`, `rearm_hooks`, `sweep` (decomposed to remove `C901`), and `cmd_sweep`.
6. `scripts/gate_ci.py` — `_without_comments`, `commit_verdict`, `cmd_commit_msg`, `cmd_commit_decision`, `cmd_push_decision`, `_range_commits`, `_range_starts`, `_range_problems`, `_report`, `ci_verdict` (decomposed to remove `C901`/`PLR0912`), `cmd_ci`, and `cmd_ci_decision`.
7. `scripts/process_gate.py` — retains the Python < 3.11-parseable bootstrap (`sys.dont_write_bytecode = True`, `EXIT_UNUSABLE`, `UNUSABLE`), re-exports all existing public and tested-private symbols, keeps `FRAMEWORK_ROOT`, `framework_file`, `_DECISION`, `_IDE`, `_remember_session`, `_context_note`, `cmd_pre_edit`, `stop_problems`, `cmd_stop`, `cmd_session_start`, `_SPAN_EVENTS`, `_traced`, `_STDIN_DEADLINE`, `_payload_text`, `main`, and `if __name__ == "__main__"`. Decomposes `cmd_pre_edit`, `stop_problems`, `cmd_session_start`, and `main` so `scripts/process_gate.py` has 0 Ruff `C901`/`PLR091x` findings.

Preserve existing contracts:
- All CLI subcommands, flags, exit codes, and hook/contract JSON schemas remain unchanged.
- All monkeypatch targets used by tests (`pg.FRAMEWORK_ROOT`, `pg.UNUSABLE`, `pg._remember_session`, `pg._IDE`) continue to work against `scripts/process_gate.py`.
- `scripts/test/test_process_gate.py`'s `GATE_FILES` retains every existing entry and adds the six new sibling modules so isolated test repositories run the split gate identically.
- `scripts/mutation_check.py` entries targeting moved functions are re-targeted to their new module files (keeping `expect` counts and assertions intact) and verified 100% caught.
- `docs/DESIGN.md` directory tree lists all six new `scripts/gate_*.py` files (`test_design_tree_drift.py`).
- Every `except ...: pass` carries `# fail-open: <reason>` (`test_bare_except_tree.py`).

## Pillars

- P1 applies — `.agent-rfc/designs/split-process-gate.md` specifies the six-module decomposition, acyclic dependency DAG, compatibility constraints, and verification plan before any gated file is edited.
- P2 applies — Ponytail 5-step analysis: (1) existing `scripts/gate_*.py` pattern already separates models, pillars, IDEs, shell, KG, history, guardrails, steps, and tracing; (2) pure Python stdlib plus existing `gate_*` modules, zero new third-party dependencies; (3) minimal move-and-decompose into 6 cohesive sibling modules leaving `process_gate.py` as a thin facade; (4) preserves all public exports, CLI contracts, and `GATE_FILES` test fixtures; (5) verified via KG impact and traceability graph checks.
- P3 applies — `_traced`, `_SPAN_EVENTS`, and `gt.gate_span` remain in `scripts/process_gate.py` emitting the exact same span names and attributes (`agent.decision`, `agent.rule`, `agent.exit_code`).
- P4 applies — verified by targeted and full `pytest` (after `git add` so tracked-file sweeps cover all new files), `ruff check .`, `mypy`, affected `scripts/mutation_check.py` suites, `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD`.
- P5 n/a — pure modular decomposition; no operational history/logging schema changes.
- P6 n/a — no user-facing wording or interface compression changes; existing CLI/hook messages preserved verbatim.
- P7 applies — Python 3.11+ typed signatures across all new modules, no blocking infinite stdin waits, existing Pydantic V2 models in `gate_models.py` unchanged.
- P8 n/a — no OTLP wire attributes, instruments, or `contract/telemetry/v1` schema changes.
- P9 n/a — no multi-agent workflow or Temporal/Celery orchestration changes.
- P10 n/a — no LLM routing, cost router, or `agentsmith/llm_gateway.py` changes.
- P11 applies — fail-closed `pre-edit`, `_reader_at` `--end-of-options`, `_payload_text` bounded stdin reader, and MCP/guardrail checks are preserved identically in the moved modules.
- P12 applies — no credentials or secrets added, logged, or changed; `gate_pillars` secret scanning continues to apply to all new modules.
- P13 applies — all 19 `scripts/mutation_check.py` mutation entries targeting moved code in `process_gate.py` are re-targeted to the new module paths with identical semantics and verified 100% caught.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` `last_modified` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are rebuilt and committed with the change.
- P15 applies — existing distinct states (`UNUSABLE`, missing vs broken config, `report` vs `enforce`, `not_gated` vs `passed`, `initialised` vs empty sweep) are preserved without conflation.
- P16 applies — Python < 3.11 `UNUSABLE` exit-3 guard stays in `scripts/process_gate.py`; `pre-edit` exception handler continues to fail closed; hook bookkeeping (`_remember_session`, `_context_note`) and `load_verified` retain explicit fail-open handling.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `small-verified-slices` — Slice 3a decomposes only `scripts/process_gate.py`, leaving the other monoliths (`mutation_check.py`, `llm_gateway.py`, `cli.py`) for separate slices.
- `no-redundant-artifacts` — code moves once into its single owning module; `process_gate.py` re-exports without duplicating logic.
- `single-source-of-truth` — each responsibility (config/git, artifacts/xrefs, records/manifests, change/transitions, sweep, CI/commit orchestration) lives in one module.
- `gate-integrity` — all `scripts/mutation_check.py` entries targeting moved code are re-targeted and verified 100% caught rather than weakened or skipped.
- `every-line-earns-its-place` — removes `C901`/`PLR091x` bloat from `scripts/process_gate.py` by extracting focused, readable helpers.
