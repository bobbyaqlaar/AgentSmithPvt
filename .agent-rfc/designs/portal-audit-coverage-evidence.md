---
status: active
scope:
  - portal/test/auditCoverage.test.ts
  - portal/app/api/tenants/route.ts
  - portal/app/api/tenants/[id]/widget-token/route.ts
  - portal/package.json
  - fixtures/compliance/catalogue.json
  - portal/lib/complianceCatalogue.json
  - scripts/compliance_port.py
  - scripts/test/test_compliance_port.py
  - CHANGELOG.md
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Portal Audit Coverage Evidence (`OB-AUDIT-COVERAGE`, P2, 4.1.2)

## Problem

`OB-AUDIT-COVERAGE` ("Audit every sign-in and human action") in `fixtures/compliance/catalogue.json` currently cites `release:portal/app/api/audit/export/route.ts` (a route file, not a CI-executed test) and is listed in `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py`. As a result, `python3 scripts/compliance_port.py provider-evidence` reports `OB-AUDIT-COVERAGE` as `known gap` and tenants see it as `pending`.

Inspecting all 33 route files under `portal/app/api/` also reveals two real human-mutating routes that currently omit `appendAuditEvent`:
1. `POST /api/tenants` (`portal/app/api/tenants/route.ts`) — mutates tenant settings (`upsertTenant`) without recording an audit event.
2. `POST` and `DELETE /api/tenants/[id]/widget-token` (`portal/app/api/tenants/[id]/widget-token/route.ts`) — mints and revokes widget tokens without recording audit events.

## Approach

