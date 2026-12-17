// /admin/apps/<id> — edit an app, and issue, rotate or revoke its machine credentials: the CI ingest token, the Ops token and the replay signing key
// (Administration › Apps; portal phase 1).

import { AppForm } from "@/components/AppForm";
import { Crumbs } from "@/components/DevBits";
import { IngestTokenPanel } from "@/components/IngestTokenPanel";
import { Timestamp } from "@/components/ui/Timestamp";
import { can } from "@/lib/authz";
import { currentAccess } from "@/lib/currentAccess";
import { ingestTokenStatus } from "@/lib/ingestTokens";
import { isSafeHttpUrl } from "@/lib/safeUrl";
import { getTenant, replayStatus } from "@/lib/tenants";

export const dynamic = "force-dynamic";

type TokenSummary = Awaited<ReturnType<typeof ingestTokenStatus>>[number];

function AdminEmptyNotice({ id, heading }: { id: string; heading: string }) {
  return (
    <div className="space-y-2">
      <Crumbs items={[{ href: "/admin/apps", text: "Apps" }, { text: id }]} />
      <h2 className="text-xl font-medium">{heading}</h2>
    </div>
  );
}

function TokenStatusText({ token, emptyText }: { token: TokenSummary; emptyText: string }) {
  if (token.active <= 0) return <>{emptyText}</>;
  return (
    <>
      One is issued{token.issuedAt && <> — <Timestamp value={token.issuedAt} /></>}
      {token.issuedBy && ` by ${token.issuedBy}`}.
    </>
  );
}

function githubSecretsUrl(repoProvider: string | null, repoUrl: string | null): string | null {
  if (repoProvider !== "github" || !repoUrl || !isSafeHttpUrl(repoUrl)) return null;
  return `${repoUrl.replace(/\/+$/, "").replace(/\.git$/, "")}/settings/secrets/actions`;
}

function CredentialsSections({
  appId,
  repoProvider,
  token,
  opsToken,
  replay,
  secretsUrl,
}: {
  appId: string;
  repoProvider: string | null;
  token: TokenSummary;
  opsToken: TokenSummary;
  replay: Awaited<ReturnType<typeof replayStatus>>;
  secretsUrl: string | null;
}) {
  return (
    <>
      <section className="space-y-3">
        <h3 className="font-medium">Ingest token</h3>
        <p className="text-sm text-black/60 dark:text-white/60">
          The app&apos;s CI sends its process gate&apos;s record to the Dev workspace with this token.{" "}
          <TokenStatusText token={token} emptyText="None is issued, so the app's CI cannot send." />
        </p>
        {repoProvider === "gitlab" && (
          <p className="text-sm text-amber-700 dark:text-amber-400">
            GitLab CI does not send gate records yet — a token has nothing to carry until it does.
          </p>
        )}
        <IngestTokenPanel appId={appId} active={token.active > 0} repoSecretsUrl={secretsUrl} />
      </section>

      <section className="space-y-3">
        <h3 className="font-medium">Ops token</h3>
        <p className="text-sm text-black/60 dark:text-white/60">
          The app&apos;s running workers report run status, dead letters and their settings with this token
          (the Ops contract). It is a different credential from the CI&apos;s.{" "}
          <TokenStatusText token={opsToken} emptyText="None is issued, so the app's workers cannot report." />
        </p>
        <IngestTokenPanel appId={appId} active={opsToken.active > 0} repoSecretsUrl={null} kind="ops" />
      </section>

      <section className="space-y-3">
        <h3 className="font-medium">Replay signing key</h3>
        <p className="text-sm text-black/60 dark:text-white/60">
          A person&apos;s fix to a dead letter is sent to the app&apos;s replay webhook, signed with this key.{" "}
          {replay.url ? <>The app declares its webhook at <code>{replay.url}</code>. </> : "The app has not declared a webhook. "}
          {replay.keyIssued ? "A key is issued." : "No key is issued, so nothing can be replayed."}
        </p>
        <IngestTokenPanel appId={appId} active={replay.keyIssued} repoSecretsUrl={null} kind="replay" />
      </section>
    </>
  );
}

export default async function AdminAppPage(props: { params: Promise<{ id: string }> }) {
  const params = await props.params;
  const app = await getTenant(params.id);
  if (!app) return <AdminEmptyNotice id={params.id} heading={`No app called ${params.id}`} />;
  if (!can(await currentAccess(), "admin.apps", app.tenantId)) {
    return <AdminEmptyNotice id={params.id} heading={`You do not have access to ${app.tenantId}`} />;
  }
  const [[token], [opsToken], replay] = await Promise.all([
    ingestTokenStatus([app.tenantId]),
    ingestTokenStatus([app.tenantId], "ops"),
    replayStatus(app.tenantId),
  ]);

  return (
    <div className="space-y-8">
      <div>
        <Crumbs items={[{ href: "/admin/apps", text: "Apps" }, { text: app.name }]} />
        <h2 className="text-xl font-medium">{app.name}</h2>
        <p className="text-sm text-black/50 dark:text-white/50">{app.tenantId}</p>
      </div>

      <section className="space-y-3">
        <h3 className="font-medium">App</h3>
        <AppForm
          mode="update"
          initial={{
            id: app.tenantId,
            name: app.name,
            repoUrl: app.repoUrl ?? "",
            repoProvider: app.repoProvider ?? "github",
            defaultBranch: app.defaultBranch ?? "",
          }}
        />
      </section>

      <CredentialsSections
        appId={app.tenantId}
        repoProvider={app.repoProvider}
        token={token}
        opsToken={opsToken}
        replay={replay}
        secretsUrl={githubSecretsUrl(app.repoProvider, app.repoUrl)}
      />
    </div>
  );
}
