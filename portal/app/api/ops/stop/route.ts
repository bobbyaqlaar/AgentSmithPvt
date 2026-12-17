// POST /api/ops/stop — stop or resume a run or a whole app.

import { NextResponse } from "next/server";

import { can } from "@/lib/authz";
import { currentAccess } from "@/lib/currentAccess";
import { HitlError, stopControl } from "@/lib/hitl";

interface StopInput {
  action: "stop" | "resume";
  scope: string;
  reason: string;
}

function parseStopBody(body: Record<string, unknown> | null): StopInput | null {
  if (!body || (body.action !== "stop" && body.action !== "resume")) return null;
  const reason = typeof body.reason === "string" ? body.reason.trim() : "";
  if (!reason || reason.length > 2000) return null;
  const scope = typeof body.scope === "string" && body.scope ? body.scope : "*";
  return { action: body.action, scope, reason };
}

export async function POST(request: Request) {
  const access = await currentAccess();
  const body = (await request.json().catch(() => null)) as Record<string, unknown> | null;
  const tenantId = typeof body?.tenantId === "string" ? body.tenantId : "";
  if (!can(access, "ops.stop", tenantId) || !access.actor) return NextResponse.json({ error: "an operator stops apps" }, { status: 403 });
  const parsed = parseStopBody(body);
  if (!parsed) return NextResponse.json({ error: "stop or resume, and a reason, are required" }, { status: 400 });
  try {
    await stopControl({ tenantId, ...parsed, actor: access.actor });
  } catch (err) {
    if (err instanceof HitlError) return NextResponse.json({ error: err.message }, { status: err.status });
    throw err;
  }
  return NextResponse.json({ ok: true });
}
