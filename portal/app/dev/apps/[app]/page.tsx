// /dev/apps/<app> — the app's commits as its CI gate judged them, newest
// first, filterable by verdict and author (portal phase 1).

import Link from "next/link";

import { PillarSummary, ShortSha, VerdictBadge } from "@/components/DevBits";
import { Timestamp } from "@/components/ui/Timestamp";
import { DEV_VERDICTS, type DevVerdict } from "@/lib/devIngest";
import { COMMIT_PAGE, listDevCommits } from "@/lib/devRead";
import { commitUrl, fileUrl } from "@/lib/devView";
import { getTenant } from "@/lib/tenants";
import { verdictLabel } from "@/components/ui/Badge";

export const dynamic = "force-dynamic";

function isVerdict(value: string | undefined): value is DevVerdict {
  return value !== undefined && (DEV_VERDICTS as readonly string[]).includes(value);
}

type Tenant = NonNullable<Awaited<ReturnType<typeof getTenant>>>;
type CommitItem = Awaited<ReturnType<typeof listDevCommits>>["commits"][number];

function signOffLabel(signedOff: boolean | null): string {
  if (signedOff === null) return "sign-off not judged";
  return signedOff ? "signed off" : "sign-off incomplete";
}

function CommitDesignRow({ tenant, base, commit }: { tenant: Tenant; base: string; commit: CommitItem }) {
  const { design } = commit;
  if (!design) return null;
  const externalUrl = design.path ? fileUrl(tenant, commit.sha, design.path) : null;
  return (
    <div className="text-sm flex flex-wrap items-center gap-x-3 gap-y-1">
      <span className="text-black/60 dark:text-white/60">Design</span>
      {design.resolved && design.path ? (
        <>
          <Link
            className="text-blue-700 dark:text-blue-400 hover:underline"
            href={`${base}/designs/${design.path.split("/").map(encodeURIComponent).join("/")}`}
          >
            {design.title ?? design.path}
          </Link>
          {externalUrl && (
            <a className="text-xs text-black/50 dark:text-white/50 hover:underline" rel="noreferrer" target="_blank" href={externalUrl}>
              file at this commit
            </a>
          )}
          <PillarSummary design={design} />
        </>
      ) : (
        <span className="text-amber-700 dark:text-amber-400">{design.ref} — {design.reason}</span>
      )}
    </div>
  );
}

function CommitReviewRow({ review }: { review: CommitItem["review"] }) {
  if (!review) return null;
  return (
    <div className="text-sm flex flex-wrap items-center gap-x-3 gap-y-1">
      <span className="text-black/60 dark:text-white/60">Review</span>
      {review.resolved ? (
        <>
          <span>
            {review.passes.length} pass{review.passes.length === 1 ? "" : "es"}
            {review.passes.length > 0 && ` (findings ${review.passes.map((p) => p.findings).join(" → ")})`}
          </span>
          <span>{signOffLabel(review.signedOff)}</span>
          {review.kgQuery && <code className="font-mono text-xs">{review.kgQuery}</code>}
        </>
      ) : (
        <span className="text-amber-700 dark:text-amber-400">{review.ref} — {review.reason}</span>
      )}
    </div>
  );
}

function CommitFindings({ errors, notes }: { errors: string[]; notes: string[] }) {
  if (errors.length === 0 && notes.length === 0) return null;
  return (
    <details className="text-sm">
      <summary className="cursor-pointer text-black/60 dark:text-white/60">
        {errors.length} error{errors.length === 1 ? "" : "s"}, {notes.length} note{notes.length === 1 ? "" : "s"}
      </summary>
      <ul className="mt-2 space-y-1 list-disc pl-5">
        {errors.map((e, i) => <li key={`e${i}`} className="text-red-700 dark:text-red-400 break-words">{e}</li>)}
        {notes.map((n, i) => <li key={`n${i}`} className="text-amber-700 dark:text-amber-400 break-words">{n}</li>)}
      </ul>
    </details>
  );
}

