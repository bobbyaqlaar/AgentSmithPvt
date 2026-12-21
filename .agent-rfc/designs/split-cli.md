---
status: active
scope:
  - agentsmith/cli.py
  - agentsmith/cli_tenant.py
  - agentsmith/cli_scaffold.py
  - agentsmith/cli_conformance.py
  - agentsmith/cli_parser.py
  - agentsmith/test/test_chosen_ides.py
  - agentsmith/test/test_cli_layering.py
  - scripts/mutation_catalogue.py
  - scripts/test/test_trajectory_evals.py
  - portal/test/catalogs.test.ts
  - portal/test/intakes.test.ts
  - portal/lib/intakeCatalog.ts
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Split `agentsmith/cli.py` into Cohesive Sibling Modules (Phase B, Slice 3d — 4.2.0)

## Problem

`agentsmith/cli.py` is 2,111 lines because tenant configuration/initialization, scaffold records and governance provisioning, contract-port/conformance CLI commands, argument parser construction, and command dispatch all live in one module. It carries 12 Ruff complexity findings (`C901`, `PLR0911`, `PLR0912`, `PLR0913`, `PLR0915`) across `init_tenant`, `write_scaffold_records`, `_provision_governance`, `_cmd_ops_compliance`, `_cmd_conformance`, and `build_parser`.

## Approach

Decompose `agentsmith/cli.py` into four acyclic, single-responsibility sibling modules under `agentsmith/`, while keeping `agentsmith/cli.py` as the thin facade and entrypoint re-exporting every public and tested-private symbol:

1. **`agentsmith/cli_tenant.py`** — Tenant config and initialization:
   - `STACKS`, `ISOLATIONS`, `TENANT_ID_PATTERN`, `validate_tenant_id`, `tenant_yaml`, `_templates_dir`, `FrameworkRootError`, `FRAMEWORK_MARKERS`, `looks_like_framework`, `WORKFLOWS`, `render_workflow`, `init_tenant`, `SECURITY_TEMPLATES`, `seed_tenant_data`, `first_push_note`. Imports `cli_scaffold` at module scope and no other sibling.
   - Decomposes `init_tenant` into cohesive helpers (`_validate_init_args`, `_write_tenant_workflows`) to reduce complexity while preserving the exact signature of `init_tenant` (including positional `tenant_id, root` and all keyword arguments).
   - Resolves `_default_framework_version` and `_framework_dir` through `_cli_attr` (one copy, in `cli_scaffold`), a `sys.modules.get("agentsmith.cli")` lookup at call time, so existing `monkeypatch.setattr(cli, "_default_framework_version", ...)` and `monkeypatch.setattr(cli, "_framework_dir", ...)` tests continue to work without an import cycle.
2. **`agentsmith/cli_scaffold.py`** — The bottom sibling (imports none of the others): framework install lookup, scaffold records and governance provisioning:
   - Shared helpers every other sibling needs: `_cli_attr`, `_framework_dir`, `_default_framework_version`, `gate_ides_module`, `framework_scripts_on_path`, `_run_tool`. They sit here, not in `cli_tenant`, so that imports run one way — `cli_scaffold` ← `cli_tenant` ← `cli_conformance`/`cli_parser` ← `cli` (review Pass 1 found a deferred `cli_tenant` ↔ `cli_scaffold` cycle and three copies of `_cli_attr`).
   - `SCAFFOLD_DESIGN`, `SCAFFOLD_RFC`, `SCAFFOLD_MANIFEST`, `_scaffold_files`, `_extended_pillars`, `write_scaffold_records`, `GATED_BY_STACK`, `ALWAYS_GATED`, `_process_gates_config`, `_framework_dir`, `GATE_HOOKS`, `missing_gate_hooks`, `install_gate_hooks`, `_provision_governance`.
   - Decomposes `_provision_governance` with `_write_ide_hook_configs` while preserving exact signatures and `_process_gates_config` / `_framework_dir` monkeypatch lookups via `sys.modules.get("agentsmith.cli")`.
3. **`agentsmith/cli_conformance.py`** — Contract-port adapter commands and conformance suite commands:
   - `_stdin_request`, `_provider_scripts`, `_cmd_gate`, `_gate_kg`, `_cmd_rules`, `_cmd_evals_run`, `_cmd_security`, `_runtime_conformance`, `_cmd_runtime`, `_compliance_conformance`, `_security_conformance`, `_evals_conformance`, `_rules_conformance`, `_telemetry_conformance`, `_record_conformance`, `_ops_conformance`, `_cmd_conformance`.
   - Replaces the long `if/elif` chain in `_cmd_conformance` with a dispatch table while preserving every port name, flag, exit code, and error message verbatim.
4. **`agentsmith/cli_parser.py`** — Argument parser builder:
   - `build_parser()` split into cohesive `_add_*_parsers` helpers so `build_parser()` has no `PLR0915` finding. Looks up command handlers via `agentsmith.cli` inside `build_parser()` so `from agentsmith.cli import build_parser` works standalone with zero import-time cycle.
