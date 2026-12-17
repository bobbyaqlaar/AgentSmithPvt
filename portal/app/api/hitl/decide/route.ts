// POST /api/hitl/decide — a signed-in reviewer decides one gate. Who decided comes
// from the session, never from the request.

import { NextResponse } from "next/server";

import { can, roleFor } from "@/lib/authz";
import { currentAccess } from "@/lib/currentAccess";
import { decideGate, HitlError } from "@/lib/hitl";

interface DecisionInput {
  recordId: number;
  approved: boolean;
  rationale: string;
}

function parseDecisionBody(body: Record<string, unknown> | null): DecisionInput | null {
  if (!body || !Number.isSafeInteger(body.recordId) || typeof body.approved !== "boolean") return null;
  const rationale = typeof body.rationale === "string" ? body.rationale.trim() : "";
  if (!rationale || rationale.length > 4000) return null;
  return { recordId: body.recordId as number, approved: body.approved, rationale };
}

export async function POST(request: Request) {
  const access = await currentAccess();
  const body = (await request.json().catch(() => null)) as Record<string, unknown> | null;
  const tenantId = typeof body?.tenantId === "string" ? body.tenantId : "";
  if (!can(access, "ops.hitl", tenantId) || !access.actor) return NextResponse.json({ error: "a HITL reviewer decides gates" }, { status: 403 });
  const parsed = parseDecisionBody(body);
  if (!parsed) {
    return NextResponse.json({ error: "a gate, a decision and a reason are all required" }, { status: 400 });
  }
  try {
    await decideGate({ tenantId, ...parsed, actor: access.actor, role: roleFor(access, "ops.hitl", tenantId) ?? "hitl_reviewer" });
  } catch (err) {
    if (err instanceof HitlError) return NextResponse.json({ error: err.message }, { status: err.status });
    throw err;
  }
  return NextResponse.json({ ok: true });
}
