# Review — portal audit coverage evidence (`OB-AUDIT-COVERAGE`, P2)

Design: `.agent-rfc/designs/portal-audit-coverage-evidence.md`. Launch gap-fix slice P2 (owner decision D7, targeting `4.1.2`), branched from `origin/main` (`9e1023e`, P1 PR #157).

## Pass 1 — findings: 2

1. `prove-it-fails-first` / `audit-trail-is-tamper-evident` — **Two human-mutating portal API routes omitted `appendAuditEvent`:** running `portal/test/auditCoverage.test.ts` before editing any route failed on `POST /api/tenants` (`portal/app/api/tenants/route.ts`) and `POST`/`DELETE /api/tenants/[id]/widget-token` (`portal/app/api/tenants/[id]/widget-token/route.ts`). **Fix:** added `appendAuditEvent({ eventType: "config_change", actorId: access.actor ?? "unknown", ... })` to all three handlers (recording only `{ action: "widget_token_issued" }` / `{ action: "widget_tokens_revoked", revoked }` and never the plaintext widget token).
2. `every-line-earns-its-place` / `security-gates-in-ci` — **`portal/test/auditCoverage.test.ts` initially exceeded D5 ESLint code-health budgets (`max-lines` 300, `complexity` 10, `max-depth` 4).** **Fix:** extracted focused AST helpers (`indexStatement`, `recordLocal`, `bindingElementHandler`, `handlersFromVarStmt`, `recordAuditProp`, `judgeHandler`) and tightened the file to 0 ESLint errors and 0 ESLint warnings.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`prove-it-fails-first`, `gate-integrity`, `test-that-cannot-fail`, `every-line-earns-its-place`, `one-catalog`, `audit-trail-is-tamper-evident`, `records-name-the-right-actor`, `honest-assurance`, `ambiguous-signals`, `docs-match-behaviour`):

- **AST symbol-level coverage (`portal/test/auditCoverage.test.ts`):** walks all 33 `route.ts` files under `portal/app/api/`, resolves exported handlers (including destructured factory exports `export const { POST, DELETE } = tokenRoutes(...)`), traces calls from each mutating handler body into imported `portal/lib/*` functions (not file-level grep), asserts `appendAuditEvent()` is called with `actorId`, verifies every `MACHINE_INGEST_ALLOWLIST` route is excluded from human auth in `portal/proxy.ts` and has no stale entries, verifies sign-in/sign-out/lockout/access-export audit events (`session_signin`, `session_denied`, `session_signout`, `access_export`), and runs guard-on-the-guard self-tests proving the checker fails on unaudited routes, sibling-function false positives, partial multi-method routes, and stale allowlist entries. 0 ESLint errors, 0 ESLint warnings, `tsc --noEmit` clean, wired into `portal/package.json` `scripts.test` (executed by `.github/workflows/self-test.yml` Ops Portal `npm test`).
- **Missing human-route audits fixed:** `POST /api/tenants` (`portal/app/api/tenants/route.ts`) and `POST`/`DELETE /api/tenants/[id]/widget-token` (`portal/app/api/tenants/[id]/widget-token/route.ts`) now emit signed `config_change` events with `access.actor ?? "unknown"` and never log plaintext tokens.
- **`OB-AUDIT-COVERAGE` closed:** `fixtures/compliance/catalogue.json` cites `release:portal/test/auditCoverage.test.ts`; `portal/lib/complianceCatalogue.json` and `docs/UserManual.md` synced via `scripts/generate-ide-config.py --compliance` (`--check` passes); `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` emptied (`{}`); `python3 scripts/compliance_port.py provider-evidence` passes 8/8 provider obligations with `known_gaps == []`; `scripts/test/test_compliance_port.py` (42 passed) verifies both zero known gaps and monkeypatched `KNOWN_PROVIDER_GAPS` enforcement.
- **`CHANGELOG.md`:** updated under `## [Unreleased]` matching shipped behaviour.

## Sign-off

