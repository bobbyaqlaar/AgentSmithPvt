# Review — install conformance, trace flush, and security open-pipe fix (P1)

Design: `.agent-rfc/designs/install-conformance-and-trace-flush.md`. Launch gap-fix slice P1 (owner decision D7, targeting `4.1.2`), branched from `origin/main` (`287c2fd`, `v4.1.1`).

## Pass 1 — findings: 1

1. `every-line-earns-its-place` / `security-gates-in-ci` — **`scripts/test/test_security_port_agentic.py` raised `AssertionError` inside `except subprocess.TimeoutExpired` without `from None` (`ruff` `B904`) and only closed `proc.stdin` in `finally:`**, leaving `proc.stdout` and `proc.stderr` pipes unclosed on early exit. **Fix:** added `from None` to the `AssertionError` and closed `(proc.stdin, proc.stdout, proc.stderr)` in `finally:`.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`prove-it-fails-first`, `every-line-earns-its-place`, `no-copy-paste`, `ambiguous-signals`, `subprocess-gets-nothing`, `when-the-fallback-fails`, `gate-integrity`, `docs-match-behaviour`):

- **Release `contract/` & gate conformance:** `install-ai-stack.sh` already copies `$INSTALLER_DIR/contract/.` to `$FRAMEWORK_DIR/contract/`; `scripts/build_release_assets.sh` now enforces `contract/gate/v1/cases.json` in `agentsmith-source.tar.gz`; `scripts/check_release_install.sh` asserts `$HOME/.agent-framework/contract/gate/v1/cases.json` and runs `agentsmith conformance --port gate --provider "agentsmith gate"` without `AGENTSMITH_DIR`; `scripts/test/test_fresh_install.py` and `scripts/test/test_release_artifact_contract.py` pin all three.
- **`flush_tracing()`:** `agentsmith/tracing.py::flush_tracing(timeout_millis: int = 5000) -> bool` delegates to `opentelemetry.trace.get_tracer_provider().force_flush(timeout_millis)`, returns `False` (never raises, never falsely reports `True`) when OpenTelemetry is absent, the provider is non-flushable/proxy, or `force_flush` raises; `configure_tracing()`'s docstring notes `flush_tracing()` for short-lived scripts. Verified by `agentsmith/test/test_tracing.py`.
- **Open-pipe stdin hang:** `agentsmith/cli.py::_cmd_security()` passes `stdin=sp.DEVNULL` to `scripts/security_port.py` when no payload is given; `_stdin_request()` guards `sys.stdin.fileno()` against `(OSError, ValueError)` for non-fd streams; `scripts/security_port.py` reuses `agentsmith.cli._stdin_request()` instead of duplicating a pipe reader. Verified by `scripts/test/test_security_port_agentic.py` with an open stdin pipe kept open for both `agentsmith security check` and direct `scripts/security_port.py check`.
- **`CHANGELOG.md`:** updated under `## [Unreleased]` accurately matching shipped behaviour.
- **`ruff check .` (0.15.20)** and **`mypy` (1.14.1)**: 0 issues.

## Sign-off

Group 1 · DRY & shared code — [x] checked — `scripts/security_port.py` reuses `agentsmith/cli.py::_stdin_request()` rather than duplicating pipe-timeout logic (`no-copy-paste`); no dead code or redundant helpers added (`every-line-earns-its-place`).
Group 2 · Quality / safety — [x] checked — `flush_tracing()` fails open returning `False` on missing OTel, proxy provider, or raising `force_flush()` (`when-the-fallback-fails`); `_stdin_request()` guards non-fd streams; targeted and full `pytest` suites pass.
Group 3 · Architecture / hygiene — [x] checked — no new dependency or file added; `CHANGELOG.md` matches shipped behaviour (`docs-match-behaviour`); `contract/` release check uses existing `scripts/build_release_assets.sh` and `scripts/check_release_install.sh`.
Group 4 · Process — [x] checked — `.agent-rfc/designs/install-conformance-and-trace-flush.md` authored with all 14 pillars before editing gated files; prove-it-fails-first tests confirmed failing before fixes landed; Pass 2 ends with 0 findings; overlapping active reviews updated; `scripts/process_gate.py ci --base origin/main --head HEAD` passes.
Group 5 · Intuitive UI — [x] n/a — no UI screens or controls changed.
Group 6 · Signal integrity — [x] checked — `flush_tracing()` returns `False` (never `True`) when no flushable provider is installed (`ambiguous-signals`); `scripts/build_release_assets.sh` and `scripts/check_release_install.sh` actively fail on missing `contract/gate/v1/cases.json` or failing gate conformance (`gate-integrity`).
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — `_cmd_security()` passes `stdin=sp.DEVNULL` when no payload is given (`subprocess-gets-nothing`); `ruff check .` (0.15.20) and `mypy` (1.14.1) pass cleanly.
Group 9 · Regulation & compliance — [x] n/a — no compliance profile, audit trail, or regulatory evidence schema changed.
Group 10 · Code optimisation — [x] n/a — no hot-path or data-volume query changed; eliminating the open-pipe hang avoids infinite stalls.

