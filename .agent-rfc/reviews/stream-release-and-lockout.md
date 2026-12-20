# Review: stream-release-and-lockout

Each fix has a test that fails without it: `test_a_stream_that_cannot_be_built_gives_back_what_it_reserved` in
`agentsmith/test/test_token_limits.py` (the review's own case: 502 tokens and $1.00 kept), and the flood tests in
`portal/test/signInPolicy.test.ts` (the map had no `MAX_TRACKED` export and evicted live counts).
`test_a_stream_refused_by_the_compliance_guard_or_the_run_gives_everything_back` passed before the fix: it pins two
exits the second-pass review found untested (its surviving mutants M1 and M5), and both mutants are now killed.

## Pass 1 — findings: 1

Against `docs/review-levers.md`, by hand mutants (seven).

1. **Pruning from the front depends on an order no test held.** An entry whose window restarts must move behind the
   live ones; restarted in place, the pruner stops at it, the map stays full of expired names, and new names are
   refused for no reason. The mutant that drops the re-insertion survived. A test now fills the map, restarts its
   oldest name below the cap, fills it again, and expects a new name to be let through. Writing it found that the
   lockout tests share one module's state: a name left live by the test before let the pruner clear everything first,
   hiding the case. The test now starts from a map it filled and let expire.

## Pass 2 — findings: 0

- Seven mutants: build outside the `try`; no release on a compliance refusal; no money in `release()`; evict the oldest
  entry at the cap; let an uncountable name through; never prune; restart in place. All killed.
- `agentsmith/test/test_token_limits.py`, `agentsmith/test/test_ttft_stream.py` and the gateway tests: 36 passed.
  Portal `npm test`: exit 0. `npx tsc --noEmit`: clean. ruff: clean.
- Siblings: the stream's `except` handler reads none of the variables now assigned inside the `try` (`url`, `headers`,
  `body`). `complete()` already builds its request inside `_invoke`, under the `try` that releases. `proxy.ts` calls
  `isLockedOut` before checking the password, so an uncountable name is refused before any guess is tried.
- Stated trade, in the design, the code comment and the CHANGELOG: a flood that fills the map with live names refuses
  new names on that process for up to fifteen minutes, instead of letting them be guessed without limit. HTTP Basic is
  refused on a compliance profile, so this reaches non-profile portals only.

## Pass 3 — findings: 0

Re-reviewed for Phase A slice A3 (`production-signal`, 2026-12-13) over agentsmith/llm_gateway.py (S2-1/S2-21/S2-22 span attributes and RunMessage.environment; stream budget release unchanged).

## Pass 4 — findings: 0

Re-reviewed for A3 mypy fix in `agentsmith/llm_gateway.py` (`cast(ops_contract.RunEnvironment, get_environment())`); behaviour unchanged.

## Sign-off

Group 1 · DRY & shared code — [x] checked — no new helper; the stream's request is built where it is released.
Group 2 · Quality / safety — [x] checked — every exit before sending releases; the lockout fails closed when it cannot count.
Group 3 · Architecture / hygiene — [x] checked — two modules changed in place; one constant exported for the tests.
Group 4 · Process — [x] checked — design first; CHANGELOG and backlog updated.
Group 5 · Intuitive UI — [x] checked — a refused sign-in says "Too many failed sign-ins. Try again later.", as before.
Group 6 · Signal integrity — [x] checked — "not tracked" no longer reads as "not locked".
Group 7 · Auth & session integrity — [x] checked — `retry-bounds`: no attacker-driven path resets a live count.

Tests added: two in `agentsmith/test/test_token_limits.py`; four in `portal/test/signInPolicy.test.ts`.
Mutation-checked: yes, by hand; seven mutants, all killed after pass 1.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json`.
Gates run: the suites above; `npm test`; `tsc`; ruff; `scripts/verify_system.py --check-kg`; the process gate against the commit.

Levers reviewed: `early-exit-keeps-the-record`, `guards-must-be-able-to-fail`, `failure-is-not-a-result`, `retry-bounds`, `test-that-cannot-fail`

KG query: kg:1a4292a6ecc6

## Pass 5 — findings: 0

A5 (`safety-switches`): off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL` declared, warn-and-allow on DB unreachable; `complete_stream` parity), MCP drift check (`mcp_pin.static_problems`) in `process_gate.py` for every tenant, and https-or-loopback enforcement on model egress (`llm_gateway.py`, `provider_dispatch.py`, `cost_router.py`). Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 6 — findings: 0

Re-reviewed agentsmith/llm_gateway.py after Slice 3c (`split-llm-gateway`): module decomposition preserves all public symbols, re-exports, telemetry/span attributes, kill-switch and egress invariants, `REVIEWED_DYNAMIC` inventory, and `mutation_catalogue.py` targets (`degraded_defaults` 12/12 + `ops_contract` 7/7 caught). See `.agent-rfc/reviews/split-llm-gateway.md`.
