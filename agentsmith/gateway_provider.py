"""
agentsmith/gateway_provider.py — Provider endpoint resolution, retry policy, and invocation.

Extracted from agentsmith/llm_gateway.py (Phase B, Slice 3c).
"""

from __future__ import annotations

import os
from typing import Any, Callable, Optional

from agentsmith.gateway_registry import timeout_s

_PROVIDER_DEFAULT_URLS: dict[str, str] = {
    "anthropic": "https://api.anthropic.com",
    "groq": "https://api.groq.com/openai/v1",
    "xai": "https://api.x.ai/v1",
    "google_ai": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openrouter": "https://openrouter.ai/api/v1",
}
_OPENAI_DEFAULT_URL = "https://api.openai.com/v1"


def coerce_messages(prompt: Any) -> list[dict]:
    if isinstance(prompt, str):
        return [{"role": "user", "content": prompt}]
    if isinstance(prompt, list):
        return prompt
    raise TypeError(f"prompt must be str or list[dict], got {type(prompt)}")


def retry_reason(exc: BaseException) -> str:
    """Coarse class for the retry metric dimension (never free text)."""
    text = str(exc).lower()
    if "429" in text or "rate limit" in text:
        return "rate_limit"
    if "timeout" in text or "timed out" in text:
        return "timeout"
    if any(code in text for code in ("500", "502", "503", "504")):
        return "server_error"
    return "transient"


def is_retryable_provider_error(exc: BaseException) -> bool:
    """Transient-only: connection/timeout issues, 429 (rate limit), and 5xx."""
    import httpx

    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or status >= 500
    return False


def on_retry(tenant_id: str, model_id: str) -> Callable[[Any], None]:
    """A tenacity `before_sleep` hook that records retries on spans and metrics."""

    def _hook(retry_state: Any) -> None:
        exc = retry_state.outcome.exception() if retry_state.outcome else None
        reason = retry_reason(exc) if exc else "unknown"
        try:
            from opentelemetry import trace

            span = trace.get_current_span()
            if span is not None and span.is_recording():
                span.add_event(
                    "llm.retry",
                    {
                        "attempt": retry_state.attempt_number,
                        "reason": reason,
                        "sleep_s": float(getattr(retry_state, "idle_for", 0.0) or 0.0),
                        "error": str(exc)[:400] if exc else "",
                        "llm.model_name": model_id,
                    },
                )
        except Exception:  # noqa: S110 -- fail-open: telemetry never breaks a retry
            pass
        try:
            from agentsmith.metrics import record_retry

            record_retry(
                tenant_id=tenant_id,
                model=model_id,
                attempt=retry_state.attempt_number,
                reason=reason,
            )
        except Exception:  # noqa: S110 -- fail-open: a failure in retry logging must not abort the retry
            pass

    return _hook


def lookup_api_key(cfg: dict, default_env: str) -> str:
    """Resolve a model's API key, honoring a per-role `api_key_env` override."""
    custom_env = cfg.get("api_key_env")
    if custom_env and custom_env != default_env:
        value = os.environ.get(custom_env, "")
        if value:
            return value
    return os.environ.get(default_env, "")


def resolve_endpoint(cfg: dict) -> tuple[str, str]:
    """(base_url, api_key) for a direct-API provider config, enforcing https-or-loopback."""
    from agentsmith.compliance import display_url, is_web_url, web_url_refusal
    from agentsmith.provider_dispatch import _DEFAULT_API_KEY_ENV

    provider = cfg.get("provider", "openai")
    key_env = _DEFAULT_API_KEY_ENV.get(provider) or "OPENAI_API_KEY"

    if provider == "ollama":
        base_url = os.path.expandvars(cfg.get("endpoint", "${OLLAMA_BASE_URL}/v1"))
        if not base_url.startswith("http"):
            base_url = (
                os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434") + "/v1"
            )
        api_key = "ollama"
    else:
        api_key = lookup_api_key(cfg, key_env)
        base_url = cfg.get("endpoint") or _PROVIDER_DEFAULT_URLS.get(
            provider, _OPENAI_DEFAULT_URL
        )

    resolved_url = os.path.expandvars(base_url)
    if not is_web_url(resolved_url):
        raise ValueError(
            f"Model endpoint {display_url(resolved_url)!r} for provider {provider!r} "
            f"refused: {web_url_refusal(resolved_url)}"
        )
    return resolved_url, api_key


def unset_key_envs(models: dict, roles: list[str]) -> list[str]:
    """Env vars the tried tiers needed and did not have."""
    from agentsmith.provider_dispatch import _DEFAULT_API_KEY_ENV

    missing: list[str] = []
    for role in roles:
        cfg = models.get(role) or {}
        provider = cfg.get("provider", "openai")
        if not _DEFAULT_API_KEY_ENV.get(provider):
            continue
        try:
            _, api_key = resolve_endpoint(cfg)
        except Exception:  # noqa: S112 -- skip broken route config when building hint
            continue
        if not api_key:
            env = str(cfg.get("api_key_env") or _DEFAULT_API_KEY_ENV[provider])
            if env not in missing:
                missing.append(env)
    return missing


def extract_error_message(resp: Any) -> str:
    """Surface a human-readable error message from a failed provider HTTP response."""
    try:
        err_body = resp.json()
        return (
            err_body.get("error", {}).get("message")
            or err_body.get("message")
            or resp.text[:400]
        )
    except Exception:
        return resp.text[:400]


async def invoke_provider(
    tenant_id: str,
    cfg: dict,
    messages: list[dict],
    max_tokens: int,
    temperature: float,
    *,
    resolve_endpoint_fn: Callable[[dict], tuple[str, str]] = resolve_endpoint,
) -> tuple[str, Optional[int], Optional[int]]:
    """Call the provider with tenacity retry; return (text, input_tokens, output_tokens)."""
    import httpx
    from tenacity import (
        retry,
        retry_if_exception,
        stop_after_attempt,
        wait_exponential,
    )

    from agentsmith.provider_dispatch import (
        build_cloud_request,
        build_request,
        is_cloud_provider,
        parse_cloud_response,
        parse_response,
    )

    provider = cfg.get("provider", "openai")
    model_id = cfg["id"]
    wait_s = timeout_s(cfg)

    if is_cloud_provider(provider):
        url, headers, body = build_cloud_request(
            provider, model_id, messages, cfg, max_tokens, temperature
        )
    else:
        base_url, api_key = resolve_endpoint_fn(cfg)
        path, headers, body = build_request(
            provider, model_id, messages, api_key, max_tokens, temperature
        )
        url = base_url.rstrip("/") + path

    @retry(
        retry=retry_if_exception(is_retryable_provider_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
        before_sleep=on_retry(tenant_id, model_id),
    )
    async def _post_with_retry() -> dict:
        async with httpx.AsyncClient(timeout=wait_s) as client:
            resp = await client.post(url, json=body, headers=headers)
            if not resp.is_success:
                err_msg = extract_error_message(resp)
                raise RuntimeError(
                    f"LLM API error {resp.status_code} (model={model_id!r}): {err_msg}"
                )
            return resp.json()

    data = await _post_with_retry()

    try:
        from opentelemetry import trace

        attempts = int(
            getattr(_post_with_retry, "statistics", {}).get("attempt_number", 1)
        )
        span = trace.get_current_span()
        if span is not None and span.is_recording():
            span.set_attribute("llm.gateway.attempts", attempts)
    except Exception:  # noqa: S110 -- fail-open: recording attempt count must never break a call
        pass

    if is_cloud_provider(provider):
        return parse_cloud_response(provider, data)
    return parse_response(provider, data)
