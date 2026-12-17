// portal/lib/intakes.ts — an author's answers for a tenant not yet created,
// pulled by `agentsmith tenant init --from <id>`
// (.agent-rfc/designs/portal-intake-pull.md; wire format contract/intake/v1/).
//
// The portal never writes into a repository. It stores the record and hands
// out one token for it; the author's own machine fetches it, scaffolds, and
// only then marks it consumed — so the first commit is still made locally and
// still vouched by .agenticframework/scaffold.json.
//
// The token is the ingest token's shape (lib/ingestTokens.ts): random, shown
// once, only its SHA-256 kept. It opens exactly one intake, for 24 hours, once.
// And the same rule: the TOKEN decides which intake a request reads, never an
// id supplied beside it — the id in the URL is checked against it, and a
// mismatch is the same 404 as an id that does not exist.
//
// Everything here is pure or takes a database, never Next, so the database test
// drives the handlers end to end exactly as the routes do.

import { randomBytes } from "node:crypto";
import type { PoolClient } from "pg";

import { appendAuditEvent } from "./auditLog";
import type { AnyRole } from "./authz";
import { getPool, withTransaction } from "./db";
import { formatUtc } from "./formatTime";
import { bearerToken, hashToken } from "./ingestTokens";
import type { Isolation } from "./isolation";
import { portalSpan } from "./tracing";
import {
  ARCHITECTURE,
  parseIntakeInput,
  type IntakeInput,
  type IntakeRecord,
  type IntakeRfc,
} from "./intakeParse";
export { ARCHITECTURE, parseIntakeInput, type IntakeInput, type IntakeRecord, type IntakeRfc };

// The catalogue lives in lib/intakeCatalog.ts, which the browser can load; it is
// re-exported here so nothing that imported it from this module changes.
import {
  INTAKE_ARCHITECTURES,
  INTAKE_IDES,
  INTAKE_LIMITS,
  INTAKE_STACKS,
  type IntakeIde,
  type IntakeStack,
} from "./intakeCatalog";
export { INTAKE_ARCHITECTURES, INTAKE_IDES, INTAKE_LIMITS, INTAKE_STACKS, type IntakeIde, type IntakeStack };

/** A new intake token and the hash that is all the portal keeps of it. */
export function newIntakeToken(): { token: string; hash: string } {
  const token = `asx_${randomBytes(32).toString("base64url")}`;
  return { token, hash: hashToken(token) };
}

export interface IssuedIntake {
  intake_id: string;
  token: string;
  expires_at: string;
}

/**
 * The tenant id is already taken — a registered app, or an open intake. A 409.
 * `open` is set for an open intake, and `mine` says whether the caller issued it:
 * only then may they replace it, so only then does the form offer to.
 */
export class IntakeTakenError extends Error {
  // A plain field, not a constructor parameter property: the tests run under
  // Node's strip-only TypeScript, which does not support those.
  readonly open?: { intakeId: string; mine: boolean };

  constructor(message: string, open?: { intakeId: string; mine: boolean }) {
    super(message);
    this.open = open;
  }
}

async function handleOpenIntakeConflict(
  client: PoolClient,
  tenantId: string,
  actor: string,
  role: AnyRole,
  replace?: string,
): Promise<void> {
  const open = await client.query(
    `SELECT intake_id, created_by, expires_at FROM tenant_intakes
      WHERE tenant_id = $1 AND consumed_at IS NULL AND expires_at > now()
      ORDER BY intake_id LIMIT 1`,
    [tenantId],
  );
  if (!open.rowCount) return;
  const held = open.rows[0];
  const heldId = String(held.intake_id);
  const mine = held.created_by === actor;
  if (!(mine && replace === heldId)) {
    throw new IntakeTakenError(
      mine
        ? `you already started ${tenantId} as intake ${heldId}, open until ${formatUtc(held.expires_at)} — use it, or replace it if you no longer have its token`
        : `intake ${heldId} already names ${tenantId} until ${formatUtc(held.expires_at)} — use that one, or wait for it to expire`,
      { intakeId: heldId, mine },
    );
  }
  await client.query(`UPDATE tenant_intakes SET expires_at = now() WHERE intake_id = $1`, [held.intake_id]);
  await appendAuditEvent(
    {
      eventType: "config_change",
      actorId: actor,
      tenantId: null,
      details: { action: "intake_withdrawn", intake_id: heldId, tenant_id: tenantId, role },
    },
    client,
  );
}

/**
 * Stores an intake and returns its token — the only time the token exists
 * outside the caller. `role` is the one that authorised it (`roleFor`).
 */
export async function createIntake(
  input: IntakeInput,
  actor: string,
  role: AnyRole,
  replace?: string,
): Promise<IssuedIntake> {
  const { token, hash } = newIntakeToken();
  return withTransaction("intake_create", async (client) => {
    await client.query(`SELECT pg_advisory_xact_lock(hashtext($1))`, [`tenant_intake:${input.tenant_id}`]);
    const registered = await client.query(`SELECT 1 FROM tenants WHERE tenant_id = $1`, [input.tenant_id]);
    if (registered.rowCount) {
      throw new IntakeTakenError(
        `${input.tenant_id} is already a registered app — an intake starts a new tenant, and changing an existing one is not what it does`,
      );
    }
    await handleOpenIntakeConflict(client, input.tenant_id, actor, role, replace);
    const { rows } = await client.query(
      `INSERT INTO tenant_intakes (token_hash, tenant_id, stack, isolation, architecture, agentic, ides, rfc, created_by, expires_at)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, now() + make_interval(hours => $10))
       RETURNING intake_id, expires_at`,
      [hash, input.tenant_id, input.stack, input.isolation, input.architecture, input.agentic,
        JSON.stringify(input.ides), JSON.stringify(input.rfc), actor, INTAKE_LIMITS.ttlHours],
    );
    const intakeId = String(rows[0].intake_id);
    await appendAuditEvent(
      {
        eventType: "config_change",
        actorId: actor,
        tenantId: null,
        details: { action: "intake_issued", intake_id: intakeId, tenant_id: input.tenant_id, role },
      },
      client,
    );
    return { intake_id: intakeId, token, expires_at: new Date(rows[0].expires_at).toISOString() };
  });
}

