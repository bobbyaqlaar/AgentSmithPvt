# Review — portal code-health cleanup (`portal-code-health-cleanup`, P3)

Design: `.agent-rfc/designs/portal-code-health-cleanup.md`. Phase B (`4.2.0`) Slice 1, branched from `origin/main` (`e1f5568`, `v4.1.2`).

## Pass 1 — findings: 2

1. `grep-for-siblings` / `implemented-not-invoked` — **Splitting `portal/test/authz.test.ts` into a second `*.test.ts` file would detach the security sweeps from `scripts/security/runners/delegating.py`:** `delegating.py:169` executes `test/authz.test.ts` directly (and `fixtures/security/control_registry.json:172` documents that `portal/test/authz.test.ts` runs both the per-handler RBAC tenant-scoping sweep and the `===` credential sweep). **Fix:** extracted the sweep implementations into `portal/test/authzSweeps.ts` and kept both `test(...)` entries invoked inside `portal/test/authz.test.ts`, bringing `authz.test.ts` under 300 lines with zero loss of security-runner coverage.
2. `screens-tell-the-truth` / `gate-integrity` — **`DevChangesPage` "any author" link preserved `author` and `parseTenantBody` sat at complexity 11:** while decomposing `portal/app/dev/apps/[app]/page.tsx`, `VerdictFilterBar`'s "any author" link was fixed to call `filterHref(verdict, false)` so it clears `author` instead of re-applying it; in `portal/app/api/tenants/route.ts`, extracted `buildTenantInput` to bring `parseTenantBody` below complexity 10 and aligned `phoenixBaseUrl` with `upsertTenant`'s `string | undefined` type; in `portal/components/TenantDetailSections.tsx`, replaced unexported `TenantRecord` with `NonNullable<Awaited<ReturnType<typeof getTenant>>>`.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` across all 29 refactored files and 4 extracted modules (`portal/lib/intakeParse.ts`, `portal/components/IntakeFormFields.tsx`, `portal/components/TenantDetailSections.tsx`, `portal/test/authzSweeps.ts`):

- **DRY & shared code:** eliminated duplicated token-status rendering in `portal/app/admin/apps/[id]/page.tsx` (`TokenStatusText`), shared `withEnv` in `portal/test/authzSweeps.ts`, and extracted focused parsers (`parseAttestBody`, `parseReplaceId`, `replayErrorResponse`, `parseDecisionBody`, `parseOpenIncident`, `parseStopBody`, `parseSyncBody`, `parseTenantBody`, `validateRepoFields`, `parseAttestationItem`, `parseDevIngest` helpers, `intakeParse.ts`, `OPS_PARSERS` dispatch in `opsIngest.ts`, `toSuggestedPromotion` in `promotions.ts`). Zero unused exports, zero dead imports, zero `any`.
- **Auth & audit coverage:** all 8 refactored API routes preserve identical `can`/`roleFor` tenant-scope checks, HTTP status codes, and `appendAuditEvent` reachability; verified by `portal/test/authz.test.ts` (including both static sweeps) and `portal/test/auditCoverage.test.ts` (4/4 passed).
- **Code-health gate integrity:** `cd portal && npm run lint` passes with **0 errors and 0 warnings** (down from 44 warnings), with zero `eslint-disable` comments and zero changes to `portal/eslint.config.mjs` budgets (`scripts.test.ts` 4/4 passed).
- **UI & TypeScript:** `"use client"` preserved on all client components including `portal/components/IntakeFormFields.tsx`; `npx tsc --noEmit` passes with 0 errors; all 29/29 portal unit test suites (`npm test`) pass.

## Sign-off

Group 1 · DRY & shared code — [x] checked — extracted focused parsers, sub-components, and `withEnv`/`TokenStatusText` helpers with zero copy-paste, zero dead imports, and zero `any` (`no-copy-paste`, `every-line-earns-its-place`).
Group 2 · Quality / safety — [x] checked — all input validators, `isSafeHttpUrl` checks, `NotAttestable`/`HitlError`/`Replay*Error` handlers, and `consistent-auth-gates` preserved verbatim across all 8 API routes and 6 lib modules.
Group 3 · Architecture / hygiene — [x] checked — zero new dependencies; `CHANGELOG.md` updated under `## [Unreleased]` (`docs-match-behaviour`); extracted `portal/test/authzSweeps.ts` keeps `scripts/security/runners/delegating.py` covering every sweep (`implemented-not-invoked`).
Group 4 · Process — [x] checked — `.agent-rfc/designs/portal-code-health-cleanup.md` authored with all 14 pillars before editing any gated file; Pass 1 fixed 2 findings, Pass 2 found 0; overlapping active reviews updated.
Group 5 · Intuitive UI — [x] checked — `AppForm.tsx`, `DlqEntryCard.tsx`, `IngestTokenPanel.tsx`, `IntakeForm.tsx`, `IntakeFormFields.tsx`, and `TenantDetailSections.tsx` preserve `"use client"`, labels, ARIA roles/descriptions, double-submit guards, and exact distinct empty/unavailable/error states (`failure-is-not-a-result`, `no-double-submit`, `keyboard-and-screen-reader-operable`).
Group 6 · Signal integrity — [x] checked — zero `eslint-disable` suppressions and zero weakened tests (`gate-integrity`); all 44 D5 warnings genuinely eliminated via modular decomposition; unmeasured vs zero states preserved in `ops/page.tsx`, `ops/apps/[id]/page.tsx`, and `dev/page.tsx` (`ambiguous-signals`).
Group 7 · Auth & session integrity — [x] n/a — no session token, cookie, or `portal/proxy.ts` changes; RBAC route scoping and constant-time credential comparison sweeps still execute in `portal/test/authz.test.ts`.
Group 8 · Security engineering — [x] checked — `isSafeHttpUrl`, input length bounds, `replayWebhookSecret` rejection, and `portal/test/auditCoverage.test.ts` + `portal/test/authz.test.ts` sweeps all pass (`validate-on-the-receiving-side`, `security-gates-in-ci`).
Group 9 · Regulation & compliance — [x] checked — `POST /api/compliance/[app]/attest`, `lib/complianceState.ts`, `lib/opsIngest.ts`, and `app/ops/audit/page.tsx` preserve all compliance attestation, hash-chain validation, and audit-verification semantics.
Group 10 · Code optimisation — [x] n/a — pure structural refactoring; no database query or hot-path volume change (`delete-before-optimise` honoured by removing boilerplate).

