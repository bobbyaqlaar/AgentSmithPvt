---
status: active
scope:
  - portal/lib/sessionToken.ts
  - portal/lib/authz.ts
  - portal/lib/safeUrl.ts
  - portal/lib/signInPolicy.ts
  - portal/lib/localAuth.ts
  - portal/proxy.ts
  - portal/app/api/auth/local-login/route.ts
  - portal/app/api/auth/logout/route.ts
  - portal/app/api/auth/callback/route.ts
  - portal/app/login/page.tsx
  - portal/components/LoginForm.tsx
  - portal/components/SignOutButton.tsx
  - portal/app/layout.tsx
  - portal/package.json
  - portal/test/localLogin.test.ts
  - portal/test/proxy.test.ts
  - portal/test/auditCoverage.test.ts
  - CHANGELOG.md
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Portal HTML Login Form for Non-SSO Local Mode (`portal-html-login`, P2b, 4.1.2)

## Problem

In non-SSO local mode (`SSO_ENABLED != true`, no `COMPLIANCE_PROFILE`), `portal/proxy.ts` currently responds to every unauthenticated request—including interactive HTML browser navigations—with `401` + `WWW-Authenticate: Basic`, forcing browsers into a native HTTP Basic Auth popup with no branded sign-in screen, no idle/absolute session lifetime management, and no sign-out control.

Per owner decision **D8 (2026-12-16)**, non-SSO local mode needs a cookie-backed HTML `/login` form that:
- Reuses `portal/lib/sessionToken.ts` (signed httpOnly `af_session` cookie with absolute + idle lifetimes) and `portal/lib/signInPolicy.ts` (lockout + constant-time no-account-oracle parity).
- Redirects unauthenticated HTML browser requests (`wantsHtml`) to `/login?redirect_to=...` (validated via `portal/lib/safeUrl.ts::safeRedirectPath`).
- Preserves HTTP Basic Auth for non-HTML API / CLI callers without a session cookie.
- Keeps `COMPLIANCE_PROFILE` strictly SSO-only (refuses non-SSO and local login).
- Enforces CSRF protection (`sec-fetch-site` / same-origin), strips forged access headers on every path including `/login`, provides a working sign-out control for both SSO and local cookie sessions, and audits sign-in, sign-out, and lockout events via `appendAuditEvent`.

## Approach

1. **Shared session token & cookie contract (`portal/lib/sessionToken.ts`):**
   - Tag session JWTs with `mode: "sso" | "local"` (defaulting omitted legacy tokens to `"sso"`). SSO proxy accepts only `mode === "sso"`; local proxy accepts only `mode === "local"` (`channel-precedence`).
   - Resolve the signing key via Web Crypto (`crypto.subtle.digest("SHA-256", ...)`, Edge-safe):
     - Under `SSO_ENABLED=true` or `COMPLIANCE_PROFILE`: require `SSO_SESSION_SECRET` (length >= 32 under `COMPLIANCE_PROFILE`), unchanged.
     - In non-SSO local mode: `SSO_SESSION_SECRET` > `SESSION_SECRET` > domain-separated SHA-256 derived from the configured local credentials (`OPS_PORTAL_USERS` or `OPS_PORTAL_USER` + `OPS_PORTAL_PASSWORD`). Rotating local credentials invalidates derived sessions; unconfigured credentials throw.
   - Export `sessionCookieOptions()` so `proxy.ts`, `callback/route.ts`, `local-login/route.ts`, and `logout/route.ts` share one cookie attribute definition (`httpOnly: true`, `secure: secureCookies()`, `sameSite: "lax"`, `maxAge: sessionLimits().absoluteSeconds`, `path: "/"`).
2. **Live local RBAC lookup & shared credential policy (`portal/lib/authz.ts`, `portal/lib/signInPolicy.ts`, `portal/lib/safeUrl.ts`):**
   - Add `getAccessForBasicUser(username)` in `portal/lib/authz.ts` so a valid local session cookie resolves the user's current grants on every request (removing or downgrading a user in `OPS_PORTAL_USERS` takes effect immediately).
   - Extract `verifyLocalSignIn(user, password, now)` in `portal/lib/signInPolicy.ts` and route `basicSignIn()` through it so Basic Auth and HTML `/login` share one constant-time comparison, lockout table, and no-account-oracle implementation.
   - Add `isCrossSiteRequest(request)` in `portal/lib/safeUrl.ts` to reject `sec-fetch-site: cross-site` and mismatched `Origin` headers across `proxy.ts`, `POST /api/auth/local-login`, and `POST /api/auth/logout`.
