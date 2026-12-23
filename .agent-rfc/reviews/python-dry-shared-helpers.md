# Review — Python DRY shared helpers (Phase B, Slice 2)

Design: `.agent-rfc/designs/python-dry-shared-helpers.md`. Phase B (`4.2.0`) Slice 2 (`python-dry-shared-helpers`), branched from `origin/main` (`51405a1`).

## Pass 1 — findings: 2

1. `when-the-fallback-fails` / `environment-parity` — **`scripts/_shared.py` raised `ModuleNotFoundError` at import time when `agentsmith/` was deleted from a synthetic repo without an installed `agentsmith` package** (`scripts/test/test_process_gate.py::test_session_start_says_when_gate_spans_are_not_emitted` deletes `gated_repo/agentsmith` and invokes `scripts/process_gate.py`). **Fix:** guarded `_stdlib()` in `scripts/_shared.py` to return `None` when neither the co-located `agentsmith/_stdlib.py` nor an installed `agentsmith._stdlib` module is present, with `_degraded_read_stdin` fallback for `read_bounded_stdin` and explicit `ImportError` on missing stdlib helpers.
2. `environment-parity` / `every-line-earns-its-place` — **`scripts/generate-ide-config.py::_detect_stack` inserted `scripts/` onto `sys.path` without removing it**, failing `agentsmith/test/test_framework_scripts_path.py::test_adopt_and_sync_leave_sys_path_as_they_found_it`. **Fix:** wrapped `sys.path.insert(0, scripts_dir)` in `try / finally` so `sys.path` is restored when `scripts_dir` was added by `_detect_stack`.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`no-copy-paste`, `merge-the-right-copy`, `single-source-of-truth`, `every-line-earns-its-place`, `when-the-fallback-fails`, `gate-integrity`, `ambiguous-signals`, `environment-parity`, `docs-match-behaviour`, `security-gates-in-ci`):

- **Pure-stdlib single source of truth (`agentsmith/_stdlib.py`):** zero third-party or `agentsmith` package imports (pinned by `test_stdlib_module_imports_zero_third_party_or_runtime_packages` and `test_shared_imports_only_stdlib`); loaded directly by path via `scripts/_shared.py::load_module_from_path` (sole `spec_from_file_location` site in `scripts/`, pinned by `test_security_registry.py`).
- **URL helpers (`web_url_refusal`, `display_url`, `is_web_url`, `unopenable`, `NoRedirect`):** re-exported identically by `agentsmith/compliance.py` and `scripts/_shared.py` (identity pinned in `agentsmith/test/test_stdlib_helpers.py`; egress parity pinned in `agentsmith/test/test_https_only_egress.py`).
- **Dotenv parser (`_dotenv_value`):** re-exported identically by `agentsmith/config.py` and `scripts/_shared.py` (pinned by `test_dotenv_parsers_agree` and `test_standalone_without_runtime.py`).
- **Stack detection (`_detect_stack`):** `agentsmith/adopt.py::_detect_stack` and `scripts/generate-ide-config.py::_detect_stack` both delegate to `detect_stack` (`(Optional[str], str)`), preserving `AdoptError` in `adopt.py`, `"generic"` fallback in `generate-ide-config.py`, and clean `sys.path` restoration.
- **Security runner `_declared` boilerplate:** `scripts/security/runners/_shared.py::declared_mode_check` consolidates provider-in-scope self-check + `declared_choice` across `moderation_hook.py`, `prompt_guard.py`, and `pii_precall.py`, preserving exact messages and evidence keys.
- **JSON HTTP response helper (`_json`):** `agentsmith/runtime_server.py::Handler._json` (`default=str`, optional extra headers) and `agentsmith/replay_webhook_server.py::ReplayHandler._json` both delegate to `agentsmith/_stdlib.py::send_json_response`.
- **Bounded `stdin` reader (`read_bounded_stdin`):** unified across `agentsmith/cli.py::_stdin_request` (4 callers), `scripts/process_gate.py::_payload_text` (3 call sites, preserving exact timeout stderr notice), and `scripts/{security_port,evals_port,rules_port}.py` (eliminating open-pipe hangs on `evals_port.py` and `rules_port.py`).
- **Mutation suites (`scripts/mutation_check.py`):** `hook_payload` (5/5 caught) and `security_contract` (16/16 caught) re-targeted to the consolidated helper definitions and verified 21/21 caught.
- **`CHANGELOG.md`:** updated under `## [Unreleased]` accurately matching shipped behaviour.

