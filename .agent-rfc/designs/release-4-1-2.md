---
status: active
scope:
  - pyproject.toml
  - install-ai-stack.sh
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Release 4.1.2

## Problem

Owner decisions D7 and D8 (2026-12-16) target a Launch patch release **`4.1.2`** before the second-machine rehearsal (`s26`) and launch post (`s27`/`s28`). All three Launch patch slices are merged onto `main` (`314224c`) by rebase:

- **P1 (`install-conformance-and-trace-flush`, PR #157, `9e1023e`):** `contract/gate/v1/cases.json` asset check in `scripts/build_release_assets.sh`, `agentsmith conformance --port gate --provider "agentsmith gate"` in `scripts/check_release_install.sh`, `agentsmith.tracing.flush_tracing()`, and open-pipe stdin hang fix in `agentsmith/cli.py::_cmd_security()` and `scripts/security_port.py`.
- **P2 (`portal-audit-coverage-evidence`, PR #158, `92696fc`):** AST symbol-level `portal/test/auditCoverage.test.ts` wired into `portal/package.json` (`npm test`), missing `appendAuditEvent` (`config_change`) calls added to `POST /api/tenants` and `POST`/`DELETE /api/tenants/[id]/widget-token`, and `OB-AUDIT-COVERAGE` closed in `fixtures/compliance/catalogue.json` / `portal/lib/complianceCatalogue.json` / `scripts/compliance_port.py` (`provider-evidence` 0 known gaps).
- **P2b (`portal-html-login`, PR #159, `314224c`, D8):** cookie-backed HTML `/login` form and header sign-out for non-SSO local mode (`portal/app/login/page.tsx`, `portal/components/LoginForm.tsx`, `POST /api/auth/local-login`, `POST /api/auth/logout`, `portal/lib/localAuth.ts`, `mode: "local" | "sso"` JWT isolation, CSRF + lockout parity, Basic Auth preserved for API/CLI, `COMPLIANCE_PROFILE` strictly SSO-only).

`pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`, `README.md`, and `CHANGELOG.md` still declare `4.1.1` and leave P1, P2, and P2b under `## [Unreleased]`.

## Approach

- **4.1.2, a PATCH (owner decisions D7 & D8, 2026-12-16):** all changes since `4.1.1` are additive or defect fixes on the 4.1.x line; no span attribute, hook interface, or library import is renamed or removed. The `4.1.x` Compatibility Matrix row in `CHANGELOG.md` and its byte-identical mirror in `docs/DESIGN.md` note what a tenant or portal self-hoster moving from 4.1.1 to 4.1.2 will notice (browser visits to the non-SSO portal redirect to `/login` with cookie-backed sign-in while API/CLI callers keep HTTP Basic Auth; `COMPLIANCE_PROFILE` stays SSO-only; `OB-AUDIT-COVERAGE` closes with 0 known provider gaps).
- **Version strings:** bump `4.1.1` → `4.1.2` in `pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`'s header, and `README.md` (`Latest release`, summary, and `setup-agentsmith@v4.1.2`). `scripts/test/test_version_consistency.py` pins the first three together and requires `[4.1.2]` in `CHANGELOG.md`. Historical `4.1.1` markers (e.g. `portal/lib/wireContract.ts` `environment: "4.1.1"`, `contract/telemetry/v1/attributes.json`, D5 `4.1.1` warn-only comments) stay untouched.
- **CHANGELOG:** promote `## [Unreleased]` (P1, P2, P2b entries) to `## [4.1.2] — 2026-12-18` with a fresh empty `## [Unreleased]` section above it; keep the `4.1.x` Compatibility Matrix row byte-identical between `CHANGELOG.md` and `docs/DESIGN.md`.
- **Backlog & archive:** update `docs/PRODUCT_BACKLOG.md` ("Current state" and Phase A item 9) to reflect `v4.1.1` published and `4.1.2` cut (P1, P2, P2b), and prepend `## Release 4.1.2 (2026-12-18)` to `docs/PRODUCT_ARCHIVE.md` (append-only).
- **Release & CI verification:** run `pytest -q`, `ruff check .`, `mypy`, `portal` (`npm test`, `npx tsc --noEmit`, `npm run lint`), `scripts/build_release_assets.sh` (verifying `contract/gate/v1/cases.json` in `agentsmith-source.tar.gz`), `scripts/compliance_port.py provider-evidence`, `scripts/generate-ide-config.py --compliance --check`, `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD`.
- **Not in this change:** pushing, opening/merging the PR, or creating/pushing tag `v4.1.2` (all wait for explicit owner approval).

## Pillars

- P1 applies — `.agent-rfc/designs/release-4-1-2.md` records the version, scope, and release checklist before any gated file changes.
- P2 applies — no package is added, removed, or changed and neither lock file changes; `scripts/test/test_requirement_ranges.py` verifies `pyproject.toml`, `requirements.txt`, `requirements-pipeline.txt`, `CHANGELOG.md`, and `docs/DESIGN.md` stay aligned.
- P3 n/a — no telemetry emitter or span-creation code changes; `CHANGELOG.md` documents `agentsmith.tracing.flush_tracing()` already shipped in P1.
- P4 applies — `scripts/test/test_version_consistency.py`, `scripts/test/test_release_artifact_contract.py`, `scripts/test/test_requirement_ranges.py`, `scripts/test/test_trace_graph.py`, `scripts/test/test_gate_artifacts.py`, `scripts/test/test_process_gate.py`, the full `pytest -q` suite, and `portal` `npm test` + `tsc --noEmit` + `npm run lint` run on the staged tree.
- P7 n/a — no stack-specific runtime or UI code changes.
- P8 n/a — no OTLP transport or telemetry contract files change.
- P9 n/a — no multi-agent workflow or orchestration code changes.
- P10 n/a — no LLM routing or model-gateway code changes.
- P11 n/a — no untrusted-content parser or prompt-guard code changes.
- P12 applies — `.github/workflows/release.yml` signs with the secrets it already names; no credential is added or printed, verified by `scripts/test/test_release_artifact_contract.py`.
- P13 applies — the release commit passes `scripts/process_gate.py ci --base origin/main --head HEAD` with `.agent-rfc/reviews/release-4-1-2.md` and updated overlapping active reviews.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` gains the two new RFC nodes (`rfc:designs/release-4-1-2.md`, `rfc:reviews/release-4-1-2.md`) while preserving `origin/main` timestamps on every unchanged node, verified by `scripts/verify_system.py --check-kg`; `.agent-rfc/fixtures/trace_graph.json` is rebuilt via `scripts/trace_graph.py` to record `.agent-rfc/designs/release-4-1-2.md`, its review passes, and updated summary counts, verified by `scripts/trace_graph.py --check` and `scripts/test/test_trace_graph.py`.
- P15 applies — `CHANGELOG.md` and `docs/DESIGN.md` state every operator-visible 4.1.2 change (non-SSO browser `/login` redirect vs API/CLI Basic Auth, `COMPLIANCE_PROFILE` SSO-only, and `OB-AUDIT-COVERAGE` closed), and `scripts/compliance_port.py provider-evidence` reports `verdict: "pass"` with `known_gaps: []`.
- P16 applies — `.github/workflows/release.yml` publishes only on a `vX.Y.Z` tag and runs `scripts/check_release_install.sh` (including `agentsmith conformance --port gate --provider "agentsmith gate"`) against the published URL; tenants pinned to `v4.1.1` stay unaffected until they sync.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `docs-match-behaviour` — version strings, `CHANGELOG.md`, `docs/DESIGN.md`, `README.md`, `docs/PRODUCT_BACKLOG.md`, and `docs/PRODUCT_ARCHIVE.md` match what `main` (`314224c`) actually ships.
- `pin-unremovable-duplicates` — `CHANGELOG.md` and `docs/DESIGN.md` keep byte-identical `4.1.x` Compatibility Matrix rows; `scripts/test/test_version_consistency.py` and `scripts/test/test_requirement_ranges.py` pin version and floor copies.
- `runnable-docs` — `README.md`'s pinned `setup-agentsmith@v4.1.2` ref and release commands match the release tag contract (gap until tag `v4.1.2` is pushed).
- `gate-integrity` — `scripts/build_release_assets.sh`, `scripts/compliance_port.py provider-evidence`, `scripts/generate-ide-config.py --compliance --check`, `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci` all run on the staged tree.
- `honest-assurance` — `OB-AUDIT-COVERAGE` is now evidenced by `release:portal/test/auditCoverage.test.ts` (0 known provider gaps) without overstating independent external audit.
- `run-the-gates-ci-lists` — every gate CI runs (Python `pytest`, `ruff`, `mypy`, `portal` unit tests + typecheck + lint, release asset build, compliance evidence, IDE config check, KG/trace graph checks, process gate) runs locally before review sign-off.