3. **Pure decision module (`portal/lib/localAuth.ts`) + `portal/proxy.ts`:**
   - Extract Next-independent `decideLocalLogin(...)` and `decideLocalProxy(...)` in `portal/lib/localAuth.ts` so unit tests drive the exact decision logic without a Next runtime.
   - Keep `/login` inside `portal/proxy.ts`'s matcher (not in the unauthenticated regex exclusion) so `proxy.ts` strips forged `x-af-grants`/`x-af-actor`/retired headers on `/login` before passing `GET`/`HEAD /login` through; redirect `/login` to `/api/auth/login` when `SSO_ENABLED=true`, and return 500 when `COMPLIANCE_PROFILE` is set without SSO.
   - In non-SSO mode (`decideLocalProxy`): accept a valid `mode: "local"` session cookie (with revocation probe + live RBAC grants + idle refresh) OR HTTP Basic Auth (`basicSignIn`); redirect unauthenticated `wantsHtml` requests to `/login?redirect_to=...` (adding `reason=expired` if an invalid/expired/revoked cookie was sent); return `401` + `WWW-Authenticate: Basic` for non-HTML API/CLI callers.
4. **Local login & logout API routes (`portal/app/api/auth/local-login/route.ts`, `portal/app/api/auth/logout/route.ts`, `portal/app/api/auth/callback/route.ts`):**
   - `POST /api/auth/local-login`: enforces `isCrossSiteRequest` (403), `COMPLIANCE_PROFILE` (403), `SSO_ENABLED=true` (404), validates JSON body and `safeRedirectPath`, verifies credentials via `verifyLocalSignIn`, signs `af_session` (`mode: "local"`), records `appendAuditEvent` (`session_signin` on success, `session_denied` on lockout), sets `af_session` cookie, and returns `{ ok: true, redirectTo }`.
   - `POST /api/auth/logout`: enforces `isCrossSiteRequest` (403), verifies and revokes `af_session` (`jti`) for both SSO and local sessions, records `appendAuditEvent` (`session_signout`), clears `af_session` cookie (`maxAge: 0` with matching attributes), and returns JSON `{ ok: true, redirectTo }` for `Accept: application/json` or `303 See Other` to `/login?reason=signed_out` (local) / `/` (SSO).
5. **HTML `/login` page & header sign-out (`portal/app/login/page.tsx`, `portal/components/LoginForm.tsx`, `portal/components/SignOutButton.tsx`, `portal/app/layout.tsx`):**
   - `portal/app/login/page.tsx` + `portal/components/LoginForm.tsx`: accessible form (`<label htmlFor>`, `autoComplete`, `submitOnce`, `role="alert"`), displays explicit sign-out/expiry notice (`reason=expired` / `reason=signed_out`), navigates via `window.location.assign(redirectTo)` on success.
   - `portal/components/SignOutButton.tsx` + `portal/app/layout.tsx`: displays actor and Sign out button in the header whenever `access.actor` and an `af_session` cookie are present (both SSO and local cookie sessions), using `submitOnce` and `fetch(..., { keepalive: true })`.
6. **Tests, changelog, and governance (`portal/test/localLogin.test.ts`, `portal/test/proxy.test.ts`, `portal/test/auditCoverage.test.ts`, `portal/package.json`, `CHANGELOG.md`):**
   - Prove-it-fails-first unit tests in `portal/test/localLogin.test.ts` (wired into `portal/package.json` `npm test`) covering `wantsHtml` redirect vs API 401 Basic Auth, RBAC grant parity, forged header stripping, `COMPLIANCE_PROFILE` refusal, lockout/no-account-oracle parity, cross-site CSRF refusal, open-redirect refusal, mode isolation (local vs SSO token), and audit event coverage.
   - Update `portal/test/auditCoverage.test.ts` to assert `POST /api/auth/local-login` records `session_signin` and `session_denied` with `actorId`.
   - Update `CHANGELOG.md` under `## [Unreleased]`, `.agent-rfc/fixtures/knowledge_graph.json`, and `.agent-rfc/fixtures/trace_graph.json`.

## Pillars

