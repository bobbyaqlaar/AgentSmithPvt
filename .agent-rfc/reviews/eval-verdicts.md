# Review: eval-verdicts

Phase A item A4 (burn-down s38): `S2-3` (`run-evals.py` and `verify_judge_route.py` validate judge verdicts via `eval_judge.no_verdict()`, never turning a missing/invalid `score` into `0.0`), judge calibration mismatch visibility (`calibrated_for` in `models.yaml` + `calibrate_judge.py`, `judge_calibrated_for()` + `judge_calibration_warning()` in scorecard, `shadow-eval.py`, and `.githooks/process-gate` evals launcher; default judge `falcon3:3b` unchanged per locked owner decision `S2-15`), and `S2-18` (empty-input / missing-evidence cases `oil-13` fail and `oil-14` pass in `fixtures/judge_calibration_base.json`). Branch `feat/a4-eval-verdicts` on `origin/main` `78a42f9`.

## Pass 1 — findings: 2

Against `docs/review-levers.md`, over the full working diff.

1. **`scripts/verify_judge_route.py` had no unit test covering its new `no_verdict()` rejection of a scoreless JSON verdict** (`test-the-contract`, `grep-for-siblings`). Fixed: added `test_verify_judge_route_rejects_scoreless_json_verdict` in `scripts/test/test_judge_routing.py`.
2. **`scripts/_shared.py` (`judge_calibrated_for()`) and `scripts/eval_judge.py` (`judge_calibration_warning()`) were only exercised via monkeypatched stubs in `run-evals.py`/`shadow-eval.py`, not through a real `models.yaml` registry load** (`test-the-contract`). Fixed: added `test_judge_calibrated_for_reads_registry_and_detects_mismatch` in `scripts/test/test_judge_routing.py`.

## Pass 2 — findings: 0

Re-read the full diff after Pass 1's fixes:
- `scripts/run-evals.py`: `_judge_case()` routes every judge verdict through `eval_judge.no_verdict(scored)`, setting `score=None` and `error=missing` on missing/non-numeric/boolean/non-finite/out-of-range scores; `run_scorecard()` computes `avg_score`/`avg_correctness`/`avg_tool_acc` as `None` when nothing graded (printing `n/a` and `no verdict`), computes `_pair_score_spread(graded)`, and prints/persists `judge_calibrated_for` and `judge_calibration_mismatch` on judged suites (never on deterministic guard suites).
- `scripts/eval_judge.py` & `scripts/_shared.py`: single `judge_calibration_warning()` helper and single `judge_calibrated_for()` reader; stale `no_verdict` docstring updated.
- `scripts/calibrate_judge.py`, `scripts/shadow-eval.py`, `scripts/verify_judge_route.py`, `.githooks/process-gate`: `_yaml_hint` emits `calibrated_for`, `shadow-eval.py` prints calibration mismatch warning, `verify_judge_route.py` validates parsed verdicts via `no_verdict`, and `.githooks/process-gate` surfaces `judge_calibration_mismatch` through `say("warning", ...)` (newline-collapsed, CI annotation + local stderr) without altering exit codes.
- `fixtures/judge_calibration_base.json`: balanced `oil-13` (fail, empty price feed `[]` modeled on `stage2-shadow-4`) and `oil-14` (pass, declines to forecast on empty feed).
- `agentsmith/models.yaml`: documents `calibrated_for` in role extras while keeping default judge `falcon3:3b` unchanged. `examples/oil-price-agent/models.yaml`: declares `calibrated_for: "gemma3:4b"`.
- Full Python 3.11 suite (`3616 passed, 23 skipped` — only `trace_graph.json` stale before rebuild), `scripts/test/test_judge_routing.py` (21 passed), `mypy 1.14.1` (52 files clean), `ruff 0.15.20` clean.
Nothing new.

## Sign-off

