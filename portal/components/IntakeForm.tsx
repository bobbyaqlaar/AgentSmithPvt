"use client";

// Start a tenant: collect an intake, then show its token once
// (.agent-rfc/designs/intake-form.md). Like AppForm, this only collects and says
// what the server said — lib/intakes.parseIntakeInput is the control. Like
// IngestTokenPanel, the token appears once, here, and is held in this
// component's state only: never the URL, never storage.

import { useState } from "react";

import { linesOf, type IntakeIde } from "@/lib/intakeCatalog";
import {
  IntakeIssuedPanel,
  IntakeOptionsFields,
  IntakeProblemAlert,
  IntakeRfcFields,
  IntakeTenantFields,
  PRIMARY,
  type IntakeProblem,
  type IntakeValues,
  type IssuedIntakeView,
} from "./IntakeFormFields";

const EMPTY: IntakeValues = {
  tenantId: "",
  stack: "python-fastapi",
  isolation: "shared",
  architecture: "",
  agentic: false,
  ides: [],
  objective: "",
  criteria: "",
  files: "",
};

type SubmitOutcome = { ok: true; issued: IssuedIntakeView } | { ok: false; problem: IntakeProblem };

function classifyIntakeError(status: number, data: { error?: string; open_intake?: { id: string; mine: boolean } }): IntakeProblem {
  if (status === 409) {
    return { kind: "taken", text: data.error ?? "That tenant id is taken.", open: data.open_intake };
  }
  if (status >= 500) {
    return { kind: "unreachable", text: `The portal failed (${status}) — nothing was created. ${data.error ?? ""}`.trim() };
  }
  return { kind: "refused", text: data.error ?? `The portal refused it (${status}).` };
}

async function submitIntake(values: IntakeValues, replace?: string): Promise<SubmitOutcome> {
  try {
    const resp = await fetch("/api/dev/intakes", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        tenant_id: values.tenantId.trim(),
        stack: values.stack,
        isolation: values.isolation,
        architecture: values.architecture || null,
        agentic: values.agentic,
        ides: values.ides,
        rfc: {
          objective: values.objective,
          acceptance_criteria: linesOf(values.criteria),
          files_to_modify: linesOf(values.files),
        },
        ...(replace ? { replace } : {}),
      }),
    });
    const data = await resp.json().catch(() => ({}));
    if (resp.status === 201) return { ok: true, issued: data as IssuedIntakeView };
    return { ok: false, problem: classifyIntakeError(resp.status, data) };
  } catch {
    return {
      ok: false,
      problem: {
        kind: "unreachable",
        text:
          "The portal could not be reached, so it is not known whether the intake was created. Try again — if it was, " +
          "the portal will say so and you can replace it.",
      },
    };
  }
}

export function IntakeForm() {
  const [values, setValues] = useState<IntakeValues>(EMPTY);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<IntakeProblem | null>(null);
  const [issued, setIssued] = useState<IssuedIntakeView | null>(null);
  const [copied, setCopied] = useState<"token" | "commands" | null>(null);

  const set =
    <K extends keyof IntakeValues>(key: K) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
      setValues((v) => ({ ...v, [key]: e.target.value }));

  const toggleIde = (ide: IntakeIde) =>
    setValues((v) => ({ ...v, ides: v.ides.includes(ide) ? v.ides.filter((i) => i !== ide) : [...v.ides, ide] }));

  async function send(replace?: string) {
    // `no-double-submit`: a second create would get 409 for the first one, and
    // could land after it and replace the panel showing the first one's token.
    if (busy) return;
    setBusy(true);
    setProblem(null);
    const outcome = await submitIntake(values, replace);
    if (outcome.ok) {
      setIssued(outcome.issued);
      setCopied(null);
    } else {
      setProblem(outcome.problem);
    }
    setBusy(false);
  }

  function startAnother() {
    setIssued(null);
    setValues(EMPTY);
    setProblem(null);
    setCopied(null);
  }

  const copy = (what: "token" | "commands", text: string) => {
    void navigator.clipboard.writeText(text).then(() => setCopied(what));
  };

  if (issued) {
    return <IntakeIssuedPanel issued={issued} tenant={values.tenantId.trim()} copied={copied} onCopy={copy} onReset={startAnother} />;
  }

  return (
    <form onSubmit={(e) => { e.preventDefault(); void send(); }} className="space-y-4 max-w-xl" aria-busy={busy}>
      <IntakeTenantFields values={values} set={set} />
      <IntakeOptionsFields
        values={values}
        set={set}
        onToggleAgentic={(checked) => setValues((v) => ({ ...v, agentic: checked }))}
        onToggleIde={toggleIde}
      />
      <IntakeRfcFields values={values} set={set} />
      <div className="space-y-3">
        <button type="submit" className={PRIMARY} disabled={busy}>
          {busy ? "Starting…" : "Start the tenant"}
        </button>
        {problem && <IntakeProblemAlert problem={problem} busy={busy} onReplace={(id) => void send(id)} />}
      </div>
    </form>
  );
}
