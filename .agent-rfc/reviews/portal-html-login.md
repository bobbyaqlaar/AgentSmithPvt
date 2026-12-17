# Review — portal HTML login form for non-SSO local mode (`portal-html-login`, P2b)

Design: `.agent-rfc/designs/portal-html-login.md`. Launch slice P2b (owner decision D8, targeting `4.1.2`), branched from `origin/main` (`92696fc`, P2 PR #158).

## Pass 1 — findings: 2

1. `early-exit-keeps-the-record` — **`decideLocalProxy` dropped `lockedNow` on `wantsHtml` redirects:** if an HTML request carried an HTTP Basic header that triggered account lockout, returning `{ kind: "redirect" }` without `lockedNow`/`lockedActor` would skip the `session_denied` audit log entry. **Fix:** added `lockedNow` and `lockedActor` to the `redirect` decision variant in `portal/lib/localAuth.ts`, logged `session_denied` in `portal/proxy.ts` before redirecting, and added a regression test in `portal/test/localLogin.test.ts`.
2. `validate-on-the-receiving-side` — **`handleSsoProxy` forwarded unvalidated `redirect_to` from `/login` to `/api/auth/login`:** when `SSO_ENABLED=true` and a browser visited `/login?redirect_to=//evil.example`, `handleSsoProxy` passed the raw query parameter into the redirect URL. **Fix:** wrapped the target in `safeRedirectPath(rawTarget, request.url) ?? "/"` in `portal/proxy.ts`.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (DRY & shared code, Quality / safety, Intuitive UI, Signal integrity, Group 7 Auth & session integrity, Security engineering, Regulation & compliance):

- **Group 7 (Auth & session integrity):**
  - `channel-precedence`: session JWTs carry `mode: "sso" | "local"` (`portal/lib/sessionToken.ts`); SSO proxy accepts only `mode === "sso"`, local proxy accepts only `mode === "local"` (falling back to HTTP Basic Auth when no valid local cookie is present).
  - `untrusted-headers-are-not-a-session`: `/login` stays inside `portal/proxy.ts` (not excluded in `config.matcher`), so `stripAccessHeaders` strips `x-af-grants`, `x-af-actor`, and retired `x-af-role`/`x-af-tenant-scope` on every path including `/login`.
  - `same-request-cookie-invisibility`: `LoginForm` performs a full navigation (`window.location.assign`) after `POST /api/auth/local-login` sets `af_session`.
  - `in-flight-must-not-undo-logout`: `SignOutButton` uses `submitOnce` + `fetch("/api/auth/logout", { method: "POST", keepalive: true })` and navigates only after server revocation and cookie clear complete.
  - `session-lifetimes`: reuses `portal/lib/sessionToken.ts` absolute + idle limits (`refreshedSessionToken` preserves `jti`, `abs`, and `mode`), and `/login` surfaces `reason=expired` and `reason=signed_out` notices.
  - `no-account-oracle`: `verifyLocalSignIn` in `portal/lib/signInPolicy.ts` shares one constant-time comparison and per-account lockout path across Basic Auth and HTML `/login`, returning the single generic message `Invalid username or password.`.
- **Compliance & CSRF:** `COMPLIANCE_PROFILE` strictly refuses non-SSO proxy traffic (500) and `POST /api/auth/local-login` (403); `SSO_ENABLED=true` refuses local login (404) and redirects `/login` to `/api/auth/login`; `isCrossSiteRequest` rejects `sec-fetch-site: cross-site` and mismatched `Origin` headers on `proxy.ts`, `POST /api/auth/local-login`, and `POST /api/auth/logout`.
- **Audit & code health:** `portal/test/auditCoverage.test.ts` AST-verifies `POST /api/auth/local-login` (`session_signin`, `session_denied`), `POST /api/auth/logout` (`session_signout`), and `portal/proxy.ts` (`session_denied`); all 16 new/touched portal files pass `tsc --noEmit` and ESLint with 0 errors and 0 warnings.

## Sign-off

Group 1 · DRY & shared code — [x] checked — extracted `verifyLocalSignIn` (`portal/lib/signInPolicy.ts`), `sessionCookieOptions` (`portal/lib/sessionToken.ts`), `isCrossSiteRequest` (`portal/lib/safeUrl.ts`), `getAccessForBasicUser` (`portal/lib/authz.ts`), and `LoginField` (`portal/components/LoginForm.tsx`) with zero duplicated auth logic.
Group 2 · Quality / safety — [x] checked — `POST /api/auth/local-login` and `POST /api/auth/logout` enforce CSRF, input bounds, and `safeRedirectPath` (`validate-on-the-receiving-side`); `appendAuditEvent` runs before setting the session cookie (`commit-before-side-effect`); fail-closed revocation returns 503 without falling through to Basic Auth (`when-the-fallback-fails`).
Group 3 · Architecture / hygiene — [x] checked — zero new dependencies; `CHANGELOG.md` updated under `## [Unreleased]` (`docs-match-behaviour`); `/login` and header sign-out wired into `portal/app/layout.tsx` (`implemented-not-invoked`).
Group 4 · Process — [x] checked — `.agent-rfc/designs/portal-html-login.md` written with all 14 pillars before editing gated files; `portal/test/localLogin.test.ts` run before implementation (`prove-it-fails-first`); Pass 1 fixed 2 findings, Pass 2 found 0; overlapping active reviews updated.
Group 5 · Intuitive UI — [x] checked — `portal/components/LoginForm.tsx` and `portal/components/SignOutButton.tsx` reuse `Card`, Tailwind tokens, and `submitOnce` (`matches-the-existing-component-language`, `no-double-submit`); semantic `<label htmlFor>`, `autoComplete`, `role="alert"`, `role="status"` (`keyboard-and-screen-reader-operable`, `screens-tell-the-truth`).
Group 6 · Signal integrity — [x] checked — `decideLocalProxy` and `decideLocalLogin` separate `misconfigured` (500), `unavailable` (503), `refuse` (403/404), `deny` (401), `redirect` (`reason=expired`), and `allow` (`ambiguous-signals`); `lockedNow` preserved on redirect (`early-exit-keeps-the-record`).
Group 7 · Auth & session integrity — [x] checked — `channel-precedence`, `untrusted-headers-are-not-a-session`, `same-request-cookie-invisibility`, `in-flight-must-not-undo-logout`, `session-lifetimes`, and `no-account-oracle` verified by `portal/test/localLogin.test.ts` and `portal/test/proxy.test.ts`.
Group 8 · Security engineering — [x] checked — no hardcoded default secret (`secrets-have-one-home`, derived local key rotates with credentials); passwords never logged; CSRF and open-redirect protections verified; `tsc --noEmit` and ESLint pass with 0 errors and 0 warnings on all touched/new files (`security-gates-in-ci`).
Group 9 · Regulation & compliance — [x] checked — `COMPLIANCE_PROFILE` remains strictly SSO-only; `session_signin`, `session_denied`, and `session_signout` events audited with `actorId` and verified by `portal/test/auditCoverage.test.ts` (`audit-trail-is-tamper-evident`, `records-name-the-right-actor`).
Group 10 · Code optimisation — [x] n/a — no database list query or hot-path data volume change.

Tests added: `portal/test/localLogin.test.ts` (13 test cases, wired into `portal/package.json` `npm test`); extended `portal/test/proxy.test.ts` and `portal/test/auditCoverage.test.ts`.
Mutation-checked: n/a — no curated mutation suite targets `portal/lib/localAuth.ts`; `portal/test/localLogin.test.ts` exercises every refusal, lockout, CSRF, open-redirect, forged-header, and mode-isolation branch directly.
Defect kind and siblings checked: open-redirect and forged-header paths across both SSO (`/api/auth/login`, `handleSsoProxy`) and local (`/login`, `POST /api/auth/local-login`, `decideLocalProxy`) auth flows; CSRF checked on `proxy.ts`, `POST /api/auth/local-login`, and `POST /api/auth/logout`.
Reproduced before fixing: yes — `portal/test/localLogin.test.ts` failed against the pre-change codebase before implementing `portal/lib/localAuth.ts` and the auth updates.
Performance measured: n/a — no performance-sensitive path changed.
Security gates: `npm test` (29/29 portal unit test suites), `npx tsc --noEmit` (0 errors), `npx eslint` on all 16 touched/new portal files (0 errors, 0 warnings), `portal/test/auditCoverage.test.ts` (4/4 passed).
Compliance evidence: `portal/test/auditCoverage.test.ts` asserts `POST /api/auth/local-login`, `POST /api/auth/logout`, `GET /api/auth/callback`, and `portal/proxy.ts` audit coverage; `COMPLIANCE_PROFILE` SSO-only enforcement pinned by `portal/test/localLogin.test.ts`.
Manual-only levers: `channel-precedence`, `untrusted-headers-are-not-a-session`, `same-request-cookie-invisibility`, `in-flight-must-not-undo-logout`, `session-lifetimes`, `no-account-oracle`, `prove-it-fails-first`, `every-line-earns-its-place`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` rebuilt.
Levers reviewed: `channel-precedence`, `untrusted-headers-are-not-a-session`, `same-request-cookie-invisibility`, `in-flight-must-not-undo-logout`, `session-lifetimes`, `no-account-oracle`, `prove-it-fails-first`, `early-exit-keeps-the-record`, `validate-on-the-receiving-side`, `commit-before-side-effect`, `when-the-fallback-fails`, `every-line-earns-its-place`, `no-double-submit`, `screens-tell-the-truth`, `audit-trail-is-tamper-evident`, `security-gates-in-ci`.

Gates run on the staged tree: `npm test` (29/29 portal unit tests including `localLogin.test.ts`, `proxy.test.ts`, `auditCoverage.test.ts`), `npx tsc --noEmit`, `npx eslint` (0 errors, 0 warnings on all touched/new files), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, `scripts/process_gate.py ci --base origin/main --head HEAD`.

KG query: kg:9ef9ba83626c
