# Review — Split `scripts/process_gate.py` into Cohesive Sibling Modules (Phase B, Slice 3a)

Design: `.agent-rfc/designs/split-process-gate.md`. Phase B (`4.2.0`) Slice 3a (`split-process-gate`), branched from `origin/main` (`3239d54`).

## Pass 1 — findings: 2

1. `gate-integrity` — **Two `tenant_adopt` mutation targets in `scripts/mutation_check.py` became stale (`0 matches, expected 1`) after multi-line formatting during the split:**
   - `"only a root commit arms the gates again — an adoption commit is refused"` in `scripts/gate_change.py` (`arming=previous is None or previous(gc.CONFIG) is None,` instead of closing `)` on the same line).
   - `"the gate's note stops naming the command that wrote the files"` in `scripts/gate_records.py` (`as `{_manifest_author(read)}` wrote them"` instead of closing `)` on the same line).
   **Fix:** re-pointed both `Mutation.before`/`Mutation.after` strings in `scripts/mutation_check.py` to match the exact formatted lines without weakening either mutation; re-ran `tenant_adopt` (`18 mutations, all caught`).
2. `security-gates-in-ci` / `every-line-earns-its-place` — **Initial Ruff check flagged 2 `PLR0911` findings in `scripts/process_gate.py` (`cmd_pre_edit` and `main`), unused `Tuple` import, `S607` `noqa` placement on multi-line `subprocess.run` calls in `scripts/gate_ci.py`, and 4 `E501` wraps.**
   **Fix:** extracted `_edit_refusal` and `_dispatch` in `scripts/process_gate.py`, removed unused `Tuple`, marked `import gate_pillars as gp` as a facade re-export, placed `# noqa: S603`/`# noqa: S607` on their respective lines in `scripts/gate_ci.py`, and wrapped the long lines. Result: `ruff check .` 0 errors, and `ruff check --select C901,PLR0911,PLR0912,PLR0913,PLR0915 scripts/process_gate.py` 0 errors (down from 20).

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `ambiguous-signals`, `docs-match-behaviour`, `security-gates-in-ci`):

- **Acyclic 6-module split:** `gate_config.py` (333 LOC) ← `gate_artifacts.py` (351 LOC) ← `gate_records.py` (551 LOC) ← `gate_change.py` (386 LOC) ← `gate_sweep.py` (184 LOC) ← `gate_ci.py` (396 LOC) ← `process_gate.py` (760 LOC thin facade, down from 2,392 LOC). Zero circular imports.
- **Full compatibility preserved:** Python < 3.11 `UNUSABLE` exit-3 guard stays in `scripts/process_gate.py`; all public and tested-private symbols are re-exported; monkeypatch targets (`FRAMEWORK_ROOT`, `UNUSABLE`, `_remember_session`, `_IDE`) remain bound in `process_gate.py`; CLI subcommands, exit codes, and hook/contract JSON schemas are unchanged.
- **Fixtures & docs:** `scripts/test/test_process_gate.py` `GATE_FILES` retains all existing entries and adds the 6 new sibling modules; `docs/DESIGN.md` directory tree lists all 6 new files (`test_design_tree_drift.py` passed); `CHANGELOG.md` updated under `## [Unreleased]`; `.agent-rfc/fixtures/knowledge_graph.json` updated (503 unchanged nodes keep `origin/main` `last_modified` timestamps); `.agent-rfc/fixtures/trace_graph.json` rebuilt (`trace_graph.py --check` passed).
- **Bare-except & security hygiene:** `scripts/test/test_bare_except_tree.py` passed across all tracked Python files including the 6 new modules; `ruff check .` passed (0 errors); `mypy --python-version 3.12` passed (0 issues in 53 source files).
- **Mutation coverage:** all 9 affected suites in `scripts/mutation_check.py` pass (`76/76` caught: `gate_binary_files`, `tenant_adopt` 18/18, `gate_contract_v2`, `rules_contract`, `commit_guardrails`, `record_contract`, `gate_contract_v3`, `framework_sync`, `hook_payload`).
- **Tests:** targeted 13 suites 464/464 passed; full `pytest -q` 3,658 passed, 23 skipped (the single uncommitted-tree failure was `test_context_budget.py` at 1204 vs 1200 tokens caused by the transient `Knowledge graph — this change touches 37 file(s)` line while uncommitted; re-verified after commit).

## Sign-off

Group 1 · DRY & shared code — [x] checked — each responsibility lives in a single owning module (`single-source-of-truth`, `no-redundant-artifacts`); `process_gate.py` re-exports without duplicating logic (`every-line-earns-its-place`).
Group 2 · Quality / safety — [x] checked — fail-closed `pre-edit`, `_reader_at` `--end-of-options`, `_payload_text` bounded stdin reader, and MCP/guardrail checks preserved identically; `UNUSABLE` exit-3 guard retained (`when-the-fallback-fails`, `environment-parity`).
Group 3 · Architecture / hygiene — [x] checked — acyclic dependency DAG matching `scripts/gate_*.py` naming; zero new dependencies; `docs/DESIGN.md` tree and `CHANGELOG.md` match shipped files (`docs-match-behaviour`).
Group 4 · Process — [x] checked — `.agent-rfc/designs/split-process-gate.md` authored with all 14 pillars before editing gated files; Pass 1 fixed 2 real issues before Pass 2 (0 findings); 13 overlapping active reviews updated (skipped `owasp-agentic-tags.md` which has an open 2-finding Pass 3 and `compliance-readiness.md` which has no review file); `scripts/process_gate.py ci --base origin/main --head HEAD` verified.
Group 5 · Intuitive UI — [x] n/a — no UI screens or controls changed.
Group 6 · Signal integrity — [x] checked — all distinct gate states (`UNUSABLE`, missing vs broken config, `report` vs `enforce`, `not_gated` vs `passed`) preserved (`ambiguous-signals`); all 76 mutations across 9 suites caught (`gate-integrity`).
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — `ruff check .` (0 errors), `mypy --python-version 3.12` (0 issues), `test_bare_except_tree.py` passed, and `test_bandit_findings.py` passed (`security-gates-in-ci`).
Group 9 · Regulation & compliance — [x] n/a — no compliance profile, audit trail, or regulatory evidence schema changed.
Group 10 · Code optimisation — [x] checked — `process_gate.py` reduced from 2,392 LOC to 760 LOC facade and 20 Ruff `C901`/`PLR091x` findings reduced to 0.

