"use client";

import { useState } from "react";
import { Badge, toneForDlqReason } from "./ui/Badge";
import { Timestamp } from "./ui/Timestamp";
import type { DLQEntry } from "@/lib/dlq";

function jsonParseError(text: string): string | null {
  try {
    JSON.parse(text);
    return null;
  } catch (e) {
    return e instanceof Error ? e.message : "Invalid JSON";
  }
}

async function postReplay(taskId: string, text: string): Promise<string> {
  const payload = JSON.parse(text);
  const resp = await fetch(`/api/dlq/${taskId}/replay`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ payload }),
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error ?? `HTTP ${resp.status}`);
  return data.resumable
    ? "Sent — the app's receiver accepted the payload and can resume the parked workflow."
    : "Sent to the app's webhook, but this entry has no live workflow to resume (it's from a terminal dead-letter, not a parked one) — what happens next is up to the app's own receiver.";
}

function DlqOutcomeNotice({ taskId, outcome }: { taskId: string; outcome: "sent" | "discarded" }) {
  return (
    <div className="border border-black/10 dark:border-white/10 rounded-lg p-4 text-sm text-black/50 dark:text-white/50">
      {outcome === "discarded" ? (
        <>{taskId} — discarded.</>
      ) : (
        <>
          {taskId} — sent to the tenant&apos;s receiver. It stays <strong>pending</strong> here
          until that receiver confirms the replay, so it will reappear on refresh if it has not.
        </>
      )}
    </div>
  );
}

function DlqCardHeader({ entry }: { entry: DLQEntry }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <div className="flex items-center gap-2 text-xs font-mono text-black/50 dark:text-white/50">
        <span>{entry.taskId}</span>
        {entry.reason && <Badge tone={toneForDlqReason(entry.reason)}>{entry.reason}</Badge>}
        {entry.workflowId && (
          <span title="Resumable — this entry came from a live, still-parked workflow">▶ {entry.workflowId}</span>
        )}
      </div>
      <Timestamp value={entry.createdAt} className="text-xs text-black/40 dark:text-white/40" />
    </div>
  );
}

function DlqActionsBar({
  busy,
  canReplay,
  resumable,
  message,
  onReplay,
  onDiscard,
}: {
  busy: boolean;
  canReplay: boolean;
  resumable: boolean;
  message: { kind: "ok" | "error"; text: string } | null;
  onReplay: () => void;
  onDiscard: () => void;
}) {
  return (
    <div className="flex items-center gap-2">
      <button
        className="px-3 py-1.5 text-sm rounded-md bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50"
        disabled={busy || !canReplay}
        onClick={onReplay}
      >
        Replay{resumable ? " (resume workflow)" : ""}
      </button>
      <button
        className="px-3 py-1.5 text-sm rounded-md border border-black/10 dark:border-white/10 hover:bg-black/5 dark:hover:bg-white/5 disabled:opacity-50"
        disabled={busy}
        onClick={onDiscard}
      >
        Discard
      </button>
      {message && (
        <span className={message.kind === "error" ? "text-sm text-red-700 dark:text-red-400" : "text-sm text-green-700 dark:text-green-400"}>
          {message.text}
        </span>
      )}
    </div>
  );
}

// CRM example (docs/PRODUCT_ARCHIVE.md HITL/DLQ redesign): the agent
// hallucinated {"account_status": "active"} where the schema expects
// "status" — an operator edits the JSON below to {"status": "active"}
// and clicks Replay. If the entry has a workflowId/gateId (came from
// run_with_recoverable_step, not a terminal dead-letter), Replay resumes
// the SAME live, still-parked workflow instead of restarting anything.
export function DlqEntryCard({ entry }: { entry: DLQEntry }) {
  const [text, setText] = useState(() => JSON.stringify(entry.payload, null, 2));
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [outcome, setOutcome] = useState<"sent" | "discarded" | null>(null);
  const parseError = jsonParseError(text);

  async function replay() {
    setBusy(true);
    setMessage(null);
    try {
      setMessage({ kind: "ok", text: await postReplay(entry.taskId, text) });
      setOutcome("sent");
    } catch (e) {
      setMessage({ kind: "error", text: e instanceof Error ? e.message : "Replay failed" });
    } finally {
      setBusy(false);
    }
  }

  async function discard() {
    if (!window.confirm(`Discard ${entry.taskId}? It cannot be replayed afterwards.`)) return;
    setBusy(true);
    setMessage(null);
    try {
      await postDiscard(entry.taskId);
      setOutcome("discarded");
    } catch (e) {
      setMessage({ kind: "error", text: e instanceof Error ? e.message : "Discard failed" });
    } finally {
      setBusy(false);
    }
  }

  if (outcome) return <DlqOutcomeNotice taskId={entry.taskId} outcome={outcome} />;

  return (
    <div className="border border-black/10 dark:border-white/10 rounded-lg p-4 space-y-3">
      <DlqCardHeader entry={entry} />
      <p className="text-sm text-red-700 dark:text-red-400">{entry.error}</p>
      <textarea
        className="w-full font-mono text-xs rounded-md border border-black/10 dark:border-white/10 bg-black/[0.02] dark:bg-white/[0.03] p-2"
        rows={6}
        value={text}
        onChange={(e) => setText(e.target.value)}
        spellCheck={false}
      />
      {parseError && <p className="text-xs text-red-700 dark:text-red-400">{parseError}</p>}
      <DlqActionsBar
        busy={busy}
        canReplay={!parseError}
        resumable={Boolean(entry.workflowId)}
        message={message}
        onReplay={replay}
        onDiscard={discard}
      />
    </div>
  );
}

async function postDiscard(taskId: string): Promise<void> {
  const resp = await fetch(`/api/dlq/${taskId}/discard`, { method: "POST" });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error ?? `HTTP ${resp.status}`);
}
