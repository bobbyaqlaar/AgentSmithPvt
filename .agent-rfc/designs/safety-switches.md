---
status: active
scope:
  - agentsmith/compliance.py
  - agentsmith/llm_gateway.py
  - agentsmith/provider_dispatch.py
  - agentsmith/mcp_pin.py
  - scripts/_shared.py
  - scripts/cost_router.py
  - scripts/process_gate.py
  - agentsmith/test/**
  - scripts/test/**
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - CHANGELOG.md
---
# Safety switches for every tenant: off-profile kill switch, MCP drift gate, and https-or-loopback model egress (Phase A, A5)

## Problem

Phase A item A5 (burn-down row `s39`) brings three safety controls that currently work only on `dubai-gov` or only on probes into every tenant (`docs/PRODUCT_BACKLOG.md` › Phase A A5, Glaring gaps 3 & 4, smaller-items `_resolve_endpoint` row):

1. **Kill switch off the profile (Gap 4, owner decision D2 + 2026-12-12 DB-unreachable rule).** `agentsmith/compliance.py::require_running()` returns immediately when `profile_active()` is False, so off-profile tenants have no kill switch at all. In addition, `agentsmith/llm_gateway.py::complete_stream()` never calls `compliance.require_running()` (sibling of `complete()`).
2. **MCP drift check in the gate for every tenant (Gap 3).** `agentsmith/mcp_pin.py::static_problems()` is currently called only from `scripts/compliance_checks.py` (when the `dubai-gov` profile is active). Off-profile tenants can commit unpinned or drifted `.mcp.json` / `.cursor/mcp.json` / `.vscode/mcp.json` / `.gemini/settings.json` / `.codex/config.toml` servers without the process gate blocking them.
3. **HTTPS or loopback only on the gateway's model path (`_resolve_endpoint` and siblings).** `agentsmith/llm_gateway.py::_resolve_endpoint()`, `agentsmith/provider_dispatch.py::build_cloud_request()`, and `scripts/cost_router.py::call()` do not enforce `is_web_url()`, allowing provider credentials to be sent over plain `http://` to a non-loopback host.

## Approach

1. **Off-profile kill switch (`agentsmith/compliance.py`, `agentsmith/llm_gateway.py`).**
   - Define `STOP_ENV = "AGENTSMITH_STOP"` and `_env_stop_reason() -> Optional[str]` in `agentsmith/compliance.py`: empty or falsy values (`0`, `false`, `no`, `off`, case-insensitive) mean not stopped; truthy values (`1`, `true`, `yes`, `on`) raise `ComplianceRefused("OB-STOP", "stopped by AGENTSMITH_STOP environment flag")`; any other non-empty string raises `ComplianceRefused("OB-STOP", f"stopped by AGENTSMITH_STOP: {raw}")`.
   - In `require_running(tenant_id, workflow_id=None, *, dsn=None)`:
     - Check `_env_stop_reason()` first (both on and off profile) — an emergency env kill switch stops immediately with zero I/O.
     - If `profile_active()`: keep existing fail-closed Postgres check (`_connect(dsn)`, raise `ComplianceRefused("OB-STOP", ...)` on row or DB error).
     - If not `profile_active()`: resolve `resolved_dsn = (dsn or os.environ.get("DATABASE_URL", "")).strip()`. If empty, return (no flag store declared; env flag was checked). If set, query `compliance_stop` via `_connect(resolved_dsn)`: raise `ComplianceRefused("OB-STOP", f"stopped ({row[0]}): {row[1]}")` if stopped; if DB is unreachable or raises a non-`ComplianceRefused` error, log a `WARNING` and allow (locked owner decision 2026-12-12: off-profile DB unreachable = warn and allow).
   - In `agentsmith/llm_gateway.py::complete_stream()`: call `compliance.require_running(self.tenant_id, workflow_id)` at the start of the method, matching `complete()`.

2. **MCP drift check in the process gate for every tenant (`agentsmith/mcp_pin.py`, `scripts/process_gate.py`).**
   - In `agentsmith/mcp_pin.py`: accept an optional `read: Optional[Callable[[str], Optional[str]]] = None` in `_servers_and_problems()`, `_allowlist()`, and `static_problems(root, *, read=None)` so `process_gate.py` can check the exact staged index (`_reader_at(root, "")`) or CI head commit (`_reader_at(root, head)`) without duplicating any MCP parsing logic (`single-source-of-truth`). Handle malformed `.agenticframework/mcp-allowlist.json` as a named problem instead of raising.
   - In `scripts/process_gate.py`: add `_mcp_problems(root, read)` calling `mcp_pin.static_problems(root, read=read)` and invoke it in both `commit_verdict()` and `ci_verdict()` (adding errors to `report`, `annotations`, and `failed`). Repositories with no MCP server config files get `[]` with zero friction.

3. **HTTPS or loopback only on the model path (`agentsmith/llm_gateway.py`, `agentsmith/provider_dispatch.py`, `scripts/cost_router.py`).**
   - `agentsmith/llm_gateway.py::_resolve_endpoint()`: validate the expanded `base_url` with `agentsmith.compliance.is_web_url()`; refuse non-loopback `http://` or invalid URLs with `ValueError` naming `display_url()` (never leaking credentials) and `web_url_refusal()`.
   - `agentsmith/provider_dispatch.py::build_cloud_request()`: validate the returned `url` with `is_web_url()`, refusing with `ValueError` naming `display_url()` and `web_url_refusal()`.
   - `scripts/cost_router.py::call()`: validate `route_result.base_url` with `_shared.is_web_url()`, refusing with `ValueError` naming `display_url()` and `web_url_refusal()`.

4. **Docs & backlog.**
   - Update `docs/PRODUCT_BACKLOG.md` (mark A5 done, update Gaps 3 & 4 and close the `_resolve_endpoint` smaller-items row), `docs/PRODUCT_ARCHIVE.md`, and `CHANGELOG.md` (Unreleased).

## Pillars

- P1 applies — this design (`.agent-rfc/designs/safety-switches.md`), written before source edits; Phase A item A5 (`s39`). Review record at `.agent-rfc/reviews/safety-switches.md`.
- P2 applies — reuses `agentsmith/compliance.py` (`is_web_url`, `web_url_refusal`, `display_url`, `require_running`), `agentsmith/mcp_pin.py` (`static_problems`), and `scripts/_shared.py` (`is_web_url`, `web_url_refusal`, `display_url`); no new dependencies.
- P3 n/a — no OpenTelemetry span schema or collector export changes.
- P4 applies — unit and integration tests in `agentsmith/test/test_compliance_runtime.py` (off-profile `AGENTSMITH_STOP`, DB stop flag, DB unreachable warn-and-allow, on-profile fail-closed unchanged, `complete_stream` stop enforcement), `scripts/test/test_process_gate.py` (commit and CI gate block unpinned/drifted `.mcp.json` and pass pinned `.mcp.json`), and `agentsmith/test/test_https_only_egress.py` (`LLMGateway._resolve_endpoint`, `provider_dispatch.build_cloud_request`, and `cost_router.call` refuse plain-http non-loopback endpoints without leaking credentials).
- P7 applies — Python type hints and async-safe gateway paths in `agentsmith/compliance.py`, `agentsmith/llm_gateway.py`, `agentsmith/provider_dispatch.py`, `agentsmith/mcp_pin.py`, `scripts/cost_router.py`, and `scripts/process_gate.py`; ruff 0.15.20 and mypy 1.14.1 clean.
- P8 n/a — no OTLP wire attributes changed.
- P9 n/a — no orchestration or checkpointer changes.
- P10 applies — `agentsmith/llm_gateway.py` (`complete` and `complete_stream`) and `scripts/cost_router.py` both enforce HTTPS-or-loopback; `LLMGateway` enforces `require_running` on both `complete` and `complete_stream`.
- P11 applies — MCP config files and `.agenticframework/mcp-allowlist.json` are treated as untrusted input in `agentsmith/mcp_pin.py` (malformed JSON/TOML returns a named problem rather than crashing the gate).
- P12 applies — endpoint refusal messages use `display_url()` so embedded `user:pass@` or query secrets never appear in exceptions or logs (`agentsmith/test/test_https_only_egress.py`).
- P13 applies — on-profile `require_running` remains strictly fail-closed; off-profile DB unreachable is explicitly warn-and-allow per owner decision (2026-12-12); MCP drift and non-loopback plain-HTTP model endpoints fail closed.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are refreshed in the same commit.
- P15 applies — `require_running` distinguishes stopped (`ComplianceRefused`), off-profile DB unreachable (logged `WARNING` and allow), and running cleanly; `mcp_pin.static_problems` distinguishes unpinned, drifted, unreadable, and pinned.
- P16 applies — off-profile DB outage in `require_running` warns and allows without crashing while `AGENTSMITH_STOP` still stops immediately even during a DB outage (`agentsmith/test/test_compliance_runtime.py`).

## Deviations

none

## Dependencies

none

## Levers

- `single-source-of-truth` / `one-catalog` — one `mcp_pin.static_problems(root, read=...)` shared by `compliance_checks.py` and `process_gate.py`; one `is_web_url` / `web_url_refusal` / `display_url` rule across gateway, cloud adapters, and `cost_router`.
- `grep-for-siblings` — found and closed `LLMGateway.complete_stream()` missing `require_running()`, plus `provider_dispatch.build_cloud_request()` and `cost_router.call()` alongside `_resolve_endpoint()`.
- `encrypted-in-transit-and-at-rest` — refuses clear-text HTTP to non-loopback hosts on every model call path.
- `validate-on-the-receiving-side` — malformed `mcp-allowlist.json` produces a named gate error instead of an uncaught exception.
- `prove-it-fails-first` — tests for all three safety switches verified to fail before code edits.
- `every-line-earns-its-place` — minimal targeted edits reusing existing primitives.
