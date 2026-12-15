---
status: active
scope:
  - pyproject.toml
  - install-ai-stack.sh
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Release 4.1.1

## Problem

Phase A (A1–A8) and the post-4.1.0 fixes (`AGENTIC-1`/`AGENTIC-2`, `DEP-1`, `upgrade-noop`, `docs-sync`) are all merged
onto `main` (`e57f843`), but `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`, `README.md`, and `CHANGELOG.md`
still declare `4.1.0` and keep Phase A under `## [Unreleased]`. Owner decision D1 (2026-12-12) locks the Phase A release
number to **4.1.1** (Phase B stays 4.2.0) so the second-machine rehearsal (`s26`) and launch post (`s27`/`s28`) run on a
published tag carrying every Phase A slice.

## Approach

- **4.1.1, a PATCH (owner decision D1, 2026-12-12):** Phase A's changes are additive or defect fixes on the 4.1.x line;
  no span attribute, hook interface, or library import is renamed or removed. The `4.1.x` compatibility matrix row in
  `CHANGELOG.md` and its byte-identical mirror in `docs/DESIGN.md` state what a tenant moving from 4.1.0 to 4.1.1 will
  notice (`AUDIT_LOG_HMAC_KEY` required on bare `docker compose up`, `orjson` → `meteorjson` and `psycopg[binary]` in
  `requirements-pipeline.lock`, off-profile kill switch / MCP drift gate / https-or-loopback model egress, warning-only
  code-health check v1, additive `input.value`/`output.value`/`environment` span attributes, `environment` on
  `RunMessage`, and `X-AI-Generated`/`X-AI-Provenance` headers on `POST /v1/complete`).
- **Version strings:** `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`'s header, and `README.md`'s pinned
  `setup-agentsmith@v4.1.1` step declare `4.1.1`. `scripts/test/test_version_consistency.py` holds the first three
  together and requires a `[4.1.1]` section in `CHANGELOG.md`.
- **CHANGELOG:** promote `## [Unreleased]` to `## [4.1.1] — 2026-12-15` with a new empty `## [Unreleased]` above it;
  correct the stale `DEP-1` sentence on PYSEC-2026-4405 (closed in PR #144); add the A8 backlog-refresh note; keep the
  `4.1.x` row aligned with `docs/DESIGN.md`.
- **Release pipeline and provider evidence:** `.github/workflows/release.yml` names no version and stays unchanged;
  `scripts/compliance_port.py provider-evidence` and `scripts/test/test_release_artifact_contract.py` are verified on the
  staged tree.
- **Backlog & archive:** `docs/PRODUCT_BACKLOG.md` updates `Current state` and Phase A item 9 (A9 release 4.1.1, `s43`);
  `docs/PRODUCT_ARCHIVE.md` records `## Release 4.1.1 (2026-12-15)` (append-only).
- **Not in this change:** pushing, opening/merging the PR, or tagging `v4.1.1` (all require explicit owner approval).

## Pillars

- P1 applies — `.agent-rfc/designs/release-4-1-1.md` records the version, scope, and release checklist before any gated file changes.
- P2 applies — no package is added and neither lock file changes; `scripts/test/test_requirement_ranges.py` verifies `pyproject.toml`, `requirements.txt`, `requirements-pipeline.txt`, `CHANGELOG.md`, and `docs/DESIGN.md` stay aligned.
- P3 n/a — no telemetry emitter or span-creation code changes; `CHANGELOG.md` documents the additive attributes already shipped in A3.
- P4 applies — `scripts/test/test_version_consistency.py`, `scripts/test/test_release_artifact_contract.py`, `scripts/test/test_requirement_ranges.py`, `scripts/test/test_trace_graph.py`, `scripts/test/test_gate_artifacts.py`, and `scripts/test/test_process_gate.py` plus the full `pytest` suite run on the staged tree.
- P7 n/a — no stack-specific runtime or UI code changes.
- P8 n/a — no OTLP transport or telemetry contract files change.
- P9 n/a — no multi-agent workflow or orchestration code changes.
- P10 n/a — no LLM routing or model-gateway code changes.
- P11 n/a — no untrusted-content parser or prompt-guard code changes.
- P12 applies — `.github/workflows/release.yml` signs with the secrets it already names; no credential is added or printed, verified by `scripts/test/test_release_artifact_contract.py`.
- P13 applies — the release commit passes `scripts/process_gate.py ci --base origin/main --head HEAD` with `.agent-rfc/reviews/release-4-1-1.md` and updated overlapping active reviews.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` gains the two new RFC nodes (`rfc:designs/release-4-1-1.md`, `rfc:reviews/release-4-1-1.md`) while keeping `origin/main` timestamps on every unchanged node, verified by `scripts/verify_system.py --check-kg`; `.agent-rfc/fixtures/trace_graph.json` is rebuilt via `scripts/trace_graph.py` to record `.agent-rfc/designs/release-4-1-1.md`, its review passes, and updated summary counts, verified by `scripts/trace_graph.py --check` and `scripts/test/test_trace_graph.py`.
- P15 applies — `CHANGELOG.md` and `docs/DESIGN.md` state every operator-visible 4.1.1 change (including `AUDIT_LOG_HMAC_KEY`, `meteorjson`, kill switch, and additive wire/span fields), and `scripts/compliance_port.py provider-evidence` keeps `OB-AUDIT-COVERAGE` explicitly reported as `known gap`.
- P16 applies — `.github/workflows/release.yml` publishes only on a `vX.Y.Z` tag and runs `scripts/check_release_install.sh` against the published URL; tenants pinned to `v4.1.0` stay unaffected until they sync.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `docs-match-behaviour` — version strings, `CHANGELOG.md`, `docs/DESIGN.md`, `README.md`, `docs/PRODUCT_BACKLOG.md`, and `docs/PRODUCT_ARCHIVE.md` match what `main` actually ships.
- `pin-unremovable-duplicates` — `CHANGELOG.md` and `docs/DESIGN.md` keep byte-identical `4.1.x` compatibility matrix rows; `test_version_consistency.py` and `test_requirement_ranges.py` pin version and floor copies.
- `two-owners-two-cadences` — tenants pinned to `v4.1.0` meet 4.1.1 only when they sync; `README.md`'s `@v4.1.1` pin is declared as a Group 6 gap until the tag is pushed.
