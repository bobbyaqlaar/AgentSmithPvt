# Review: caps-at-load-and-guard-tests

P2-R2's fix has tests that fail without it: `test_an_unreadable_cap_on_any_tier_stops_the_gateway_at_start` (a real
`LLMGateway` built over a registry whose fallback tier declares `"512k"`) and `test_every_declared_cap_is_read`, in
`agentsmith/test/test_token_limits.py`. P2-R3 adds tests, not code: two cases in `scripts/test/test_trajectory_evals.py`
pass on the existing guards, and the point is that they fail without them (below).

## Pass 1 — findings: 0

Against `docs/review-levers.md`, by hand mutants (six).

- The load-time check not called; the input cap not checked: both killed.
- The four guards the second-pass review named under P2-R3, with the mutants it reported surviving: the stream's release
  on a compliance refusal (M1), the money in `release()` (M5), booleans counted as tokens (M8), `llm.usage.reported:
  false` ignored (M9). All four killed now: M1 and M5 by the stream tests added with P2-R1, M8 and M9 by the two new
  trace cases.
- `agentsmith/test`: 901 passed, 18 skipped (every gateway built in a test now goes through the check). ruff and mypy
  1.14.1: clean.
- Siblings: `LLMGateway.__init__` is the one place the gateway's registry is loaded, so the sidecar
  (`agentsmith runtime serve`) and every app get the check. `scripts/_shared.py` loads the registry for the eval path,
  which applies no token caps. The per-call reads stay, and `test_an_unreadable_cap_on_a_fallback_tier_is_named_not_wrapped`
  keeps holding them, for a registry changed after start.

## Pass 2 — findings: 0

Re-reviewed for Phase A slice A3 (`production-signal`, 2026-12-13) over agentsmith/llm_gateway.py (S2-1 redacted span payloads + S2-21/S2-22 environment); token caps and guard behaviour unchanged.

## Pass 3 — findings: 0

Re-reviewed for A3 mypy fix in `agentsmith/llm_gateway.py` (`cast(ops_contract.RunEnvironment, get_environment())`); behaviour unchanged.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one `_positive` for both reads; one `check_declared_caps`.
Group 2 · Quality / safety — [x] checked — a broken model file stops the gateway at start, not at failover.
Group 3 · Architecture / hygiene — [x] checked — one function and one call.
Group 4 · Process — [x] checked — design first; CHANGELOG and backlog updated.
Group 5 · Intuitive UI — [x] n/a — no screen.
Group 6 · Signal integrity — [x] checked — each token guard is seen failing; an unmeasured count stays `not_gradable`.
Group 7 · Auth & session integrity — [x] n/a — no auth code.

Tests added: four in `agentsmith/test/test_token_limits.py`; two in `scripts/test/test_trajectory_evals.py`.
Mutation-checked: yes, by hand; six mutants, all killed.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json`.
Gates run: the suites above; ruff; mypy; `scripts/verify_system.py --check-kg`; the process gate against the commit.

Levers reviewed: `when-the-fallback-fails`, `test-that-pins-a-defect`, `guards-must-be-able-to-fail`, `test-that-cannot-fail`

KG query: kg:1a4292a6ecc6

## Pass 4 — findings: 0

A5 (`safety-switches`): off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL` declared, warn-and-allow on DB unreachable; `complete_stream` parity), MCP drift check (`mcp_pin.static_problems`) in `process_gate.py` for every tenant, and https-or-loopback enforcement on model egress (`llm_gateway.py`, `provider_dispatch.py`, `cost_router.py`). Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 5 — findings: 0

Re-reviewed agentsmith/llm_gateway.py after Slice 3c (`split-llm-gateway`): module decomposition preserves all public symbols, re-exports, telemetry/span attributes, kill-switch and egress invariants, `REVIEWED_DYNAMIC` inventory, and `mutation_catalogue.py` targets (`degraded_defaults` 12/12 + `ops_contract` 7/7 caught). See `.agent-rfc/reviews/split-llm-gateway.md`.

## Pass 6 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.