- P1 applies — `.agent-rfc/designs/portal-html-login.md` defines the D8 local HTML login architecture, channel precedence, CSRF/lockout/audit contracts, and test plan before editing any gated file.
- P2 applies — zero new dependencies added; reuses `jose` (`portal/lib/sessionToken.ts`), `portal/lib/signInPolicy.ts`, `portal/lib/authz.ts`, `portal/lib/safeUrl.ts`, `portal/lib/submitOnce.ts`, and `portal/components/ui/Card.tsx`.
- P3 n/a — no OpenTelemetry span attributes, exporters, or `agentsmith/tracing.py` changes; auth events are recorded to the signed Postgres `audit_log` via `appendAuditEvent`.
- P4 applies — prove-it-fails-first unit tests added in `portal/test/localLogin.test.ts` (wired into `portal/package.json` `npm test`), plus updates in `portal/test/proxy.test.ts` and `portal/test/auditCoverage.test.ts`; full `npm test`, `npx tsc --noEmit`, and `npm run lint` run before sign-off.
- P7 applies — strict TypeScript with no `any` across `portal/lib/localAuth.ts`, `portal/lib/sessionToken.ts`, `portal/proxy.ts`, `portal/app/api/auth/local-login/route.ts`, `portal/app/api/auth/logout/route.ts`, `portal/app/login/page.tsx`, and `"use client"` on `portal/components/LoginForm.tsx` and `portal/components/SignOutButton.tsx`.
- P8 n/a — no `contract/telemetry/v1` wire or OTLP resource changes.
- P9 n/a — no Temporal/Celery or LangGraph orchestration changes.
- P10 n/a — no LLM routing, cost router, or `agentsmith/llm_gateway.py` changes.
- P11 applies — `portal/lib/localAuth.ts` and `portal/app/api/auth/local-login/route.ts` treat request JSON, `redirect_to`, `Origin`, `sec-fetch-site`, and `x-af-*` headers as untrusted input (length-capped, `safeRedirectPath`-validated, forged access headers stripped in `portal/proxy.ts`); verified by `portal/test/localLogin.test.ts`.
- P12 applies — `portal/lib/sessionToken.ts` never embeds a hardcoded fallback secret (derives local key from configured credentials or explicit `SESSION_SECRET`/`SSO_SESSION_SECRET`, throwing when unconfigured), and `portal/app/api/auth/local-login/route.ts` never logs passwords in audit details; verified by `portal/test/localLogin.test.ts`.
- P13 applies — `portal/lib/localAuth.ts` and `portal/proxy.ts` keep `COMPLIANCE_PROFILE` strictly SSO-only (refusing local login and non-SSO traffic) and preserve `portal/test/auditCoverage.test.ts` without widening allowlists or lowering checks; verified by `portal/test/localLogin.test.ts` and `portal/test/auditCoverage.test.ts`.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are updated and verified via `scripts/verify_system.py --check-kg` and `scripts/trace_graph.py --check`.
- P15 applies — `portal/lib/localAuth.ts` and `portal/components/LoginForm.tsx` report distinct states separately (`expired` vs `signed_out` vs generic invalid credentials, `unavailable` 503 vs unauthenticated 401/redirect, misconfigured 500 vs compliance refusal 403); verified by `portal/test/localLogin.test.ts`.
- P16 applies — when session-status revocation check fails under `SSO_REVOCATION_MODE=fail-closed`, `portal/proxy.ts` / `portal/lib/localAuth.ts` fails closed with `503` instead of falling through to Basic Auth; when `appendAuditEvent` fails on lockout denial, the `401` refusal still stands; verified by `portal/test/localLogin.test.ts`.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `channel-precedence` — explicit precedence in `portal/lib/localAuth.ts` (`mode: "local"` cookie > Basic Auth in non-SSO mode; `mode: "sso"` cookie only in SSO mode; cross-mode cookies rejected).
- `untrusted-headers-are-not-a-session` — `/login` stays inside `portal/proxy.ts` so `stripAccessHeaders` strips forged `x-af-grants`/`x-af-actor`/retired headers on every path.
- `same-request-cookie-invisibility` — `LoginForm` performs a full navigation (`window.location.assign`) after `POST /api/auth/local-login` sets `af_session`.
- `in-flight-must-not-undo-logout` — `SignOutButton` uses `submitOnce` + `fetch(..., { keepalive: true })` and navigates only after server revocation and cookie clear complete.
- `session-lifetimes` — reuses `portal/lib/sessionToken.ts` absolute + idle limits and surfaces `reason=expired` / `reason=signed_out` on `/login`.
- `no-account-oracle` — `verifyLocalSignIn` in `portal/lib/signInPolicy.ts` runs constant-time comparison and returns one generic error for unknown user, wrong password, and locked account.
- `prove-it-fails-first` — write and run `portal/test/localLogin.test.ts` before implementing the production changes to confirm it fails against the pre-change code.
