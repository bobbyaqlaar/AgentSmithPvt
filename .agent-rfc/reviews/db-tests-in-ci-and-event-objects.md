# Review: db-tests-in-ci-and-event-objects

Each fix has a test that fails without it: `test_ci_runs_the_compliance_database_tests` in
`scripts/test/test_compliance_port.py` (no workflow set the DSN), `test_the_database_tests_run_where_they_are_required`
in `agentsmith/test/test_compliance_runtime.py` (fails with `AGENTSMITH_REQUIRE_DB=1` and no DSN, passes otherwise),
and twelve object cases plus the author-guard case in `scripts/test/test_agent_workflow_injection.py` (each passed the
old pattern).

## Pass 1 — findings: 1

Against `docs/review-levers.md`, by hand mutants (seven).

1. **The guard on the database tests could not be seen failing.** Turning `test_the_database_tests_run_where_they_are_required`
   into `assert True` survived: nothing ran it in the state it exists for. A test now runs it in a subprocess with the
   requirement set and no DSN, and expects red; and with no requirement, green.

## Pass 2 — findings: 0

- The seven mutants again (objects dropped; the lookahead removed, so a field of an object reads as the object; the
  `pull_request.head` object dropped; the bare `github.event` dropped; the DSN removed from the job; the requirement
  removed; the guard made vacuous): all killed.
- The CI job's environment reproduced locally: one Postgres 16 database shared by the idempotency and compliance tests,
  `DATABASE_URL`, `IDEMPOTENCY_BACKEND=postgres`, `COMPLIANCE_TEST_DSN` and `AGENTSMITH_REQUIRE_DB=1`, then
  `pytest agentsmith/test/`: 914 passed, 2 skipped (a dead-model check with nothing to check, and Bedrock without
  credentials), none of the compliance tests skipped.
- Why only that job requires the database: the curated mutation shards and other GitHub jobs may import the file
  with no database; there the database tests still skip.
- `.github/workflows` and `workflow-templates` scanned with the new pattern: no problem. `scripts/test/test_security_contract.py`:
  the provider passes all 40 cases. ruff clean.
- Siblings: `github.event_name` and `github.event.action` stay trusted (tested); an object cannot be guarded, since
  `_guarded` accepts only a four-part authored field.

## Pass 3 — findings: 0

Re-read `.github/workflows/self-test.yml` after `.agent-rfc/designs/mutation-shards-required.md` (reviewed in `.agent-rfc/reviews/mutation-shards-required.md`), which reaches this record through this design's scope. The change edits comments, removes `needs: mutations`, the job `if:` and the verdict step from `Python scripts/runtime/examples`, and touches nothing in `python-behaviour`. That job still sets `COMPLIANCE_TEST_DSN` and `AGENTSMITH_REQUIRE_DB=1`, and the mutation shards still set neither. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the job's existing Postgres serves both test sets; one pattern for objects.
Group 2 · Quality / safety — [x] checked — the check reports more, never less; the job fails when its database is missing.
Group 3 · Architecture / hygiene — [x] checked — two variables in one job; one alternative in one pattern.
Group 4 · Process — [x] checked — design first; CHANGELOG and backlog updated.
Group 5 · Intuitive UI — [x] n/a — no screen.
Group 6 · Signal integrity — [x] checked — a skip where a run is required is a failure.
Group 7 · Auth & session integrity — [x] checked — an object's author guard is not accepted.

Tests added: two in `scripts/test/test_compliance_port.py` (`test_ci_runs_the_compliance_database_tests`, `test_a_required_database_that_is_missing_fails_rather_than_skips`); one in `agentsmith/test/test_compliance_runtime.py`; seventeen cases in `scripts/test/test_agent_workflow_injection.py`; one contract case.
Mutation-checked: yes, by hand; seven mutants, all killed after pass 1.
Fixtures re-pinned: `scripts/test/test_security_contract.py` case count (39 to 40); `.agent-rfc/fixtures/knowledge_graph.json`.
Gates run: the suites above; the CI job's environment reproduced; ruff; `scripts/verify_system.py --check-kg`; the process gate against the commit.

Levers reviewed: `run-the-gates-ci-lists`, `test-that-cannot-fail`, `grep-for-siblings`, `test-the-contract`

KG query: kg:503a434f46e9

## Pass 4 — findings: 0

A5 (`safety-switches`): off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL` declared, warn-and-allow on DB unreachable; `complete_stream` parity), MCP drift check (`mcp_pin.static_problems`) in `process_gate.py` for every tenant, and https-or-loopback enforcement on model egress (`llm_gateway.py`, `provider_dispatch.py`, `cost_router.py`). Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 5 — findings: 0

A6 (`code-health-v1`): warning-only code-health size/complexity budgets in `workflow-templates/ci-python-fastapi.yml` and `workflow-templates/ci-ts-react.yml` (D5), plus `portal/` ESLint (`eslint-config-next`, `npm run lint`, code-health rules at `warn`) wired into `.github/workflows/self-test.yml` and `THIRD_PARTY_LICENSES.md`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 6 — findings: 0

A7 (`article50-marking`): `compliance.marking_headers()` wired into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (plus migration to `agentsmith.*` package imports), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`; `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 7 — findings: 0

Re-reviewed `scripts/test/test_compliance_port.py` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.