function DevCommitCard({ tenant, base, commit }: { tenant: Tenant; base: string; commit: CommitItem }) {
  return (
    <li className="border border-black/10 dark:border-white/10 rounded-lg p-4 space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <VerdictBadge verdict={commit.verdict} />
        <Link className="font-medium hover:underline" href={`${base}/commits/${commit.sha}`}>
          {commit.subject}
        </Link>
      </div>
      <div className="text-sm text-black/60 dark:text-white/60 flex flex-wrap gap-x-3 gap-y-1">
        <ShortSha sha={commit.sha} href={commitUrl(tenant, commit.sha)} />
        {commit.authorName && (
          <Link className="hover:underline" href={`${base}?author=${encodeURIComponent(commit.authorName)}`}>
            {commit.authorName}
          </Link>
        )}
        {commit.committedAt && <Timestamp value={commit.committedAt} />}
        {commit.verdict === "before_adoption" && <span>before this app adopted the gates — not checked</span>}
      </div>
      <CommitDesignRow tenant={tenant} base={base} commit={commit} />
      <CommitReviewRow review={commit.review} />
      <CommitFindings errors={commit.errors} notes={commit.notes} />
    </li>
  );
}

function VerdictFilterBar({ base, verdict, author }: { base: string; verdict?: DevVerdict; author?: string }) {
  const filterHref = (v?: string, keepAuthor = true) => {
    const q = new URLSearchParams();
    if (v) q.set("verdict", v);
    if (keepAuthor && author) q.set("author", author);
    const s = q.toString();
    return s ? `${base}?${s}` : base;
  };
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="text-black/60 dark:text-white/60">Show:</span>
      {[undefined, ...DEV_VERDICTS].map((v) => (
        <Link
          key={v ?? "all"}
          href={filterHref(v)}
          aria-current={v === verdict ? "page" : undefined}
          className={`px-2 py-0.5 rounded-md ${
            v === verdict ? "bg-black/[0.06] dark:bg-white/[0.1]" : "text-blue-700 dark:text-blue-400 hover:underline"
          }`}
        >
          {v ? verdictLabel(v) : "all"}
        </Link>
      ))}
      {author && (
        <span className="ml-2">
          by <strong>{author}</strong> ·{" "}
          <Link className="text-blue-700 dark:text-blue-400 hover:underline" href={filterHref(verdict, false)}>
            any author
          </Link>
        </span>
      )}
    </div>
  );
}

export default async function DevChangesPage(props: {
  params: Promise<{ app: string }>;
  searchParams: Promise<{ verdict?: string; author?: string }>;
}) {
  const [params, searchParams] = await Promise.all([props.params, props.searchParams]);
  // The layout has already refused a missing app or one the user may not see.
  const tenant = await getTenant(params.app);
  if (!tenant) return null;
  const verdict = isVerdict(searchParams.verdict) ? searchParams.verdict : undefined;
  const author = searchParams.author?.slice(0, 320) || undefined;
  const { commits, truncated } = await listDevCommits(tenant.tenantId, { verdict, author });
  const base = `/dev/apps/${tenant.tenantId}`;

  return (
    <div className="space-y-4">
      <VerdictFilterBar base={base} verdict={verdict} author={author} />
      {commits.length === 0 ? (
        <p className="text-black/60 dark:text-white/60">
          {verdict || author
            ? "No commits match this filter."
            : "No commits received for this app yet — its CI has not sent a gate result."}
        </p>
      ) : (
        <ol className="space-y-3">
          {commits.map((c) => <DevCommitCard key={c.sha} tenant={tenant} base={base} commit={c} />)}
        </ol>
      )}
      {truncated && (
        <p className="text-sm text-black/50 dark:text-white/50">
          Showing the newest {COMMIT_PAGE}. Filter by verdict or author to narrow it.
        </p>
      )}
    </div>
  );
}
