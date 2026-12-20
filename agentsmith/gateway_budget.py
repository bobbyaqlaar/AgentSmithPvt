"""
agentsmith/gateway_budget.py — Per-tenant budget tracking backends (memory, Redis, Postgres).

Extracted from agentsmith/llm_gateway.py (Phase B, Slice 3c).
"""

from __future__ import annotations

import os
import sys
import threading
import time
from dataclasses import dataclass


class BudgetExceededError(RuntimeError):
    """Raised when the degrade ladder is exhausted (halt + alert tier, §29)."""


def _current_period() -> str:
    """ "YYYY-MM" in UTC — pinned explicitly rather than via bare
    time.strftime("%Y-%m"), which uses the server's LOCAL timezone.
    portal/lib/cost.ts derives the same period via
    `new Date().toISOString().slice(0, 7)`, which is always UTC.
    """
    return time.strftime("%Y-%m", time.gmtime())


def _resolve_period() -> str:
    """Honor monkeypatches applied to `agentsmith.llm_gateway._current_period`."""
    gw = sys.modules.get("agentsmith.llm_gateway")
    fn = getattr(gw, "_current_period", None) if gw is not None else None
    return fn() if callable(fn) else _current_period()


@dataclass
class BudgetStatus:
    tenant_id: str
    spent_usd: float
    cap_usd: float
    period_start: str

    @property
    def remaining_usd(self) -> float:
        return max(0.0, self.cap_usd - self.spent_usd)

    @property
    def breached(self) -> bool:
        return self.spent_usd >= self.cap_usd


class _BudgetBackend:
    def get_spend(self, tenant_id: str) -> float:
        raise NotImplementedError

    def add_spend(self, tenant_id: str, amount_usd: float) -> float:
        raise NotImplementedError

    def try_reserve(self, tenant_id: str, amount_usd: float, cap_usd: float) -> bool:
        """Atomically add amount_usd to spend IF the result would not exceed
        cap_usd, in one indivisible operation. Returns True if reserved or
        False if it would have breached the cap (nothing was added).
        """
        raise NotImplementedError


class _MemoryBudgetBackend(_BudgetBackend):
    """Single-process budget tracking. Suitable for dev/CI; not for multi-worker prod fleets.

    Keyed by (tenant_id, period) like Redis and Postgres so the monthly cap resets
    at UTC month boundaries.
    """

    def __init__(self) -> None:
        self._spend: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _key(tenant_id: str) -> tuple[str, str]:
        return (tenant_id, _resolve_period())

    def get_spend(self, tenant_id: str) -> float:
        with self._lock:
            return self._spend.get(self._key(tenant_id), 0.0)

    def add_spend(self, tenant_id: str, amount_usd: float) -> float:
        with self._lock:
            key = self._key(tenant_id)
            self._spend[key] = self._spend.get(key, 0.0) + amount_usd
            return self._spend[key]

    def try_reserve(self, tenant_id: str, amount_usd: float, cap_usd: float) -> bool:
        with self._lock:
            key = self._key(tenant_id)
            current = self._spend.get(key, 0.0)
            if current + amount_usd > cap_usd:
                return False
            self._spend[key] = current + amount_usd
            return True


class _RedisBudgetBackend(_BudgetBackend):
    def __init__(self) -> None:
        import redis  # type: ignore

        self._client = redis.from_url(os.environ["REDIS_URL"])

    def _key(self, tenant_id: str) -> str:
        period = _resolve_period()
        return f"agenticframework:budget:{tenant_id}:{period}"

    def get_spend(self, tenant_id: str) -> float:
        val = self._client.get(self._key(tenant_id))
        return float(val) if val else 0.0

    def add_spend(self, tenant_id: str, amount_usd: float) -> float:
        key = self._key(tenant_id)
        new_total = self._client.incrbyfloat(key, amount_usd)
        self._client.expire(key, 40 * 86400)  # budgets are monthly; expire stale keys
        return float(new_total)

    def try_reserve(self, tenant_id: str, amount_usd: float, cap_usd: float) -> bool:
        # INCRBYFLOAT serializes on the key; compensating DECRBYFLOAT makes
        # the reserve-or-release atomic with respect to the cap.
        key = self._key(tenant_id)
        new_total = float(self._client.incrbyfloat(key, amount_usd))
        if new_total > cap_usd:
            self._client.incrbyfloat(key, -amount_usd)
            return False
        self._client.expire(key, 40 * 86400)
        return True


