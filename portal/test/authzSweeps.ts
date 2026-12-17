// portal/test/authzSweeps.ts — static-analysis sweep helpers invoked by
// portal/test/authz.test.ts (RBAC tenant-scoping sweep & constant-time
// credential comparison sweep).

import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

function routeFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...routeFiles(full));
    else if (entry.name === "route.ts") out.push(full);
  }
  return out;
}

/** One route file, split into its exported HTTP handlers (per handler, not per file). */
function handlers(source: string): Array<{ name: string; body: string }> {
  const pattern = /export\s+(?:async\s+)?function\s+(GET|POST|PUT|PATCH|DELETE)\b/g;
  const starts = [...source.matchAll(pattern)];
  return starts.map((m, i) => ({
    name: m[1],
    body: source.slice(m.index!, i + 1 < starts.length ? starts[i + 1].index! : source.length),
  }));
}

/**
 * Handlers that may ask ONE permission with no app, and why. Each entry names the
 * permission; the handler must ask exactly that one app-less, and an entry that
 * matches no handler fails — so this table cannot go stale or grow quietly.
 */
const APP_LESS: Record<string, { permission: string; because: string }> = {
  "app/api/admin/access-export/route.ts:GET": {
    permission: "admin.org",
    because: "an access review covers the whole organisation, so the permission is the organisation-wide one only a Super user holds",
  },
  "app/api/dev/intakes/route.ts:POST": {
    permission: "dev.create",
    because:
      "it starts a tenant that is not an app yet, so there is no app to scope to; lib/intakes.ts " +
      "refuses any id that IS a registered app, which test/intakesDb.test.ts proves — stronger than " +
      "scoping to the caller's apps (.agent-rfc/designs/intake-dev-create.md)",
  },
};

export function assertRbacHandlersScopeTenants(portalDir: string): void {
  const routes = routeFiles(join(portalDir, "app", "api"));
  assert.ok(routes.length >= 10, `expected the API tree to have routes, found ${routes.length}`);

  let checked = 0;
  const used = new Set<string>();
  for (const file of routes) {
    const rel = file.replace(`${portalDir}/`, "");
    for (const handler of handlers(readFileSync(file, "utf8"))) {
      if (!handler.body.includes("currentAccess(")) continue; // machine-to-machine
      checked += 1;
      const key = `${rel}:${handler.name}`;
      const exempt = APP_LESS[key];
      if (exempt) {
        used.add(key);
        const asksIt = new RegExp(`\\b(?:can|roleFor)\\(\\s*access\\s*,\\s*"${exempt.permission.replace(".", "\\.")}"\\s*\\)`);
        assert.ok(asksIt.test(handler.body), `${handler.name} in ${file} is exempt for ${exempt.permission} but does not ask it`);
        continue;
      }
      const scoped = /\bcan\(\s*access\s*,\s*"[\w.]+"\s*,/.test(handler.body) || handler.body.includes("appsWith(");
      assert.ok(
        scoped,
        `${handler.name} in ${rel} resolves Access but never ` +
          `scopes it to an app — a permission check with no app lets a user act on apps ` +
          `outside their grants`,
      );
    }
  }
  assert.ok(checked >= 8, `expected several RBAC handlers, examined ${checked} — the split is broken, not the routes`);
  for (const key of Object.keys(APP_LESS)) assert.ok(used.has(key), `APP_LESS names ${key}, which is not a handler — remove it`);
}

const CREDENTIAL_COMPARE =
  /(?:pass|password|secret|token)\w*\s*[!=]==(?!=)\s*(?!undefined\b|null\b)|[!=]==(?!=)\s*\w*(?:pass|password|secret|token)\b/i;

export function withEnv(vars: Record<string, string | undefined>, fn: () => void): void {
  const prev: Record<string, string | undefined> = {};
  for (const [k, v] of Object.entries(vars)) {
    prev[k] = process.env[k];
    if (v === undefined) delete process.env[k]; else process.env[k] = v;
  }
  try { fn(); } finally {
    for (const [k, v] of Object.entries(prev)) {
      if (v === undefined) delete process.env[k]; else process.env[k] = v;
    }
  }
}

export function assertNoDirectCredentialComparison(portalDir: string): void {
  const files = [
    "proxy.ts",
    "lib/authz.ts",
    "lib/bearerAuth.ts",
    "lib/sessionToken.ts",
    "lib/widgetTokens.ts",
  ];
  let scanned = 0;
  for (const rel of files) {
    const source = readFileSync(join(portalDir, rel), "utf8")
      .replace(/^\s*\/\/.*$/gm, "")
      .replace(/\/\*[\s\S]*?\*\//g, "");
    scanned += 1;
    for (const line of source.split("\n")) {
      assert.ok(
        !CREDENTIAL_COMPARE.test(line),
        `${rel}: \`${line.trim()}\` compares a credential with ===/!== — use ` +
          `constantTimeEquals from lib/constantTime`,
      );
    }
  }
  assert.equal(scanned, files.length, "the scan did not read every file it names");
}
