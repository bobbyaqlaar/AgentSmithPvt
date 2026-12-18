---
status: active
scope:
  - agentsmith/_stdlib.py
  - agentsmith/compliance.py
  - agentsmith/config.py
  - agentsmith/adopt.py
  - agentsmith/runtime_server.py
  - agentsmith/replay_webhook_server.py
  - agentsmith/cli.py
  - agentsmith/test/test_stdlib_helpers.py
  - scripts/_shared.py
  - scripts/generate-ide-config.py
  - scripts/process_gate.py
  - scripts/evals_port.py
  - scripts/rules_port.py
  - scripts/security_port.py
  - scripts/security/runners/_shared.py
  - scripts/security/runners/moderation_hook.py
  - scripts/security/runners/prompt_guard.py
  - scripts/security/runners/pii_precall.py
  - scripts/mutation_check.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Python DRY Shared Helpers (Phase B, Slice 2 — 4.2.0)

## Problem

Six helper families are duplicated across `agentsmith/` and `scripts/`, creating drift risk and divergent edge-case behaviour:

1. **URL validation / redaction (`web_url_refusal`, `display_url`, `is_web_url`, `unopenable`, `NoRedirect`, URL constants):** byte-for-byte duplicated between `agentsmith/compliance.py` and `scripts/_shared.py` because `scripts/_shared.py` must remain stdlib-only and must not import the `agentsmith` package.
2. **`.env` value parsing (`_dotenv_value`):** byte-for-byte duplicated between `agentsmith/config.py` and `scripts/_shared.py` across the same boundary.
3. **Repository stack detection (`_detect_stack`):** duplicated between `agentsmith/adopt.py` (returns `str`, raises `AdoptError`) and `scripts/generate-ide-config.py` (returns `(stack, default_test_cmd)`).
4. **Declared-mode security runner boilerplate (`_declared`):** repeated provider-in-scope self-check + `declared_choice` validation skeleton across `scripts/security/runners/{moderation_hook,prompt_guard,pii_precall}.py`.
5. **JSON HTTP response writer (`_json`):** duplicated `BaseHTTPRequestHandler` response writing between `agentsmith/runtime_server.py` and `agentsmith/replay_webhook_server.py`.
6. **Bounded `stdin` reading:** split across `agentsmith/cli.py::_stdin_request` (4 callers), `scripts/process_gate.py::_payload_text` (3 call sites), `scripts/security_port.py` (try-import of `agentsmith.cli` with blocking fallback), and raw blocking `sys.stdin.read()` in `scripts/evals_port.py` and `scripts/rules_port.py`.

## Approach

1. **Create pure-stdlib single source of truth `agentsmith/_stdlib.py`** (zero third-party imports, Python 3.11+ typed, safe to load either as `agentsmith._stdlib` or directly by file path without importing the `agentsmith` package):
   - **URL helpers:** `LOOPBACK_HOSTS`, `WEB_URL_RULE`, `NO_HOST`, `BAD_PORT`, `DOES_NOT_PARSE`, `UNPARSED_URL`, `ENTANGLED_URL`, `is_web_url`, `web_url_refusal`, `display_url`, `unopenable`, `NoRedirect`. Re-exported by `agentsmith/compliance.py` and `scripts/_shared.py`.
   - **Dotenv parser:** `dotenv_value(raw: str) -> str`. Re-exported as `_dotenv_value` by `agentsmith/config.py` and `scripts/_shared.py`.
   - **Stack detector:** `detect_stack(root: Path) -> tuple[Optional[str], str]`. `agentsmith/adopt.py::_detect_stack` delegates to it (raising `AdoptError` on `None`); `scripts/generate-ide-config.py::_detect_stack` delegates via `scripts/_shared.py` (returning `stack or "generic"`).
   - **JSON HTTP response helper:** `send_json_response(handler, status, body, headers=None, *, default=None) -> None`. Delegated to by `agentsmith/runtime_server.py::Handler._json` (`default=str`) and `agentsmith/replay_webhook_server.py::ReplayHandler._json`.
   - **Bounded stdin reader:** `read_bounded_stdin(stream=None, deadline=1.0, *, skip_tty=True, on_timeout=None) -> str` using `bytearray()`, monotonic total deadline, `select.select`, EOF break, and non-fd `stream.read()` fallback. Delegated to by `agentsmith/cli.py::_stdin_request` (4 callers), `scripts/process_gate.py::_payload_text` (3 call sites, preserving exact timeout stderr warning), and `scripts/{security_port,evals_port,rules_port}.py` via `scripts/_shared.py`.
2. **Bridge `scripts/_shared.py` across the standalone boundary without importing `agentsmith`:**
   - Load the co-located `Path(__file__).resolve().parent.parent / "agentsmith" / "_stdlib.py"` through `load_module_from_path("_agentsmith_stdlib", path)` (sole `spec_from_file_location` site in `scripts/`), falling back to `importlib.import_module("agentsmith._stdlib")` only if the co-located file is absent.
   - Keeps `test_shared_imports_only_stdlib` (`agentsmith`, `pydantic`, `httpx`, `yaml` absent from `sys.modules`) and `test_standalone_without_runtime` green.
