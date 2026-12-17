# Review: code-health-v1

Phase A item A6 (burn-down `s40`): size and complexity budgets in tenant CI templates (`workflow-templates/ci-python-fastapi.yml` via Ruff `C901`/`PLR0911`/`PLR0912`/`PLR0913`/`PLR0915`; `workflow-templates/ci-ts-react.yml` via pinned `eslint@9.39.5` + `typescript-eslint@8.56.0` in `$RUNNER_TEMP` enforcing `complexity`, `max-lines`, `max-lines-per-function`, `max-depth`, `max-params`, `max-statements`), warning only per owner decision D5 (4.1.1 warns, 4.2.0 fails); plus ESLint (`eslint-config-next`, `npm run lint`, code-health rules at `warn`) wired into `portal/` and `.github/workflows/self-test.yml`. Branch `feat/a6-code-health` on `origin/main` `0e11736`.

## Pass 1 — findings: 2

Against `docs/review-levers.md`, over the full staged diff:

1. **`portal/test/scripts.test.ts` only asserted rule names in `portal/eslint.config.mjs` without pinning the 6 budget thresholds against `workflow-templates/ci-ts-react.yml`** (`pin-unremovable-duplicates`). Fixed: imported both `portal/eslint.config.mjs` and the extracted `ci-ts-react.yml` config in `portal/test/scripts.test.ts`, asserting exact equality of all 6 budgets (`complexity: 10`, `max-lines: 300`, `max-lines-per-function: 60`, `max-depth: 4`, `max-params: 5`, `max-statements: 50`) with `"warn"` in `portal/` and `"error"` (under `continue-on-error: true` + `::warning::`) in `ci-ts-react.yml`.
2. **`scripts/test/test_workflow_template_wiring.py::test_python_code_health_step_catches_over_budget_and_passes_clean` placed `import shutil` and `import subprocess` inside the test body instead of module scope** (`every-line-earns-its-place`). Fixed: moved both imports to module top.

## Pass 2 — findings: 0

