// portal/test/authz.test.ts — cross-tenant isolation regression tests
// (docs/PRODUCT_ARCHIVE.md Part 3: "there is no test anywhere that asserts
// tenant A's session/token/gateway instance cannot read tenant B's data").
//
// Run (from portal/):
//   node --experimental-strip-types \
//     --experimental-loader=./test/ts-extension-loader.mjs \
//     test/authz.test.ts
//
// THE LOADER IS REQUIRED. lib/ modules import each other with
// extensionless relative specifiers, which bare type-stripping cannot
// resolve. Every invocation in this repo passes it — see
// scripts/test/test_ts_runner_invocations.py, which enforces that.
// Plain node:assert, no framework dependency — mirrors
// templates/in-app-widget/test/widget.test.mjs.

import assert from "node:assert/strict";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import {
  ACTOR_HEADER,
  AREAS,
  GRANTS_HEADER,
  LEGACY_ROLES,
  configuredGrants,
  holdsEverywhere,
  isBasicAccount,
  PERMISSIONS,
  RETIRED_HEADERS,
  ROLES,
  ROLE_PERMISSIONS,
  SINGLE_USER_GRANTS,
  appsWith,
  areas,
  can,
  decodeGrantsHeader,
  encodeActorHeader,
  encodeGrantsHeader,
  getAccessForSsoEmail,
  getAccessFromHeaderValue,
  parseGrants,
  roleFor,
  stripAccessHeaders,
  verifyBasicAuthCredentials,
  type Access,
} from "../lib/authz.ts";
import { scopeAuditEvents } from "../lib/auditSignature.ts";

import { WORKSPACES, workspacesFor } from "../lib/workspaces.ts";
import { assertNoDirectCredentialComparison, assertRbacHandlersScopeTenants, withEnv } from "./authzSweeps.ts";

const PORTAL_DIR = resolve(dirname(fileURLToPath(import.meta.url)), "..");

let passed = 0;
function test(name: string, fn: () => void) {
  try {
    fn();
    passed += 1;
    console.log(`ok - ${name}`);
  } catch (err) {
    console.error(`not ok - ${name}`);
    console.error(err);
    process.exitCode = 1;
  }
}

const viewerOf = (...apps: string[]): Access => ({ grants: [{ role: "viewer", apps }] });

test("SECURITY: viewer scoped to tenant A cannot access tenant B", () => {
  const access = viewerOf("acme");
  assert.equal(can(access, "ops.read", "acme"), true);
  assert.equal(can(access, "ops.read", "globex"), false);
});

test("SECURITY: appsWith drops out-of-scope apps, not just hides UI", () => {
  assert.deepEqual(appsWith(viewerOf("acme"), "ops.read", ["acme", "globex", "initech"]), ["acme"]);
});

test("a grant over '*' covers every app", () => {
  const access: Access = { grants: [{ role: "administrator", apps: "*" }] };
  assert.equal(can(access, "ops.read", "anything"), true);
  assert.deepEqual(appsWith(access, "ops.read", ["a", "b"]), ["a", "b"]);
});

test("SECURITY: an SSO identity not in OPS_PORTAL_SSO_USERS gets no grants, not all", () => {
  delete process.env.OPS_PORTAL_SSO_USERS;
  const access = getAccessForSsoEmail("unknown@example.com");
  assert.deepEqual(access.grants, []);
  assert.equal(can(access, "ops.read", "acme"), false);
  assert.deepEqual(areas(access), []);
});

test("SSO identity listed in OPS_PORTAL_SSO_USERS gets its configured grants", () => {
  process.env.OPS_PORTAL_SSO_USERS = JSON.stringify([
    { email: "Ops@Example.com", grants: [{ role: "operator", apps: ["acme"] }] },
  ]);
  const access = getAccessForSsoEmail("ops@example.com"); // case-insensitive match
  assert.equal(can(access, "ops.dlq", "acme"), true);
  assert.equal(can(access, "ops.dlq", "globex"), false);
  delete process.env.OPS_PORTAL_SSO_USERS;
});

test("SECURITY: basic-auth credentials for tenant-A user do not grant tenant-B access", () => {
  process.env.OPS_PORTAL_USERS = JSON.stringify([
    { username: "acme-viewer", password: "correct-horse", role: "viewer", tenants: ["acme"] },
  ]);
  const access = verifyBasicAuthCredentials("acme-viewer", "correct-horse");
  assert.ok(access);
  assert.equal(can(access!, "ops.read", "acme"), true);
  assert.equal(can(access!, "ops.read", "globex"), false);
  delete process.env.OPS_PORTAL_USERS;
});