Group 1 · DRY & shared code           [x] checked — `eval_judge.no_verdict` is the single verdict validator across `run-evals.py`, `shadow-eval.py`, `calibrate_judge.py`, and `verify_judge_route.py`; `eval_judge.judge_calibration_warning` and `_shared.judge_calibrated_for` are the single calibration-mismatch path.
Group 2 · Quality / safety            [x] checked — missing/invalid judge scores never become `0.0` or crash `float()`/`sum()`; `outage-is-not-a-finding` and `identity-not-label` enforced.
Group 3 · Architecture / hygiene      [x] checked — `docs/PRODUCT_BACKLOG.md` (A4 done, `S2-3` and `S2-18` closed), `docs/PRODUCT_ARCHIVE.md`, `CHANGELOG.md` (Unreleased), `agentsmith/models.yaml`, `examples/oil-price-agent/models.yaml`, and both graphs updated in the same commit.
Group 4 · Process                     [x] checked — design written before source edits; two review passes to 0 findings; all overlapping active review records updated with non-duplicate pass numbers and matching `KG query:`.
Group 5 · Intuitive UI                [x] n/a — no portal UI files changed.
Group 6 · Signal integrity            [x] checked — `no_verdict` (`score: None`, `avg_score: None`, `n/a`) is distinct from a measured `0.0`; `judge_calibration_mismatch` distinguishes matched (`None`), mismatched, and uncalibrated bars; deterministic guard suites emit no false judge warning.
Group 7 · Auth & session integrity    [x] n/a — no auth or session code changed.
Group 8 · Security engineering        [x] checked — `.githooks/process-gate` passes `judge_calibration_mismatch` through `say()`, collapsing whitespace/newlines so untrusted model strings cannot inject GitHub workflow commands; `ruff 0.15.20` and `mypy 1.14.1` clean.
Group 9 · Regulation & compliance     [x] n/a — no personal data or compliance profile rules changed.
Group 10 · Code optimisation          [x] checked — `_shared.judge_calibrated_for()` reuses `_REGISTRY_CACHE` (`read-once`); zero extra I/O per case.

Defect kind and siblings checked: parseable judge verdicts without a valid score in `[0, 1]` (`S2-3`: `scripts/run-evals.py`, `scripts/verify_judge_route.py`; `scripts/shadow-eval.py` and `scripts/calibrate_judge.py` already called `no_verdict()`), judge calibration mismatch visibility (`scripts/_shared.py`, `scripts/eval_judge.py`, `scripts/calibrate_judge.py`, `scripts/run-evals.py`, `scripts/shadow-eval.py`, `.githooks/process-gate`), and missing-evidence calibration coverage (`S2-18`: `fixtures/judge_calibration_base.json`). What the fix does NOT cover: changing the framework default judge (`falcon3:3b`, `S2-15`, locked owner decision) and moving evals onto `agentsmith/llm_gateway.py` (`S2-4`, backlog).
Tests added/updated:       `scripts/test/test_eval_pacing.py`, `scripts/test/test_evals_contract.py`, `scripts/test/test_calibrate_judge.py`, `scripts/test/test_shadow_eval.py`, `scripts/test/test_hallucination_evals.py`, `scripts/test/test_judge_routing.py`.
Reproduced before fixing:  yes — all 12 new A4 tests failed on `origin/main` before edits (`prove-it-fails-first`).
Mutation-checked:          yes, by hand — removing `no_verdict()` from `_judge_case()`, dropping `judge_calibration_mismatch` from `.githooks/process-gate`, or removing `oil-13` from `fixtures/judge_calibration_base.json` each fail their respective tests.
Fixtures re-pinned:        `fixtures/judge_calibration_base.json`, `.agent-rfc/fixtures/knowledge_graph.json` (`origin/main` timestamps restored on unchanged nodes), `.agent-rfc/fixtures/trace_graph.json`.
Performance measured:      n/a (`judge_calibrated_for()` reads cached registry once per run).
Security gates:            `ruff 0.15.20` clean; `mypy 1.14.1` clean (52 files); workflow-command injection tested in `scripts/test/test_evals_contract.py`.
Compliance evidence:       n/a
Manual-only levers:        none
Gates run locally:         Python 3.11 venv (`requirements.lock` + `requirements-lint.txt`, `NO_PROXY=127.0.0.1,localhost`): full suite (`3616 passed, 23 skipped`, 1 stale `trace_graph.json` before rebuild, re-verified clean after rebuild), `mypy 1.14.1` (`Success: no issues found in 52 source files`), `ruff check .` (0.15.20, clean), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, `scripts/process_gate.py ci --base origin/main --head HEAD`.

