# Review: declaration-ratchet-and-atomic-test

P2-R12 follows the owner's decision of 2026-11-13: agents may edit the declaration, a weakening needs the owner's
approval, and the action is logged in the audit log. Each part has tests that fail without it, in
`scripts/test/test_declaration_ratchet.py`: fifteen weakenings named, seven strengthenings and placeholder filling not
named, the approval rule, the shell no longer refusing the file, the ratchet in every mode gated or not, and one commit
sequence through the real hooks (declare, refused weakening, approved weakening) that reads the three audit-log entries
back. P2-R16: `test_a_purge_whose_record_fails_in_the_database_deletes_nothing` and
`test_a_stop_or_resume_whose_record_fails_in_the_database_changes_nothing` run against Postgres, in a schema of their
own with a trigger that refuses the record.

## Pass 1 — findings: 2

Against `docs/review-levers.md`, by hand mutants (ten) and with the database tests run.

1. **The ratchet was untested where the declaration is not gated and artifacts are enforced.** That branch returns
   early, and dropping the declaration's errors there survived: the end-to-end repository uses `artifacts: report`. A
   direct `check_change` test now covers both modes, gated and not.
2. **The two database tests interfered.** Both used one schema name; the compliance module caches "tables created" by
   DSN, so the second test's fresh schema never got its tables. Each test now has a schema of its own. Found by running
   the file whole, not the tests one at a time.

## Pass 2 — findings: 0

- The mutants again: the record written after the change commits (the second-pass review's surviving R13 mutant) is
  now killed by the database test; an approval not required; a cited but unrecorded approval accepted; placeholders
  counted as real values; languages ignored; retention read the wrong way; the ratchet only for gated commits; no log
  entry; a refused weakening logged as resolved; the shell refusing the file again. All killed.
- `agentsmith/test` with the database, `scripts/test/test_declaration_ratchet.py`, `scripts/test/test_process_gate.py`,
  `scripts/test/test_compliance_port.py`, `scripts/test/test_gate_shell.py`: 1,212 passed, 10 skipped. The whole of
  `scripts/test`: 2,092 passed. ruff and mypy 1.14.1: clean. The test schemas are dropped after each run.
- Where "the audit log" is: `.agent-history.log`, the repository's gate history, the log the session-start checklist
  reads. An approved weakening is MAJOR and resolved (the approval is the resolution); a refused one is MAJOR and
  unresolved, so the next session start surfaces it. The portal's audit log records run-time actions, not commits, and
  is not written from a commit hook.
- Siblings: the `compliance` key in `process-gates.json` keeps its own ratchet (`compliance_transition_problems`);
  both now cite approvals from the same `approvals.jsonl`. Deleting the declaration is a weakening here and, where the
  profile is enforced, a failing verdict (R24).
- Limits, stated: the rule reads the fields the profile defines today; a field added later needs a line in
  `declaration_weakenings`. CI refuses the same commits but does not write the local log.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one verdict function, used by the hook and by CI; one approvals file for both ratchets.
Group 2 · Quality / safety — [x] checked — a weakening needs the owner's recorded approval; strengthening and filling need nothing.
Group 3 · Architecture / hygiene — [x] checked — the rule sits beside the config ratchet in `gate_pillars.py`; one logging function.
Group 4 · Process — [x] checked — design first with the owner's decision; CHANGELOG, backlog and manual updated.
Group 5 · Intuitive UI — [x] checked — the refusal names each weakened field and says how to approve.
Group 6 · Signal integrity — [x] checked — every change is logged; a refused one stays unresolved until someone resolves it.
Group 7 · Auth & session integrity — [x] checked — only an approval recorded at a terminal unlocks a weakening; an agent cannot write `approvals.jsonl`.

Tests added: thirty-one in `scripts/test/test_declaration_ratchet.py`; two database tests in `agentsmith/test/test_compliance_runtime.py`; the old shell-gate test, which asserted the opposite, removed.
Mutation-checked: yes, by hand; eleven mutants, all killed after pass 1.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json`.
Gates run: the suites above with `COMPLIANCE_TEST_DSN`; the whole of `scripts/test`; ruff; mypy; `scripts/verify_system.py --check-kg`; the process gate against the commit.

Levers reviewed: `consistent-auth-gates`, `declared-vs-enforced`, `failure-mode-visibility`, `test-that-cannot-fail`

KG query: kg:503a434f46e9

## Pass 3 — findings: 0

A5 (`safety-switches`): off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL` declared, warn-and-allow on DB unreachable; `complete_stream` parity), MCP drift check (`mcp_pin.static_problems`) in `process_gate.py` for every tenant, and https-or-loopback enforcement on model egress (`llm_gateway.py`, `provider_dispatch.py`, `cost_router.py`). Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 4 — findings: 0

A5 follow-up (`safety-switches`): extracted `load_module_from_path` in `scripts/_shared.py` so `scripts/process_gate.py::_mcp_problems` keeps `spec_from_file_location` single-sourced in `_shared.py`. Checked against `docs/review-levers.md`; no regressions. Nothing new.

## Pass 5 — findings: 0

A7 (`article50-marking`): `compliance.marking_headers()` wired into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (plus migration to `agentsmith.*` package imports), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`; `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 6 — findings: 0

Re-reviewed `scripts/test/test_compliance_port.py` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.

## Pass 7 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): scripts/process_gate.py::_payload_text delegates to scripts/_shared.py::read_bounded_stdin; declaration ratchet and atomic checks unchanged. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 8 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.

## Pass 9 — findings: 0

Re-checked for commit B2 of `.agent-rfc/designs/invariants-not-instances.md` (`feat(gate): a design states its invariants`, 2026-12-22), which changes `scripts/process_gate.py` in this design's scope: the `invariants` mode is passed through every gate route, `## Invariants` and the sign-off's Groups 8–11, `Oracle:` and `Ran on:` are checked where it is on, and a blank sign-off field no longer reads the next line. Checked against `docs/review-levers.md`; nothing this design built is changed in behaviour where the mode is off, and its tests pass. The same commit sets this design to `status: done`: its commits are on `main`. Nothing new.