test("SECURITY: wrong password is rejected even for a real username", () => {
  process.env.OPS_PORTAL_USERS = JSON.stringify([
    { username: "acme-viewer", password: "correct-horse", role: "viewer", tenants: ["acme"] },
  ]);
  assert.equal(verifyBasicAuthCredentials("acme-viewer", "wrong"), null);
  delete process.env.OPS_PORTAL_USERS;
});

// ── Roles and permissions ────────────────────────────────────────────────────

test("the access review lists Basic and SSO users, and never a password", () => {
  withEnv({
    OPS_PORTAL_USERS: JSON.stringify([{ username: "bob", password: "s3cret", grants: [{ role: "operator", apps: ["a"] }] }]),
    OPS_PORTAL_SSO_USERS: JSON.stringify([{ email: "Rita@X", grants: [{ role: "hitl_reviewer", apps: ["a"] }] }]),
  }, () => {
    const listed = configuredGrants();
    assert.deepEqual(listed.map((g) => g.user), ["bob", "rita@x"]);
    assert.ok(!JSON.stringify(listed).includes("s3cret"));
  });
});

test("audit events: a reader sees their own apps, and app-less events only with the permission everywhere", () => {
  const events = [{ tenantId: "a" }, { tenantId: "b" }, { tenantId: null }];
  const visible = new Set(["a"]);
  assert.deepEqual(scopeAuditEvents(events, visible, false), [{ tenantId: "a" }]);
  assert.deepEqual(scopeAuditEvents(events, visible, true), [{ tenantId: "a" }, { tenantId: null }]);
  const one = { grants: [{ role: "administrator", apps: ["a"] }] };
  const all = { grants: [{ role: "administrator", apps: "*" }] };
  assert.equal(holdsEverywhere(one as never, "admin.audit"), false);
  assert.equal(holdsEverywhere(all as never, "admin.audit"), true);
});

test("the eight roles, and one legacy role accepted only from the old form", () => {
  assert.deepEqual([...ROLES], [
    "developer", "design_approver", "operator", "hitl_reviewer", "release_approver", "administrator", "super_user", "compliance_officer",
  ]);
  assert.deepEqual([...LEGACY_ROLES], ["viewer"]);
  for (const role of [...ROLES, ...LEGACY_ROLES]) {
    for (const permission of ROLE_PERMISSIONS[role]) assert.ok(PERMISSIONS.includes(permission), `${role}: ${permission}`);
  }
});

test("roles combine: Developer and Design approver on the same app, from one person", () => {
  const access = { grants: parseGrants({ grants: [
    { role: "developer", apps: ["acme"] }, { role: "design_approver", apps: ["acme"] },
  ] }) };
  assert.equal(can(access, "dev.approve", "acme"), true);
  assert.equal(can(access, "dev.allowlist", "acme"), true);
  assert.equal(can(access, "ops.read", "acme"), false);
});

test("a Developer may approve a deviation but not an allowlist entry", () => {
  const access = { grants: parseGrants({ grants: [{ role: "developer", apps: ["acme"] }] }) };
  assert.equal(can(access, "dev.approve", "acme"), true);
  assert.equal(can(access, "dev.allowlist", "acme"), false);
});

test("a Developer may start a tenant: dev.create, asked app-less", () => {
  // The tenant is not an app yet, so there is no app to ask about — a grant on
  // any app is enough (.agent-rfc/designs/intake-dev-create.md). What keeps that
  // safe is lib/intakes.ts refusing an id that is already an app.
  const scoped = { grants: parseGrants({ grants: [{ role: "developer", apps: ["acme"] }] }) };
  assert.equal(can(scoped, "dev.create"), true);
  assert.equal(roleFor(scoped, "dev.create"), "developer");
});

test("only the Dev roles and up may start a tenant", () => {
  for (const role of ["operator", "hitl_reviewer", "release_approver"] as const) {
    const access = { grants: parseGrants({ grants: [{ role, apps: "*" }] }) };
    assert.equal(can(access, "dev.create"), false, role);
  }
  const viewer = { grants: parseGrants({ role: "viewer", tenants: "*" }) };
  assert.equal(can(viewer, "dev.create"), false, "viewer");
  for (const role of ["design_approver", "administrator", "super_user"] as const) {
    const access = { grants: parseGrants({ grants: [{ role, apps: "*" }] }) };
    assert.equal(can(access, "dev.create"), true, role);
  }
});

test("a Design approver holds everything a Developer does — the role table says so", () => {
  // docs/DESIGN.md: "Design approver | Developer's, and …". Derived in code now;
  // pinned here so a permission added to one alone fails.
  for (const permission of ROLE_PERMISSIONS.developer) {
    assert.ok(ROLE_PERMISSIONS.design_approver.includes(permission), permission);
  }
});