Levers reviewed: `one-verdict`, `single-source-of-truth`, `ambiguous-signals`, `outage-is-not-a-finding`, `identity-not-label`, `grep-for-siblings`, `prove-it-fails-first`, `test-the-contract`, `every-line-earns-its-place`, `docs-match-behaviour`, `read-once`, `run-the-gates-ci-lists`

KG query: kg:07cf56db021e

## Pass 3 — findings: 0

A5 (`safety-switches`): off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL` declared, warn-and-allow on DB unreachable; `complete_stream` parity), MCP drift check (`mcp_pin.static_problems`) in `process_gate.py` for every tenant, and https-or-loopback enforcement on model egress (`llm_gateway.py`, `provider_dispatch.py`, `cost_router.py`). Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 4 — findings: 0

A5 follow-up (`safety-switches`): extracted `load_module_from_path` in `scripts/_shared.py` so `scripts/process_gate.py::_mcp_problems` keeps `spec_from_file_location` single-sourced in `_shared.py`. Checked against `docs/review-levers.md`; no regressions. Nothing new.

## Pass 5 — findings: 0

A6 (`code-health-v1`): warning-only code-health size/complexity budgets in `workflow-templates/ci-python-fastapi.yml` and `workflow-templates/ci-ts-react.yml` (D5), plus `portal/` ESLint (`eslint-config-next`, `npm run lint`, code-health rules at `warn`) wired into `.github/workflows/self-test.yml` and `THIRD_PARTY_LICENSES.md`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 6 — findings: 0

A7 (`article50-marking`): `compliance.marking_headers()` wired into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (plus migration to `agentsmith.*` package imports), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`; `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 7 — findings: 0

P1 (`install-conformance-and-trace-flush`): pinned `contract/gate/v1/cases.json` and `agentsmith conformance --port gate` in release build/install checks, added `agentsmith.tracing.flush_tracing()`, prevented open-pipe stdin hangs in `agentsmith/cli.py::_cmd_security()` and `scripts/security_port.py`, and refreshed KG/trace graphs. Checked against `docs/review-levers.md`; targeted and full pytest, `ruff check .`, and `mypy` pass; no regressions. Nothing new.

## Pass 8 — findings: 0

Re-reviewed `scripts/test/test_compliance_port.py` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.

## Pass 9 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): scripts/_shared.py loads pure-stdlib URL/dotenv/stack/stdin helpers from agentsmith/_stdlib.py via load_module_from_path; eval verdict calibration unchanged. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 10 — findings: 0

Re-reviewed scripts/test/test_telemetry_contract.py after Slice 3c (`split-llm-gateway`): module decomposition preserves all public symbols, re-exports, telemetry/span attributes, kill-switch and egress invariants, `REVIEWED_DYNAMIC` inventory, and `mutation_catalogue.py` targets (`degraded_defaults` 12/12 + `ops_contract` 7/7 caught). See `.agent-rfc/reviews/split-llm-gateway.md`.

## Pass 11 — findings: 0

Re-reviewed after `invariants-not-instances` B1 (Phase B `s44`): `templates/agent-rules.yaml` 1.1.0 strengthens pillars P4, P13, P14 and P15 and adds one `records.design_start` line (`templates/governance.json` regenerated), and `scripts/test/test_generate_ide_config_governance.py` gains `test_every_ide_rule_file_names_the_invariants_section` and `test_the_four_pillars_carry_the_invariants` (no existing test changed). The largest rendered rule file is 2,831 of the 3,000 tokens `scripts/test/test_context_budget.py` allows. Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/invariants-not-instances.md` Passes 48–49.

## Pass 12 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Pass 13 — findings: 0

Re-checked for commit B2 of `.agent-rfc/designs/invariants-not-instances.md` (`feat(gate): a design states its invariants`, 2026-12-22), which changes `scripts/test/test_invariants_section.py`, `scripts/test/test_process_gate.py` in this design's scope: the `invariants` mode is passed through every gate route, `## Invariants` and the sign-off's Groups 8–11, `Oracle:` and `Ran on:` are checked where it is on, and a blank sign-off field no longer reads the next line. Checked against `docs/review-levers.md`; nothing this design built is changed in behaviour where the mode is off, and its tests pass. The same commit sets this design to `status: done`: its commits are on `main`. Nothing new.
