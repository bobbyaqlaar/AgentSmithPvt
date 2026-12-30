"""
agentsmith/llm_gateway.py — Production LLM gateway facade.

Centralised routing for all production agent LLM calls.
Replaces cost_router.py for production use.

Cohesive helpers live in sibling modules:
  - agentsmith/gateway_registry.py  — model registry loading, profiles, degrade_chain
  - agentsmith/gateway_budget.py    — BudgetStatus, BudgetExceededError, memory/Redis/Postgres backends
  - agentsmith/gateway_telemetry.py — OTel span/metric recording and Ops Portal run-status reporting
  - agentsmith/gateway_provider.py  — endpoint resolution, retry policy, HTTP/cloud invocation

Workers MUST NOT import cost_router.py directly.

See docs/DESIGN.md › LLM Gateway (Production) for full specification.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Optional

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic import Field as PydanticField

logger = logging.getLogger(__name__)

from agentsmith.config import resolve  # noqa: E402
from agentsmith.gateway_budget import (  # noqa: F401,E402
    _BUDGET_DDL,
    BudgetExceededError,
    BudgetStatus,
    _BudgetBackend,
    _current_period,
    _make_budget_backend,
    _MemoryBudgetBackend,
    _PostgresBudgetBackend,
    _RedisBudgetBackend,
)
from agentsmith.gateway_provider import (  # noqa: E402
    coerce_messages,
    extract_error_message,
    invoke_provider,
    is_retryable_provider_error,
    lookup_api_key,
    on_retry,
    resolve_endpoint,
    retry_reason,
    unset_key_envs,
)
from agentsmith.gateway_registry import (  # noqa: F401,E402
    _FRAMEWORK_MODELS_YAML,
    _active_profile_name,
    _load_yaml,
    _roles_from_doc,
    bound_role,
    degrade_chain,
    load_model_registry,
    timeout_s,
)
from agentsmith.gateway_telemetry import (  # noqa: F401,E402
    SpanCallInfo,
    _span_input_text,
    emit_call_metrics,
    record_guardrail_attributes,
    record_span_attributes,
    report_run_status,
    stamp_llm_span,
)
from agentsmith.moderation import (  # noqa: F401,E402 — re-export block, deliberately after the logger
    ModerationBlockedError,
    ModerationHookRequiredError,
    ModerationResult,
    apply_output_moderation,
    get_output_moderator,
    register_output_moderator,
    reset_output_moderator,
    resolve_mode as resolve_moderation_mode,
)

if TYPE_CHECKING:
    from agentsmith.ops_contract import RunStatus


@dataclass
class CompletionResult:
    """Result of a gateway-routed completion."""

    text: str
    model_used: str
    # None = the provider reported no usage. Not 0.
    input_tokens: Optional[int]
    output_tokens: Optional[int]
    cost_usd: float
    degrade_tier: Optional[str] = None
    ttft_ms: Optional[float] = None
    guardrail_counts: dict[str, int] = field(default_factory=dict)
    prompt_guard_reasons: list[str] = field(default_factory=list)
    ai_generated: bool = True
    provenance: Optional[dict] = field(default=None, compare=False)

    def __post_init__(self) -> None:
        if self.provenance is None:
            from agentsmith.compliance import ai_marking

            self.provenance = ai_marking(self.text or "", self.model_used)


CACHE_SCHEMA_VERSION = 1
LEGACY_ROW_VERSION = 0


class _CachedCompletion(BaseModel):
    """One idempotency row, as it is stored and as it is read back."""

    model_config = ConfigDict(extra="forbid")

    v: int = LEGACY_ROW_VERSION
    text: str
    model_used: str
    input_tokens: Optional[int]
    output_tokens: Optional[int]
    cost_usd: float
    degrade_tier: Optional[str] = None
    ttft_ms: Optional[float] = None
    guardrail_counts: dict[str, int] = PydanticField(default_factory=dict)
    prompt_guard_reasons: list[str] = PydanticField(default_factory=list)
    ai_generated: bool = True
    provenance: Optional[dict] = None

    @field_validator("v")
    @classmethod
    def _readable_here(cls, value: int) -> int:
        if value > CACHE_SCHEMA_VERSION:
            raise ValueError(
                f"row schema v{value} is newer than this build reads (v{CACHE_SCHEMA_VERSION}) — "
                "a newer deployment wrote it; treated as a miss rather than guessed at"
            )
        return value

    @classmethod
    def from_result(cls, result: "CompletionResult") -> "_CachedCompletion":
        """Declared fields only: private attributes cannot leak into the store."""
        return cls(
            v=CACHE_SCHEMA_VERSION,
            **{name: getattr(result, name) for name in cls.model_fields if name != "v"},
        )

    def to_result(self) -> "CompletionResult":
        return CompletionResult(
            **{name: value for name, value in self.model_dump().items() if name != "v"}
        )


@dataclass
class _Reservation:
    """In-flight budget and run-token reservation state for a single gateway call."""

    max_tokens: int
    estimated_cost_usd: float
    reserved: bool
    run_tokens: int = 0


@dataclass
class _AttemptOutcome:
    """Result of walking the degrade chain for a single complete() call."""

    text: Optional[str]
    in_tok: Optional[int]
    out_tok: Optional[int]
    cfg: dict
    model_id: str
    degrade_tier: Optional[str]
    tried: list[str]
    last_exc: Optional[Exception]


@dataclass
class _CallContext:
    """Shared context passed into completion finalization."""

    role: str
    model_id: str
    degrade_tier: Optional[str]
    workflow_id: Optional[str]
    run_id: str
    started_ns: int
    messages: list[dict]
    cfg: dict


class LLMGateway:
    """
    Production LLM gateway. Instantiate once per worker process.

    Usage:
        gateway = LLMGateway(tenant_id="acme")
        result = await gateway.complete(
            prompt=messages,
            model_hint="developer",
            workflow_id="wf-oil-0042",
            idempotency_key="sha256:...",
        )
    """

    _run_status_failure_logged = False

    def __init__(
        self, tenant_id: Optional[str] = None, budget_cap_usd: Optional[float] = None
    ) -> None:
        from agentsmith import token_limits
        from agentsmith.tenancy import resolve_tenant_id

        self.tenant_id = resolve_tenant_id(tenant_id)
        self.models = load_model_registry()
        token_limits.check_declared_caps(self.models)
        self.budget_cap_usd = resolve(
            "budget.monthly_usd_cap",
            explicit=budget_cap_usd,
            env_var="AGENT_MONTHLY_USD_CAP",
            default=150.0,
            cast=float,
        )
        self._budget = _make_budget_backend()
        self._idempotency = self._make_idempotency_store()

    @staticmethod
    def _make_idempotency_store() -> Any:
        try:
            from agentsmith.idempotency import IdempotencyStore

            return IdempotencyStore()
        except Exception as exc:
            logger.warning(
                "idempotency store unavailable, duplicate-call suppression disabled: %s",
                exc,
            )
            return None

    # ── Budget ────────────────────────────────────────────────────────────────

    def get_budget_status(self) -> BudgetStatus:
        """Return current budget status for this tenant."""
        spent = self._budget.get_spend(self.tenant_id)
        return BudgetStatus(
            tenant_id=self.tenant_id,
            spent_usd=spent,
            cap_usd=self.budget_cap_usd,
            period_start=f"{_current_period()}-01",
        )

    # ── Degrade ladder (§29) ─────────────────────────────────────────────────

    def _degrade_chain(self, model_hint: str) -> list[str]:
        """[model_hint, ...downgrade targets...] following models.yaml degrade_to links."""
        return degrade_chain(self.models, model_hint)

    @staticmethod
    def _is_free_tier(cfg: dict) -> bool:
        return (
            cfg.get("provider") == "ollama" or cfg.get("cost_per_input_token", 1) == 0
        )

    @staticmethod
    def _is_provider_exhausted(exc: Exception) -> bool:
        from agentsmith.provider_dispatch import is_provider_exhausted

        return is_provider_exhausted(exc)

    def _resolve_role(
        self, model_hint: str, budget: BudgetStatus
    ) -> tuple[str, Optional[str]]:
        """Walk the degrade ladder. Returns (role, degrade_tier); None at full strength."""
        if not budget.breached:
            return model_hint, None

        hint_cfg = self.models.get(model_hint, {})
        if self._is_free_tier(hint_cfg):
            return model_hint, None

        chain = self._degrade_chain(model_hint)
        if len(chain) < 2:
            raise BudgetExceededError(
                f"tenant={self.tenant_id} budget exhausted (${budget.spent_usd:.2f}/${budget.cap_usd:.2f}) "
                f"and no cheaper tier available below {model_hint!r}. Halting (alert tier)."
            )

        for candidate in chain[1:]:
            cfg = self.models.get(candidate)
            if not cfg:
                continue
            if self._is_free_tier(cfg):
                return candidate, "local"

        for candidate in chain[1:]:
            if self.models.get(candidate):
                return candidate, "downgrade"

        raise BudgetExceededError(
            f"tenant={self.tenant_id} budget exhausted (${budget.spent_usd:.2f}/${budget.cap_usd:.2f}) "
            f"and no configured tier below {model_hint!r}. Halting (alert tier)."
        )

    # ── Run status & span delegation ─────────────────────────────────────────

    def _report_run_status(
        self,
        run_id: str,
        status: RunStatus,
        workflow_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        error_summary: Optional[str] = None,
        **metrics: Any,
    ) -> None:
        def _flag() -> bool:
            was = LLMGateway._run_status_failure_logged
            LLMGateway._run_status_failure_logged = True
            return was

        report_run_status(
            self.tenant_id,
            run_id,
            status,
            workflow_id=workflow_id,
            trace_id=trace_id,
            error_summary=error_summary,
            input_tokens=metrics.get("input_tokens"),
            output_tokens=metrics.get("output_tokens"),
            cost_usd=metrics.get("cost_usd"),
            on_legacy_failure=_flag,
        )

    def _record_span_attributes(
        self,
        role: str,
        model_id: str,
        degrade_tier: Optional[str],
        workflow_id: Optional[str],
        cost_usd: float,
        ttft_ms: Optional[float] = None,
        **extra: Any,
    ) -> None:
        info = SpanCallInfo(
            tenant_id=self.tenant_id,
            role=role,
            model_id=model_id,
            degrade_tier=degrade_tier,
            workflow_id=workflow_id,
            cost_usd=cost_usd,
            ttft_ms=ttft_ms,
            input_tokens=extra.get("input_tokens"),
            output_tokens=extra.get("output_tokens"),
            cost_estimated=bool(extra.get("cost_estimated", False)),
            started_ns=extra.get("started_ns"),
            messages=extra.get("messages"),
            prompt_template_id=extra.get("prompt_template_id"),
            outcome=extra.get("outcome"),
            output_text=extra.get("output_text"),
        )
        record_span_attributes(info)

    def _emit_call_metrics(
        self,
        role: str,
        model_id: str,
        degrade_tier: Optional[str],
        cost_usd: float,
        **extra: Any,
    ) -> None:
        emit_call_metrics(
            SpanCallInfo(
                tenant_id=self.tenant_id,
                role=role,
                model_id=model_id,
                degrade_tier=degrade_tier,
                workflow_id=None,
                cost_usd=cost_usd,
                ttft_ms=extra.get("ttft_ms"),
                input_tokens=extra.get("input_tokens"),
                output_tokens=extra.get("output_tokens"),
                outcome=extra.get("outcome"),
            )
        )

    def _stamp_llm_span(
        self,
        span: Any,
        role: str,
        model_id: str,
        degrade_tier: Optional[str],
        workflow_id: Optional[str],
        **extra: Any,
    ) -> None:
        stamp_llm_span(
            span,
            SpanCallInfo(
                tenant_id=self.tenant_id,
                role=role,
                model_id=model_id,
                degrade_tier=degrade_tier,
                workflow_id=workflow_id,
                cost_usd=float(extra.get("cost_usd", 0.0)),
                ttft_ms=extra.get("ttft_ms"),
                input_tokens=extra.get("input_tokens"),
                output_tokens=extra.get("output_tokens"),
                cost_estimated=bool(extra.get("cost_estimated", False)),
                messages=extra.get("messages"),
                prompt_template_id=extra.get("prompt_template_id"),
                output_text=extra.get("output_text"),
            ),
        )

    # ── Shared call preparation & finalization ───────────────────────────────

    def _new_run_id(self, workflow_id: Optional[str]) -> str:
        return (
            f"{workflow_id}-{uuid.uuid4().hex[:8]}"
            if workflow_id
            else f"{self.tenant_id}-{uuid.uuid4().hex[:12]}"
        )

    def _select_role(
        self, model_hint: str
    ) -> tuple[BudgetStatus, str, Optional[str], dict]:
        budget = self.get_budget_status()
        role, degrade_tier = self._resolve_role(bound_role(self.models, model_hint), budget)
        cfg = self.models.get(role)
        if not cfg:
            raise ValueError(
                f"No model registered for role {role!r}. Check models.yaml."
            )
        return budget, role, degrade_tier, cfg

    def _prepare_prompt_and_guardrails(
        self, prompt: Any, *, record_span: bool
    ) -> tuple[list[dict], list[str], dict[str, int]]:
        messages = self._coerce_messages(prompt)

        from agentsmith.prompt_guard import (
            PromptGuardBlockedError,
            apply_prompt_guard,
            is_enforcing as prompt_guard_is_enforcing,
            resolve_mode as resolve_prompt_guard_mode,
        )

        pg_mode = resolve_prompt_guard_mode()
        pg_reasons: list[str] = []
        if pg_mode != "off":
            pg_result = apply_prompt_guard(messages)
            pg_reasons = list(pg_result.reasons)
            if pg_result.blocked:
                if prompt_guard_is_enforcing(pg_mode):
                    logger.warning(
                        "prompt_guard blocked tenant=%s mode=%s reasons=%s",
                        self.tenant_id,
                        pg_mode,
                        pg_result.reasons,
                    )
                    raise PromptGuardBlockedError(
                        f"prompt blocked: {', '.join(pg_result.reasons)}",
                        reasons=pg_result.reasons,
                    )
                logger.warning(
                    "prompt_guard flagged (not blocked) tenant=%s mode=%s reasons=%s "
                    "— call proceeding; findings on CompletionResult.prompt_guard_reasons",
                    self.tenant_id,
                    pg_mode,
                    pg_result.reasons,
                )

        from agentsmith.input_guardrail import resolve_mode, scrub_messages

        guardrail_mode = resolve_mode()
        messages, guardrail_counts = scrub_messages(messages, mode=guardrail_mode)
        if guardrail_counts:
            logger.info(
                "input_guardrail applied tenant=%s mode=%s counts=%s",
                self.tenant_id,
                guardrail_mode,
                guardrail_counts,
            )
        if record_span:
            record_guardrail_attributes(pg_mode, guardrail_mode, guardrail_counts)
        return messages, pg_reasons, guardrail_counts

    def _reserve_money(
        self,
        cfg: dict,
        model_hint: str,
        budget: BudgetStatus,
        max_tokens: int,
    ) -> _Reservation:
        estimated_cost_usd = max_tokens * (
            cfg.get("cost_per_input_token", 0) + cfg.get("cost_per_output_token", 0)
        )
        reserved = True
        if estimated_cost_usd and not self._is_free_tier(cfg):
            reserved = self._budget.try_reserve(
                self.tenant_id, estimated_cost_usd, self.budget_cap_usd
            )
            if not reserved:
                raise BudgetExceededError(
                    f"tenant={self.tenant_id} budget reservation of ${estimated_cost_usd:.4f} for "
                    f"model_hint={model_hint!r} would exceed cap (${budget.spent_usd:.2f}/${budget.cap_usd:.2f}). "
                    "Concurrent in-flight calls already reserved the remaining budget."
                )
        return _Reservation(
            max_tokens=max_tokens,
            estimated_cost_usd=estimated_cost_usd,
            reserved=reserved,
        )

    def _release_reservation(
        self, res: _Reservation, workflow_id: Optional[str]
    ) -> None:
        from agentsmith import token_limits

        if res.reserved and res.estimated_cost_usd:
            self._budget.add_spend(self.tenant_id, -res.estimated_cost_usd)
        token_limits.release_run(self._budget, self.tenant_id, workflow_id, res.run_tokens)

    def _moderate_and_record(
        self,
        ctx: _CallContext,
        text: str,
        cost_usd: float,
        *,
        in_tok: Optional[int],
        out_tok: Optional[int],
        cost_estimated: bool,
        ttft_ms: Optional[float] = None,
    ) -> None:
        # Caught rather than raised through so blocked calls that were already
        # charged still emit cost, tokens, and call counters before raising.
        blocked: Optional[Exception] = None
        try:
            self._compliance_output(ctx.messages, text, ctx.workflow_id, ctx.cfg)
            apply_output_moderation(text, raise_on_block=True)
        except (ModerationBlockedError, ModerationHookRequiredError) as exc:
            blocked = exc

        self._record_span_attributes(
            ctx.role,
            ctx.model_id,
            ctx.degrade_tier,
            ctx.workflow_id,
            cost_usd,
            ttft_ms=ttft_ms,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_estimated=cost_estimated,
            started_ns=ctx.started_ns,
            messages=ctx.messages,
            outcome="blocked" if blocked else None,
            output_text=None if blocked else text,
        )

        if blocked is not None:
            self._report_run_status(
                ctx.run_id,
                "failed",
                workflow_id=ctx.workflow_id,
                error_summary=str(blocked)[:500],
            )
            raise blocked

        self._report_run_status(
            ctx.run_id,
            "degraded" if ctx.degrade_tier else "success",
            workflow_id=ctx.workflow_id,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=cost_usd or None if ttft_ms is not None else cost_usd,
        )

    # ── Completion ────────────────────────────────────────────────────────────

    async def _stream_sse_response(
        self,
        cfg: dict,
        messages: list[dict],
        max_tokens: int,
        temperature: float,
        start: float,
    ) -> tuple[str, Optional[float]]:
        import httpx

        from agentsmith.provider_dispatch import build_request, parse_stream_delta

        provider = cfg.get("provider", "openai")
        model_id = cfg["id"]
        base_url, api_key = self._resolve_endpoint(cfg)
        path, headers, body = build_request(
            provider, model_id, messages, api_key, max_tokens, temperature
        )
        body = {**body, "stream": True}
        url = base_url.rstrip("/") + path

        ttft_ms: Optional[float] = None
        chunks: list[str] = []
        async with httpx.AsyncClient(timeout=timeout_s(cfg)) as client:
            async with client.stream("POST", url, json=body, headers=headers) as resp:
                if not resp.is_success:
                    await resp.aread()
                    err_msg = extract_error_message(resp)
                    raise RuntimeError(
                        f"LLM API error {resp.status_code} (model={model_id!r}): {err_msg}"
                    )
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line.removeprefix("data:").strip()
                    if not payload or payload == "[DONE]":
                        continue
                    content = parse_stream_delta(provider, json.loads(payload))
                    if not content:
                        continue
                    if ttft_ms is None:
                        ttft_ms = (time.perf_counter() - start) * 1000
                    chunks.append(content)
        return "".join(chunks), ttft_ms

    async def complete_stream(
        self,
        prompt: Any,
        model_hint: str = "developer",
        workflow_id: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.2,
        **kwargs: Any,
    ) -> CompletionResult:
        """Stream a completion and measure TTFT."""
        data_class, user_id = kwargs.pop("data_class", None), kwargs.pop("user_id", None)
        del kwargs

        from agentsmith import compliance, token_limits
        from agentsmith.provider_dispatch import supports_streaming

        compliance.require_running(self.tenant_id, workflow_id)
        budget, role, degrade_tier, cfg = self._select_role(model_hint)
        provider = cfg.get("provider", "openai")
        if not supports_streaming(provider):
            logger.info(
                "provider %r does not support streaming; falling back to complete() "
                "for tenant=%s role=%s (ttft_ms will be None)",
                provider,
                self.tenant_id,
                role,
            )
            return await self.complete(
                prompt,
                model_hint=model_hint,
                workflow_id=workflow_id,
                max_tokens=max_tokens,
                temperature=temperature,
                data_class=data_class,
                user_id=user_id,
            )

        model_id = cfg["id"]
        messages, pg_reasons, guardrail_counts = self._prepare_prompt_and_guardrails(
            prompt, record_span=False
        )
        max_tokens = token_limits.output_cap(cfg, max_tokens)
        token_limits.check_input(cfg, messages, role)

        res = self._reserve_money(cfg, model_hint, budget, max_tokens)
        try:
            res.run_tokens = token_limits.reserve_run(
                self._budget, self.tenant_id, workflow_id, messages, max_tokens
            )
            self._compliance_guard(cfg, workflow_id, data_class, user_id)
        except Exception:
            self._release_reservation(res, workflow_id)
            raise

        run_id = self._new_run_id(workflow_id)
        started_ns = time.time_ns()
        self._report_run_status(run_id, "running", workflow_id=workflow_id)
        start = time.perf_counter()
        try:
            text, ttft_ms = await self._stream_sse_response(
                cfg, messages, max_tokens, temperature, start
            )
        except Exception as exc:
            self._release_reservation(res, workflow_id)
            self._report_run_status(
                run_id, "failed", workflow_id=workflow_id, error_summary=str(exc)[:500]
            )
            if self._is_provider_exhausted(exc):
                logger.warning(
                    "streaming attempt exhausted for role=%r model=%r: %s — "
                    "falling back to complete()'s degrade chain (ttft_ms will be None)",
                    role,
                    model_id,
                    exc,
                )
                return await self.complete(
                    prompt,
                    model_hint=model_hint,
                    workflow_id=workflow_id,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    data_class=data_class,
                    user_id=user_id,
                )
            raise

        cost_usd = (
            res.estimated_cost_usd if (res.reserved and res.estimated_cost_usd) else 0.0
        )
        ctx = _CallContext(
            role=role,
            model_id=model_id,
            degrade_tier=degrade_tier,
            workflow_id=workflow_id,
            run_id=run_id,
            started_ns=started_ns,
            messages=messages,
            cfg=cfg,
        )
        self._moderate_and_record(
            ctx, text, cost_usd, in_tok=None, out_tok=None, cost_estimated=True, ttft_ms=ttft_ms
        )
        return CompletionResult(
            text=text,
            model_used=model_id,
            input_tokens=0,
            output_tokens=0,
            cost_usd=cost_usd,
            degrade_tier=degrade_tier,
            ttft_ms=ttft_ms,
            guardrail_counts=dict(guardrail_counts),
            prompt_guard_reasons=list(pg_reasons),
        )

    def _cached_completion(self, idempotency_key: str) -> Optional["CompletionResult"]:
        """A previous answer for this key, or None to go and get one."""
        from agentsmith.metrics import record_cache

        try:
            cached = self._idempotency.get(idempotency_key)
        except Exception as exc:
            logger.error(
                "idempotency lookup failed tenant=%s key=%s: %s",
                self.tenant_id,
                idempotency_key,
                exc,
            )
            return None

        if cached is None:
            record_cache(tenant_id=self.tenant_id, hit=False)
            logger.debug("idempotency cache miss tenant=%s key=%s", self.tenant_id, idempotency_key)
            return None

        try:
            row = _CachedCompletion.model_validate(cached)
        except Exception as exc:
            record_cache(tenant_id=self.tenant_id, hit=False)
            logger.warning(
                "idempotency row unreadable by this build, re-running the call "
                "tenant=%s key=%s: %s",
                self.tenant_id,
                idempotency_key,
                exc,
            )
            return None

        record_cache(tenant_id=self.tenant_id, hit=True)
        logger.info("idempotency cache hit tenant=%s key=%s", self.tenant_id, idempotency_key)
        result = row.to_result()
        apply_output_moderation(result.text, raise_on_block=True)
        return result

    def _cache_completion(self, idempotency_key: str, result: "CompletionResult") -> None:
        """Store the answer as a declared row."""
        try:
            self._idempotency.set(
                idempotency_key, _CachedCompletion.from_result(result).model_dump()
            )
        except Exception as exc:
            logger.error(
                "idempotency write failed tenant=%s key=%s: %s",
                self.tenant_id,
                idempotency_key,
                exc,
            )

    async def _attempt_degrade_chain(
        self,
        ctx: _CallContext,
        max_tokens: int,
        temperature: float,
        data_class: Optional[str],
        user_id: Optional[str],
    ) -> _AttemptOutcome:
        from agentsmith import token_limits

        tried: list[str] = []
        text: Optional[str] = None
        in_tok: Optional[int] = None
        out_tok: Optional[int] = None
        cfg = ctx.cfg
        model_id = ctx.model_id
        degrade_tier = ctx.degrade_tier
        last_exc: Optional[Exception] = None

        for attempt_role in self._degrade_chain(ctx.role):
            attempt_cfg = self.models.get(attempt_role)
            if not attempt_cfg:
                continue
            try:
                self._compliance_guard(attempt_cfg, ctx.workflow_id, data_class, user_id)
                token_limits.check_input(attempt_cfg, ctx.messages, attempt_role)
                text, in_tok, out_tok = await self._invoke(
                    attempt_cfg,
                    ctx.messages,
                    token_limits.output_cap(attempt_cfg, max_tokens),
                    temperature,
                )
                if attempt_role != ctx.role:
                    degrade_tier = (
                        "local" if self._is_free_tier(attempt_cfg) else "downgrade"
                    )
                    cfg = attempt_cfg
                    model_id = attempt_cfg["id"]
                    logger.warning(
                        "Degraded from %r to %r due to provider error: %s",
                        ctx.role,
                        attempt_role,
                        last_exc,
                    )
                last_exc = None
                break
            except Exception as exc:
                tried.append(attempt_role)
                last_exc = exc
                if self._is_provider_exhausted(exc):
                    logger.warning(
                        "Provider exhausted for role=%r model=%r: %s — trying next tier",
                        attempt_role,
                        attempt_cfg.get("id"),
                        exc,
                    )
                    continue
                break

        return _AttemptOutcome(
            text=text,
            in_tok=in_tok,
            out_tok=out_tok,
            cfg=cfg,
            model_id=model_id,
            degrade_tier=degrade_tier,
            tried=tried,
            last_exc=last_exc,
        )

    def _raise_attempt_failure(
        self,
        outcome: _AttemptOutcome,
        res: _Reservation,
        ctx: _CallContext,
    ) -> None:
        from agentsmith import token_limits
        from agentsmith.compliance import ComplianceRefused

        self._release_reservation(res, ctx.workflow_id)
        exc = outcome.last_exc
        if exc is not None:
            self._report_run_status(
                ctx.run_id, "failed", workflow_id=ctx.workflow_id, error_summary=str(exc)[:500]
            )
            if isinstance(
                exc,
                (ComplianceRefused, token_limits.ContextTooLargeError, token_limits.LimitUnreadableError),
            ):
                raise exc
            if outcome.tried:
                missing = self._unset_key_envs(outcome.tried)
                hint = (
                    f" No API key is set for: {', '.join(missing)} — an unset key "
                    "reads as an auth failure, which this gateway treats as tier exhaustion."
                    if missing
                    else ""
                )
                raise RuntimeError(
                    f"All model tiers exhausted (tried: {outcome.tried}). Last error: {exc}.{hint}"
                ) from exc
            raise exc

        raise RuntimeError(
            f"No configured model tier for role {ctx.role!r}: the degrade chain "
            f"{self._degrade_chain(ctx.role)} resolved to nothing in this "
            f"tenant's registry, so no provider was called. Check "
            f"models.yaml for a role entry, or a degrade_to pointing at a "
            f"role that does not exist."
        )

    def _reconcile_cost(
        self,
        outcome: _AttemptOutcome,
        res: _Reservation,
        workflow_id: Optional[str],
    ) -> tuple[float, bool]:
        from agentsmith import token_limits

        in_tok, out_tok = outcome.in_tok, outcome.out_tok
        usage_reported = in_tok is not None and out_tok is not None
        if usage_reported and in_tok is not None and out_tok is not None:
            cost_usd = in_tok * outcome.cfg.get(
                "cost_per_input_token", 0
            ) + out_tok * outcome.cfg.get("cost_per_output_token", 0)
        else:
            logger.warning(
                "provider %r returned no usage block for model=%r — billing the "
                "reserved estimate ($%.4f) rather than treating the call as free",
                outcome.cfg.get("provider"),
                outcome.model_id,
                res.estimated_cost_usd,
            )
            cost_usd = (
                res.estimated_cost_usd if (res.reserved and res.estimated_cost_usd) else 0.0
            )

        token_limits.settle_run(
            self._budget, self.tenant_id, workflow_id, res.run_tokens, in_tok, out_tok
        )
        if res.reserved and res.estimated_cost_usd:
            delta = cost_usd - res.estimated_cost_usd
            if delta:
                self._budget.add_spend(self.tenant_id, delta)
        elif cost_usd:
            self._budget.add_spend(self.tenant_id, cost_usd)
        return cost_usd, usage_reported

    async def complete(
        self,
        prompt: Any,
        model_hint: str = "developer",
        workflow_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.2,
        **kwargs: Any,
    ) -> CompletionResult:
        """Route a completion request with per-tenant budget enforcement."""
        data_class = kwargs.pop("data_class", None)
        user_id = kwargs.pop("user_id", None)

        from agentsmith import compliance, token_limits

        # Before the cache: a stopped app does not answer, even from memory.
        compliance.require_running(self.tenant_id, workflow_id)
        if idempotency_key and self._idempotency is not None:
            served = self._cached_completion(idempotency_key)
            if served is not None:
                return served

        budget, role, degrade_tier, cfg = self._select_role(model_hint)
        messages, pg_reasons, guardrail_counts = self._prepare_prompt_and_guardrails(
            prompt, record_span=True
        )
        max_tokens = token_limits.output_cap(cfg, max_tokens)
        token_limits.check_input(cfg, messages, role)

        res = self._reserve_money(cfg, model_hint, budget, max_tokens)
        try:
            res.run_tokens = token_limits.reserve_run(
                self._budget, self.tenant_id, workflow_id, messages, max_tokens
            )
        except Exception:
            if res.reserved and res.estimated_cost_usd:
                self._budget.add_spend(self.tenant_id, -res.estimated_cost_usd)
            raise

        ctx = _CallContext(
            role=role,
            model_id=cfg["id"],
            degrade_tier=degrade_tier,
            workflow_id=workflow_id,
            run_id=self._new_run_id(workflow_id),
            started_ns=time.time_ns(),
            messages=messages,
            cfg=cfg,
        )
        self._report_run_status(ctx.run_id, "running", workflow_id=workflow_id)

        outcome = await self._attempt_degrade_chain(
            ctx, max_tokens, temperature, data_class, user_id
        )
        if outcome.last_exc is not None or outcome.text is None:
            self._raise_attempt_failure(outcome, res, ctx)
            raise RuntimeError("unreachable: _raise_attempt_failure always raises")

        text = outcome.text
        cost_usd, usage_reported = self._reconcile_cost(outcome, res, workflow_id)
        ctx.cfg = outcome.cfg
        ctx.model_id = outcome.model_id
        ctx.degrade_tier = outcome.degrade_tier
        self._moderate_and_record(
            ctx,
            text,
            cost_usd,
            in_tok=outcome.in_tok,
            out_tok=outcome.out_tok,
            cost_estimated=not usage_reported,
        )

        result = CompletionResult(
            text=text,
            model_used=outcome.model_id,
            input_tokens=outcome.in_tok,
            output_tokens=outcome.out_tok,
            cost_usd=cost_usd,
            degrade_tier=outcome.degrade_tier,
            guardrail_counts=dict(guardrail_counts),
            prompt_guard_reasons=list(pg_reasons),
        )
        if idempotency_key and self._idempotency is not None:
            self._cache_completion(idempotency_key, result)
        return result

    # ── Provider helper delegation ───────────────────────────────────────────

    @staticmethod
    def _coerce_messages(prompt: Any) -> list[dict]:
        return coerce_messages(prompt)

    @staticmethod
    def _retry_reason(exc: BaseException) -> str:
        return retry_reason(exc)

    def _on_retry(self, model_id: str) -> Any:
        return on_retry(self.tenant_id, model_id)

    @staticmethod
    def _is_retryable_provider_error(exc: BaseException) -> bool:
        return is_retryable_provider_error(exc)

    def _unset_key_envs(self, roles: list[str]) -> list[str]:
        return unset_key_envs(self.models, roles)

    def _compliance_output(
        self, messages: list, text: str, workflow_id: Optional[str], cfg: dict
    ) -> None:
        from agentsmith import compliance

        if compliance.profile_active():
            compliance.guard_output(self.tenant_id, workflow_id, messages, text, cfg["id"])

    def _compliance_guard(
        self,
        cfg: dict,
        workflow_id: Optional[str],
        data_class: Optional[str],
        user_id: Optional[str] = None,
    ) -> None:
        from agentsmith import compliance

        if not compliance.profile_active():
            return
        try:
            base_url, _ = self._resolve_endpoint(cfg)
        except Exception:  # an endpoint nobody can name is outside any boundary
            base_url = ""
        compliance.guard_model_call(
            self.tenant_id, workflow_id, data_class, base_url, cfg["id"], user_id
        )

    @staticmethod
    def _resolve_endpoint(cfg: dict) -> tuple[str, str]:
        return resolve_endpoint(cfg)

    @staticmethod
    def _lookup_api_key(cfg: dict, default_env: str) -> str:
        return lookup_api_key(cfg, default_env)

    async def _invoke(
        self, cfg: dict, messages: list[dict], max_tokens: int, temperature: float
    ) -> tuple[str, Optional[int], Optional[int]]:
        return await invoke_provider(
            self.tenant_id,
            cfg,
            messages,
            max_tokens,
            temperature,
            resolve_endpoint_fn=self._resolve_endpoint,
        )