## Sign-off

Group 1 · DRY & shared code — [x] checked — all six duplicated Python helper families consolidated into `agentsmith/_stdlib.py` and `scripts/security/runners/_shared.py::declared_mode_check` (`no-copy-paste`, `single-source-of-truth`, `merge-the-right-copy`); unused imports removed (`every-line-earns-its-place`).
Group 2 · Quality / safety — [x] checked — `scripts/_shared.py` degrades cleanly if `agentsmith/` is absent (`when-the-fallback-fails`); `scripts/generate-ide-config.py::_detect_stack` restores `sys.path` (`environment-parity`); full `pytest` suite passes.
Group 3 · Architecture / hygiene — [x] checked — no new third-party dependencies; `agentsmith/` remains independent of `scripts/` and `scripts/_shared.py` keeps zero `agentsmith` package imports in `sys.modules`; `CHANGELOG.md` matches shipped behaviour (`docs-match-behaviour`).
Group 4 · Process — [x] checked — `.agent-rfc/designs/python-dry-shared-helpers.md` authored with all 14 pillars before editing gated files; Pass 1 caught 2 real defects fixed before Pass 2 (0 findings); overlapping active reviews updated; `scripts/process_gate.py ci --base origin/main --head HEAD` passes.
Group 5 · Intuitive UI — [x] n/a — no UI screens or controls changed.
Group 6 · Signal integrity — [x] checked — `detect_stack` returns `None` (never `"generic"`) for unknown stacks and `read_bounded_stdin` fires `on_timeout` only on deadline expiry with zero bytes (`ambiguous-signals`); `mutation_check.py` suites `hook_payload` and `security_contract` re-targeted and verified 21/21 caught (`gate-integrity`).
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — `display_url` / `unopenable` credential redaction, `is_web_url` HTTPS-or-loopback checks, `declared_mode_check` enforcement, and bounded stdin reads verified; `ruff check .` and `mypy` pass with 0 issues (`security-gates-in-ci`).
Group 9 · Regulation & compliance — [x] n/a — no compliance profile, audit trail, or regulatory evidence schema changed.
Group 10 · Code optimisation — [x] checked — removed duplicated implementations across 13 modules (`delete-before-optimise`) with no hot-path regressions.