Tests added: `scripts/test/test_fresh_install.py::test_release_install_ships_contract_and_checks_gate_conformance`, `scripts/test/test_release_artifact_contract.py::test_the_source_archive_unpacks_as_a_checkout` (`contract/gate/v1/cases.json` assertion), `agentsmith/test/test_tracing.py::test_flush_tracing_delegates_to_real_tracer_provider`, `agentsmith/test/test_tracing.py::test_flush_tracing_returns_false_for_proxy_or_raising_provider`, `scripts/test/test_security_port_agentic.py::test_security_check_does_not_hang_on_open_pipe_stdin`.
Mutation-checked: n/a — no curated mutation suite targets `flush_tracing`, `security_port.py` stdin handling, or `check_release_install.sh`; every new behaviour is directly pinned by prove-it-fails-first unit/subprocess tests.
Defect kind and siblings checked: open-pipe stdin hang (`sys.stdin.read()` on non-TTY pipes); grepped `sys.stdin.read` across `scripts/*.py` and `agentsmith/*.py` (`scripts/evals_port.py:370` and `scripts/rules_port.py:211` remain out of P1 scope — documented here as what this fix does NOT cover, while `scripts/process_gate.py` already uses `_payload_text` and `agentsmith/cli.py` uses `_stdin_request`); grepped `contract/` lookup helpers across `agentsmith/conformance.py` (all check `$AGENTSMITH_DIR`, package parent, and `~/.agent-framework`).
Reproduced before fixing: yes — all four new tests were run before applying the fixes and failed as expected (`contract/gate/v1/cases.json` missing from `build_release_assets.sh`, `ImportError: cannot import name 'flush_tracing'`, and `scripts/security_port.py check` timed out after 8s on an open stdin pipe).
Performance measured: n/a — no performance-sensitive path changed.
Security gates: `ruff check .` (0.15.20) passed; `mypy` (1.14.1) passed (0 issues in 52 source files).
Compliance evidence: n/a — no compliance obligation or provider-evidence control changed.
Manual-only levers: `prove-it-fails-first`, `every-line-earns-its-place`, `no-copy-paste`, `ambiguous-signals`, `subprocess-gets-nothing`, `when-the-fallback-fails`, `gate-integrity`, `docs-match-behaviour`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` gains the two P1 RFC nodes (`rfc:designs/install-conformance-and-trace-flush.md`, `rfc:reviews/install-conformance-and-trace-flush.md`, preserving `origin/main` timestamps on all unchanged nodes); `.agent-rfc/fixtures/trace_graph.json` rebuilt via `python3 scripts/trace_graph.py`.
Levers reviewed: `prove-it-fails-first`, `every-line-earns-its-place`, `no-copy-paste`, `ambiguous-signals`, `subprocess-gets-nothing`, `when-the-fallback-fails`, `gate-integrity`, `docs-match-behaviour`, `security-gates-in-ci`.

Gates run on the staged tree (Python 3.11.15 venv, `NO_PROXY=127.0.0.1,localhost`): targeted 6-file suite (`164 passed` in 79.98s: `test_fresh_install.py`, `test_release_artifact_contract.py`, `test_tracing.py`, `test_security_port_agentic.py`, `test_trace_graph.py`, `test_process_gate.py`); full `pytest -q` (`3644 passed, 23 skipped, 0 failed` in 999.97s); `ruff check .` (0.15.20, all checks passed); `mypy` (1.14.1, 0 issues in 52 source files); `scripts/trace_graph.py --check` (passed); `scripts/verify_system.py --check-kg` (passed, 827 nodes / 1290 edges, `origin/main` timestamps preserved on unchanged nodes); `scripts/process_gate.py ci --base origin/main --head HEAD` (passed).

KG query: kg:07cf56db021e

## Pass 3 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): agentsmith/cli.py::_stdin_request and scripts/security_port.py both delegate bounded stdin reading to agentsmith/_stdlib.py::read_bounded_stdin (via scripts/_shared.py); open-pipe protection preserved and extended to evals_port and rules_port. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 4 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.

## Pass 5 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.
