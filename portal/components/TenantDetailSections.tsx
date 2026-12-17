import Link from "next/link";

import { CostChart } from "@/components/CostChart";
import { Badge, toneForLevel, toneForRunStatus } from "@/components/ui/Badge";
import { Timestamp } from "@/components/ui/Timestamp";
import { isTruncated } from "@/lib/cappedList";
import type { getTenantCost } from "@/lib/cost";
import type { getUnresolvedIssues } from "@/lib/issues";
import { tenantTraceUrl, type getRecentTraceStats } from "@/lib/phoenix";
import type { PromotionScan } from "@/lib/promotions";
import type { listRecentRuns } from "@/lib/runStatus";
import { isSafeHttpUrl } from "@/lib/safeUrl";
import type { getTenant } from "@/lib/tenants";
import { explainAbsent } from "@/lib/wireContract";

type Tenant = NonNullable<Awaited<ReturnType<typeof getTenant>>>;

type TenantCost = Awaited<ReturnType<typeof getTenantCost>>;
type UnresolvedIssues = Awaited<ReturnType<typeof getUnresolvedIssues>>;
type TraceStats = Awaited<ReturnType<typeof getRecentTraceStats>>;
type RecentRun = Awaited<ReturnType<typeof listRecentRuns>>[number];

export function TenantPhoenixSummary({
  tenant,
  phoenixUp,
  traceStats,
}: {
  tenant: Tenant;
  phoenixUp: boolean | null;
  traceStats: TraceStats;
}) {
  return (
    <div>
      <h2 className="text-xl font-medium">
        {tenant.name} <span className="text-black/40 dark:text-white/40">({tenant.tenantId})</span>
      </h2>
      <p className="text-black/60 dark:text-white/60 text-sm mt-1">Isolation: {tenant.isolation}</p>
      {tenant.phoenixBaseUrl ? (
        <p className="text-sm mt-1">
          Phoenix:{" "}
          {isSafeHttpUrl(tenant.phoenixBaseUrl) ? (
            <a className="text-blue-700 dark:text-blue-400 hover:underline" href={tenantTraceUrl(tenant.phoenixBaseUrl, { environment: "production" })}>
              {tenant.phoenixBaseUrl}
            </a>
          ) : (
            <span className="font-mono text-black/60 dark:text-white/60">{tenant.phoenixBaseUrl}</span>
          )}{" "}
          {phoenixUp === false && <Badge tone="danger">unreachable</Badge>}
          {phoenixUp === true && <Badge tone="success">reachable</Badge>}
        </p>
      ) : (
        <p className="text-sm text-black/40 dark:text-white/40 mt-1">No Phoenix endpoint registered for this app.</p>
      )}
      {traceStats !== null && (
        <p className="text-sm mt-1 text-black/60 dark:text-white/60">
          Last 24h: {traceStats.traceCount} trace(s) in project{" "}
          <code className="text-black/80 dark:text-white/80">{traceStats.projectName}</code>
          {traceStats.errorRate !== null && (
            <>
              {" "}— error rate{" "}
              <Badge tone={traceStats.errorRate > 0.05 ? "danger" : "success"}>
                {(traceStats.errorRate * 100).toFixed(1)}%
              </Badge>
            </>
          )}
          {traceStats.projectCount > 1 && (
            <span className="ml-2 text-amber-700 dark:text-amber-400">
              — this Phoenix has {traceStats.projectCount} projects; only the first is counted
            </span>
          )}
        </p>
      )}
    </div>
  );
}

function RecentRunRow({ tenantId, run }: { tenantId: string; run: RecentRun }) {
  return (
    <tr className="border-t border-black/10 dark:border-white/10">
      <td className="py-1 pr-4"><Badge tone={toneForRunStatus(run.status)}>{run.status}</Badge></td>
      <td className="py-1 pr-4">
        {run.environment ? (
          <Badge tone={run.environment === "production" ? "neutral" : "warning"}>{run.environment}</Badge>
        ) : (
          <span className="text-black/50 dark:text-white/50">
            {explainAbsent(run.frameworkVersion, "environment") ?? "not reported"}
          </span>
        )}
      </td>
      <td className="py-1 pr-4"><Timestamp value={run.startedAt} /></td>
      <td className="py-1 pr-4 font-mono text-xs break-all">{run.workflowId ?? "—"}</td>
      <td className="py-1 pr-4 font-mono text-xs">
        {run.inputTokens === null || run.outputTokens === null ? (
          <span className="text-black/50 dark:text-white/50">not reported</span>
        ) : (
          `${run.inputTokens} / ${run.outputTokens}`
        )}
      </td>
      <td className="py-1 pr-4">
        {run.appCommit ? (
          <Link className="font-mono text-xs text-blue-700 dark:text-blue-400 hover:underline" href={`/dev/apps/${tenantId}/commits/${run.appCommit}`}>
            {run.appCommit.slice(0, 10)}
          </Link>
        ) : (
          <span className="text-black/50 dark:text-white/50">not reported</span>
        )}
      </td>
    </tr>
  );
}

