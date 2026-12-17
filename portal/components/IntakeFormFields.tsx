"use client";

import { Timestamp } from "@/components/ui/Timestamp";
import {
  INTAKE_ARCHITECTURES,
  INTAKE_IDES,
  INTAKE_LIMITS,
  INTAKE_STACKS,
  type IntakeIde,
  type IntakeStack,
} from "@/lib/intakeCatalog";

export const FIELD =
  "w-full text-sm rounded-md border border-black/10 dark:border-white/10 bg-black/[0.02] dark:bg-white/[0.03] px-2 py-1.5";
export const PRIMARY = "px-3 py-1.5 text-sm rounded-md bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50";
export const SECONDARY =
  "px-3 py-1.5 text-sm rounded-md border border-black/10 dark:border-white/10 hover:bg-black/5 dark:hover:bg-white/5 disabled:opacity-50";
export const DANGER = "px-3 py-1.5 text-sm rounded-md bg-red-600 text-white hover:bg-red-700 disabled:opacity-50";
const HINT = "text-xs text-black/60 dark:text-white/60";

export interface IntakeValues {
  tenantId: string;
  stack: IntakeStack;
  isolation: "shared" | "dedicated";
  architecture: string;
  agentic: boolean;
  ides: IntakeIde[];
  objective: string;
  criteria: string;
  files: string;
}

export interface IssuedIntakeView {
  intake_id: string;
  token: string;
  expires_at: string;
  command: string;
}

// Three different failures, rendered three different ways (`failure-is-not-a-result`).
export type IntakeProblem =
  | { kind: "refused"; text: string }
  | { kind: "taken"; text: string; open?: { id: string; mine: boolean } }
  | { kind: "unreachable"; text: string };

type FieldSetter = <K extends keyof IntakeValues>(
  key: K,
) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => void;

export function IntakeIssuedPanel({
  issued,
  tenant,
  copied,
  onCopy,
  onReset,
}: {
  issued: IssuedIntakeView;
  tenant: string;
  copied: "token" | "commands" | null;
  onCopy: (what: "token" | "commands", text: string) => void;
  onReset: () => void;
}) {
  const origin = window.location.origin;
  const commands = [
    `mkdir ${tenant} && cd ${tenant} && git init`,
    `export AGENTSMITH_PORTAL_URL=${origin}`,
    issued.command,
  ].join("\n");

  return (
    <div className="space-y-4 max-w-xl text-sm">
      <div className="border border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-950/30 rounded-lg p-3 space-y-2" role="status">
        <p className="font-medium">
          Intake {issued.intake_id} is ready. Copy its token now — it is not shown again.
        </p>
        <div className="flex items-center gap-2">
          <code className="font-mono text-xs break-all flex-1">{issued.token}</code>
          <button type="button" className={SECONDARY} onClick={() => onCopy("token", issued.token)} aria-label="Copy the intake token">
            {copied === "token" ? "Copied" : "Copy"}
          </button>
        </div>
        <p>
          It works once, for this tenant only, until <Timestamp value={issued.expires_at} />.
        </p>
      </div>

      <div className="space-y-2">
        <p className="font-medium">On your own machine, in a terminal:</p>
        <div className="flex items-start gap-2">
          <pre className="font-mono text-xs flex-1 overflow-x-auto rounded-md border border-black/10 dark:border-white/10 bg-black/[0.02] dark:bg-white/[0.03] p-2">
            {commands}
          </pre>
          <button type="button" className={SECONDARY} onClick={() => onCopy("commands", commands)} aria-label="Copy the commands">
            {copied === "commands" ? "Copied" : "Copy"}
          </button>
        </div>
        <p className={HINT}>
          The last command asks for the token: paste it there. Asked, it stays out of your shell history, which an
          <code> export</code> would not. It scaffolds the tenant, writes your RFC as its first, and prints the exact
          command for its first commit.
        </p>
      </div>

      <button type="button" className={SECONDARY} onClick={onReset}>
        Start another tenant
      </button>
    </div>
  );
}