5. **`agentsmith/cli.py` facade & command dispatch** — Re-exports all symbols from the four sibling modules, owns the remaining `_cmd_*` handlers and `main()`, decomposes `_cmd_ops_compliance` into action helpers (`_ops_stop`, `_ops_resume`, `_ops_purge`, `_ops_vector_claim`, `_ops_restore_drill`) so `agentsmith/cli.py` has **0** Ruff `C901`/`PLR091x` findings.
6. **Re-target tests & mutation catalogue:**
   - Re-target `agentsmith/test/test_chosen_ides.py` (`WRITERS` list) to include `agentsmith/cli_scaffold.py` where `chosen_ides` is called.
   - Re-target `scripts/test/test_trajectory_evals.py` to read `agentsmith/cli_parser.py` where `"rag_poison", "trajectory"` lives.
   - Re-target all moved entries in `scripts/mutation_catalogue.py` to `cli_tenant.py`, `cli_scaffold.py`, or `cli_conformance.py` and keep every mutation intact and 100% caught.
7. **Update `docs/DESIGN.md`, `CHANGELOG.md`, and graph fixtures:**
   - List all four new `agentsmith/cli_*.py` modules in `docs/DESIGN.md`'s directory tree (`test_design_tree_drift.py`) and module table.
   - Ensure every `except ...: pass` in moved code carries `# fail-open: <reason>` (`test_bare_except_tree.py`).
   - Rebuild `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` `last_modified` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` after writing design and review records.

## Pillars

- P1 applies — `.agent-rfc/designs/split-cli.md` documents the split, re-exports, monkeypatch compatibility, and mutation/test re-targets before any gated file is edited.
- P2 applies — Ponytail 5-step analysis: (1) follows the Slice 3a/3b/3c split pattern (`gate_*.py`, `mutation_catalogue.py`, `gateway_*.py`); (2) pure Python stdlib + existing runtime deps only, zero new third-party dependencies; (3) four acyclic cohesive sibling modules plus one thin facade; (4) preserves all CLI subcommands, flags, exit codes, exact positional/keyword signatures, public/tested-private symbols, re-exports, and monkeypatch targets; (5) verified via KG impact and traceability graph checks.
- P3 n/a — no OpenTelemetry span names, resource attributes, or tracing exporters are modified; `_telemetry_conformance` moves verbatim into `agentsmith/cli_conformance.py`.
- P4 applies — verified by full `pytest` (after `git add` so tracked-file sweeps cover the new modules), `ruff check .`, `ruff check --select C901,PLR091x agentsmith/cli.py`, `mypy --python-version 3.12`, affected `scripts/mutation_check.py` suites, `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD`.
- P5 n/a — no operational history log format changes.
- P6 n/a — no CLI wording, prompts, or error messages change; all strings move verbatim.
- P7 applies — Python 3.11+ typed signatures with `from __future__ import annotations`; synchronous CLI entrypoints unchanged.
- P8 n/a — no OTLP wire attributes, instruments, or `contract/telemetry/v1` schema changes.
- P9 n/a — no multi-agent workflow or Temporal/Celery orchestration changes.
- P10 n/a — no LLM routing or cost-optimization changes.
- P11 applies — all tenant id validation, framework root checks, hook arming order, `stdin=sp.DEVNULL` security-port guard, and `chosen_ides` routing move verbatim.
- P12 applies — no credential is added, logged or changed. The tokens the CLI reads from the environment move verbatim and are never printed: `AGENTSMITH_RUNTIME_TOKEN` in `_cmd_runtime` and the receiver/sender/ops token variables in `_record_conformance` / `_ops_conformance` (`agentsmith/cli_conformance.py`), and `ops_contract.TOKEN_ENV` in `_cmd_ops_settings` (`agentsmith/cli.py`); covered by `scripts/test/test_cli_install.py` and the `ops_contract` and `security_contract` mutation suites (116/116 caught).
- P13 applies — every `scripts/mutation_catalogue.py` entry targeting moved code in `agentsmith/cli.py` is re-targeted to its new owning module (never removed or weakened) and verified caught.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are regenerated and committed with the change.
- P15 applies — exit codes, missing-vs-empty distinctions, `first_push_note`, and conformance refusal messages are preserved verbatim.
- P16 applies — `_run_tool` fail-open reporting, `install_gate_hooks` raising when hooks are missing, `write_scaffold_records` manifest vouching of earlier runs, and `init_tenant` validation-before-mkdir ordering are preserved verbatim.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `small-verified-slices` — Slice 3d decomposes only `agentsmith/cli.py`, completing Phase B's `python-monolith-splits` queue.
- `no-redundant-artifacts` — each moved function lives in one sibling module and is re-exported cleanly from `agentsmith/cli.py`.
- `single-source-of-truth` — tenant init, scaffold/governance, conformance ports, and argument parsing each have one owning module.
- `gate-integrity` — all mutation catalogue entries targeting moved functions are re-targeted (never weakened or dropped) and verified caught.
- `every-line-earns-its-place` — eliminates all Ruff `C901`/`PLR091x` findings in `agentsmith/cli.py`.
