# Review — release 4.1.1

Design: `.agent-rfc/designs/release-4-1-1.md`. Phase A slice A9 (burn-down `s43`, owner decision D1: release number 4.1.1),
branched from `origin/main` (`e57f843`, after PR #155 A8 merged by rebase).

## Pass 1 — findings: 2

1. `docs-match-behaviour` — **`CHANGELOG.md`'s `DEP-1` entry still claimed PYSEC-2026-4405 "stays open in the backlog"**,
   contradicting `docs/PRODUCT_ARCHIVE.md` (PR #144 closed `DEP-1` after upstream PR #67 `20b2e23` fixed 4405 and it was
   verified against released memoryviews and closed `mmap`). **Fix:** updated the `DEP-1` bullet in `CHANGELOG.md` to match
   PR #144 and `docs/PRODUCT_ARCHIVE.md`.
2. `docs-match-behaviour` — **`README.md` › "Where AgentSmith stands" still listed `the kill switch` under "Not yet"**,
   even though A5 (PR #150) shipped the off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL`
   is declared). **Fix:** removed `the kill switch` from "Not yet" and updated the section to summarize 4.1.1 (Phase A).

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`docs-match-behaviour`, `pin-unremovable-duplicates`, `two-owners-two-cadences`,
`runnable-docs`, `gate-integrity`, `backlog-discipline`):

- Version strings: `pyproject.toml` (`4.1.1`), `install-ai-stack.sh` (`FRAMEWORK_VERSION="4.1.1"`), `docs/DESIGN.md`
  (`**Version:** 4.1.1`), and `README.md` (`setup-agentsmith@v4.1.1`) all agree; `scripts/test/test_version_consistency.py`
  passes.
- `CHANGELOG.md` and `docs/DESIGN.md` `4.1.x` Compatibility Matrix rows are byte-identical and keep `Min LangGraph = 1.2`
  and `Node 22.6` (`scripts/test/test_requirement_ranges.py` passes). `CHANGELOG.md` keeps an empty `## [Unreleased]` above
  `## [4.1.1] — 2026-12-15` and accurately covers A1–A8 plus post-4.1.0 fixes (`AGENTIC-1`/`AGENTIC-2`, `DEP-1`,
  `upgrade-noop`, `docs-sync`).