export function IntakeTenantFields({ values, set }: { values: IntakeValues; set: FieldSetter }) {
  return (
    <>
      <div className="space-y-1">
        <label htmlFor="intake-tenant" className="block text-sm">Tenant id</label>
        <input
          id="intake-tenant"
          className={FIELD}
          value={values.tenantId}
          onChange={set("tenantId")}
          required
          pattern="[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
          aria-describedby="intake-tenant-hint"
          autoComplete="off"
        />
        <p id="intake-tenant-hint" className={HINT}>
          Lower-case letters, digits and dashes — the id the app will be registered under. It must not already be an app.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1">
          <label htmlFor="intake-stack" className="block text-sm">Stack</label>
          <select id="intake-stack" className={FIELD} value={values.stack} onChange={set("stack")}>
            {INTAKE_STACKS.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor="intake-architecture" className="block text-sm">Architecture</label>
          <select id="intake-architecture" className={FIELD} value={values.architecture} onChange={set("architecture")} aria-describedby="intake-architecture-hint">
            <option value="">Not decided yet</option>
            {INTAKE_ARCHITECTURES.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
          <p id="intake-architecture-hint" className={HINT}>
            The structure the scaffold lays out and the design records.
          </p>
        </div>
      </div>
    </>
  );
}

export function IntakeOptionsFields({
  values,
  set,
  onToggleAgentic,
  onToggleIde,
}: {
  values: IntakeValues;
  set: FieldSetter;
  onToggleAgentic: (checked: boolean) => void;
  onToggleIde: (ide: IntakeIde) => void;
}) {
  return (
    <>
      <fieldset className="space-y-1">
        <legend className="text-sm">Isolation</legend>
        <div className="flex gap-4 text-sm">
          {(["shared", "dedicated"] as const).map((iso) => (
            <label key={iso} className="flex items-center gap-1.5">
              <input type="radio" name="intake-isolation" value={iso} checked={values.isolation === iso} onChange={set("isolation")} />
              {iso === "shared" ? "Shared workers" : "Its own worker pool"}
            </label>
          ))}
        </div>
      </fieldset>

      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-0.5"
          checked={values.agentic}
          onChange={(e) => onToggleAgentic(e.target.checked)}
        />
        <span>
          Agentic — add the agent layer: agents, allowlisted tools, the model gateway, durable workflows and evals
        </span>
      </label>

      <fieldset className="space-y-1" aria-describedby="intake-ides-hint">
        <legend className="text-sm">IDEs</legend>
        <div className="flex gap-4 text-sm">
          {INTAKE_IDES.map((ide) => (
            <label key={ide} className="flex items-center gap-1.5">
              <input type="checkbox" checked={values.ides.includes(ide)} onChange={() => onToggleIde(ide)} />
              {ide === "claude" ? "Claude Code" : "Cursor"}
            </label>
          ))}
        </div>
        <p id="intake-ides-hint" className={HINT}>
          Which editors get a hook config. None ticked means every editor whose config can be written.
        </p>
      </fieldset>
    </>
  );
}

export function IntakeRfcFields({ values, set }: { values: IntakeValues; set: FieldSetter }) {
  return (
    <>
      <div className="space-y-1">
        <label htmlFor="intake-objective" className="block text-sm">
          Objective
        </label>
        <textarea
          id="intake-objective"
          className={FIELD}
          rows={3}
          value={values.objective}
          onChange={set("objective")}
          required
          maxLength={INTAKE_LIMITS.objective}
          aria-describedby="intake-objective-hint"
        />
        <p id="intake-objective-hint" className={HINT}>
          What the first change is for, in the words of whoever asked for it. It becomes the RFC an agent works from.
        </p>
      </div>

      <div className="space-y-1">
        <label htmlFor="intake-criteria" className="block text-sm">
          Acceptance criteria
        </label>
        <textarea
          id="intake-criteria"
          className={FIELD}
          rows={4}
          value={values.criteria}
          onChange={set("criteria")}
          required
          aria-describedby="intake-criteria-hint"
        />
        <p id="intake-criteria-hint" className={HINT}>
          One per line, up to {INTAKE_LIMITS.criteria} — what someone can check, not the code that produces it.
        </p>
      </div>

      <div className="space-y-1">
        <label htmlFor="intake-files" className="block text-sm">
          Files to modify <span className="text-black/50 dark:text-white/50">(optional)</span>
        </label>
        <textarea
          id="intake-files"
          className={FIELD}
          rows={3}
          value={values.files}
          onChange={set("files")}
          aria-describedby="intake-files-hint"
        />
        <p id="intake-files-hint" className={HINT}>
          One per line, if you know them yet.
        </p>
      </div>
    </>
  );
}

export function IntakeProblemAlert({
  problem,
  busy,
  onReplace,
}: {
  problem: IntakeProblem;
  busy: boolean;
  onReplace: (id: string) => void;
}) {
  const tone = problem.kind === "unreachable" ? "text-amber-700 dark:text-amber-400" : "text-red-700 dark:text-red-400";
  return (
    <div role="alert" className="text-sm space-y-2">
      <p className={tone}>{problem.text}</p>
      {problem.kind === "taken" && problem.open?.mine && (
        <button type="button" className={DANGER} disabled={busy} onClick={() => onReplace(problem.open!.id)}>
          {busy ? "Replacing…" : `Replace intake ${problem.open.id} — its token stops working`}
        </button>
      )}
    </div>
  );
}
