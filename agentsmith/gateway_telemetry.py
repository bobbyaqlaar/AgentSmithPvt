"""
agentsmith/gateway_telemetry.py — OpenTelemetry spans, call metrics, and Ops Portal run-status reporting.

Extracted from agentsmith/llm_gateway.py (Phase B, Slice 3c).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Optional, cast

logger = logging.getLogger("agentsmith.llm_gateway")

if TYPE_CHECKING:
    from agentsmith.ops_contract import RunStatus


@dataclass(frozen=True)
class SpanCallInfo:
    """Bundled call facts written to OTel spans and call metrics."""

    tenant_id: str
    role: str
    model_id: str
    degrade_tier: Optional[str]
    workflow_id: Optional[str]
    cost_usd: float
    ttft_ms: Optional[float] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_estimated: bool = False
    started_ns: Optional[int] = None
    messages: Any = None
    prompt_template_id: Optional[str] = None
    outcome: Optional[str] = None
    output_text: Optional[str] = None


def _extract_message_text(item: Any) -> Optional[tuple[str, str]]:
    if not isinstance(item, dict):
        return None
    role = str(item.get("role") or "").strip().lower()
    if role == "system":
        return None
    content = item.get("content")
    if isinstance(content, str) and content:
        return (role or "user", content)
    if isinstance(content, list):
        chunks = [
            str(block.get("text"))
            for block in content
            if isinstance(block, dict) and block.get("text")
        ]
        if chunks:
            return (role or "user", "\n".join(chunks))
    return None


def _span_input_text(messages: Any) -> Optional[str]:
    """Non-system message text for `input.value` on an LLM span.

    System messages are excluded by contract (`prompt.system.sha256` carries
    their digest so the system prompt itself never reaches a span).
    """
    if not messages:
        return None
    if isinstance(messages, str):
        return messages
    if not isinstance(messages, list):
        return None
    parts = [p for item in messages if (p := _extract_message_text(item)) is not None]
    if not parts:
        return None
    if len(parts) == 1:
        return parts[0][1]
    return "\n\n".join(f"[{role}] {text}" for role, text in parts)


def record_guardrail_attributes(
    pg_mode: str, guardrail_mode: str, guardrail_counts: dict[str, int]
) -> None:
    """Stamp prompt-guard and input-guardrail modes/counts onto the active span."""
    try:
        from opentelemetry import trace as _otel_trace

        span = _otel_trace.get_current_span()
        if span and span.is_recording():
            span.set_attribute("llm.gateway.prompt_guard.mode", pg_mode)
            span.set_attribute("llm.gateway.input_guardrail.mode", guardrail_mode)
            span.set_attribute(
                "llm.gateway.input_guardrail.redactions",
                sum(guardrail_counts.values()),
            )
            for kind, n in guardrail_counts.items():
                span.set_attribute(f"llm.gateway.input_guardrail.{kind}", n)
    except Exception:  # noqa: S110 -- fail-open: tracing must never break the LLM call
        pass


def emit_call_metrics(info: SpanCallInfo) -> None:
    """Counters and histograms emitted alongside the span."""
    from agentsmith.metrics import record_llm_call

    record_llm_call(
        tenant_id=info.tenant_id,
        model=info.model_id,
        role=info.role,
        outcome=info.outcome or ("degraded" if info.degrade_tier else "success"),
        ttft_ms=info.ttft_ms,
        input_tokens=info.input_tokens,
        output_tokens=info.output_tokens,
        cost_usd=info.cost_usd,
        degraded=bool(info.degrade_tier),
    )


def _stamp_usage_attributes(span: Any, info: SpanCallInfo) -> None:
    reported = info.input_tokens is not None and info.output_tokens is not None
    span.set_attribute("llm.usage.reported", reported)
    if info.input_tokens is not None and info.output_tokens is not None:
        in_tok = int(info.input_tokens)
        out_tok = int(info.output_tokens)
        span.set_attribute("llm.usage.input_tokens", in_tok)
        span.set_attribute("llm.usage.output_tokens", out_tok)
        span.set_attribute("gen_ai.usage.input_tokens", in_tok)
        span.set_attribute("gen_ai.usage.output_tokens", out_tok)
        span.set_attribute("llm.usage.total_tokens", in_tok + out_tok)


def _stamp_io_attributes(span: Any, info: SpanCallInfo) -> None:
    from agentsmith.trace_redactor import scrub_payload
    from agentsmith.tracing import _serialise_payload

    span_input = _span_input_text(info.messages)
    if span_input:
        payload_in = _serialise_payload(span_input)
        if payload_in:
            span.set_attribute("input.value", scrub_payload(payload_in))
    if info.output_text:
        payload_out = _serialise_payload(info.output_text)
        if payload_out:
            span.set_attribute("output.value", scrub_payload(payload_out))


def stamp_llm_span(span: Any, info: SpanCallInfo) -> None:
    """Write the gateway attribute set to whichever span the caller resolved."""
    try:
        from agentsmith.environment import get_environment
        from agentsmith.telemetry_contract import genai_provider

        span.set_attribute("tenant.id", info.tenant_id)
        span.set_attribute("environment", get_environment())
        span.set_attribute("llm.model_name", info.model_id)
        span.set_attribute("llm.gateway.tier", info.role)
        span.set_attribute("llm.gateway.cost_usd", info.cost_usd)
        span.set_attribute("gen_ai.operation.name", "chat")
        span.set_attribute("gen_ai.request.model", info.model_id)
        provider = genai_provider(info.model_id)
        if provider:
            span.set_attribute("gen_ai.provider.name", provider)
        span.set_attribute("llm.gateway.cost_estimated", info.cost_estimated)

        if info.messages is not None:
            from agentsmith.prompt_identity import prompt_attributes

            for key, value in prompt_attributes(
                info.messages, template_id=info.prompt_template_id
            ).items():
                span.set_attribute(key, value)

        _stamp_usage_attributes(span, info)

        if info.ttft_ms is not None:
            span.set_attribute("llm.gateway.ttft_ms", info.ttft_ms)
        if info.degrade_tier:
            span.set_attribute("llm.gateway.degrade_reason", info.degrade_tier)
        if info.workflow_id:
            span.set_attribute("workflow.id", info.workflow_id)

        _stamp_io_attributes(span, info)
    except Exception:  # noqa: S110 -- fail-open: an attribute write must never break the call
        pass


def record_span_attributes(info: SpanCallInfo) -> None:
    """Record gateway facts onto the active span, or onto a synthetic root span."""
    try:
        from opentelemetry import trace

        span = trace.get_current_span()
        if span is not None and span.is_recording():
            stamp_llm_span(span, info)
            emit_call_metrics(info)
            return

        if info.started_ns is None:
            return
        tracer = trace.get_tracer("agentsmith.runtime")
        span = tracer.start_span(f"llm.{info.role}", start_time=info.started_ns)
        try:
            span.set_attribute("llm.gateway.span_source", "gateway")
            stamp_llm_span(span, info)
            emit_call_metrics(info)
        finally:
            span.end()
    except Exception:  # noqa: S110 -- fail-open: tracing must never break the actual LLM call
        pass


_run_status_failure_logged = False


def report_run_status(
    tenant_id: str,
    run_id: str,
    status: RunStatus,
    *,
    workflow_id: Optional[str] = None,
    trace_id: Optional[str] = None,
    error_summary: Optional[str] = None,
    input_tokens: Optional[int] = None,
    output_tokens: Optional[int] = None,
    cost_usd: Optional[float] = None,
    on_legacy_failure: Optional[Any] = None,
) -> None:
    """Best-effort POST to the Ops Portal's run-status ingest endpoint."""
    global _run_status_failure_logged
    from agentsmith import ops_contract

    if ops_contract.configured():
        # The Ops contract (contract/ops/v1): this app's own Ops token decides
        # whose run it is; the message names no tenant.
        try:
            from agentsmith.environment import get_environment
            from agentsmith.tracing import current_trace_id, inject_context
            from agentsmith.version import app_commit, framework_version

            ops_contract.send(
                ops_contract.RunMessage(
                    run_id=run_id,
                    status=status,
                    workflow_id=workflow_id,
                    trace_id=trace_id or current_trace_id(),
                    error_summary=error_summary[: ops_contract.TEXT_LIMIT] if error_summary else None,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=cost_usd,
                    framework_version=framework_version(),
                    app_commit=app_commit(),
                    environment=cast(ops_contract.RunEnvironment, get_environment()),
                ),
                headers=inject_context({}),
            )
        except Exception as exc:  # fail-open: a malformed report never fails the call it reports on
            ops_contract._say_once("run-status-build", f"a run-status report could not be built: {exc}")
        return
    ops_portal_url = os.environ.get("OPS_PORTAL_URL")
    sync_token = os.environ.get("OPS_PORTAL_SYNC_TOKEN")
    if not ops_portal_url or not sync_token:
        return
    ops_contract._say_once(
        "legacy-run-status",
        "run status goes to the deprecated shared-token route — "
        f"issue this app an Ops token and set {ops_contract.TOKEN_ENV}",
    )
    try:
        import httpx

        from agentsmith import compliance
        from agentsmith.tracing import current_trace_id, inject_context
        from agentsmith.version import framework_version

        if not compliance.is_web_url(ops_portal_url):
            ops_contract._say_once(
                "legacy-scheme",
                f"OPS_PORTAL_URL {compliance.web_url_refusal(ops_portal_url)} "
                "— run status and the shared token were not sent",
            )
            return
        if not compliance.outbound_allowed(ops_portal_url):
            return
        httpx.post(
            f"{ops_portal_url.rstrip('/')}/api/runs/ingest",
            json={
                "tenantId": tenant_id,
                "runId": run_id,
                "workflowId": workflow_id,
                "status": status,
                "traceId": trace_id or current_trace_id(),
                "errorSummary": error_summary,
                "inputTokens": input_tokens,
                "outputTokens": output_tokens,
                "costUsd": cost_usd,
                "frameworkVersion": framework_version(),
            },
            headers=inject_context({"Authorization": f"Bearer {sync_token}"}),
            timeout=httpx.Timeout(connect=1.0, read=2.0, write=2.0, pool=1.0),
        )
    except Exception as exc:
        already_logged = (
            on_legacy_failure() if callable(on_legacy_failure) else _run_status_failure_logged
        )
        if not already_logged:
            _run_status_failure_logged = True
            logger.warning(
                "run-status reporting to the Ops Portal is failing (further "
                "occurrences at DEBUG) tenant=%s run_id=%s: %s",
                tenant_id,
                run_id,
                exc,
            )
        else:
            logger.debug(
                "run-status report failed tenant=%s run_id=%s: %s",
                tenant_id,
                run_id,
                exc,
            )
