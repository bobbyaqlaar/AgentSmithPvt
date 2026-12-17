// POST /api/compliance/:app/attest — a signed-in compliance officer signs one
// obligation. The actor is the session's, never the request's.

import { NextResponse } from "next/server";

import { can } from "@/lib/authz";
import { NotAttestable, signObligation } from "@/lib/compliance";
import { LIMITS } from "@/lib/complianceState";
import { currentAccess } from "@/lib/currentAccess";
import { getTenant } from "@/lib/tenants";

interface AttestInput {
  obligation: string;
  evidence: string;
  note: string;
}

function parseAttestBody(body: unknown): AttestInput | null {
  if (!body || typeof body !== "object") return null;
  const raw = body as { obligation?: unknown; evidence?: unknown; note?: unknown };
  if (typeof raw.obligation !== "string") return null;
  const evidence = typeof raw.evidence === "string" ? raw.evidence.trim() : "";
  const note = typeof raw.note === "string" ? raw.note.trim() : "";
  if (!evidence || evidence.length > LIMITS.evidence || note.length > LIMITS.note) return null;
  return { obligation: raw.obligation, evidence, note };
}

export async function POST(request: Request, props: { params: Promise<{ app: string }> }) {
  const params = await props.params;
  const access = await currentAccess();
  if (!can(access, "compliance.attest", params.app) || !access.actor) {
    return NextResponse.json({ error: "a compliance officer signs obligations" }, { status: 403 });
  }
  if (!(await getTenant(params.app))) return NextResponse.json({ error: "no such app" }, { status: 404 });
  const parsed = parseAttestBody(await request.json().catch(() => null));
  if (!parsed) {
    return NextResponse.json({ error: "an obligation and where the evidence is are both required" }, { status: 400 });
  }
  try {
    const record = await signObligation({ tenantId: params.app, actor: access.actor, ...parsed });
    return NextResponse.json(record);
  } catch (err) {
    if (err instanceof NotAttestable) return NextResponse.json({ error: err.message }, { status: 400 });
    throw err;
  }
}
