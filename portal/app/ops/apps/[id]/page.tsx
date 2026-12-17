import Link from "next/link";
import { notFound } from "next/navigation";
import { getTenant } from "@/lib/tenants";
import { getTenantCost } from "@/lib/cost";
import { getUnresolvedIssues } from "@/lib/issues";
import { checkPhoenixHealth, getRecentTraceStats } from "@/lib/phoenix";
import { getSuggestedPromotions } from "@/lib/promotions";
import { StopControl } from "@/components/StopControl";
import {
  RecentRunsSection,
  SuggestedPromotionsSection,
  TenantCostSection,
  TenantPhoenixSummary,
  UnresolvedIssuesSection,
} from "@/components/TenantDetailSections";
import { can } from "@/lib/authz";
import { appStopState } from "@/lib/hitl";
import { listRecentRuns } from "@/lib/runStatus";
import { currentAccess } from "@/lib/currentAccess";
import { Badge } from "@/components/ui/Badge";
import { MetricCard } from "@/components/ui/Card";

export const dynamic = "force-dynamic";

function StopStatusBanner({ stop }: { stop: Awaited<ReturnType<typeof appStopState>> }) {
  return (
    <>
      {stop.stopped && (
        <p role="status" className="text-sm">
          <Badge tone="danger">Stopped</Badge> by {stop.actor}{stop.reason ? `: ${stop.reason}` : ""}
        </p>
      )}
      {stop.sent && (
        <p role="status" className="text-sm text-black/60 dark:text-white/60">
          {stop.sent.action === "stop" ? "Stop" : "Resume"} sent by {stop.sent.actor}; the app has not recorded it yet.
        </p>
      )}
    </>
  );
}

async function loadPhoenixData(phoenixUrl: string | null) {
  if (!phoenixUrl) return { phoenixUp: null, traceStats: null, suggestedPromotions: null };
  const [phoenixUp, traceStats, suggestedPromotions] = await Promise.all([
    checkPhoenixHealth(phoenixUrl),
    getRecentTraceStats(phoenixUrl, { sinceHours: 24 }),
    // null when no Phoenix endpoint is registered — NOT []: unmeasured, not clean.
    getSuggestedPromotions(phoenixUrl, { sinceHours: 24 }),
  ]);
  return { phoenixUp, traceStats, suggestedPromotions };
}

export default async function TenantDetailPage(props: { params: Promise<{ id: string }> }) {
  const params = await props.params;
  const access = await currentAccess();
  // Treat out-of-scope tenants identically to nonexistent ones — a 403 page
  // would itself leak "this tenant id exists" to a viewer who shouldn't see it.
  if (!can(access, "ops.read", params.id)) notFound();

  const tenant = await getTenant(params.id);
  if (!tenant) notFound();

  const [stop, recentRuns, cost, issues, phoenix] = await Promise.all([
    appStopState(tenant.tenantId),
    listRecentRuns(tenant.tenantId),
    getTenantCost(tenant.tenantId),
    getUnresolvedIssues(tenant.tenantId),
    loadPhoenixData(tenant.phoenixBaseUrl),
  ]);
  const showCompliance = can(access, "compliance.read", tenant.tenantId);

  return (
    <div className="space-y-8">
      <nav className="text-sm text-black/50 dark:text-white/50">
        <Link href="/ops" className="hover:text-black dark:hover:text-white">Apps</Link>
        <span className="mx-1.5">/</span>
        <span className="text-black/80 dark:text-white/80">{tenant.name}</span>
        {showCompliance && (
          <>
            <Link href={`/ops/apps/${encodeURIComponent(tenant.tenantId)}/compliance`} className="ml-4 text-blue-700 dark:text-blue-400 hover:underline">Compliance checklist</Link>
            <Link href={`/ops/apps/${encodeURIComponent(tenant.tenantId)}/decisions`} className="ml-4 text-blue-700 dark:text-blue-400 hover:underline">Decision trail</Link>
          </>
        )}
      </nav>

      <StopStatusBanner stop={stop} />
      {can(access, "ops.stop", tenant.tenantId) && <StopControl tenantId={tenant.tenantId} stopped={stop.stopped} />}

      <TenantPhoenixSummary tenant={tenant} phoenixUp={phoenix.phoenixUp} traceStats={phoenix.traceStats} />

      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <MetricCard label="Spend this month" value={cost.wired ? `$${cost.spentUsd.toFixed(2)}` : "—"} />
        <MetricCard label="Budget cap" value={cost.cap !== null ? `$${cost.cap.toFixed(2)}` : "—"} />
        <MetricCard label="Unresolved issues" value={issues.total} tone={issues.total > 0 ? "danger" : "success"} />
      </div>

      <RecentRunsSection tenantId={tenant.tenantId} runs={recentRuns} />
      <TenantCostSection cost={cost} />
      <UnresolvedIssuesSection issues={issues} />
      <SuggestedPromotionsSection phoenixBaseUrl={tenant.phoenixBaseUrl} promotions={phoenix.suggestedPromotions} />
    </div>
  );
}
