// portal/lib/intakeParse.ts — pure validation for tenant intake payloads
// (contract/intake/v1/record.schema.json), re-exported from lib/intakes.ts.

import { APP_ID, type Parsed } from "./apps";
import {
  INTAKE_ARCHITECTURES,
  INTAKE_IDES,
  INTAKE_LIMITS,
  INTAKE_STACKS,
  type IntakeIde,
  type IntakeStack,
} from "./intakeCatalog";
import { ISOLATION_VALUES, type Isolation } from "./isolation";

// A structural style's shape — the contract's pattern, pinned by test/intakes.test.ts.
export const ARCHITECTURE = /^[a-z][a-z-]{0,39}$/;
// Newline and tab are the only control characters a paragraph needs; the rest
// have no business in a Markdown file an agent will read.
const CONTROL = /[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g;

export interface IntakeRfc {
  objective: string;
  acceptance_criteria: string[];
  files_to_modify: string[];
}

export interface IntakeInput {
  tenant_id: string;
  stack: IntakeStack;
  isolation: Isolation;
  architecture: string | null;
  agentic: boolean;
  ides: IntakeIde[];
  rfc: IntakeRfc;
}

/** contract/intake/v1/record.schema.json — what the CLI receives. */
export interface IntakeRecord extends IntakeInput {
  schema_version: 1;
  intake_id: string;
  expires_at: string;
}

function text(value: unknown, max: number): string | null {
  if (typeof value !== "string") return null;
  const cleaned = value.replace(CONTROL, "").trim();
  return cleaned.length >= 1 && cleaned.length <= max ? cleaned : null;
}

function lines(value: unknown, min: number, max: number): string[] | null {
  if (value === undefined || value === null) return min === 0 ? [] : null;
  if (!Array.isArray(value) || value.length < min || value.length > max) return null;
  const out = value.map((v) => text(v, INTAKE_LIMITS.item));
  return out.every((v): v is string => v !== null) ? out : null;
}

function parseTenantAndStack(b: Record<string, unknown>): Parsed<{ tenantId: string; stack: IntakeStack; isolation: Isolation }> {
  const tenantId = typeof b.tenant_id === "string" ? b.tenant_id.trim() : "";
  if (!APP_ID.test(tenantId)) {
    return {
      ok: false,
      error: "tenant_id must be lower-case letters, digits and dashes, 1–63 characters, not starting or ending with a dash — the rule a portal app id follows, so the tenant can register",
    };
  }
  if (!(INTAKE_STACKS as readonly unknown[]).includes(b.stack)) {
    return { ok: false, error: `stack must be one of ${INTAKE_STACKS.join(", ")}` };
  }
  const isolation = b.isolation ?? "shared";
  if (!(ISOLATION_VALUES as readonly unknown[]).includes(isolation)) {
    return { ok: false, error: `isolation must be one of ${ISOLATION_VALUES.join(", ")}` };
  }
  return { ok: true, value: { tenantId, stack: b.stack as IntakeStack, isolation: isolation as Isolation } };
}

function parseArchitecture(raw: unknown): Parsed<string | null> {
  if (raw === undefined || raw === null || raw === "") return { ok: true, value: null };
  if (typeof raw === "string" && ARCHITECTURE.test(raw) && INTAKE_ARCHITECTURES.some((a) => a.id === raw)) {
    return { ok: true, value: raw };
  }
  return { ok: false, error: `architecture must be one of ${INTAKE_ARCHITECTURES.map((a) => a.id).join(", ")}, or omitted` };
}

function parseIdes(raw: unknown): Parsed<IntakeIde[]> {
  const ides = raw ?? [];
  if (Array.isArray(ides) && ides.every((i) => (INTAKE_IDES as readonly unknown[]).includes(i)) && new Set(ides).size === ides.length) {
    return { ok: true, value: ides as IntakeIde[] };
  }
  return {
    ok: false,
    error: `ides must list IDEs with a verified config schema, each once: ${INTAKE_IDES.join(", ")} — or be empty for all of them`,
  };
}

function parseRfc(raw: unknown): Parsed<IntakeRfc> {
  if (typeof raw !== "object" || raw === null) return { ok: false, error: "rfc is required: objective and acceptance_criteria" };
  const r = raw as Record<string, unknown>;
  const objective = text(r.objective, INTAKE_LIMITS.objective);
  if (objective === null) return { ok: false, error: `rfc.objective must be 1–${INTAKE_LIMITS.objective} characters` };
  const criteria = lines(r.acceptance_criteria, 1, INTAKE_LIMITS.criteria);
  if (criteria === null) {
    return { ok: false, error: `rfc.acceptance_criteria must be 1–${INTAKE_LIMITS.criteria} items of 1–${INTAKE_LIMITS.item} characters` };
  }
  const files = lines(r.files_to_modify, 0, INTAKE_LIMITS.files);
  if (files === null) {
    return { ok: false, error: `rfc.files_to_modify must be at most ${INTAKE_LIMITS.files} items of 1–${INTAKE_LIMITS.item} characters` };
  }
  return { ok: true, value: { objective, acceptance_criteria: criteria, files_to_modify: files } };
}

/** An author's intake, or why not. Pure, so the test runs what the route runs. */
export function parseIntakeInput(body: unknown): Parsed<IntakeInput> {
  if (typeof body !== "object" || body === null) return { ok: false, error: "the body must be a JSON object" };
  const b = body as Record<string, unknown>;
  const head = parseTenantAndStack(b);
  if (!head.ok) return head;
  const arch = parseArchitecture(b.architecture);
  if (!arch.ok) return arch;
  if (b.agentic !== undefined && typeof b.agentic !== "boolean") return { ok: false, error: "agentic must be true or false" };
  const ides = parseIdes(b.ides);
  if (!ides.ok) return ides;
  const rfc = parseRfc(b.rfc);
  if (!rfc.ok) return rfc;
  return {
    ok: true,
    value: {
      tenant_id: head.value.tenantId,
      stack: head.value.stack,
      isolation: head.value.isolation,
      architecture: arch.value,
      agentic: b.agentic === true,
      ides: ides.value,
      rfc: rfc.value,
    },
  };
}