export function RecentRunsSection({ tenantId, runs }: { tenantId: string; runs: RecentRun[] }) {
  return (
    <section>
      <h3 className="text-lg font-medium mb-1">Recent runs</h3>
      <p className="text-sm text-black/60 dark:text-white/60 mb-3">
        Each links to the commit it was built from, and through it to the design and approvals.
      </p>
      {runs.length === 0 ? (
        <p className="text-black/60 dark:text-white/60">No runs reported yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="text-black/60 dark:text-white/60">
                <th className="py-1 pr-4 font-medium">Status</th>
                <th className="py-1 pr-4 font-medium">Environment</th>
                <th className="py-1 pr-4 font-medium">Started</th>
                <th className="py-1 pr-4 font-medium">Workflow</th>
                <th className="py-1 pr-4 font-medium">Tokens in / out</th>
                <th className="py-1 pr-4 font-medium">Commit</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => <RecentRunRow key={run.runId} tenantId={tenantId} run={run} />)}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function TenantCostSection({ cost }: { cost: TenantCost }) {
  return (
    <section>
      <h3 className="text-lg font-medium mb-3">
        {cost.wired ? `Cost — last ${cost.history.length} month(s)` : "Cost"}
      </h3>
      {cost.wired ? (
        <CostChart history={cost.history} />
      ) : (
        <p className="text-amber-700 dark:text-amber-400 text-sm">
          Not wired — no gateway has recorded a call against this database yet. This is
          unmeasured, not zero.
        </p>
      )}
    </section>
  );
}

export function UnresolvedIssuesSection({ issues }: { issues: UnresolvedIssues }) {
  return (
    <section>
      <h3 className="text-lg font-medium mb-3">
        Unresolved MAJOR / CRITICAL issues
        {isTruncated(issues) && (
          <span className="ml-2 text-sm font-normal text-black/50 dark:text-white/50">
            showing the {issues.limit} most recent of {issues.total}
          </span>
        )}
      </h3>
      {issues.total === 0 ? (
        <p className="text-black/60 dark:text-white/60">None — clean.</p>
      ) : (
        <ul className="space-y-2">
          {issues.entries.map((i) => (
            <li key={i.entryId} className="border border-black/10 dark:border-white/10 rounded-lg p-3 text-sm">
              <Badge tone={toneForLevel(i.level)}>{i.level}</Badge>
              <span className="ml-2">{i.event}</span>{" "}
              <span className="text-black/40 dark:text-white/40">
                — <Timestamp value={i.timestamp} />
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function SuggestedPromotionsSection({
  phoenixBaseUrl,
  promotions,
}: {
  phoenixBaseUrl: string | null;
  promotions: PromotionScan | null;
}) {
  return (
    <section>
      <h3 className="text-lg font-medium mb-3">Suggested promotions (shadow eval)</h3>
      {promotions === null ? (
        <p className="text-black/60 dark:text-white/60">
          {phoenixBaseUrl
            ? "Could not read shadow-eval results from Phoenix — this list is unavailable, not empty."
            : "No Phoenix endpoint registered for this app, so nothing has been read — this list is unavailable, not empty."}
        </p>
      ) : promotions.failures.length === 0 ? (
        <p className="text-black/60 dark:text-white/60">
          No shadow-eval failures among the {promotions.spansScanned} span(s) read
          from the last 24h
          {promotions.truncated
            ? " — and this window holds more than one page, so this is a sample, not the window."
            : " — nothing suggested."}
        </p>
      ) : (
        <ul className="space-y-2">
          {promotions.truncated && (
            <li className="text-sm text-amber-700 dark:text-amber-400">
              More spans exist in this window than were read — these failures come from the
              most recent {promotions.spansScanned}.
            </li>
          )}
          {promotions.failures.map((p) => (
            <li key={p.spanId} className="border border-black/10 dark:border-white/10 rounded-lg p-3 text-sm space-y-1">
              <div>
                <Badge tone="danger">score {p.score.toFixed(2)}</Badge>{" "}
                {p.environment === null ? (
                  <Badge tone="neutral">environment not recorded</Badge>
                ) : (
                  <Badge tone={p.environment === "production" ? "neutral" : "warning"}>{p.environment}</Badge>
                )}
                <span className="ml-2 text-black/40 dark:text-white/40 font-mono text-xs">{p.spanId}</span>
              </div>
              {p.inputValue && <p className="text-black/70 dark:text-white/70">Input: {p.inputValue}</p>}
              {p.outputValue && <p className="text-black/70 dark:text-white/70">Output: {p.outputValue}</p>}
              {p.explanation && <p className="text-black/50 dark:text-white/50 italic">{p.explanation}</p>}
              <p className="text-black/40 dark:text-white/40 text-xs">
                Review in Phoenix, then run <code>agentsmith promote</code> to add to the golden dataset — never auto-promoted.
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