- `docs/UserManual.md` references to `4.1.0` ("4.1.0 or later", "Preview in 4.1.0", "In 4.1.0 it cannot run on a runner
  with no route to the internet") remain accurate.
- `.github/workflows/release.yml` names no version and is unchanged; `scripts/test/test_release_artifact_contract.py` and
  `scripts/compliance_port.py provider-evidence` pass (with `OB-AUDIT-COVERAGE` explicitly reported as `known gap`).
- `docs/PRODUCT_BACKLOG.md` ("Current state" and Phase A item 9) and `docs/PRODUCT_ARCHIVE.md` (`## Release 4.1.1 (2026-12-15)`,
  append-only) match `main` (`e57f843`).
- `.agent-rfc/fixtures/knowledge_graph.json` is unchanged (`verify_system.py --check-kg` passes; fixture restored to
  `origin/main` timestamps). `.agent-rfc/fixtures/trace_graph.json` is rebuilt from the staged tree (`trace_graph.py --check`
  passes).

## Pass 3 — findings: 1

1. `gate-integrity` — **`scripts/verify_system.py --check-kg` reported `.agent-rfc/fixtures/knowledge_graph.json` stale after committing**, because `map_codebase.py` indexes the two newly committed RFC files (`rfc:designs/release-4-1-1.md` and `rfc:reviews/release-4-1-1.md`). **Fix:** added `.agent-rfc/fixtures/knowledge_graph.json` to `.agent-rfc/designs/release-4-1-1.md` scope and P14, kept the 2 new nodes (+16 lines) while restoring `origin/main` timestamps on all unchanged nodes, added Pass 4 to overlapping active review `.agent-rfc/reviews/sync-refreshes-rule-files.md`, rebuilt `.agent-rfc/fixtures/trace_graph.json`, and updated `KG query:` across all overlapping active reviews.

## Pass 4 — findings: 0

Re-checked after Pass 3's fix: `.agent-rfc/fixtures/knowledge_graph.json` diff is strictly +16 lines (the two new RFC nodes `rfc:designs/release-4-1-1.md` and `rfc:reviews/release-4-1-1.md`; 0 timestamp churn on unchanged nodes); `scripts/verify_system.py --check-kg`, `scripts/trace_graph.py --check`, and `scripts/process_gate.py ci --base origin/main --head HEAD` all pass cleanly.

## Sign-off

Group 1 · DRY & shared code — [x] checked — no code duplicated; `CHANGELOG.md` and `docs/DESIGN.md` keep byte-identical `4.1.x` compatibility rows (`pin-unremovable-duplicates`), and `test_version_consistency.py` / `test_requirement_ranges.py` pin version and floor copies across `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`, `CHANGELOG.md`, and `portal/package.json`.
Group 2 · Quality / safety — [x] checked — `scripts/test/test_version_consistency.py`, `scripts/test/test_release_artifact_contract.py`, `scripts/test/test_requirement_ranges.py`, `scripts/test/test_trace_graph.py`, `scripts/test/test_gate_artifacts.py`, `scripts/test/test_process_gate.py`, and the full `pytest` suite pass on the staged tree (exact counts in Gates below).
Group 3 · Architecture / hygiene — [x] checked — no package added, removed, or changed; neither lock file modified; minimal release-cut diff only.
Group 4 · Process — [x] checked — `.agent-rfc/designs/release-4-1-1.md` written with all 14 pillars before editing gated files; `.agent-rfc/reviews/release-4-1-1.md` ends in a 0-finding pass with complete Sign-off; overlapping active reviews updated; `.agent-rfc/fixtures/trace_graph.json` rebuilt; `scripts/process_gate.py ci --base origin/main --head HEAD` passes.
Group 5 · Intuitive UI — [x] n/a — no UI screens or controls changed.
Group 6 · Signal integrity — [x] gap: `README.md`'s pinned setup step (`setup-agentsmith@v4.1.1`) and "Latest release: 4.1.1" refer to tag `v4.1.1`, which does not exist until the release PR merges by rebase and the owner pushes tag `v4.1.1`. Same arrangement as 4.1.0; the gap closes when `v4.1.1` is tagged and `release.yml`'s `verify-published-release` job runs `scripts/check_release_install.sh` against the published URL. `docs/PRODUCT_BACKLOG.md` explicitly notes `v4.1.0` remains the latest tagged release until `v4.1.1` is tagged.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — `.github/workflows/release.yml` and `scripts/build_release_assets.sh` unchanged; `scripts/test/test_release_artifact_contract.py` verifies all release assets and checksums; `ruff check .` (0.15.20) and `mypy` (1.14.1) pass cleanly.
Group 9 · Regulation & compliance — [x] checked — `scripts/compliance_port.py provider-evidence` passes with `OB-AUDIT-COVERAGE` explicitly declared as `known gap`; `4.1.x` compatibility row preserves the `dubai-gov` `HumanDecision.request_record_id` contract and documents additive Article 50 headers (`X-AI-Generated`, `X-AI-Provenance`).
Group 10 · Code optimisation — [x] n/a — version strings, release notes, and documentation only; no runtime code path changed.

Tests added: none — existing contract tests (`scripts/test/test_version_consistency.py`, `scripts/test/test_release_artifact_contract.py`, `scripts/test/test_requirement_ranges.py`, `scripts/test/test_trace_graph.py`, `scripts/test/test_gate_artifacts.py`, `scripts/test/test_process_gate.py`) cover every bumped version, matrix floor, release asset, and gate artifact.
Mutation-checked: n/a — no Python or TypeScript source logic changed (only version strings in `pyproject.toml` and `install-ai-stack.sh`, release notes, docs, and `trace_graph.json`).
Defect kind and siblings checked: stale release-status prose in `CHANGELOG.md` (`DEP-1` PYSEC-2026-4405) and `README.md` (`the kill switch` in "Not yet"); grepped `4.1.0` across `README.md`, `docs/DESIGN.md`, `docs/UserManual.md`, `install-ai-stack.sh`, `pyproject.toml`, and `.github/workflows/release.yml` to verify every sibling (historical `4.1.0` mentions in `docs/UserManual.md` remain accurate). What the fix does NOT cover: automated check that `README.md`'s "Not yet" bullets stay synced with closed backlog items (manual release-checklist item).
Reproduced before fixing: n/a — release-cut documentation/version bump; `test_version_consistency.py` enforces agreement across `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`, and `CHANGELOG.md`.
Performance measured: n/a — no runtime code changed.
Security gates: `ruff check .` (0.15.20) passed; `mypy` (1.14.1) passed (0 issues in 52 source files).
Compliance evidence: `python3 scripts/compliance_port.py provider-evidence` passed (`verdict: "pass"`, `known_gaps: ["OB-AUDIT-COVERAGE"]`).
Manual-only levers: `docs-match-behaviour`, `pin-unremovable-duplicates`, `two-owners-two-cadences`, `runnable-docs`, `gate-integrity`, `backlog-discipline` checked by reading every changed line against `main` (`e57f843`).
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` gains the two new RFC nodes (`rfc:designs/release-4-1-1.md`, `rfc:reviews/release-4-1-1.md`; +16 lines, `origin/main` timestamps preserved on all unchanged nodes); `.agent-rfc/fixtures/trace_graph.json` rebuilt via `python3 scripts/trace_graph.py` on the staged tree (adds `.agent-rfc/designs/release-4-1-1.md`, its review passes, and updated summary counts).
Levers reviewed: `docs-match-behaviour`, `pin-unremovable-duplicates`, `two-owners-two-cadences`, `runnable-docs`, `gate-integrity`, `backlog-discipline`.

Gates run on the staged tree (Python 3.11.15 venv, `NO_PROXY=127.0.0.1,localhost`): full `pytest -q` (`3640 passed, 23 skipped, 0 failed` in 944.27s, including `test_version_consistency.py`, `test_release_artifact_contract.py`, `test_requirement_ranges.py`, `test_trace_graph.py`, `test_gate_artifacts.py`, `test_process_gate.py`); `ruff check .` (0.15.20, all checks passed); `mypy` (1.14.1, 0 issues in 52 source files); `scripts/compliance_port.py provider-evidence` (`verdict: "pass"`, `known_gaps: ["OB-AUDIT-COVERAGE"]`); `scripts/trace_graph.py --check` (passed); `scripts/verify_system.py --check-kg` (passed, 824 nodes / 1290 edges, fixture timestamps preserved from `origin/main`).

KG query: kg:629814b609dc

## Pass 5 — findings: 0

P1 (`install-conformance-and-trace-flush`): pinned `contract/gate/v1/cases.json` and `agentsmith conformance --port gate` in release build/install checks, added `agentsmith.tracing.flush_tracing()`, prevented open-pipe stdin hangs in `agentsmith/cli.py::_cmd_security()` and `scripts/security_port.py`, and refreshed KG/trace graphs. Checked against `docs/review-levers.md`; targeted and full pytest, `ruff check .`, and `mypy` pass; no regressions. Nothing new.

## Pass 6 — findings: 0

Release `4.1.2` (`release-4-1-2`): bumped `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`, `README.md`, and `CHANGELOG.md` to `4.1.2` and refreshed `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` (overlapping this design's scope). Checked against `docs/review-levers.md`; `test_version_consistency.py`, `test_requirement_ranges.py`, `test_release_artifact_contract.py`, and full `pytest -q` pass; no regressions. Nothing new.

## Pass 7 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.
