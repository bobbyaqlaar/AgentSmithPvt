---
status: active
scope:
  - workflow-templates/ci-python-fastapi.yml
  - workflow-templates/ci-ts-react.yml
  - portal/package.json
  - portal/package-lock.json
  - portal/eslint.config.mjs
  - portal/lib/useDarkMode.ts
  - portal/components/CostChart.tsx
  - portal/components/ui/ThemeToggle.tsx
  - portal/app/ops/dlq/page.tsx
  - portal/postcss.config.mjs
  - portal/test/**
  - .github/workflows/self-test.yml
  - scripts/test/test_workflow_template_wiring.py
  - scripts/test/test_agpl_compliance.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/validation-checklist.md
  - CHANGELOG.md
  - THIRD_PARTY_LICENSES.md
---
# Code-health check v1 (warning only, D5) and Ops Portal ESLint (Phase A, A6)

## Problem

Phase A item A6 (burn-down row `s40`, `docs/PRODUCT_BACKLOG.md` › "The launch plan: Phase A, B and C") addresses two missing lint/slop controls before launch:

1. **No size/complexity budget check in tenant CI templates.** Process gates review designs and mutation tests, but nothing measures function size, file size, or cyclomatic complexity in `workflow-templates/ci-python-fastapi.yml` or `workflow-templates/ci-ts-react.yml`. Per owner decision **D5** (2026-12-12), code-health v1 warns in its first release (4.1.1, A6) and promotes to a failing gate in the release after (4.2.0, B7).
2. **No ESLint in `portal/` since Next.js 16 removed `next lint`.** `portal/package.json` has had no `lint` script since `portal-compliance-holds` (R27), and `.github/workflows/self-test.yml` runs `tsc` and tests on `portal/` without ESLint.

## Approach

1. **Python tenant CI template (`workflow-templates/ci-python-fastapi.yml`).**
   - Add a `"Code health (size & complexity, warning only)"` step after `Format check (ruff format)` using the already-installed pinned `ruff==0.15.20`:
     `ruff check --select C901,PLR0911,PLR0912,PLR0913,PLR0915 .`
     (McCabe complexity > 10, returns > 6, branches > 12, args > 5, statements > 50; respects tenant `pyproject.toml`/`ruff.toml` exclusions and overrides).
   - Emit `::warning title=Code health budget exceeded::...` on breach and set `continue-on-error: true` per D5 (warns in 4.1.1; promotes to blocking in 4.2.0).

2. **TypeScript tenant CI template (`workflow-templates/ci-ts-react.yml`).**
   - Add a `"Code health (size & complexity, warning only)"` step after `Lint` that installs pinned `eslint@9.39.5` and `typescript-eslint@8.56.0` into `"${RUNNER_TEMP:-/tmp}/agentsmith-eslint"` (`--no-save --no-package-lock`, never mutating the tenant's repository, `package.json`, lockfile, or `node_modules` — works identically for npm, pnpm, oxlint, or unconfigured tenants) with an inline flat config enforcing `complexity` (10), `max-lines` (300, skipping blanks/comments), `max-lines-per-function` (60, skipping blanks/comments, including IIFEs), `max-depth` (4), `max-params` (5), and `max-statements` (50).
   - Emit `::warning title=Code health budget exceeded::...` on breach and set `continue-on-error: true` per D5.

3. **Ops Portal ESLint (`portal/`) and Self-Test (`.github/workflows/self-test.yml`).**
   - Add `"lint": "eslint ."` to `portal/package.json` (never calling `next lint`, holding `portal/test/scripts.test.ts`), with pinned/locked `eslint` (`^9.39.5`) and `eslint-config-next` (`16.4.5`).
   - Add `portal/eslint.config.mjs` extending `eslint-config-next/core-web-vitals` and `eslint-config-next/typescript`, configuring `@typescript-eslint/no-unused-vars` (`argsIgnorePattern: "^_"`, `varsIgnorePattern: "^_"`, `ignoreRestSiblings: true`), and enabling the six code-health rules at `"warn"` level per D5 (`eslint .` fails on real React/Next/TS errors and warns on size/complexity breaches).
   - Fix the 7 pre-existing ESLint errors and non-budget warnings surfaced in `portal/`:
     - `portal/app/ops/dlq/page.tsx`: escape unescaped apostrophe (`&apos;`).
     - `portal/lib/useDarkMode.ts`: extract one shared `"use client"` `useSyncExternalStore` hook observing `document.documentElement`'s `dark` class, replacing the `useEffect` + `setState` calls in both `portal/components/CostChart.tsx` and `portal/components/ui/ThemeToggle.tsx` (eliminating duplication and `react-hooks/set-state-in-effect`).
     - `portal/test/dlqCostWidget.test.ts`: replace the 4 `any` casts in `globalThis.fetch` mocks with `typeof fetch` + `new Response(...)` (matching line 246 in the same file).
     - `portal/test/tracing.test.ts` & `portal/postcss.config.mjs`: remove unused `trace` import and name the default export object.
   - Wire `npm run lint` as a `# agentsmith:gate no-services` step in `.github/workflows/self-test.yml`'s `portal` job and regenerate `docs/validation-checklist.md` (`scripts/generate-ide-config.py --gates`).
   - Regenerate `THIRD_PARTY_LICENSES.md` via `scripts/third_party_notices.py` and record the two newly pulled dev-only transitive licenses (`Python-2.0` on `argparse` via `eslint`/`js-yaml`, SPDX alias of already-reviewed `PSF-2.0`; `CC0-1.0` on `language-subtag-registry` via `eslint-config-next`/`eslint-plugin-jsx-a11y`) in `scripts/test/test_agpl_compliance.py` for owner review.

4. **Backlog, Archive, Changelog.**
   - Update `docs/PRODUCT_BACKLOG.md` (A6 done, portal lint open item closed, code-health section updated for A6 warning-only vs B7 blocking), `docs/PRODUCT_ARCHIVE.md`, and `CHANGELOG.md` (`Unreleased`).

## Pillars

- P1 applies — this design (`.agent-rfc/designs/code-health-v1.md`), written before source edits; Phase A item A6 (`s40`). Review record at `.agent-rfc/reviews/code-health-v1.md`.
- P2 applies — reuses pinned `ruff==0.15.20` in `workflow-templates/ci-python-fastapi.yml` and adds `portal/lib/useDarkMode.ts` to deduplicate DOM `dark` class observation across `portal/components/CostChart.tsx` and `portal/components/ui/ThemeToggle.tsx`; adds `eslint` and `eslint-config-next` to `portal/package.json` (documented in `## Dependencies` and `THIRD_PARTY_LICENSES.md`).
- P3 n/a — no runtime command, route, hook, or LLM span added.
- P4 applies — contract and behavioral tests in `scripts/test/test_workflow_template_wiring.py` (verifying Python Ruff and TS ESLint code-health steps warn-only via `continue-on-error: true`, and executing both configs against clean vs over-budget fixtures so breaches are proven caught) and `portal/test/scripts.test.ts` (asserting `npm run lint` uses `eslint` without `next lint` and `portal/eslint.config.mjs` sets the D5 code-health rules to `"warn"`).
- P7 applies — `"use client"` on `portal/lib/useDarkMode.ts`, `portal/components/CostChart.tsx`, and `portal/components/ui/ThemeToggle.tsx`; removes all `any` types in `portal/test/dlqCostWidget.test.ts`; `npx tsc --noEmit` and `npm run lint` clean.
- P8 n/a — no OTLP wire attributes changed.
- P9 n/a — no orchestration or checkpointer changes.
- P10 n/a — no LLM call or routing changes.
- P11 n/a — static lint rules and local DOM class check only; no untrusted input parsed.
- P12 n/a — no credentials or secrets touched.
- P13 applies — existing blocking lint/type gates remain blocking (`Lint (ruff)`, `Lint`, `npx tsc --noEmit`, and `npm run lint` on ESLint errors); code-health budget checks explicitly warn without weakening existing gates per D5; `scripts/test/test_agpl_compliance.py` keeps explicit license review tracking.
- P14 applies — `THIRD_PARTY_LICENSES.md`, `docs/validation-checklist.md`, `.agent-rfc/fixtures/knowledge_graph.json` (restoring `origin/main` timestamps on unchanged nodes), and `.agent-rfc/fixtures/trace_graph.json` are refreshed in the same commit.
- P15 applies — code-health CI steps emit explicit `::warning title=Code health budget exceeded::` annotations on non-zero linter exit rather than silently swallowing breaches; `test_workflow_template_wiring.py` tests both clean pass and over-budget failure.
- P16 n/a — CI lint steps and client UI theme hook only; no multi-step recovery ladder.

## Deviations

none

## Dependencies

Direct (`portal/package.json` `devDependencies` only — not shipped in production standalone runtime):
- `eslint` (`^9.39.5`, MIT)
- `eslint-config-next` (`16.4.5`, MIT)

Transitive (`portal/package-lock.json` `devDependencies` only — all 301 direct + transitive lockfile entries recorded in `THIRD_PARTY_LICENSES.md`; dev-only `@isaacs/nonrecursive-glob-match` under `BlueOak-1.0.0`, `argparse` under `Python-2.0`, and `language-subtag-registry` under `CC0-1.0` flagged in `scripts/test/test_agpl_compliance.py` for owner confirmation):
`@babel/code-frame`, `@babel/compat-data`, `@babel/core`, `@babel/core/node_modules/semver`, `@babel/generator`, `@babel/helper-compilation-targets`, `@babel/helper-compilation-targets/node_modules/semver`, `@babel/helper-globals`, `@babel/helper-module-imports`, `@babel/helper-module-transforms`, `@babel/helper-string-parser`, `@babel/helper-validator-identifier`, `@babel/helper-validator-option`, `@babel/helpers`, `@babel/parser`, `@babel/template`, `@babel/traverse`, `@babel/types`, `@eslint-community/eslint-utils`, `@eslint-community/eslint-utils/node_modules/eslint-visitor-keys`, `@eslint-community/regexpp`, `@eslint/config-array`, `@eslint/config-helpers`, `@eslint/core`, `@eslint/eslintrc`, `@eslint/js`, `@eslint/object-schema`, `@eslint/plugin-kit`, `@humanfs/core`, `@humanfs/node`, `@humanfs/types`, `@humanwhocodes/module-importer`, `@humanwhocodes/retry`, `@isaacs/nonrecursive-glob-match`, `@jridgewell/remapping`, `@next/eslint-plugin-next`, `@next/eslint-plugin-next/node_modules/@eslint-community/eslint-utils`, `@next/eslint-plugin-next/node_modules/eslint-visitor-keys`, `@next/eslint-plugin-next/node_modules/fast-glob`, `@next/eslint-plugin-next/node_modules/glob-parent`, `@nolyfill/is-core-module`, `@rtsao/scc`, `@types/estree`, `@types/json-schema`, `@types/json5`, `@typescript-eslint/eslint-plugin`, `@typescript-eslint/eslint-plugin/node_modules/ignore`, `@typescript-eslint/parser`, `@typescript-eslint/project-service`, `@typescript-eslint/scope-manager`, `@typescript-eslint/tsconfig-utils`, `@typescript-eslint/type-utils`, `@typescript-eslint/types`, `@typescript-eslint/typescript-estree`, `@typescript-eslint/typescript-estree/node_modules/balanced-match`, `@typescript-eslint/typescript-estree/node_modules/brace-expansion`, `@typescript-eslint/typescript-estree/node_modules/minimatch`, `@typescript-eslint/utils`, `@typescript-eslint/visitor-keys`, `@typescript-eslint/visitor-keys/node_modules/eslint-visitor-keys`, `@unrs/resolver-binding-android-arm-eabi`, `@unrs/resolver-binding-android-arm64`, `@unrs/resolver-binding-darwin-arm64`, `@unrs/resolver-binding-darwin-x64`, `@unrs/resolver-binding-freebsd-x64`, `@unrs/resolver-binding-linux-arm-gnueabihf`, `@unrs/resolver-binding-linux-arm-musleabihf`, `@unrs/resolver-binding-linux-arm64-gnu`, `@unrs/resolver-binding-linux-arm64-musl`, `@unrs/resolver-binding-linux-loong64-gnu`, `@unrs/resolver-binding-linux-loong64-musl`, `@unrs/resolver-binding-linux-ppc64-gnu`, `@unrs/resolver-binding-linux-riscv64-gnu`, `@unrs/resolver-binding-linux-riscv64-musl`, `@unrs/resolver-binding-linux-s390x-gnu`, `@unrs/resolver-binding-linux-x64-gnu`, `@unrs/resolver-binding-linux-x64-musl`, `@unrs/resolver-binding-openharmony-arm64`, `@unrs/resolver-binding-win32-arm64-msvc`, `@unrs/resolver-binding-win32-ia32-msvc`, `@unrs/resolver-binding-win32-x64-msvc`, `acorn`, `acorn-jsx`, `ajv`, `ansi-styles`, `argparse`, `aria-query`, `array-buffer-byte-length`, `array-includes`, `array.prototype.findlast`, `array.prototype.findlastindex`, `array.prototype.flat`, `array.prototype.flatmap`, `array.prototype.tosorted`, `arraybuffer.prototype.slice`, `ast-types-flow`, `async-function`, `available-typed-arrays`, `axe-core`, `axobject-query`, `balanced-match`, `brace-expansion`, `call-bind`, `call-bind-apply-helpers`, `call-bound`, `callsites`, `chalk`, `color-convert`, `color-name`, `concat-map`, `convert-source-map`, `cross-spawn`, `damerau-levenshtein`, `data-view-buffer`, `data-view-byte-length`, `data-view-byte-offset`, `debug`, `deep-is`, `define-data-property`, `define-properties`, `doctrine`, `dunder-proto`, `emoji-regex`, `es-abstract`, `es-abstract-get`, `es-define-property`, `es-iterator-helpers`, `es-object-atoms`, `es-set-tostringtag`, `es-shim-unscopables`, `es-to-primitive`, `escape-string-regexp`, `eslint`, `eslint-config-next`, `eslint-config-next/node_modules/globals`, `eslint-import-resolver-node`, `eslint-import-resolver-node/node_modules/debug`, `eslint-import-resolver-node/node_modules/resolve`, `eslint-import-resolver-typescript`, `eslint-module-utils`, `eslint-module-utils/node_modules/debug`, `eslint-plugin-import`, `eslint-plugin-import/node_modules/debug`, `eslint-plugin-import/node_modules/semver`, `eslint-plugin-jsx-a11y`, `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-react/node_modules/resolve`, `eslint-plugin-react/node_modules/semver`, `eslint-scope`, `eslint-visitor-keys`, `espree`, `esquery`, `esrecurse`, `estraverse`, `esutils`, `fast-deep-equal`, `fast-json-stable-stringify`, `fast-levenshtein`, `file-entry-cache`, `find-up`, `flat-cache`, `flatted`, `for-each`, `function.prototype.name`, `functions-have-names`, `generator-function`, `gensync`, `get-intrinsic`, `get-proto`, `get-symbol-description`, `get-tsconfig`, `globals`, `globalthis`, `gopd`, `has-bigints`, `has-flag`, `has-property-descriptors`, `has-proto`, `has-symbols`, `has-tostringtag`, `hermes-estree`, `hermes-parser`, `ignore`, `import-fresh`, `imurmurhash`, `internal-slot`, `is-array-buffer`, `is-async-function`, `is-bigint`, `is-boolean-object`, `is-bun-module`, `is-callable`, `is-data-view`, `is-date-object`, `is-document.all`, `is-finalizationregistry`, `is-generator-function`, `is-map`, `is-negative-zero`, `is-number-object`, `is-regex`, `is-set`, `is-shared-array-buffer`, `is-string`, `is-symbol`, `is-typed-array`, `is-weakmap`, `is-weakref`, `is-weakset`, `isarray`, `isexe`, `iterator.prototype`, `js-yaml`, `jsesc`, `json-buffer`, `json-schema-traverse`, `json-stable-stringify-without-jsonify`, `json5`, `jsx-ast-utils`, `keyv`, `language-subtag-registry`, `language-tags`, `levn`, `locate-path`, `lodash.merge`, `lru-cache`, `math-intrinsics`, `minimatch`, `minimist`, `ms`, `napi-postinstall`, `natural-compare`, `node-exports-info`, `node-exports-info/node_modules/semver`, `object-inspect`, `object-keys`, `object.assign`, `object.entries`, `object.fromentries`, `object.groupby`, `object.values`, `optionator`, `own-keys`, `p-limit`, `p-locate`, `parent-module`, `path-exists`, `path-key`, `possible-typed-array-names`, `prelude-ls`, `punycode`, `reflect.getprototypeof`, `regexp.prototype.flags`, `resolve-from`, `resolve-pkg-maps`, `safe-array-concat`, `safe-push-apply`, `safe-regex-test`, `set-function-length`, `set-function-name`, `set-proto`, `shebang-command`, `shebang-regex`, `side-channel`, `side-channel-list`, `side-channel-map`, `side-channel-weakmap`, `stable-hash`, `stop-iteration-iterator`, `string.prototype.includes`, `string.prototype.matchall`, `string.prototype.repeat`, `string.prototype.trim`, `string.prototype.trimend`, `string.prototype.trimstart`, `strip-bom`, `strip-json-comments`, `supports-color`, `ts-api-utils`, `tsconfig-paths`, `tsconfig-paths/node_modules/json5`, `type-check`, `typed-array-buffer`, `typed-array-byte-length`, `typed-array-byte-offset`, `typed-array-length`, `typescript-eslint`, `unbox-primitive`, `unrs-resolver`, `uri-js`, `which`, `which-boxed-primitive`, `which-builtin-type`, `which-collection`, `which-typed-array`, `word-wrap`, `yallist`, `yocto-queue`, `zod`, `zod-validation-error`.

CI-only ephemeral tooling (`workflow-templates/ci-ts-react.yml` installs into `${RUNNER_TEMP}`):
- `eslint@9.39.5`, `typescript-eslint@8.56.0`

## Levers

- `prove-it-fails-first` — run template and portal lint tests against clean and over-budget inputs before/after edits, and fix all 7 pre-existing `portal/` ESLint errors surfaced on first run.
- `single-source-of-truth` — `portal/lib/useDarkMode.ts` holds the single `document.documentElement` `dark` observer; `portal/eslint.config.mjs` and `ci-ts-react.yml` share the exact same 6 code-health budget thresholds (`complexity: 10`, `max-lines: 300`, `max-lines-per-function: 60`, `max-depth: 4`, `max-params: 5`, `max-statements: 50`).
- `every-line-earns-its-place` — minimal inline Ruff/ESLint steps in CI templates without adding config files to every tenant scaffold.
- `supply-chain-is-pinned` — `eslint@9.39.5` and `typescript-eslint@8.56.0` pinned in `ci-ts-react.yml`; `portal/package-lock.json` locks all devDependencies; `THIRD_PARTY_LICENSES.md` regenerated from lockfiles.
- `run-the-gates-ci-lists` — `npm run lint` tagged `# agentsmith:gate no-services` in `.github/workflows/self-test.yml` and synced into `docs/validation-checklist.md`.
