import { NextResponse } from "next/server";
import { appendAuditEvent } from "@/lib/auditLog";
import { listTenants, upsertTenant } from "@/lib/tenants";
import { getAllTenantsCurrentSpend } from "@/lib/cost";
import { getUnresolvedCountByTenant } from "@/lib/issues";
import { getDLQStatus } from "@/lib/dlq";
import { appsWith, can } from "@/lib/authz";
import { currentAccess } from "@/lib/currentAccess";
import { ISOLATION_VALUES, isValidIsolation } from "@/lib/isolation";
import { isSafeHttpUrl } from "@/lib/safeUrl";

export async function GET() {
  const access = await currentAccess();

  try {
    const [tenants, spend, issues, dlq] = await Promise.all([
      listTenants(),
      getAllTenantsCurrentSpend(),
      getUnresolvedCountByTenant(),
      getDLQStatus(),
    ]);

    const visibleIds = new Set(appsWith(access, "ops.read", tenants.map((t) => t.tenantId)));

    const data = tenants
      .filter((t) => visibleIds.has(t.tenantId))
      .map((t) => ({
        ...t,
        // null, not 0, when the gateway's budget table does not exist — the
        // same distinction dlqPending draws one line below.
        currentSpendUsd: spend.wired ? spend.byTenant[t.tenantId] ?? 0 : null,
        unresolvedIssues: issues[t.tenantId] ?? 0,
        dlqPending: dlq.wired ? dlq.pendingByTenant[t.tenantId] ?? 0 : null,
      }));

    return NextResponse.json({ tenants: data, dlqWired: dlq.wired, spendWired: spend.wired });
  } catch (err) {
    return NextResponse.json({ error: String(err) }, { status: 500 });
  }
}

interface TenantUpsertInput {
  tenantId: string;
  name: string;
  isolation: (typeof ISOLATION_VALUES)[number] | undefined;
  phoenixBaseUrl: string | undefined;
  budgetCapUsd: number | null;
  replayWebhookUrl: string | null;
}

function validateOptionalUrls(raw: Record<string, unknown>): string | null {
  // Both of these are FETCHED server-side by the portal, and phoenixBaseUrl is
  // also rendered as an <a href> on the tenant page — so an unvalidated value
  // is a `javascript:` link and a server-side request to any scheme at all.
  // See lib/safeUrl for why the check is the scheme and not the host.
  for (const field of ["phoenixBaseUrl", "replayWebhookUrl"] as const) {
    const val = raw[field];
    if (val !== undefined && val !== null && !isSafeHttpUrl(val)) {
      return `${field} must be an http(s) URL`;
    }
  }
  return null;
}

function validateTenantFields(raw: Record<string, unknown>): string | null {
  if (raw.isolation !== undefined && !isValidIsolation(raw.isolation)) {
    return `isolation must be one of: ${ISOLATION_VALUES.join(", ")}`;
  }
  const urlErr = validateOptionalUrls(raw);
  if (urlErr) return urlErr;
  // Rejected rather than coerced or quietly dropped: a string cap like "50"
  // silently discarded would leave the dashboard showing the previous number.
  if (raw.budgetCapUsd !== undefined && raw.budgetCapUsd !== null && typeof raw.budgetCapUsd !== "number") {
    return "budgetCapUsd must be a number";
  }
  // A replay key is not set here: Administration › Apps issues it, once and
  // audited (contract/ops/v1); a body that carries one is refused, not ignored.
  if (raw.replayWebhookSecret !== undefined) {
    return "replayWebhookSecret is not accepted — issue the replay key in Administration › Apps";
  }
  return null;
}

function buildTenantInput(raw: Record<string, unknown>, tenantId: string, name: string): TenantUpsertInput {
  return {
    tenantId,
    name,
    isolation: raw.isolation as (typeof ISOLATION_VALUES)[number] | undefined,
    phoenixBaseUrl: (raw.phoenixBaseUrl as string | null | undefined) ?? undefined,
    budgetCapUsd: (raw.budgetCapUsd as number | null | undefined) ?? null,
    replayWebhookUrl: (raw.replayWebhookUrl as string | null | undefined) ?? null,
  };
}

function parseTenantBody(body: unknown): { ok: true; value: TenantUpsertInput } | { ok: false; error: string } {
  if (!body || typeof body !== "object") return { ok: false, error: "tenantId and name are required" };
  const raw = body as Record<string, unknown>;
  if (!raw.tenantId || !raw.name) return { ok: false, error: "tenantId and name are required" };
  if (typeof raw.tenantId !== "string") return { ok: false, error: "tenantId must be a string" };
  if (typeof raw.name !== "string") return { ok: false, error: "name must be a string" };
  const err = validateTenantFields(raw);
  if (err) return { ok: false, error: err };
  return { ok: true, value: buildTenantInput(raw, raw.tenantId, raw.name) };
}

export async function POST(request: Request) {
  const access = await currentAccess();
  if (!can(access, "ops.app_settings")) {
    return NextResponse.json({ error: "Operator or Administrator role required" }, { status: 403 });
  }

  // `.catch(() => null)` like every other body-reading route — malformed JSON
  // is the caller's 400, not this route's 500. It was the one route without it.
  const parsed = parseTenantBody(await request.json().catch(() => null));
  if (!parsed.ok) return NextResponse.json({ error: parsed.error }, { status: 400 });

  // TENANT SCOPE. Every other mutating route checks this — both DLQ actions,
  // both widget-token actions — and this one checked only the role. A scoped
  // operator can still edit its own tenants; creating a new one requires "*".
  if (!can(access, "ops.app_settings", parsed.value.tenantId)) {
    return NextResponse.json(
      { error: `forbidden: no access to tenant ${parsed.value.tenantId}` },
      { status: 403 },
    );
  }

  // Named fields, not the request body.
  await upsertTenant(parsed.value);
  await appendAuditEvent({
    eventType: "config_change",
    actorId: access.actor ?? "unknown",
    tenantId: parsed.value.tenantId,
    details: { action: "tenant_upsert", name: parsed.value.name, isolation: parsed.value.isolation ?? "shared" },
  });
  return NextResponse.json({ ok: true });
}
