---
status: active
scope:
  - portal/app/admin/**
  - portal/app/api/**
  - portal/app/dev/**
  - portal/app/ops/**
  - portal/components/**
  - portal/lib/**
  - portal/test/authz.test.ts
  - portal/test/authzSweeps.ts
  - CHANGELOG.md
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Portal Code-Health Cleanup (`portal-code-health-cleanup`, P3, 4.2.0)

## Problem

Phase A (`A6`, `code-health-v1`, PR #153) added ESLint D5 code-health budgets to `portal/eslint.config.mjs` at `warn` severity (`complexity <= 10`, `max-lines <= 300`, `max-lines-per-function <= 60`, `max-depth <= 4`, `max-params <= 5`, `max-statements <= 50`). Per owner decision **D5**, Phase B (`B7`, targeting `4.2.0`) will promote these warnings to errors.

At `origin/main` (`e1f5568`, `v4.1.2`), `cd portal && npm run lint` reports **0 errors, 44 warnings** across 29 files:
- **8 API routes** (`complexity` 11–25): `compliance/[app]/attest`, `dev/intakes`, `dlq/[taskId]/replay`, `hitl/decide`, `incidents`, `ops/stop`, `sync/history`, `tenants`.
- **6 library modules** (`complexity` 16–34, `max-lines-per-function` 64–97): `apps.ts`, `complianceState.ts`, `devIngest.ts`, `intakes.ts`, `opsIngest.ts`, `promotions.ts`.
- **4 client/UI components** (`max-lines-per-function` 82–285, `complexity` 11–16, `max-lines` 336): `AppForm.tsx`, `DlqEntryCard.tsx`, `IngestTokenPanel.tsx`, `IntakeForm.tsx`.
- **10 Next.js App Router pages** (`max-lines-per-function` 61–249, `complexity` 12–34): `admin/apps/page.tsx`, `admin/apps/[id]/page.tsx`, `dev/page.tsx`, `dev/apps/[app]/page.tsx`, `dev/apps/[app]/commits/[sha]/page.tsx`, `dev/apps/[app]/designs/[...path]/page.tsx`, `dev/apps/[app]/gates/page.tsx`, `ops/page.tsx`, `ops/audit/page.tsx`, `ops/apps/[id]/page.tsx`.
- **1 test file** (`max-lines` 379): `portal/test/authz.test.ts`.

We must eliminate all 44 warnings cleanly by extracting focused, reusable helpers and presentational sub-components with strictly DRY code, zero `any`, `"use client"` preserved on client components, zero behaviour regression, and zero ESLint disable comments.

## Approach

1. **API routes (8 files):**
   - Extract pure request-parsing/validation helpers and response/audit helpers (keeping `appendAuditEvent` reachable via AST call tracing in `portal/test/auditCoverage.test.ts` and preserving exact HTTP status codes, authz checks, error messages, and audit event payloads).
   - Reuse shared helpers where multiple routes repeat the same JSON-body parsing or error-response mapping.
2. **Library modules (6 files):**
   - Decompose `parseAppInput` (`lib/apps.ts`), `parseAttestations` (`lib/complianceState.ts`), `parseDevIngest` (`lib/devIngest.ts`), `parseIntakeInput` & `createIntake` (`lib/intakes.ts`), `parseOpsMessage` (`lib/opsIngest.ts`), and `getSuggestedPromotions` (`lib/promotions.ts`) into small, single-responsibility field validators, record mappers, and query/aggregation helpers.
   - Preserve all exported function signatures, return types, and edge-case semantics verified by existing unit tests.
3. **UI components (4 files):**
   - Extract focused sub-components and submit/payload helpers in `AppForm.tsx`, `DlqEntryCard.tsx`, `IngestTokenPanel.tsx`, and split `IntakeForm.tsx` (336 lines) by extracting its reusable field/step sections into a dedicated sibling component (e.g., `portal/components/IntakeFormFields.tsx`), preserving `"use client"`, accessibility attributes, `submitOnce` double-submit guards, and exact UI copy/DOM structure.
4. **App Router pages (10 files):**
   - Decompose large server page functions into focused section sub-components (co-located or in `portal/components/` where shared) and data-preparation helpers so every page component and helper stays well under `60` lines and `complexity <= 10`.
5. **Test file (`portal/test/authz.test.ts`):**
   - Consolidate repetitive test setup and assertions using concise, typed table-driven helpers so `portal/test/authz.test.ts` stays under 300 lines while keeping 100% of existing test cases and assertions intact.
6. **Verification & fixtures:**
   - Run `portal` `npm test` (including `auditCoverage.test.ts` and `scripts.test.ts`), `npx tsc --noEmit`, `npm run lint` (0 errors, 0 warnings), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, and `scripts/process_gate.py ci --base origin/main --head HEAD`.
   - Rebuild `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json`, and update `CHANGELOG.md` under `## [Unreleased]`.

## Pillars

- P1 applies — `.agent-rfc/designs/portal-code-health-cleanup.md` is authored before modifying any gated file in `portal/`.
- P2 applies — zero new third-party dependencies added; reuses existing portal utilities (`portal/lib/`, `portal/components/ui/`) and decomposes existing files with minimal surface-area change.
- P3 n/a — no OpenTelemetry span attributes, exporters, or `agentsmith/tracing.py` changes.
- P4 applies — all existing portal unit test suites (`npm test`, 29 suites including `authz.test.ts`, `apps.test.ts`, `complianceState.test.ts`, `devIngest.test.ts`, `intakes.test.ts`, `promotions.test.ts`, `opsContract.test.ts`, `auditCoverage.test.ts`, `scripts.test.ts`) and `npx tsc --noEmit` must pass with zero skipped or weakened tests.
- P7 applies — strict TypeScript with zero `any`, `"use client"` preserved on all client components (including any newly extracted client sub-components), and no blocking I/O changes.
- P8 n/a — no `contract/telemetry/v1` wire or OTLP resource changes.
- P9 n/a — no Temporal/Celery or LangGraph orchestration changes.
- P10 n/a — no LLM routing, cost router, or `agentsmith/llm_gateway.py` changes.
- P11 applies — all input validation, length/type checks, and untrusted-input guards in API routes and `lib/*` parsers are preserved verbatim during decomposition.
- P12 applies — no secrets or credentials touched; `IngestTokenPanel.tsx` and API routes preserve existing secret-handling and redaction behaviour.
- P13 applies — zero `eslint-disable` suppressions, zero relaxed thresholds in `portal/eslint.config.mjs`, and zero weakened assertions in `portal/test/authz.test.ts` or `portal/test/auditCoverage.test.ts`.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are updated and verified via `scripts/verify_system.py --check-kg` and `scripts/trace_graph.py --check`.
- P15 applies — distinct unmeasured/unavailable/empty/zero states remain separated across `portal/app/ops/page.tsx`, `portal/app/ops/apps/[id]/page.tsx`, `portal/components/TenantDetailSections.tsx`, `portal/components/IntakeForm.tsx`, and `portal/lib/promotions.ts` (verified by `portal/test/promotions.test.ts`).
- P16 applies — all error-handling and fallback paths in API routes (`dlq/[taskId]/replay`, `ops/stop`, `hitl/decide`, etc.) and client forms (`submitOnce`) preserve their exact recovery behaviour.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `no-copy-paste` & `parameterize-dont-clone` — extract shared helpers instead of duplicating validation/formatting blocks.
- `every-line-earns-its-place` — keep extracted helpers focused and readable without unnecessary wrapper indirection.
- `consistent-auth-gates` — preserve identical authz and `appendAuditEvent` coverage across all 8 refactored API routes (verified by `portal/test/auditCoverage.test.ts`).
- `gate-integrity` — eliminate all 44 ESLint warnings genuinely via refactoring, never by disabling lint rules or relaxing `eslint.config.mjs`.
- `no-double-submit` & `keyboard-and-screen-reader-operable` — preserve `submitOnce`, labels, and ARIA attributes when decomposing form components.