3. **Consolidate `_declared` boilerplate into `scripts/security/runners/_shared.py`:**
   - Add `declared_mode_check(control, ctx, key, allowed, provider_check)` and delegate from `moderation_hook.py`, `prompt_guard.py`, and `pii_precall.py`, preserving exact messages and evidence keys.
4. **Update mutation suite targets and tests:**
   - Re-target the moved `hook_payload` mutations in `scripts/mutation_check.py` to `agentsmith/_stdlib.py` and update the `security_contract` `prompt_guard` mutation to match `declared_mode_check`, verifying both suites still kill 100% of mutants.
   - Add unit and parity tests in `agentsmith/test/test_stdlib_helpers.py` covering every shared helper, single-definition identity, and open-pipe non-hanging reads for `evals_port` and `rules_port`.
   - Update `CHANGELOG.md` (`## [Unreleased]`), `.agent-rfc/fixtures/knowledge_graph.json`, and `.agent-rfc/fixtures/trace_graph.json`.

## Pillars

- P1 applies — `.agent-rfc/designs/python-dry-shared-helpers.md` specifies all 6 helper consolidations, boundary constraints, and verification plan before any gated file is modified.
- P2 applies — Ponytail 5-step analysis: (1) helpers exist in duplicate across `agentsmith/` and `scripts/`; (2) pure Python stdlib only, zero new third-party dependencies; (3) one new pure-stdlib leaf module `agentsmith/_stdlib.py` plus one helper in existing `scripts/security/runners/_shared.py`; (4) preserves all public exports, signatures, and standalone script isolation; (5) verified via KG impact and traceability graph checks.
- P3 n/a — pure refactoring of internal helpers; no OpenTelemetry span attributes, exporter endpoints, or tracing instrumentation are added or altered.
- P4 applies — new tests in `agentsmith/test/test_stdlib_helpers.py` plus existing targeted suites, mutation suites (`hook_payload`, `security_contract`), full `pytest`, `ruff check .`, and `mypy`.
- P7 applies — Python 3.11+ typed signatures in `agentsmith/_stdlib.py`, no blocking infinite stdin waits, no `any`, and existing Pydantic V2 request validation in port scripts preserved.
- P8 n/a — no OTLP wire attributes, instruments, or `contract/telemetry/v1` schema changes.
- P9 n/a — no multi-agent workflow or Temporal/Celery orchestration changes.
- P10 n/a — no LLM routing, cost router, or `agentsmith/llm_gateway.py` changes.
- P11 applies — `read_bounded_stdin` bounds untrusted stdin reads by a monotonic deadline across all port callers (`process_gate`, `security_port`, `evals_port`, `rules_port`, `cli`), and `display_url`/`web_url_refusal` continue to redact credentials and refuse non-HTTPS non-loopback endpoints; `prompt_guard` runner keeps enforcing declared posture.
- P12 applies — `display_url` and `unopenable` remain the single credential-redacting URL formatter across both `agentsmith/` and `scripts/`; `_dotenv_value` remains the single `.env` parser without logging or printing secrets.
- P13 applies — `scripts/mutation_check.py` suites `hook_payload` and `security_contract` are re-targeted to the consolidated helper locations rather than weakened or skipped, and verified to kill every mutant.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` (preserving `origin/main` timestamps on unchanged nodes) and `.agent-rfc/fixtures/trace_graph.json` are updated in the same change and verified with `scripts/verify_system.py --check-kg` and `scripts/trace_graph.py --check`.
- P15 applies — `detect_stack` returns `(None, default_cmd)` when no stack marker is found rather than conflating unknown with a real stack; `read_bounded_stdin` invokes `on_timeout` only when the deadline expires with zero bytes received, keeping EOF/empty-input distinct from timeout.
- P16 applies — `scripts/_shared.py` loads co-located `agentsmith/_stdlib.py` with clean fallback to `agentsmith._stdlib` import; `read_bounded_stdin` falls back cleanly to `stream.read()` on non-fd streams (e.g. `StringIO`) and never hangs indefinitely on an open pipe.

## Deviations

none

## Dependencies

No package added, removed, or changed, direct or transitive.

## Levers

- `no-copy-paste` — eliminates 6 duplicated Python helper families across `agentsmith/` and `scripts/`.
- `merge-the-right-copy` — merges `_stdin_request` and `_payload_text` into `read_bounded_stdin` keeping `_payload_text`'s superior monotonic total deadline, `bytearray` EOF handling, and optional timeout warning.
- `single-source-of-truth` — `agentsmith/_stdlib.py` owns URL validation/redaction, `.env` value parsing, stack detection, JSON HTTP responses, and bounded stdin reading; `scripts/security/runners/_shared.py` owns `declared_mode_check`.
- `gate-integrity` — `scripts/mutation_check.py` (`hook_payload`, `security_contract`) updated to target the consolidated definitions and verified to kill all mutants.
- `every-line-earns-its-place` — removes duplicated code bodies while keeping thin public re-exports/wrappers where required for backwards compatibility.
