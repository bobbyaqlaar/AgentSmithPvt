# Review: trajectory-evals

Gap 9 of `docs/PRODUCT_BACKLOG.md`, after the owner's instruction of 2026-11-09 to fix the gaps.

## Pass 1 — findings: 3

Against `docs/review-levers.md`.

1. **Five places named the suites by hand,** in the request, scorecard, declared port and bars models. Replaced by one `EvalSuite` alias, so a seventh suite is one edit.
2. **`contract/rules/v1/extends.schema.json` also lists the suites,** for `extends.evals`. Regenerated, and added to the design's scope.
3. **The first trace reader guessed between one object and one per line from the text's shape.** Replaced by trying one object, then one per line, as the telemetry contract's own reader does.

## Pass 2 — findings: 1

1. **The commit went in with three lint findings:** a long CLI line, two unused `noqa` markers and a `zip()` without `strict=`. CI's ruff would have failed it. Fixed in a follow-up commit, and ruff is now run before each commit, not after.

## Pass 3 — findings: 0

- `scripts/test/test_trajectory_evals.py` covers each rule, repeated tools in `in_order`, both sources, start order over file order, both trace layouts, and four ways a trace cannot be read.
- `contract/evals/v1/cases.json` gains a passing and a failing case, and AgentSmith passes its own contract with them: 19 cases.
- Evals, rules and trajectory suites: 168 passed.
- Eight hand mutants, all caught: order ignored; `never` inverted; `max_calls` off by one; a path escaping the repository; an empty trace graded; start order ignored; an unreadable trace graded anyway; the floor ignored.

Not in this slice, and on the backlog: "approved before", which needs human decisions recorded on spans, and a template CI job for the suite.

## Pass 4 — findings: 0

Re-read `agentsmith/cli.py` after `.agent-rfc/designs/pr123-review-fixes.md` (PR #123 review fixes, reviewed in `.agent-rfc/reviews/pr123-review-fixes.md`): one optional flag on `agentsmith promote`; the eval commands and trajectory grading are untouched. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one suite alias; the grader beside the suites the port already answers.
Group 2 · Quality / safety — [x] checked — a trace path is confined to the repository and parsed as data.
Group 3 · Architecture / hygiene — [x] checked — additive in every contract file; no existing suite's behaviour moves.
Group 4 · Process — [x] checked — design first; protocol, CHANGELOG and backlog updated.
Group 5 · Intuitive UI — [x] n/a — no screen changes.
Group 6 · Signal integrity — [x] checked — an unreadable trace is `not_gradable`, never a pass; a broken run is named in the reason.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code.

Tests added: `scripts/test/test_trajectory_evals.py`; two cases in `contract/evals/v1/cases.json`.
Mutation-checked: yes, by hand; eight mutants, all killed.
Fixtures re-pinned: the evals request, scorecard, providers and new dataset schemas; `contract/rules/v1/extends.schema.json`; `.agent-rfc/fixtures/knowledge_graph.json`.
Gates run: the suites above; ruff; mypy; the process gate against the commit.

Levers reviewed: `failure-is-not-a-result`, `test-that-cannot-fail`, `implemented-not-invoked`.

KG query: kg:07cf56db021e

## Pass 5 — findings: 0

*Renumbered on 2026-12-03 from Pass 4: PR #123's pass reached `main` first with the same number, and git merged both without a conflict. The gate reads passes as 1..N in order.*

A review by the author of the ruff-s-rules change (branch `feat/ruff-s-rules`), not an independent pass. It covers only that branch's edits to files in this design's scope, against `docs/review-levers.md`. This design shipped earlier; its own work is unchanged. Files: `agentsmith/cli.py`.

- `_cmd_evals_run`'s `evals_port.py` call and the other subprocess calls in `cli.py` gain `# noqa: S603/S607 -- <reason>` only. Their argv, input and exit codes are unchanged.
- Unrelated to evals but in this file: the new `framework_scripts_on_path` helper, and the record and ops conformance handlers now catch `conformance.ReceiverRefused` as well. Neither touches the evals port or the trajectory suite.
- The suites that pin this design passed: `scripts/test/test_trajectory_evals.py`, `scripts/test/test_evals_contract.py` and `evals_contract` (14/14 mutations caught).

Evidence: on the branch's original tree (before the rebuild below), the full suite gave 3048 passed, 17 skipped, 0 failed, and the curated mutation suites CI selects for the branch gave 270 of 270 caught.

Rebuilt on PR #117's head `c2583ff` (2026-11-24; `.agent-rfc/reviews/ruff-s-rules.md` Pass 15). The claims above were re-read against the rebuilt files. They hold: #117's edits to `agentsmith/cli.py` (`_gate_kg` rebuilds the trace graph; `ops vector-claim`) gain `# noqa: S603`/`S607` reasons only and do not touch the evals port. On the rebuilt head the full suite gave 3420 passed, 21 skipped; the one failure was a stale trace-graph fixture, rebuilt.

## Pass 6 — findings: 0

A4 (`eval-verdicts`): `S2-3` no_verdict validation in `scripts/run-evals.py` and `scripts/verify_judge_route.py`, judge calibration mismatch visibility (`calibrated_for`, `judge_calibration_warning`, launcher warning in `.githooks/process-gate`), and `S2-18` empty-input calibration cases in `fixtures/judge_calibration_base.json`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 7 — findings: 0

P1 (`install-conformance-and-trace-flush`): pinned `contract/gate/v1/cases.json` and `agentsmith conformance --port gate` in release build/install checks, added `agentsmith.tracing.flush_tracing()`, prevented open-pipe stdin hangs in `agentsmith/cli.py::_cmd_security()` and `scripts/security_port.py`, and refreshed KG/trace graphs. Checked against `docs/review-levers.md`; targeted and full pytest, `ruff check .`, and `mypy` pass; no regressions. Nothing new.

## Pass 8 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): agentsmith/cli.py::_stdin_request and scripts/evals_port.py delegate bounded stdin reading to agentsmith/_stdlib.py::read_bounded_stdin; trajectory eval grading unchanged. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 9 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.

## Pass 10 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Pass 11 — findings: 0

Re-checked for commit B2 of `.agent-rfc/designs/invariants-not-instances.md` (`feat(gate): a design states its invariants`, 2026-12-22), which changes `scripts/gate_models.py` in this design's scope: the `invariants` mode is passed through every gate route, `## Invariants` and the sign-off's Groups 8–11, `Oracle:` and `Ran on:` are checked where it is on, and a blank sign-off field no longer reads the next line. Checked against `docs/review-levers.md`; nothing this design built is changed in behaviour where the mode is off, and its tests pass. The same commit sets this design to `status: done`: its commits are on `main`. Nothing new.
