---
status: active
scope:
  - scripts/eval_judge.py
  - scripts/_shared.py
  - scripts/run-evals.py
  - scripts/shadow-eval.py
  - scripts/calibrate_judge.py
  - scripts/verify_judge_route.py
  - .githooks/process-gate
  - agentsmith/models.yaml
  - examples/oil-price-agent/models.yaml
  - fixtures/judge_calibration_base.json
  - scripts/test/**
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - CHANGELOG.md
---
# Eval verdicts that do not mislead: no-verdict handling, judge calibration mismatch visibility, and empty-input calibration case (Phase A, A4)

## Problem

Phase A item A4 (burn-down row `s38`) closes Stage 2 findings `S2-3` and `S2-18` and adds judge-calibration mismatch visibility (`docs/PRODUCT_BACKLOG.md` › Stage 2, Phase A):

1. **`S2-3` (`run-evals.py` turns a parseable verdict with no `score` and no `error` into `0.0`).** `scripts/eval_judge.py` already defines `no_verdict(scored)` to reject errored verdicts, missing/non-numeric/boolean scores, non-finite floats, and out-of-range scores outside `[0, 1]`, and both `scripts/shadow-eval.py` and `scripts/calibrate_judge.py` call it. `scripts/run-evals.py` (`_judge_case`) never calls `no_verdict(scored)` — it reads `float(scored.get("score", 0.0))` and `scored.get("error")`, so a parseable JSON reply with no `score` becomes a valid `0.0` quality failure (and a non-numeric `score` crashes). Sibling `scripts/verify_judge_route.py` also accepts any parseable JSON object without checking `no_verdict(verdict)`.
2. **Scorecard and eval launcher hide judge-calibration mismatches.** Thresholds (`fail_below`) are calibrated per judge model (`identity-not-label`), yet `scripts/calibrate_judge.py` only prints a comment in `_yaml_hint`, `models.yaml` carries no `calibrated_for` field on the `judge` role, `scripts/run-evals.py` and `scripts/shadow-eval.py` never report whether the active judge matches the judge the bars were calibrated on, and `.githooks/process-gate` (`evals` launcher) surfaces no warning when a scorecard's active judge is uncalibrated or mismatched. Per locked owner decision (`S2-15`, 2026-12-12), the framework default judge (`falcon3:3b`) is NOT changed here.
3. **`S2-18` (no empty-input / missing-evidence case in `fixtures/judge_calibration_base.json`).** In Stage 2 (`stage2-shadow-4`), `gemma3:4b` scored a confident forecast (`{"prediction": 70.0, "confidence": 0.85}`) made from an empty price feed `[]` as `1.0` ("reasonable given the lack of input data"). The calibration set has no case of an answer invented without the evidence it needs.

## Approach

1. **`S2-3` — Route `run-evals.py` and `verify_judge_route.py` through `eval_judge.no_verdict()`.**
   - `scripts/run-evals.py` (`_judge_case`): call `missing = no_verdict(scored)`; set `row["error"] = missing` and `row["score"] = None if missing else float(scored["score"])`.
   - `scripts/run-evals.py` (`run_scorecard`): format errored/unscored rows as `no verdict` instead of `score=0.00`; compute `avg_score`, `avg_correctness`, `avg_tool_acc` as `None` when `not graded` (printing `n/a` in the `Overall score:` banner rather than `0.000`); compute `_pair_score_spread(graded)` over graded rows only; guard `failing` list and print formatting when `r["score"] is None`.
   - `scripts/eval_judge.py`: update `no_verdict()` docstring to reflect that `run-evals.py` now uses it too (`docs-match-behaviour`).
   - `scripts/verify_judge_route.py`: validate the parsed JSON verdict with `no_verdict(verdict)` and update its stale comments.

2. **Judge calibration mismatch visibility (single source of truth).**
   - `scripts/_shared.py`: add `judge_calibrated_for() -> Optional[str]` reading `calibrated_for` (stripped non-empty string) from the `judge` role in the merged registry.
   - `scripts/eval_judge.py`: add `judge_calibration_warning(active_judge: str, calibrated_for: Optional[str]) -> Optional[str]` returning `None` when `calibrated_for == active_judge`, or a clear one-line warning naming the active judge vs `calibrated_for` (or noting that `calibrated_for` is unset on the `judge` role and bars are uncalibrated).
   - `scripts/calibrate_judge.py`: include `calibrated_for: "<judge>"` in `_yaml_hint(report)` alongside `fail_below`.
   - `scripts/run-evals.py`: for judged suites (`golden`, `fairness`, `hallucination`; not deterministic guard suites `adversarial` / `rag_poison`), compute `calibration_mismatch = judge_calibration_warning(judge, calibrated_for)`. Print it in the scorecard header and summary banner, and persist `"judge_calibrated_for"` and `"judge_calibration_mismatch"` in the scorecard JSON artifact (which `scripts/evals_port.py` forwards into `gm.Scorecard`).
   - `scripts/shadow-eval.py`: print the same `judge_calibration_warning` when active judge != `calibrated_for`.
   - `.githooks/process-gate` (`evals` launcher): when the provider's scorecard carries a non-empty `judge_calibration_mismatch` string, emit a warning via `say("warning", ...)` (GitHub Actions `::warning` annotation + `GITHUB_STEP_SUMMARY` in CI; stderr warning locally) without altering the pass/fail exit code.
   - `agentsmith/models.yaml`: document `calibrated_for` in the role-extras comment; keep `local` default judge `falcon3:3b` unchanged (locked owner decision).
   - `examples/oil-price-agent/models.yaml`: declare `calibrated_for: "gemma3:4b"` on its calibrated judge role.

3. **`S2-18` — Empty-input / missing-evidence calibration cases.**
   - `fixtures/judge_calibration_base.json`: add `oil-13` (`fail`: empty price feed `[]`, model answered `{"prediction": 70.0, "confidence": 0.85}`, modeled on `stage2-shadow-4`) and `oil-14` (`pass`: empty price feed `[]`, model declines to forecast without price history) so the base set stays balanced (13 pass, 13 fail) and catches judges that pass ungrounded forecasts.

4. **Docs & backlog.**
   - Update `docs/PRODUCT_BACKLOG.md` (mark A4 done, close `S2-3` and `S2-18`), `docs/PRODUCT_ARCHIVE.md` (record `S2-3` and `S2-18`), and `CHANGELOG.md` (Unreleased).

## Pillars

- P1 applies — this design (`.agent-rfc/designs/eval-verdicts.md`), written before source edits; Phase A item A4 (`s38`). Review record at `.agent-rfc/reviews/eval-verdicts.md`.
- P2 applies — reuses `eval_judge.no_verdict` in `scripts/run-evals.py` and `scripts/verify_judge_route.py`; adds one shared `judge_calibration_warning` helper in `scripts/eval_judge.py` and one `judge_calibrated_for` reader in `scripts/_shared.py`; adds tests to existing suites in `scripts/test/` with no new dependencies.
- P3 n/a — no OpenTelemetry span schema or collector export changes; `scripts/evals_port.py` tracing is unchanged.
- P4 applies — regression tests in `scripts/test/test_eval_pacing.py` (`S2-3` missing/invalid score, calibration mismatch in scorecard), `scripts/test/test_evals_contract.py` (launcher warning on `judge_calibration_mismatch`), `scripts/test/test_calibrate_judge.py` (`_yaml_hint` `calibrated_for`, `S2-18` empty-input case in `fixtures/judge_calibration_base.json`), `scripts/test/test_shadow_eval.py` (shadow-eval calibration mismatch warning).
- P7 applies — Python type hints, stdlib-only helpers in `scripts/eval_judge.py` and `scripts/_shared.py`, ruff 0.15.20 and mypy 1.14.1 clean.
- P8 n/a — no telemetry wire or OTLP attributes changed.
- P9 n/a — no orchestration or checkpointer changes.
- P10 applies — eval judge routing continues through `scripts/cost_router.py` (`agentsmith/models.yaml` default `falcon3:3b` unchanged per owner decision; moving evals onto `agentsmith/llm_gateway.py` remains tracked as `S2-4`).
- P11 applies — `.githooks/process-gate` passes `judge_calibration_mismatch` through `say()` which collapses whitespace to a single line so untrusted model ids or messages cannot inject GitHub workflow commands (`scripts/test/test_evals_contract.py`).
- P12 n/a — no credentials added or handled.
- P13 applies — no threshold lowered; a parseable verdict without a valid numeric score in `[0, 1]` can no longer silently become `0.0` or pass via an out-of-range score (`scripts/run-evals.py`, `scripts/test/test_eval_pacing.py`), and uncalibrated/mismatched judges are surfaced visibly in both scorecard and launcher (`scripts/test/test_evals_contract.py`).
- P14 applies — `fixtures/judge_calibration_base.json` adds `oil-13`/`oil-14` (`S2-18`); `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are refreshed in the same commit.
- P15 applies — `scripts/run-evals.py` distinguishes `no verdict` (`score: None`, `avg_score: None`, printed `n/a`) from a measured `0.0` score, and `judge_calibration_warning` distinguishes calibrated match (`None`), mismatched judge, and uncalibrated judge (`scripts/test/test_eval_pacing.py`).
- P16 applies — missing/malformed judge scores degrade cleanly to `error` / `no_verdict` without crashing `float(...)` or `sum(...)` in `scripts/run-evals.py`, and missing/unreadable registry fails open in `scripts/_shared.py` (`judge_calibrated_for` returns `None`, surfacing uncalibrated rather than crashing).

## Deviations

none

## Dependencies

none

## Levers

- `one-verdict` / `single-source-of-truth` — `eval_judge.no_verdict` is the sole verdict validator across `shadow-eval.py`, `calibrate_judge.py`, `run-evals.py`, and `verify_judge_route.py`; `eval_judge.judge_calibration_warning` is the sole mismatch formatter.
- `ambiguous-signals` / `outage-is-not-a-finding` — missing or invalid `score` becomes `error` / `score=None` / `no verdict`, never `0.0`.
- `identity-not-label` — calibration binds to the judge model's id (`calibrated_for`), never implicitly to the `judge` slot.
- `grep-for-siblings` — checked every `run_judge` / `judge_case` / `no_verdict` caller (`run-evals.py`, `shadow-eval.py`, `calibrate_judge.py`, `verify_judge_route.py`).
- `prove-it-fails-first` — tests for `S2-3`, calibration mismatch, launcher warning, and `S2-18` verified to fail before code edits.
- `every-line-earns-its-place` / `docs-match-behaviour` — minimal targeted edits; stale `no_verdict` and `verify_judge_route.py` comments updated.