test("a HITL reviewer sees nothing else in Ops", () => {
  const access = { grants: parseGrants({ grants: [{ role: "hitl_reviewer", apps: ["acme"] }] }) };
  assert.equal(can(access, "ops.hitl", "acme"), true);
  assert.equal(can(access, "ops.read", "acme"), false);
  assert.equal(can(access, "ops.dlq", "acme"), false);
});

test("only a Super user holds organisation settings", () => {
  const admin = { grants: parseGrants({ grants: [{ role: "administrator", apps: "*" }] }) };
  const superUser = { grants: parseGrants({ grants: [{ role: "super_user", apps: "*" }] }) };
  assert.equal(can(admin, "admin.users"), true);
  assert.equal(can(admin, "admin.org"), false);
  assert.equal(can(superUser, "admin.org"), true);
});

test("SECURITY: an Administrator or Super user grant must cover every app", () => {
  assert.throws(() => parseGrants({ grants: [{ role: "administrator", apps: ["acme"] }] }), /whole organisation/);
  assert.throws(() => parseGrants({ grants: [{ role: "super_user", apps: [] }] }), /whole organisation/);
});

test("SECURITY: the legacy viewer role is not accepted in the new form", () => {
  assert.throws(() => parseGrants({ grants: [{ role: "viewer", apps: "*" }] }), /invalid role/);
  assert.throws(() => parseGrants({ grants: [{ role: "admin", apps: "*" }] }), /invalid role/);
});

// ── The old configuration grants exactly what it did ─────────────────────────

test("old `viewer` reads Ops, and nothing more", () => {
  const access = { grants: parseGrants({ role: "viewer", tenants: ["acme"] }) };
  assert.equal(can(access, "ops.read", "acme"), true);
  for (const p of PERMISSIONS.filter((p) => p !== "ops.read")) assert.equal(can(access, p, "acme"), false, p);
});

test("old `operator` keeps DLQ, widget minting and app settings — the old canWrite — within its tenants", () => {
  const access = { grants: parseGrants({ role: "operator", tenants: ["acme"] }) };
  for (const p of ["ops.read", "ops.dlq", "ops.widget", "ops.app_settings"] as const) {
    assert.equal(can(access, p, "acme"), true, p);
    assert.equal(can(access, p, "globex"), false, p);
  }
  assert.equal(can(access, "admin.audit"), false);
  assert.equal(can(access, "admin.apps", "acme"), false);
});

test("old `admin` is an Administrator over the tenants it listed", () => {
  const scoped = { grants: parseGrants({ role: "admin", tenants: ["acme"] }) };
  assert.equal(can(scoped, "admin.audit"), true);
  assert.equal(can(scoped, "admin.apps", "acme"), true);
  assert.equal(can(scoped, "admin.apps", "globex"), false, "a scoped admin stays scoped");
});

test("the single-user configuration is an Administrator on every app", () => {
  assert.deepEqual(SINGLE_USER_GRANTS, [{ role: "administrator", apps: "*" }]);
});

test("an unknown old role is refused, not defaulted", () => {
  assert.throws(() => parseGrants({ role: "superuser", tenants: "*" }), /invalid role/);
});

// ── Areas ────────────────────────────────────────────────────────────────────

test("the areas follow the permissions a user holds", () => {
  const dev = { grants: parseGrants({ grants: [{ role: "developer", apps: ["a"] }] }) };
  const ops = { grants: parseGrants({ grants: [{ role: "operator", apps: ["a"] }] }) };
  const admin = { grants: parseGrants({ grants: [{ role: "administrator", apps: "*" }] }) };
  assert.deepEqual(areas(dev), ["dev"]);
  assert.deepEqual(areas(ops), ["ops"]);
  assert.deepEqual(areas(admin), [...AREAS]);
});

test("the switcher offers only areas that exist", () => {
  const admin = { grants: parseGrants({ grants: [{ role: "administrator", apps: "*" }] }), actor: null };
  assert.deepEqual(workspacesFor(admin), ["dev", "ops", "admin"]);
  const unbuilt = { ...WORKSPACES, admin: { ...WORKSPACES.admin, built: false } };
  assert.deepEqual(workspacesFor(admin, unbuilt), ["dev", "ops"], "a permission alone does not make an area appear");
});

// ── The trusted header ───────────────────────────────────────────────────────

