# Review — Split `scripts/mutation_check.py` Catalogue and Reduce Complexity (Phase B, Slice 3b)

Design: `.agent-rfc/designs/split-mutation-check.md`. Phase B (`4.2.0`) Slice 3b (`split-mutation-check`), branched from `origin/main` (`5dfe1db`).

## Pass 1 — findings: 1

1. `every-line-earns-its-place` — **Initial `_validate_and_restore` extraction triggered Ruff `PLR0913` (7 arguments > 5)** after decomposing `_recover_journal` in `scripts/mutation_check.py`. **Fix:** passed the parsed `entry` dict directly into `_validate_and_restore(entry, refuse)` (2 arguments) while preserving every validation check, refusal message, and recovery path. Re-verified `ruff check --select C901,PLR0911,PLR0912,PLR0913,PLR0915 scripts/mutation_check.py` → 0 errors.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `docs-match-behaviour`, `security-gates-in-ci`):

- **Verbatim extraction:** `Mutation`, `Suite`, and `CATALOGUE` (2,132 LOC) moved into `scripts/mutation_catalogue.py` and re-exported from `scripts/mutation_check.py` (2,731 → 638 LOC). `--list` output diff against baseline is empty across all 37 suites.
- **Monkeypatch & CLI compatibility:** `REPO`, `_pytest`, `subprocess`, `changed_files`, `triggers`, `select_suites`, `shard`, `run_suite`, and all journal helpers remain directly in `scripts/mutation_check.py`; `test_mutation_check_scope.py` updated to copy `mutation_catalogue.py` alongside `mutation_check.py` in its standalone temp repo.
- **Fixtures & docs:** `docs/DESIGN.md` directory tree lists `scripts/mutation_catalogue.py` (`test_design_tree_drift.py` passed); `CHANGELOG.md` updated under `## [Unreleased]`; `.agent-rfc/fixtures/knowledge_graph.json` (unchanged `last_modified` timestamps preserved) and `.agent-rfc/fixtures/trace_graph.json` rebuilt after writing all design and review records.
- **Verification:** `ruff check .` (0 errors); `ruff check --select C901,PLR0911,PLR0912,PLR0913,PLR0915 scripts/mutation_check.py` (0 errors, down from 5); `mypy --python-version 3.12` (0 issues in 53 source files); 144/144 targeted tests passed (`test_mutation_check_journal.py`, `test_mutation_check_scope.py`, `test_design_tree_drift.py`, `test_bare_except_tree.py`, `test_gate_steps.py`, `test_gate_models.py`).

## Pass 3 — findings: 0

Re-reviewed scripts/mutation_catalogue.py after Slice 3c (`split-llm-gateway`): module decomposition preserves all public symbols, re-exports, telemetry/span attributes, kill-switch and egress invariants, `REVIEWED_DYNAMIC` inventory, and `mutation_catalogue.py` targets (`degraded_defaults` 12/12 + `ops_contract` 7/7 caught). See `.agent-rfc/reviews/split-llm-gateway.md`.

## Pass 4 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — `Mutation`, `Suite`, and `CATALOGUE` live solely in `scripts/mutation_catalogue.py` and are re-exported from `scripts/mutation_check.py` (`single-source-of-truth`, `no-redundant-artifacts`).
Group 2 · Quality / safety — [x] checked — crash-recovery journal (`_write_journal`, `_recover_journal`, `_validate_and_restore`, `_clear_journal`) and signal-restore handlers remain intact inside `scripts/mutation_check.py` (`when-the-fallback-fails`).
Group 3 · Architecture / hygiene — [x] checked — zero new dependencies; `docs/DESIGN.md` tree and `CHANGELOG.md` match shipped files (`docs-match-behaviour`).
Group 4 · Process — [x] checked — `.agent-rfc/designs/split-mutation-check.md` authored with all 14 pillars before editing gated files; Pass 1 fixed `PLR0913` before Pass 2 (0 findings); 5 overlapping active reviews updated; `scripts/process_gate.py ci --base origin/main --head HEAD` passes.
Group 5 · Intuitive UI — [x] n/a — no UI screens or controls changed.
Group 6 · Signal integrity — [x] checked — `--list` parity confirmed identical across all 37 suites and `--changed-since` skipped-suite reporting preserved (`gate-integrity`, `ambiguous-signals`).
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — `ruff check .` (0 errors), `mypy --python-version 3.12` (0 issues), and `test_bare_except_tree.py` passed (`security-gates-in-ci`).
Group 9 · Regulation & compliance — [x] n/a — no compliance profile, audit trail, or regulatory evidence schema changed.
Group 10 · Code optimisation — [x] checked — `scripts/mutation_check.py` reduced from 2,731 LOC to 638 LOC and Ruff `C901`/`PLR091x` findings reduced from 5 to 0.

Tests added: none required for pure data extraction and helper decomposition; updated `scripts/test/test_mutation_check_scope.py` to copy `scripts/mutation_catalogue.py` alongside `scripts/mutation_check.py`.
Mutation-checked: no — pure data extraction (`CATALOGUE` moved verbatim) verified via exact `--list` diff parity and all 144 targeted tests including `test_mutation_check_journal.py` and `test_mutation_check_scope.py`.
Defect kind and siblings checked: monolithic data/runner file and `C901`/`PLR091x` hotspots; grepped `mutation_check` across `scripts/test/` and `.github/workflows/` — all callers and monkeypatch targets preserved.
Reproduced before fixing: yes — Ruff baseline reported 5 `C901`/`PLR091x` findings; Pass 1 reproduced `PLR0913` on `_validate_and_restore`.
Performance measured: n/a — pure structural extraction.
Security gates: `ruff check .` passed (0 errors); `mypy --python-version 3.12` passed (0 issues in 53 source files); `test_bare_except_tree.py` passed.
Compliance evidence: n/a — no compliance obligation or provider-evidence control changed.
Manual-only levers: `small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `docs-match-behaviour`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (unchanged `last_modified` timestamps preserved); `.agent-rfc/fixtures/trace_graph.json` rebuilt via `scripts/trace_graph.py`.
Levers reviewed: `small-verified-slices`, `no-redundant-artifacts`, `single-source-of-truth`, `gate-integrity`, `every-line-earns-its-place`, `when-the-fallback-fails`, `environment-parity`, `docs-match-behaviour`, `security-gates-in-ci`.

Gates run on the branch tree: 144/144 targeted pytest passed; `--list` exact parity (37 suites); `ruff check .` (0 errors); `ruff check --select C901,PLR0911,PLR0912,PLR0913,PLR0915 scripts/mutation_check.py` (0 errors, down from 5); `mypy --python-version 3.12` (0 issues/53 files); `scripts/verify_system.py --check-kg` (passed); `scripts/trace_graph.py --check` (passed); `scripts/process_gate.py ci --base origin/main --head HEAD` (passed).

KG query: kg:9623fa18cbaf
