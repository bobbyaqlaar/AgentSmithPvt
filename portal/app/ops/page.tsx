import Link from "next/link";
import { listTenants } from "@/lib/tenants";
import { getAllTenantsCurrentSpend } from "@/lib/cost";
import { getUnresolvedCountByTenant } from "@/lib/issues";
import { getDLQStatus } from "@/lib/dlq";
import { getFrameworkVersionByTenant } from "@/lib/runStatus";
import { FIRST_VERSIONED_RELEASE, versionBreakdown } from "@/lib/wireContract";
import { appsWith } from "@/lib/authz";
import { currentAccess } from "@/lib/currentAccess";
import { MetricCard } from "@/components/ui/Card";
import { Badge, toneForRunStatus } from "@/components/ui/Badge";

export const dynamic = "force-dynamic";

type TenantRow = Awaited<ReturnType<typeof listTenants>>[number];
type SpendSummary = Awaited<ReturnType<typeof getAllTenantsCurrentSpend>>;
type DlqSummary = Awaited<ReturnType<typeof getDLQStatus>>;

function FrameworkVersionCell({ versions, tenantId }: { versions: Map<string, string | null>; tenantId: string }) {
  if (!versions.has(tenantId)) {
    return <span className="text-black/40 dark:text-white/40" title="no runs reported yet">—</span>;
  }
  const version = versions.get(tenantId);
  if (version === null) {
    return <span title={`reported no version, so older than ${FIRST_VERSIONED_RELEASE}`}>{`< ${FIRST_VERSIONED_RELEASE}`}</span>;
  }
  return <>{version}</>;
}

function OpsAppsTable({
  tenants,
  frameworkVersions,
  spend,
  issues,
  dlq,
}: {
  tenants: TenantRow[];
  frameworkVersions: Map<string, string | null>;
  spend: SpendSummary;
  issues: Record<string, number>;
  dlq: DlqSummary;
}) {
  return (
    <div className="border border-black/10 dark:border-white/10 rounded-lg overflow-hidden">
      <table className="w-full text-left text-sm">
        <thead className="bg-black/[0.03] dark:bg-white/[0.05] text-black/60 dark:text-white/60">
          <tr>
            <th className="py-2.5 px-4 font-medium">App</th>
            <th className="py-2.5 px-4 font-medium">Isolation</th>
            <th className="py-2.5 px-4 font-medium">AgentSmith</th>
            <th className="py-2.5 px-4 font-medium">Spend (this month)</th>
            <th className="py-2.5 px-4 font-medium">Unresolved issues</th>
            <th className="py-2.5 px-4 font-medium">DLQ pending</th>
          </tr>
        </thead>
        <tbody>
          {tenants.map((t) => (
            <tr key={t.tenantId} className="border-t border-black/10 dark:border-white/10">
              <td className="py-2.5 px-4">
                <Link className="text-blue-700 dark:text-blue-400 hover:underline" href={`/ops/apps/${t.tenantId}`}>
                  {t.name}
                </Link>
                <span className="ml-2 text-black/40 dark:text-white/40">({t.tenantId})</span>
              </td>
              <td className="py-2.5 px-4 text-black/70 dark:text-white/70">{t.isolation}</td>
              <td className="py-2.5 px-4 text-black/70 dark:text-white/70">
                <FrameworkVersionCell versions={frameworkVersions} tenantId={t.tenantId} />
              </td>
              <td className="py-2.5 px-4">
                {spend.wired ? `$${(spend.byTenant[t.tenantId] ?? 0).toFixed(2)}` : "—"}
              </td>
              <td className="py-2.5 px-4">
                {issues[t.tenantId] ? (
                  <Badge tone="danger">{issues[t.tenantId]}</Badge>
                ) : (
                  <Badge tone={toneForRunStatus("success")}>0</Badge>
                )}
              </td>
              <td className="py-2.5 px-4 text-black/70 dark:text-white/70">
                {dlq.wired ? dlq.pendingByTenant[t.tenantId] ?? 0 : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function OpsFleetMetrics({
  tenants,
  spend,
  issues,
  dlq,
  frameworkVersions,
}: {
  tenants: TenantRow[];
  spend: SpendSummary;
  issues: Record<string, number>;
  dlq: DlqSummary;
  frameworkVersions: Map<string, string | null>;
}) {
  const totalSpend = spend.wired ? tenants.reduce((sum, t) => sum + (spend.byTenant[t.tenantId] ?? 0), 0) : null;
  const totalIssues = tenants.reduce((sum, t) => sum + (issues[t.tenantId] ?? 0), 0);
  const totalDlq = dlq.wired ? tenants.reduce((sum, t) => sum + (dlq.pendingByTenant[t.tenantId] ?? 0), 0) : null;
  const versions = versionBreakdown(
    tenants.filter((t) => frameworkVersions.has(t.tenantId)).map((t) => frameworkVersions.get(t.tenantId) ?? null),
  );
  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      <MetricCard label="Spend this month" value={totalSpend === null ? "—" : `$${totalSpend.toFixed(2)}`} />
      <MetricCard label="Unresolved issues" value={totalIssues} tone={totalIssues > 0 ? "danger" : "success"} />
      <MetricCard label="DLQ pending" value={totalDlq ?? "—"} tone={totalDlq ? "warning" : "default"} />
      <MetricCard label="Apps" value={tenants.length} />
      <MetricCard label="AgentSmith versions in the fleet" value={versions.length === 0 ? "—" : versions.length} tone={versions.length > 1 ? "warning" : "default"} />
    </div>
  );
}

export default async function OpsAppsPage() {
  const access = await currentAccess();
  const [allTenants, spend, issues, dlq, frameworkVersions] = await Promise.all([
    listTenants(),
    getAllTenantsCurrentSpend(),
    getUnresolvedCountByTenant(),
    getDLQStatus(),
    getFrameworkVersionByTenant(),
  ]);
  const visibleIds = new Set(appsWith(access, "ops.read", allTenants.map((t) => t.tenantId)));
  const tenants = allTenants.filter((t) => visibleIds.has(t.tenantId));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-medium">Apps</h2>
        <div className="flex flex-col items-end gap-0.5 text-sm text-amber-700 dark:text-amber-400">
          {!dlq.wired && <span>DLQ not wired — no worker has constructed a DeadLetterQueue against this database yet</span>}
          {!spend.wired && <span>Spend not wired — no gateway has recorded a call against this database yet</span>}
        </div>
      </div>

      <OpsFleetMetrics tenants={tenants} spend={spend} issues={issues} dlq={dlq} frameworkVersions={frameworkVersions} />

      {tenants.length === 0 ? (
        <p className="text-black/60 dark:text-white/60">
          No apps registered yet. They&apos;ll appear automatically the first time an app&apos;s CD pipeline calls{" "}
          <code className="text-black/80 dark:text-white/80">POST /api/sync/history</code>.
        </p>
      ) : (
        <OpsAppsTable tenants={tenants} frameworkVersions={frameworkVersions} spend={spend} issues={issues} dlq={dlq} />
      )}
    </div>
  );
}