interface IntakeRow {
  intake_id: string | number;
  tenant_id: string;
  stack: IntakeStack;
  isolation: Isolation;
  architecture: string | null;
  agentic: boolean;
  ides: IntakeIde[];
  rfc: IntakeRfc;
  created_by: string;
  expires_at: Date | string;
  consumed_at: Date | string | null;
  /** Judged by Postgres, never by this process's clock: the consume UPDATE
   *  compares against the database's now(), so the read must too, or clock
   *  skew lets an intake read as live and then fail to consume. */
  expired: boolean;
}

function toRecord(row: IntakeRow): IntakeRecord {
  return {
    schema_version: 1,
    intake_id: String(row.intake_id),
    tenant_id: row.tenant_id,
    stack: row.stack,
    isolation: row.isolation,
    architecture: row.architecture,
    agentic: row.agentic,
    ides: row.ides,
    rfc: row.rfc,
    expires_at: new Date(row.expires_at).toISOString(),
  };
}

export interface ScaffoldResult {
  status: number;
  body: Record<string, unknown>;
}

const iso = (value: Date | string) => new Date(value).toISOString();

/**
 * Why `row` cannot be used, or null if it can. `denied-vs-missing`: a used
 * intake and an expired one are different answers, because the fix differs —
 * one needs nothing, the other needs a new intake.
 */
function unusable(row: IntakeRow): ScaffoldResult | null {
  if (row.consumed_at !== null) {
    return {
      status: 410,
      body: { error: `intake ${row.intake_id} was already used at ${formatUtc(row.consumed_at)} — a tenant was scaffolded from it`, reason: "consumed" },
    };
  }
  if (row.expired) {
    return {
      status: 410,
      body: { error: `intake ${row.intake_id} expired at ${formatUtc(row.expires_at)} — ask for a new intake in the portal`, reason: "expired" },
    };
  }
  return null;
}

/** The token's intake, or the answer to give instead. */
async function resolve(authorization: string | null, id: string): Promise<{ row: IntakeRow } | ScaffoldResult> {
  const token = bearerToken(authorization);
  if (!token) return { status: 401, body: { error: "Authorization: Bearer <intake token> is required" } };
  const { rows } = await getPool().query(`SELECT *, expires_at <= now() AS expired FROM tenant_intakes WHERE token_hash = $1`, [hashToken(token)]);
  const row = rows[0] as IntakeRow | undefined;
  if (!row) return { status: 401, body: { error: "unknown intake token" } };
  // The token decided; the id only has to agree with it.
  if (String(row.intake_id) !== id) return { status: 404, body: { error: `no intake ${id} for this token` } };
  return { row };
}

/** GET /api/dev/scaffold/:id — the record, repeatable until consumed or expired. */
export async function handleScaffoldRead(authorization: string | null, id: string): Promise<ScaffoldResult> {
  return portalSpan("portal.dev.scaffold.read", { attributes: { "intake.id": id } }, async () => {
    const found = await resolve(authorization, id);
    if (!("row" in found)) return found;
    return unusable(found.row) ?? { status: 200, body: toRecord(found.row) as unknown as Record<string, unknown> };
  });
}

/**
 * POST /api/dev/scaffold/:id/consume — marks the intake used, once. Called by
 * the CLI only after the scaffold is written, so a scaffold that fails half-way
 * leaves the intake usable and the retry is the same command.
 */
export async function handleScaffoldConsume(authorization: string | null, id: string): Promise<ScaffoldResult> {
  return portalSpan("portal.dev.scaffold.consume", { attributes: { "intake.id": id } }, async () => {
    const found = await resolve(authorization, id);
    if (!("row" in found)) return found;

    return withTransaction("intake_consume", async (client) => {
      // The UPDATE's own conditions are the ONLY gate — no check on the row
      // read above, which could be stale by now. So two consumes racing each
      // other cannot both succeed, and a test of "used once" cannot pass on a
      // pre-check while the guard that matters under concurrency is missing.
      const { rows } = await client.query(
        `UPDATE tenant_intakes SET consumed_at = now()
          WHERE intake_id = $1 AND consumed_at IS NULL AND expires_at > now()
          RETURNING *`,
        [found.row.intake_id],
      );
      const row = rows[0] as IntakeRow | undefined;
      if (!row) {
        const { rows: now } = await client.query(
          `SELECT *, expires_at <= now() AS expired FROM tenant_intakes WHERE intake_id = $1`,
          [found.row.intake_id],
        );
        // The UPDATE refused, so by the same clock the row is used or expired;
        // the 409 is what a row that is neither would get, which the UPDATE's
        // conditions make unreachable.
        return unusable(now[0] as IntakeRow) ?? { status: 409, body: { error: "the intake changed while it was being consumed — retry" } };
      }
      // The actor is the author the token was issued to; the audit says the
      // token, not a login, is what authenticated this.
      await appendAuditEvent(
        {
          eventType: "tenant_created",
          actorId: row.created_by,
          tenantId: null,
          details: { action: "intake_consumed", intake_id: String(row.intake_id), tenant_id: row.tenant_id, authenticated_by: "intake_token" },
        },
        client,
      );
      return { status: 200, body: { intake_id: String(row.intake_id), consumed_at: iso(row.consumed_at!) } };
    });
  });
}