_BUDGET_DDL = """
    CREATE TABLE IF NOT EXISTS llm_gateway_budget (
        tenant_id TEXT NOT NULL,
        period TEXT NOT NULL,
        spent_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
        PRIMARY KEY (tenant_id, period)
    )
"""


class _PostgresBudgetBackend(_BudgetBackend):
    def __init__(self) -> None:
        self._dsn = os.environ["DATABASE_URL"]
        # Once per DSN per process so gateway construction avoids a DDL round-trip.
        from agentsmith.pg_pool import ensure_schema

        ensure_schema(self._dsn, _BUDGET_DDL, key="llm_gateway_budget")

    def _connect(self):
        from agentsmith.pg_pool import connect as pg_connect

        return pg_connect(self._dsn)

    def _period(self) -> str:
        return _resolve_period()

    def get_spend(self, tenant_id: str) -> float:
        conn = self._connect()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT spent_usd FROM llm_gateway_budget WHERE tenant_id = %s AND period = %s",
                    (tenant_id, self._period()),
                )
                row = cur.fetchone()
                return float(row[0]) if row else 0.0
        finally:
            conn.close()

    def add_spend(self, tenant_id: str, amount_usd: float) -> float:
        conn = self._connect()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO llm_gateway_budget (tenant_id, period, spent_usd)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (tenant_id, period)
                    DO UPDATE SET spent_usd = llm_gateway_budget.spent_usd + EXCLUDED.spent_usd
                    RETURNING spent_usd
                    """,
                    (tenant_id, self._period(), amount_usd),
                )
                new_total = cur.fetchone()[0]
                return float(new_total)
        finally:
            conn.close()

    def try_reserve(self, tenant_id: str, amount_usd: float, cap_usd: float) -> bool:
        # Single atomic UPDATE check evaluated under the row lock.
        conn = self._connect()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO llm_gateway_budget (tenant_id, period, spent_usd)
                    VALUES (%s, %s, 0)
                    ON CONFLICT (tenant_id, period) DO NOTHING
                    """,
                    (tenant_id, self._period()),
                )
                cur.execute(
                    """
                    UPDATE llm_gateway_budget
                    SET spent_usd = spent_usd + %s
                    WHERE tenant_id = %s AND period = %s AND spent_usd + %s <= %s
                    RETURNING spent_usd
                    """,
                    (amount_usd, tenant_id, self._period(), amount_usd, cap_usd),
                )
                row = cur.fetchone()
                return row is not None
        finally:
            conn.close()


def _make_budget_backend() -> _BudgetBackend:
    from agentsmith.environment import env_choice, warn_degraded_default

    backend = env_choice(
        "BUDGET_BACKEND", default="memory", allowed=("memory", "redis", "postgres")
    )
    if backend == "redis":
        return _RedisBudgetBackend()
    if backend == "postgres":
        return _PostgresBudgetBackend()

    # The spend cap is per-process on this backend, and it is the default.
    warn_degraded_default(
        "budget-backend-memory",
        "BUDGET_BACKEND is unset: the spend cap is tracked IN PROCESS. Every "
        "worker enforces its own copy of the cap, so a fleet of N workers can "
        "spend N times it. Set BUDGET_BACKEND=redis or =postgres for a shared "
        "ledger.",
    )
    return _MemoryBudgetBackend()