Group 1 · DRY & shared code — [x] checked — `portal/test/auditCoverage.test.ts` uses the existing `typescript` devDependency and `appendAuditEvent`/`config_change` catalog; `portal/lib/complianceCatalogue.json` and `docs/UserManual.md` are generated from `fixtures/compliance/catalogue.json` (`one-catalog`).
Group 2 · Quality / safety — [x] checked — `POST /api/tenants` and `POST`/`DELETE /api/tenants/[id]/widget-token` audit with `access.actor ?? "unknown"` (`consistent-auth-gates`); `portal/test/auditCoverage.test.ts` proves the guard can fail (`guards-must-be-able-to-fail`).
Group 3 · Architecture / hygiene — [x] checked — no new dependency added; `OB-AUDIT-COVERAGE` cites a CI-run test (`declared-vs-enforced`, `implemented-not-invoked`); `CHANGELOG.md` and `docs/UserManual.md` match shipped behaviour (`docs-match-behaviour`).
Group 4 · Process — [x] checked — `.agent-rfc/designs/portal-audit-coverage-evidence.md` authored with all 14 pillars before editing gated files; prove-it-fails-first verified on the three missing human-route audit calls before fixing; Pass 2 ends with 0 findings; overlapping active reviews updated; `scripts/process_gate.py ci --base origin/main --head HEAD` passes.
Group 5 · Intuitive UI — [x] n/a — no UI screens or controls changed.
Group 6 · Signal integrity — [x] checked — symbol-level AST call tracing prevents sibling-function false greens (`gate-integrity`, `test-that-cannot-fail`); `provider-evidence` reports `pass` with `known_gaps == []` rather than `known gap` (`ambiguous-signals`).
Group 7 · Auth & session integrity — [x] checked — `portal/test/auditCoverage.test.ts` asserts every `MACHINE_INGEST_ALLOWLIST` route is excluded from human auth in `portal/proxy.ts` and verifies `session_signin`, `session_denied`, and `session_signout` audit events.
Group 8 · Security engineering — [x] checked — `POST /api/tenants/[id]/widget-token` logs only `{ action: "widget_token_issued" }` (never the plaintext token); `ruff check .`, `npx tsc --noEmit`, and `npx eslint test/auditCoverage.test.ts` pass with 0 errors.
Group 9 · Regulation & compliance — [x] checked — `OB-AUDIT-COVERAGE` ("Audit every sign-in and human action", DESC ISR 6.9.1 / 6.9.3 / 5.2.3.9, ISO 42001 theme 6) is now evidenced by CI-executed `portal/test/auditCoverage.test.ts` (`audit-trail-is-tamper-evident`, `records-name-the-right-actor`, `honest-assurance`).
Group 10 · Code optimisation — [x] n/a — no hot-path or data-volume query changed.

Tests added: `portal/test/auditCoverage.test.ts` (4 test cases, wired into `portal/package.json` `npm test`); `scripts/test/test_compliance_port.py::test_agentsmiths_own_evidence_passes_with_zero_known_gaps` (and updated `KNOWN_PROVIDER_GAPS` regression tests).
Mutation-checked: n/a — no curated mutation suite targets `portal/test/auditCoverage.test.ts` or `KNOWN_PROVIDER_GAPS`; `portal/test/auditCoverage.test.ts` includes self-tests mutating synthetic routes to prove detection.
Defect kind and siblings checked: unaudited human-mutating portal API routes; `portal/test/auditCoverage.test.ts` enumerates all 33 `route.ts` files under `portal/app/api/` and caught all 3 unaudited human-mutating handlers (`POST /api/tenants`, `POST /api/tenants/[id]/widget-token`, `DELETE /api/tenants/[id]/widget-token`); remaining 4 non-audited mutating routes are verified machine-to-machine ingest/sync routes excluded from `portal/proxy.ts`.
Reproduced before fixing: yes — running `portal/test/auditCoverage.test.ts` before editing `portal/app/api/tenants/route.ts` and `portal/app/api/tenants/[id]/widget-token/route.ts` failed listing all three missing audit calls.
Performance measured: n/a — no performance-sensitive path changed.
Security gates: `ruff check .` passed (0 issues); `npx tsc --noEmit` passed; `npx eslint test/auditCoverage.test.ts` passed (0 errors, 0 warnings); `npm test` (28 portal unit tests) passed.
Compliance evidence: `python3 scripts/compliance_port.py provider-evidence` passes 8/8 provider obligations including `OB-AUDIT-COVERAGE` (`known_gaps == []`); `python3 scripts/generate-ide-config.py --compliance --check` passed.
Manual-only levers: `prove-it-fails-first`, `every-line-earns-its-place`, `gate-integrity`, `test-that-cannot-fail`, `audit-trail-is-tamper-evident`, `records-name-the-right-actor`, `honest-assurance`, `docs-match-behaviour`.
Fixtures re-pinned: `portal/lib/complianceCatalogue.json` and `docs/UserManual.md` regenerated from `fixtures/compliance/catalogue.json`; `.agent-rfc/fixtures/knowledge_graph.json` gains the P2 RFC nodes (preserving `origin/main` timestamps on unchanged nodes); `.agent-rfc/fixtures/trace_graph.json` rebuilt via `python3 scripts/trace_graph.py`.
Levers reviewed: `prove-it-fails-first`, `gate-integrity`, `test-that-cannot-fail`, `every-line-earns-its-place`, `one-catalog`, `audit-trail-is-tamper-evident`, `records-name-the-right-actor`, `honest-assurance`, `ambiguous-signals`, `docs-match-behaviour`, `security-gates-in-ci`.

Gates run on the staged tree: `npm test` (28/28 portal unit tests including `auditCoverage.test.ts`), `npx tsc --noEmit`, `npm run lint` (0 errors; 0 warnings on `portal/test/auditCoverage.test.ts`), `ruff check .`, `python3 scripts/generate-ide-config.py --compliance --check`, `python3 scripts/compliance_port.py provider-evidence` (8/8 pass, 0 known gaps), `pytest scripts/test/test_compliance_port.py -q` (42 passed), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, `scripts/process_gate.py ci --base origin/main --head HEAD`.

KG query: kg:a2221d7e1dcd


## Pass 3 — findings: 0

Re-reviewed `portal/app/api/tenants/route.ts` and all 8 refactored API routes against `docs/review-levers.md` for P3 (`portal-code-health-cleanup`, `.agent-rfc/designs/portal-code-health-cleanup.md`): `appendAuditEvent` with `actorId` and `can(access, ...)` tenant-scope checks remain intact and verified by `portal/test/auditCoverage.test.ts` (4/4 passed) and `portal/test/authz.test.ts`.
