// POST /api/sync/history — ingestion endpoint for .agent-history.log entries.
//
// Nothing AgentSmith ships calls it any more (see DEPRECATED below). A sender
// already deployed posts MAJOR/CRITICAL entries with Authorization: Bearer
// $OPS_PORTAL_SYNC_TOKEN — one secret shared by every tenant (docs/DESIGN.md ›
// Structured Agent History Log, Federated Observability).
//
// Body shape:
//   { "tenantId": "acme", "entries": [...], "budgetCapUsd"?: number,
//     "replayWebhookUrl"?: ignored, "replayWebhookSecret"?: ignored }
//
// DEPRECATED with its sender, scripts/sync-portal-history.py (retired): a
// worker reports its settings by the Ops contract (/api/ops/ingest,
// contract/ops/v1). Kept, with the shared token, until an operator unsets
// OPS_PORTAL_SYNC_TOKEN; it no longer stores a replay secret.
//
// budgetCapUsd (docs/PRODUCT_ARCHIVE.md P2b) is optional — when
// the sender found gateway.budget_cap_usd in this
// tenant's .agenticframework/tenant.yaml, it's included on every sync call
// (not just the first) so the portal's displayed cap stays current if the
// tenant repo's tenant.yaml changes. This is a display value only — it
// does not enforce anything; the real enforcement is
// agentsmith/llm_gateway.py's own AGENT_MONTHLY_USD_CAP on the worker.
//
// replayWebhookUrl/replayWebhookSecret in a body are ignored: where a
// person's fix is sent, and the key it is signed with, are the app's own Ops
// settings and the portal's issued key (contract/ops/v1) — never something a
// caller holding the shared token can set for any tenant.

import { NextResponse } from "next/server";
import { requireBearer } from "@/lib/bearerAuth";
import { syncHistoryEntries, type SyncEntryInput } from "@/lib/issues";
import { upsertTenant, getTenant } from "@/lib/tenants";
import { portalSpan, withIdentity } from "@/lib/tracing";

interface SyncHistoryInput {
  tenantId: string;
  entries: SyncEntryInput[];
  budgetCapUsd: number | null;
}

function parseSyncBody(body: unknown): SyncHistoryInput | null {
  if (!body || typeof body !== "object") return null;
  const raw = body as { tenantId?: unknown; entries?: unknown; budgetCapUsd?: unknown };
  if (!raw.tenantId || typeof raw.tenantId !== "string" || !Array.isArray(raw.entries)) return null;
  const budgetCapUsd = typeof raw.budgetCapUsd === "number" && Number.isFinite(raw.budgetCapUsd) ? raw.budgetCapUsd : null;
  return { tenantId: raw.tenantId, entries: raw.entries as SyncEntryInput[], budgetCapUsd };
}

export async function POST(request: Request) {
  const denied = requireBearer(request, { envVar: "OPS_PORTAL_SYNC_TOKEN", purpose: "sync ingestion" });
  if (denied) return denied;

  const parsed = parseSyncBody(await request.json().catch(() => null));
  if (!parsed) {
    return NextResponse.json({ error: "tenantId and entries[] are required" }, { status: 400 });
  }
  const { tenantId, entries, budgetCapUsd } = parsed;

  // replayWebhookUrl and replayWebhookSecret are never stored from this
  // shared-token route (see header comment): pass null so only budgetCapUsd
  // updates when present.
  const existingTenant = await getTenant(tenantId);
  if (!existingTenant) {
    // Auto-register on first sync so a tenant doesn't need a separate
    // provisioning step before its CD pipeline can push history.
    await upsertTenant({ tenantId, name: tenantId, budgetCapUsd, replayWebhookUrl: null });
  } else if (budgetCapUsd !== null) {
    // upsertTenant's UPDATE sets name unconditionally (not COALESCE) — pass
    // the tenant's own current name back, not tenantId, or this would
    // silently clobber a real display name (e.g. "Acme") to the raw id on
    // every sync that happens to carry any of these optional fields.
    await upsertTenant({ tenantId, name: existingTenant.name, budgetCapUsd, replayWebhookUrl: null });
  }

  // Both counts, because they are different numbers: syncHistoryEntries
  // deduplicates by entryId before it writes, so received > written is a
  // tenant pushing the same entry twice in one batch — visible here and
  // nowhere else, since the upsert makes it harmless and silent.
  const written = await withIdentity({ tenantId }, () =>
    portalSpan(
      "portal.sync.history",
      { attributes: { "sync.entries_received": entries.length } },
      async (span) => {
        const count = await syncHistoryEntries(tenantId, entries);
        span.setAttribute("sync.entries_written", count);
        return count;
      },
    ),
  );
  return NextResponse.json({ ok: true, written });
}