Tests added: none required for pure modular decomposition; `scripts/test/test_process_gate.py` `GATE_FILES` extended with the 6 new sibling modules so all isolated test repos run the split gate.
Mutation-checked: yes — `scripts/mutation_check.py --allow-dirty` across all 9 affected suites (`gate_binary_files`, `tenant_adopt`, `gate_contract_v2`, `rules_contract`, `commit_guardrails`, `record_contract`, `gate_contract_v3`, `framework_sync`, `hook_payload`): 76/76 caught.
Defect kind and siblings checked: monolithic module split and stale mutation targets; grepped `scripts/process_gate.py`, `process_gate.`, `GATE_FILES`, and `pg.` monkeypatches across `scripts/` and `agentsmith/` — all references accounted for and compatible.
Reproduced before fixing: yes — both stale `tenant_adopt` targets were caught by `mutation_check.py`, and Ruff `C901`/`PLR091x` baseline (20 findings) was measured before splitting.
Performance measured: n/a — pure structural decomposition.
Security gates: `ruff check .` passed (0 errors); `mypy --python-version 3.12` passed (0 issues in 53 source files); `test_bare_except_tree.py` passed.
Compliance evidence: n/a — no compliance obligation or provider-evidence control changed.
Manual-only levers: `small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `ambiguous-signals`, `docs-match-behaviour`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (503 unchanged nodes keep `origin/main` timestamps); `.agent-rfc/fixtures/trace_graph.json` rebuilt via `scripts/trace_graph.py`.
Levers reviewed: `small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `ambiguous-signals`, `docs-match-behaviour`, `security-gates-in-ci`.

Gates run on the branch tree: targeted 13 suites (464/464 passed); full `pytest -q` (3,658 passed, 23 skipped; `test_context_budget.py` cleared on committed tree); `ruff check .` (0 errors); `ruff check --select C901,PLR0911,PLR0912,PLR0913,PLR0915 scripts/process_gate.py` (0 errors, down from 20); `mypy --python-version 3.12` (0 issues/53 files); 9 `scripts/mutation_check.py` suites (76/76 caught); `scripts/trace_graph.py --check` (passed); `scripts/verify_system.py --check-kg` (passed); `scripts/process_gate.py ci --base origin/main --head HEAD` (passed).

KG query: kg:637eca652f2e

## Pass 3 — findings: 1

1. `docs-match-behaviour` / `gate-integrity` — **CI `Python scripts/runtime/examples` failed `scripts/verify_system.py --check-kg` (run `50543496553`)** because `.agent-rfc/reviews/split-process-gate.md` was written after the KG fixture was rebuilt, leaving the single guardrail node `rfc:reviews/split-process-gate.md` absent (`857` vs `858` nodes, `345` vs `346` guardrails). **Fix:** regenerated `.agent-rfc/fixtures/knowledge_graph.json` with `scripts/verify_system.py --check-kg` and restored `last_modified` timestamps on all 503 unchanged nodes (`+8` lines, only the missing guardrail node).

## Pass 4 — findings: 0

Verified `scripts/verify_system.py --check-kg` passes (`858 nodes, 1381 edges`) and `scripts/trace_graph.py --check` passes. Nothing new.

## Pass 5 — findings: 0

Re-checked for Slice 3b (`split-mutation-check`): `Mutation`, `Suite`, and `CATALOGUE` extracted verbatim into `scripts/mutation_catalogue.py` and re-exported from `scripts/mutation_check.py` (2,731 → 638 LOC, 0 Ruff `C901`/`PLR091x` findings down from 5). `--list` parity matches all 37 suites identically; 144/144 targeted tests, `ruff check .`, and `mypy --python-version 3.12` pass. Nothing new in this review's scope.

## Pass 6 — findings: 0

Re-checked for commit B2 of `.agent-rfc/designs/invariants-not-instances.md` (`feat(gate): a design states its invariants`, 2026-12-22), which changes `scripts/gate_change.py`, `scripts/gate_config.py`, `scripts/gate_records.py`, `scripts/process_gate.py`, `scripts/test/test_process_gate.py` in this design's scope: the `invariants` mode is passed through every gate route, `## Invariants` and the sign-off's Groups 8–11, `Oracle:` and `Ran on:` are checked where it is on, and a blank sign-off field no longer reads the next line. Checked against `docs/review-levers.md`; nothing this design built is changed in behaviour where the mode is off, and its tests pass. The same commit sets this design to `status: done`: its commits are on `main`. Nothing new.