Re-read the full diff after Pass 1's fixes:
- `workflow-templates/ci-python-fastapi.yml`: `"Code health (size & complexity, warning only)"` uses already-pinned `ruff==0.15.20`, runs `--select C901,PLR0911,PLR0912,PLR0913,PLR0915 .`, emits `::warning title=Code health budget exceeded::` on non-zero exit, and sets `continue-on-error: true` per D5.
- `workflow-templates/ci-ts-react.yml`: `"Code health (size & complexity, warning only)"` installs pinned `"eslint@9.39.5"` and `"typescript-eslint@8.56.0"` into `$RUNNER_TEMP/agentsmith-eslint` (`--no-save --no-package-lock --silent`, never touching the tenant's repository or `node_modules`), runs the 6 size/complexity rules, emits `::warning title=Code health budget exceeded::` on breach, and sets `continue-on-error: true` per D5.
- `portal/`: `portal/package.json` adds `"lint": "eslint ."` (without `next lint`), `eslint@^9.39.5`, and `eslint-config-next@16.4.5`; `portal/eslint.config.mjs` enables `core-web-vitals`, `typescript`, `@typescript-eslint/no-unused-vars` (`^_`), and the 6 D5 code-health rules at `"warn"`. `portal/lib/useDarkMode.ts` deduplicates the `MutationObserver` + `document.documentElement` `dark` check across `CostChart.tsx` and `ThemeToggle.tsx` (fixing `react-hooks/set-state-in-effect`); `dlq/page.tsx` escapes `&apos;`; `dlqCostWidget.test.ts` replaces 4 `any` casts with `typeof fetch` + `new Response(...)`; `postcss.config.mjs` names default export; `tracing.test.ts` removes unused `trace`.
- `.github/workflows/self-test.yml` + `docs/validation-checklist.md`: `npm run lint` tagged `# agentsmith:gate no-services` in `portal` job and synced via `scripts/generate-ide-config.py --gates`.
- `THIRD_PARTY_LICENSES.md` + `scripts/test/test_agpl_compliance.py`: regenerated from `portal/package-lock.json` via `scripts/third_party_notices.py`; three new dev-only transitive licenses (`BlueOak-1.0.0`, `Python-2.0` / PSF-2.0, `CC0-1.0`) explicitly recorded for owner confirmation.
- `ruff 0.15.20`, `mypy 1.14.1`, `portal` `npm run lint` (0 errors, 47 D5 code-health warnings), `npx tsc --noEmit`, `npm test`, and `npm run build` all pass.
Nothing new.

## Pass 3 — findings: 0

Re-reviewed `portal/package.json, portal/test/auditCoverage.test.ts` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.

## Sign-off

Group 1 · DRY & shared code           [x] checked — `portal/lib/useDarkMode.ts` deduplicates `CostChart.tsx` and `ThemeToggle.tsx` DOM `dark` class observation; `portal/test/scripts.test.ts` pins the 6 TypeScript code-health budgets between `portal/eslint.config.mjs` and `workflow-templates/ci-ts-react.yml`.
Group 2 · Quality / safety            [x] checked — `useSyncExternalStore` keeps `ThemeToggle` SSR hydration-safe (`null` server snapshot) and eliminates `react-hooks/set-state-in-effect`; `ci-ts-react.yml` installs tooling into `$RUNNER_TEMP`, never mutating tenant lockfiles or `node_modules`.
Group 3 · Architecture / hygiene      [x] checked — `docs/PRODUCT_BACKLOG.md` (A6 done, portal lint closed, B7 move-to-failure noted), `docs/PRODUCT_ARCHIVE.md`, `docs/validation-checklist.md`, `CHANGELOG.md` (Unreleased), `THIRD_PARTY_LICENSES.md`, and both graphs updated in the same commit.
Group 4 · Process                     [x] checked — design written before source edits; two review passes to 0 findings; all 11 overlapping active review records updated with non-duplicate pass numbers and matching `KG query:`.
Group 5 · Intuitive UI                [x] checked — `ThemeToggle.tsx` and `CostChart.tsx` preserve identical rendered controls/colors via `useIsDark`; `dlq/page.tsx` renders identical copy with `&apos;`; verified via `next build` + `tsc --noEmit` (interactive browser toggle not run in headless CLI).
Group 6 · Signal integrity            [x] checked — `test_python_code_health_step_catches_over_budget_and_passes_clean` and `portal/test/scripts.test.ts` execute real `ruff` and `eslint` against both clean and over-budget inputs; CI templates emit `::warning title=Code health budget exceeded::` rather than swallowing non-zero exits silently.
Group 7 · Auth & session integrity    [x] n/a — no auth or session code changed.
Group 8 · Security engineering        [x] checked — `ruff 0.15.20`, `mypy 1.14.1`, `npm run lint` (0 errors), and `npx tsc --noEmit` clean; `eslint` and `typescript-eslint` versions pinned in `ci-ts-react.yml` and locked in `portal/package-lock.json`; `THIRD_PARTY_LICENSES.md` regenerated.
Group 9 · Regulation & compliance     [x] checked — `THIRD_PARTY_LICENSES.md` and `scripts/test/test_agpl_compliance.py` updated for `portal/package-lock.json` additions (`BlueOak-1.0.0`, `Python-2.0`, `CC0-1.0` dev-only transitive licenses flagged for owner confirmation).
Group 10 · Code optimisation          [x] checked — `useSyncExternalStore` replaces per-component `useState` + `useEffect` in `ThemeToggle`/`CostChart`.

Defect kind and siblings checked: size/complexity budgets across Python (`workflow-templates/ci-python-fastapi.yml`) and TypeScript (`workflow-templates/ci-ts-react.yml`, `portal/eslint.config.mjs`); React `set-state-in-effect` siblings (`CostChart.tsx` and `ThemeToggle.tsx`, both unified onto `portal/lib/useDarkMode.ts`); `@typescript-eslint/no-explicit-any` in `portal/test/` (`dlqCostWidget.test.ts`). What the fix does NOT cover: promoting code-health from warning to failure (Phase B item `B7`, D5) and duplication detection (Phase B).
Tests added/updated:       `scripts/test/test_workflow_template_wiring.py`, `portal/test/scripts.test.ts`, `portal/test/dlqCostWidget.test.ts`, `portal/test/tracing.test.ts`.
Reproduced before fixing:  yes — new tests in `test_workflow_template_wiring.py` (4 failed) and `portal/test/scripts.test.ts` (1 failed) failed before edits, and initial ESLint run surfaced 7 real errors in `portal/` (`prove-it-fails-first`).
Mutation-checked:          yes, by hand — removing `continue-on-error: true`, `::warning::`, or budget rules fails `test_workflow_template_wiring.py` / `portal/test/scripts.test.ts`; clean vs over-budget fixture runs verify both `ruff` and `eslint` catch violations.
Fixtures re-pinned:        `THIRD_PARTY_LICENSES.md`, `docs/validation-checklist.md`, `.agent-rfc/fixtures/knowledge_graph.json` (`origin/main` timestamps restored on unchanged nodes), `.agent-rfc/fixtures/trace_graph.json`.
Performance measured:      n/a (static CI lint checks only).
Security gates:            `ruff 0.15.20` clean; `mypy 1.14.1` clean (52 files); `npm run lint` 0 errors; `scripts/test/test_agpl_compliance.py` passing (with 3 new dev-only transitive licenses flagged for owner confirmation).
Compliance evidence:       n/a
Manual-only levers:        `keyboard-and-screen-reader-operable` / interactive theme toggle click in live browser (`ThemeToggle.tsx` / `CostChart.tsx` verified via `tsc --noEmit`, `eslint`, and `next build`); owner confirmation of the 3 new dev-only npm licenses (`BlueOak-1.0.0`, `Python-2.0`, `CC0-1.0`).
Gates run locally:         Python 3.11 venv (`requirements.lock` + `requirements-lint.txt`, `NO_PROXY=127.0.0.1,localhost`), `mypy 1.14.1` (`Success: no issues found in 52 source files`), `ruff check .` (0.15.20, clean), `portal` (`npm run lint`, `npx tsc --noEmit`, `npm test`, `npm run build`), `scripts/trace_graph.py --check`, `scripts/verify_system.py --check-kg`, `scripts/process_gate.py ci --base origin/main --head HEAD`.

Levers reviewed: `prove-it-fails-first`, `pin-unremovable-duplicates`, `single-source-of-truth`, `every-line-earns-its-place`, `supply-chain-is-pinned`, `run-the-gates-ci-lists`, `test-the-contract`, `ambiguous-signals`, `gate-integrity`

KG query: kg:3324def8ae73


## Pass 4 — findings: 0

Re-reviewed `portal/test/authz.test.ts` and `portal/test/authzSweeps.ts` against `docs/review-levers.md` for P3 (`portal-code-health-cleanup`, `.agent-rfc/designs/portal-code-health-cleanup.md`): all 44 D5 ESLint warnings across `portal/` eliminated via modular refactoring with zero `eslint-disable` suppressions and zero budget changes in `portal/eslint.config.mjs`; `npm run lint` passes with 0 errors and 0 warnings, and `portal/test/scripts.test.ts` (4/4) passes unchanged.