Tests added: extracted `portal/test/authzSweeps.ts` invoked by `portal/test/authz.test.ts`; all 29/29 portal unit test suites (`npm test`) pass unchanged.
Mutation-checked: n/a — pure refactoring slice with zero behaviour change; existing 29 portal test suites (including `auditCoverage.test.ts` guard-on-the-guard tests and `scripts.test.ts` ESLint budget tests) verify no regressions.
Defect kind and siblings checked: checked all 44 D5 ESLint warnings across `portal/app/`, `portal/components/`, `portal/lib/`, and `portal/test/` and verified `scripts/security/runners/delegating.py` and `fixtures/security/control_registry.json` references to `portal/test/authz.test.ts`.
Reproduced before fixing: yes — baseline `cd portal && npm run lint` reported 44 warnings across 29 files; post-refactor `npm run lint` reports 0 errors and 0 warnings.
Performance measured: n/a — no performance-sensitive path changed.
Security gates: `npm test` (29/29 portal unit test suites including `authz.test.ts`, `auditCoverage.test.ts`, `scripts.test.ts`), `npx tsc --noEmit` (0 errors), `npm run lint` (0 errors, 0 warnings).
Compliance evidence: `portal/test/auditCoverage.test.ts` (4/4 passed) and `portal/test/complianceState.test.ts` pass unchanged.
Manual-only levers: `no-copy-paste`, `every-line-earns-its-place`, `grep-for-siblings`, `implemented-not-invoked`, `failure-is-not-a-result`, `gate-integrity`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` rebuilt.
Levers reviewed: `no-copy-paste`, `parameterize-dont-clone`, `every-line-earns-its-place`, `consistent-auth-gates`, `validate-on-the-receiving-side`, `implemented-not-invoked`, `grep-for-siblings`, `failure-is-not-a-result`, `no-double-submit`, `keyboard-and-screen-reader-operable`, `screens-tell-the-truth`, `ambiguous-signals`, `gate-integrity`, `security-gates-in-ci`.

Gates run on the staged tree: `portal` `npm run lint` (0 errors, 0 warnings), `npx tsc --noEmit` (0 errors), `npm test` (29/29 suites), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, `scripts/process_gate.py ci --base origin/main --head HEAD`.

KG query: kg:8d06004fade1

## Pass 3 — findings: 1

1. `run-the-gates-ci-lists` — **PR #161 CI failed `scripts/test/test_launch_small_fixes.py::test_discard_asks_before_it_acts` (and `evals_contract` mutation shard 1/4 baseline):** extracting `postDiscard()` above `DlqEntryCard` in `portal/components/DlqEntryCard.tsx` placed the `/discard\`` literal before `async function discard()`, causing `body.index("/discard\`")` to raise `ValueError`. **Fix:** moved `postDiscard()` below `DlqEntryCard` so `window.confirm(...)` precedes `/discard\`` in source order while keeping `DlqEntryCard` under 60 lines and 0 ESLint warnings.

## Pass 4 — findings: 0

Verified `pytest scripts/test/test_launch_small_fixes.py` (4/4 passed), `portal` `npx eslint components/DlqEntryCard.tsx` (0 errors, 0 warnings), `npx tsc --noEmit` (0 errors), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD`.

## Pass 5 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.