Tests added: `agentsmith/test/test_stdlib_helpers.py` (`test_compliance_and_config_reexport_single_stdlib_implementations`, `test_stdlib_module_imports_zero_third_party_or_runtime_packages`, `test_detect_stack_and_callers_agree`, `test_send_json_response_headers_and_default_serializer`, `test_read_bounded_stdin_handles_stringio_eof_and_open_pipe`, `test_port_scripts_do_not_hang_on_open_pipe_stdin`, `test_declared_mode_check_shared_skeleton`).
Mutation-checked: yes — `scripts/mutation_check.py --allow-dirty hook_payload security_contract` (`21 mutations, all caught`: 16/16 `security_contract`, 5/5 `hook_payload`).
Defect kind and siblings checked: duplicated Python helpers across the `agentsmith/` ↔ `scripts/` boundary and bounded stdin readers; grepped `web_url_refusal`, `display_url`, `_dotenv_value`, `_detect_stack`, `_declared`, `def _json(`, `sys.stdin.read(`, and `isatty()` across `agentsmith/` and `scripts/` — all targeted siblings consolidated; `scripts/agent_tokens.py::_json(path: Path)` is a file reader (not an HTTP helper) and left untouched.
Reproduced before fixing: yes — Pass 1 defects reproduced directly by `test_session_start_says_when_gate_spans_are_not_emitted` and `test_adopt_and_sync_leave_sys_path_as_they_found_it` before fixes landed.
Performance measured: n/a — pure helper consolidation; open-pipe port tests confirm bounded return well below timeout.
Security gates: `ruff check .` passed (0 errors); `mypy --python-version 3.14` passed (0 issues in 53 source files) and `mypy --python-version 3.11 --no-site-packages` passed (0 issues in all 7 edited `agentsmith/` files).
Compliance evidence: n/a — no compliance obligation or provider-evidence control changed.
Manual-only levers: `no-copy-paste`, `merge-the-right-copy`, `single-source-of-truth`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `ambiguous-signals`, `gate-integrity`, `docs-match-behaviour`, `delete-before-optimise`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` updated (preserving `origin/main` timestamps on unchanged nodes); `.agent-rfc/fixtures/trace_graph.json` rebuilt via `scripts/trace_graph.py`.
Levers reviewed: `no-copy-paste`, `merge-the-right-copy`, `single-source-of-truth`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `ambiguous-signals`, `gate-integrity`, `docs-match-behaviour`, `security-gates-in-ci`, `delete-before-optimise`.

Gates run on the branch tree: targeted pytest suites + full `pytest -q` (all non-skipped tests pass, 0 failed); `ruff check .` (0 errors); `mypy` (0 issues); `scripts/mutation_check.py --allow-dirty hook_payload security_contract` (21/21 caught); `scripts/trace_graph.py --check` (passed); `scripts/verify_system.py --check-kg` (passed); `scripts/process_gate.py ci --base origin/main --head HEAD` (passed).

KG query: kg:6618fea3af57

## Pass 3 — findings: 2

1. `security-gates-in-ci` / `when-the-fallback-fails` — **`agentsmith/_stdlib.py:219` had `except (AttributeError, OSError, ValueError): pass` without a `# fail-open:` justification comment**, failing `scripts/test/test_bare_except_tree.py` once `agentsmith/_stdlib.py` was git-tracked in CI. **Fix:** added `# fail-open: stream without isatty() falls through to read`.
2. `docs-match-behaviour` — **`agentsmith/_stdlib.py` was omitted from `docs/DESIGN.md`'s second-level directory tree**, failing `scripts/test/test_design_tree_drift.py` once tracked in CI. **Fix:** added `agentsmith/_stdlib.py` to `docs/DESIGN.md`'s `agentsmith/` tree.

## Pass 4 — findings: 0

Verified `ruff check .` (0 errors), `scripts/test/test_bare_except_tree.py`, `scripts/test/test_design_tree_drift.py`, `agentsmith/test/test_stdlib_helpers.py` (28 passed), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD`. Nothing new.

## Pass 5 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.

## Pass 6 — findings: 0

Re-checked for Slice 3b (`split-mutation-check`): `Mutation`, `Suite`, and `CATALOGUE` extracted verbatim into `scripts/mutation_catalogue.py` and re-exported from `scripts/mutation_check.py` (2,731 → 638 LOC, 0 Ruff `C901`/`PLR091x` findings down from 5). `--list` parity matches all 37 suites identically; 144/144 targeted tests, `ruff check .`, and `mypy --python-version 3.12` pass. Nothing new in this review's scope.

## Pass 7 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Pass 8 — findings: 0

Re-checked for commit B2 of `.agent-rfc/designs/invariants-not-instances.md` (`feat(gate): a design states its invariants`, 2026-12-22), which changes `scripts/process_gate.py` in this design's scope: the `invariants` mode is passed through every gate route, `## Invariants` and the sign-off's Groups 8–11, `Oracle:` and `Ran on:` are checked where it is on, and a blank sign-off field no longer reads the next line. Checked against `docs/review-levers.md`; nothing this design built is changed in behaviour where the mode is off, and its tests pass. The same commit sets this design to `status: done`: its commits are on `main`. Nothing new.