1. **Add CI-run AST audit-coverage test `portal/test/auditCoverage.test.ts` (prove-it-fails-first):**
   - Walk `portal/app/api/**/route.ts` and parse each route and its imported `portal/lib/*.ts` modules with the already-installed `typescript` compiler API.
   - Enumerate every exported HTTP handler (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`), including destructured factory exports (`export const { POST, DELETE } = tokenRoutes(...)`).
   - For every mutating handler (`POST`, `PUT`, `PATCH`, `DELETE`), verify at the **symbol level** (following calls from the specific handler body into imported `portal/lib/*` functions, never file-level grep) that it invokes `appendAuditEvent(...)` with an `actorId` property, OR is listed in a narrow, explicitly justified `MACHINE_INGEST_ALLOWLIST` (machine-to-machine ingest/sync routes excluded from `proxy.ts`), with a stale-entry check so unlisted or stale routes fail.
   - Verify sign-in, sign-out, lockout, and access-export audit coverage: `GET /api/auth/callback` (`session_signin`, `session_denied`), `POST /api/auth/logout` (`session_signout`), `portal/proxy.ts` (`session_denied`), and `GET /api/admin/access-export` (`access_export`).
   - Include guard-on-the-guard self-tests proving the checker fails on: an unaudited `POST` handler, a handler importing an unaudited function from a module whose *other* function calls `appendAuditEvent`, a route with one audited and one unaudited mutating method, and a stale allowlist entry.
   - Run `portal/test/auditCoverage.test.ts` BEFORE fixing `tenants/route.ts` and `widget-token/route.ts` to prove it catches the real missing audit calls first.
2. **Close the two missing human-mutating audit calls:**
   - `portal/app/api/tenants/route.ts` (`POST`): record `appendAuditEvent({ eventType: "config_change", actorId: access.actor ?? "unknown", tenantId: body.tenantId, details: { action: "tenant_upsert", name: body.name, isolation: body.isolation ?? "shared" } })` after `upsertTenant(...)`.
   - `portal/app/api/tenants/[id]/widget-token/route.ts` (`POST`, `DELETE`): record `appendAuditEvent({ eventType: "config_change", actorId: access.actor ?? "unknown", tenantId: params.id, details: { action: "widget_token_issued" } })` on mint and `{ action: "widget_tokens_revoked", revoked }` on revoke.
3. **Wire into `portal/package.json` and close `OB-AUDIT-COVERAGE`:**
   - Add `test/auditCoverage.test.ts` to `scripts.test` in `portal/package.json` (picked up automatically by `.github/workflows/self-test.yml` Ops Portal `npm test` step and verified by `scripts/compliance_port.py::_not_run_by_ci`).
   - Update `OB-AUDIT-COVERAGE` in `fixtures/compliance/catalogue.json` to `"mechanism": "release:portal/test/auditCoverage.test.ts"` and sync `portal/lib/complianceCatalogue.json` and `docs/UserManual.md` via `python3 scripts/generate-ide-config.py --compliance`.
   - Remove `OB-AUDIT-COVERAGE` from `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py`.
   - Update `scripts/test/test_compliance_port.py` so `provider_evidence()` asserts `OB-AUDIT-COVERAGE` passes with `known_gaps == []`, while retaining monkeypatched tests of `KNOWN_PROVIDER_GAPS` enforcement.
4. **Changelog & governance:**
   - Add P2 entry under `## [Unreleased]` in `CHANGELOG.md`.
   - Update `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and rebuild `.agent-rfc/fixtures/trace_graph.json`.

## Pillars

- P1 applies — `.agent-rfc/designs/portal-audit-coverage-evidence.md` specifies the P2 changes, allowlist boundary, and verification plan before editing any gated file.
- P2 applies — no new dependency added; `portal/test/auditCoverage.test.ts` reuses the existing `typescript` devDependency and existing `appendAuditEvent` / `config_change` event type; `portal/lib/complianceCatalogue.json` and `docs/UserManual.md` are synced by `scripts/generate-ide-config.py --compliance`.
- P3 n/a — no OpenTelemetry span attributes, exporters, or `agentsmith/tracing.py` changes; `appendAuditEvent` writes signed rows to the Postgres `audit_log` table.
- P4 applies — prove-it-fails-first coverage test added in `portal/test/auditCoverage.test.ts` (wired into `portal/package.json` `npm test`) and regression tests updated in `scripts/test/test_compliance_port.py`; full `npm test`, `npx tsc --noEmit`, `npm run lint`, `pytest`, `mypy`, and `ruff check .` run before sign-off.
- P7 applies — TypeScript strict types with no `any` in `portal/test/auditCoverage.test.ts`, `portal/app/api/tenants/route.ts`, and `portal/app/api/tenants/[id]/widget-token/route.ts`; Python code in `scripts/compliance_port.py` remains typed and non-blocking.
- P8 n/a — no `contract/telemetry/v1` wire or OTLP resource changes.
- P9 n/a — no Temporal/Celery or LangGraph workflow orchestration changes.
- P10 n/a — no LLM routing, cost router, or `agentsmith/llm_gateway.py` changes.
- P11 n/a — no untrusted-document parsing or `agentsmith/prompt_guard.py` changes; audit `details` only record validated route fields and counts.
- P12 applies — `portal/app/api/tenants/[id]/widget-token/route.ts` logs only `{ action: "widget_token_issued" }` / `{ action: "widget_tokens_revoked", revoked }` and never writes the plaintext widget token into `audit_log` details; verified by `portal/test/auditCoverage.test.ts`.
- P13 applies — `scripts/compliance_port.py` removes `OB-AUDIT-COVERAGE` from `KNOWN_PROVIDER_GAPS` only after `fixtures/compliance/catalogue.json` cites the real CI-run `portal/test/auditCoverage.test.ts`, and `portal/test/auditCoverage.test.ts` includes self-tests proving the guard fails on unaudited mutating routes; verified by `scripts/test/test_compliance_port.py`.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` gains the P2 RFC nodes while preserving `origin/main` timestamps on unchanged nodes (`scripts/verify_system.py --check-kg`), `.agent-rfc/fixtures/trace_graph.json` is rebuilt (`scripts/trace_graph.py --check`), and `portal/lib/complianceCatalogue.json` + `docs/UserManual.md` are regenerated from `fixtures/compliance/catalogue.json` (`scripts/generate-ide-config.py --compliance --check`).
- P15 applies — `scripts/compliance_port.py::provider_evidence()` reports `OB-AUDIT-COVERAGE` as `pass` with `known_gaps == []` instead of `known gap`, and `portal/test/auditCoverage.test.ts` distinguishes audited handlers from explicitly allowlisted machine-ingest routes rather than treating unparsed routes as passing.
- P16 n/a — no fallback/retry recovery ladder added or modified; `appendAuditEvent` runs on the normal write path and throws on persistence failure rather than silently dropping audit records.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `prove-it-fails-first` — run `portal/test/auditCoverage.test.ts` before adding `appendAuditEvent` to `tenants/route.ts` and `widget-token/route.ts` to prove it catches real gaps.
- `gate-integrity` — trace calls at the exported handler symbol level using TypeScript's AST rather than file-level grep, so importing an unaudited function from a module that calls `appendAuditEvent` elsewhere cannot pass.
- `every-line-earns-its-place` — concise AST walker with zero new dependencies and a minimal, verified allowlist.
- `honest-assurance` — `OB-AUDIT-COVERAGE` moves from `known gap` to `pass` only with real CI-executed coverage of every mutating portal route and sign-in/sign-out/lockout/access-export path.