test("SECURITY: a forged grants header decodes, but proxy.ts strips client copies before this is trusted", () => {
  // Asserting the decode shape here so a change to the header format cannot
  // silently widen access. See proxy.ts for the half that strips.
  const grants = [{ role: "operator", apps: ["acme", "a,b;c"] }] as const;
  assert.deepEqual(decodeGrantsHeader(encodeGrantsHeader([...grants].map((g) => ({ ...g, apps: [...g.apps] })))),
    [{ role: "operator", apps: ["acme", "a,b;c"] }]);
  assert.equal(GRANTS_HEADER, "x-af-grants");
  assert.deepEqual([...RETIRED_HEADERS], ["x-af-role", "x-af-tenant-scope"]);
});

test("SECURITY: an unknown role or malformed apps in the header is dropped, never widened", () => {
  const header = encodeURIComponent(JSON.stringify([
    { role: "god", apps: "*" }, { role: "operator", apps: "everything" }, { role: "viewer", apps: ["acme"] },
  ]));
  assert.deepEqual(decodeGrantsHeader(header), [{ role: "viewer", apps: ["acme"] }]);
});

test("SECURITY: every access header a client sends is stripped, retired names included", () => {
  const forged = new Headers({
    [GRANTS_HEADER]: encodeGrantsHeader([{ role: "super_user", apps: "*" }]),
    "x-af-role": "admin",
    "x-af-tenant-scope": "*",
    accept: "text/html",
  });
  forged.set(ACTOR_HEADER, "someone-else");
  const stripped = stripAccessHeaders(forged);
  for (const name of [GRANTS_HEADER, ACTOR_HEADER, ...RETIRED_HEADERS]) assert.equal(stripped.get(name), null, name);
  assert.equal(stripped.get("accept"), "text/html", "only access headers are removed");
});

test("the actor is who signed in, and survives the header whatever it contains", () => {
  process.env.OPS_PORTAL_USERS = JSON.stringify([
    { username: "alice", password: "pw", grants: [{ role: "developer", apps: ["acme"] }] },
  ]);
  assert.equal(verifyBasicAuthCredentials("alice", "pw")?.actor, "alice");
  delete process.env.OPS_PORTAL_USERS;
  assert.equal(getAccessForSsoEmail("Alice@Corp.com").actor, "alice@corp.com");
  const odd = "ünïcode, commas; and %";
  assert.equal(getAccessFromHeaderValue(null, encodeActorHeader(odd)).actor, odd);
  assert.equal(getAccessFromHeaderValue(null, "%E0%A4%A").actor, null, "unreadable is none, not garbage");
});

test("SECURITY: a role named after an Object.prototype property is not a role", () => {
  for (const role of ["constructor", "toString", "__proto__", "hasOwnProperty"]) {
    const header = encodeURIComponent(JSON.stringify([{ role, apps: "*" }]));
    assert.deepEqual(decodeGrantsHeader(header), [], role);
  }
});

test("the role recorded for an action is the one whose grant allowed it", () => {
  const access = { grants: parseGrants({ grants: [
    { role: "developer", apps: ["acme"] }, { role: "operator", apps: ["acme"] },
  ] }) };
  assert.equal(roleFor(access, "ops.dlq", "acme"), "operator");
  assert.equal(roleFor(access, "dev.approve", "acme"), "developer");
  assert.equal(roleFor(access, "ops.dlq", "globex"), undefined);
});

test("missing or unreadable grants header decodes to no grants (deny by default)", () => {
  assert.deepEqual(decodeGrantsHeader(null), []);
  assert.deepEqual(decodeGrantsHeader("%E0%A4%A"), []);
  assert.deepEqual(decodeGrantsHeader(encodeURIComponent("{}")), []);
  assert.deepEqual(getAccessFromHeaderValue(null), { grants: [], actor: null });
});

// ── Every RBAC route scopes to a tenant & no secret is compared with === ────

test("every HANDLER that reads an operator's Access also scopes it to tenants", () => {
  assertRbacHandlersScopeTenants(PORTAL_DIR);
});

test("no credential is compared with === or !==", () => {
  assertNoDirectCredentialComparison(PORTAL_DIR);
});


// ── P3-R6: the sign-in lockout counts only names that have an account ──
test("isBasicAccount knows the single user and every multi-user name, and nothing else", () => {
  withEnv({ OPS_PORTAL_USERS: undefined, OPS_PORTAL_USER: "ops" }, () => {
    assert.equal(isBasicAccount("ops"), true);
    assert.equal(isBasicAccount("invented"), false);
    process.env.OPS_PORTAL_USERS = JSON.stringify([{ username: "alice", password: "x", grants: [{ role: "operator", apps: "*" }] }]);
    assert.equal(isBasicAccount("alice"), true);
    assert.equal(isBasicAccount("ops"), false);
  });
});

console.log(`\n${passed} passed`);
process.exit(process.exitCode || 0);
