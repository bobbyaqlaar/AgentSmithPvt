# Review: provider-outside-workspace

Design: `.agent-rfc/designs/provider-outside-workspace.md`. `setup-agentsmith` moves the provider's checkout out of the
tenant's workspace, so the `ts-react` and `ts-react-pnpm` scratch tenants' `vitest run` no longer collects AgentSmith's
own tests.

**Reproduced first.** Both tenants were built with `.github/scratch-tenants/build.sh` from this checkout, and the
rendered CI job's own steps were run in order by a script that clones the provider where the workflow does. Before
the fix the `ts-react` job failed at "Unit tests" with the failures of run 52753902256 (32 failed files, all under
`.agentsmith-provider/`). The `ts-react-pnpm` job was not reproduced before the fix: this machine's corepack cannot run
pnpm 12.4.1, so it stopped at the install. Its GitHub run 52753945841 fails at the same step.

**After the fix**, each from a fresh build:

| Tenant, workflow | Result |
|---|---|
| `ts-react`, CI | all steps pass; Vitest: 1 file, 1 test, the tenant's own |
| `ts-react-pnpm`, CI (pnpm 12.4.1 through npx) | all steps pass; Vitest: 1 file, 1 test |
| `python-fastapi`, CI (uses `install-python-deps` after the move) | all steps pass |
| `ts-react`, "AgentSmith gates" and "Security (declared provider)" | all steps pass |

"Code health" (warning only) went from 5 problems to 1, the tenant's own `src/App.tsx`. The local runs used Node
22.17.1 where the template pins 20, and skipped the steps that are GitHub's (`setup-node`, `setup-python`, uploads).

## Pass 1 — findings: 3

Against `docs/review-levers.md`, by re-reading the diff.

1. **`adopt._provider_checkout`'s docstring said the git exclude keeps the provider from "linters"**
   (`docs-match-behaviour`). True of ruff and oxlint, false of ESLint, and the belief behind this defect. It now says
   what the exclude reaches and what the setup action does.
2. **The action's new comment said no test runner or linter reads `.git/info/exclude`** (`honest-assurance`). ruff and
   oxlint do. It now names the tools that do not.
3. **A test line over ruff's length limit** (`run-the-gates-ci-lists`). Split.

Checked and not a finding:

- *The post steps.* `actions/checkout`'s cleanup returns when `<path>/.git/config` is missing (`v4`,
  `src/git-source-provider.ts`). The runner calls `LoadAction` at every stage, post included
  (`src/Runner.Worker/ActionRunner.cs`), so the definitions are put back. Neither can be run here; both were read.
- *Jest collects dot directories too.* `jest --listTests` (30) over a tenant with one test under
  `.agentsmith-provider/` lists it.
- *A setup step run twice, or a self-hosted runner's next job.* The second step uses the moved copy; a new job's
  checkout replaces the directory and the move starts by removing the old copy.
- *The path is written twice, in the action and in `adopt.PROVIDER_CHECKOUT`* (`pin-unremovable-duplicates`). An action
  cannot import it. The tests run the action at the path the renderer writes.
- *A tenant's own script reading `.agentsmith-provider/…`.* It breaks, and the CHANGELOG says to use `$AGENTSMITH_DIR`.

## Pass 2 — findings: 2

The catalogue's mutation suites this change selects, and the tests' own cost.

1. **The new tests copied the whole repository, about 1,270 files, in every case** (`narrow-locally-broad-in-ci`), up to
   8 s a case and paid again in each mutation run of `framework_sync`. The provider under test is now what a setup
   runs plus files a tenant's tools would collect, asserted to include `portal/test/*.test.ts`; the workspace × runs
   grid went from six cases to three that still cover each value.
2. **I1's cases in the design then named a copy of this repository** (`docs-match-behaviour`). They now name the
   provider's own files.

Mutation results: the 13 suites `mutation_check.py --changed-since HEAD` selects, 153 mutations, all caught, on
`ci_tree` exports of the staged tree. The four new ones were run again on their own and are each caught by the test
written for them, not by a timeout. Two things about the runs:

- The harness counts a test that passes `mutation_check`'s 120-second limit as a catch. Later runs printed which test
  caught each mutant, and showed that eight of `security_contract`'s 16 had "died" of its slow whole-repository test
  timing out. Those eight were run again with a 900-second limit and are caught by their own tests. The mutants caught
  before that (about half) were not checked for this. The slow test is not this change's: `private-provider`'s review
  records it.
- They ran one mutant at a time with the likeliest test file first, and the baseline is the full suite below rather
  than a run per suite. The machine was shared with other test runs, and an unsplit run would have taken hours.

## Pass 3 — findings: 0

The whole diff re-read after Pass 2, with the action's script traced for: the first setup in a job, the second, an action
fetched by GitHub, AgentSmith's own repository, a failed `mv` (`set -e` stops the step), and a workspace path with a
space or a symlink. `git grep agentsmith-provider` names no reader of the checkout's other files outside the setup
action: the templates use only `.agentsmith-provider/.github/actions/`. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the move is in the one action every job already runs; the path it compares with is run at the renderer's path by the tests.
Group 2 · Quality / safety — [x] checked — only the exact checkout path is moved; any other root is left alone and tested so.
Group 3 · Architecture / hygiene — [x] checked — no new file, input or dependency; what is left open is backlog `PVT-2`.
Group 4 · Process — [x] checked — design first; CHANGELOG, backlog, `docs/DESIGN.md`, `docs/UserManual.md` and `docs/scratch-tenants.md` updated.
Group 5 · Intuitive UI — [x] n/a — no screen or control.
Group 6 · Signal integrity — [x] checked — the check is not weakened: the same `"$PM" test` runs over the tenant's own files; each new mutant is caught by the test written for it.
Group 7 · Auth & session integrity — [x] n/a — no cookie, bearer or session.
Group 8 · Security engineering — [x] checked — the private source leaves the image build's context; no secret or input is added; every path is quoted.
Group 9 · Regulation & compliance — [x] n/a — no personal data, AI judgement or audit evidence.
Group 10 · Code optimisation — [x] checked — one rename on the runner's disk and a copy of six small files.
Group 11 · Invariants, not instances — [x] checked — the invariant is what the workspace holds, not which tool misread it; the oracle is the test's own file map.
Oracle: `scripts/test/test_private_provider.py::test_after_setup_the_workspace_holds_the_tenant_and_the_action_definitions`, `scripts/test/test_private_provider.py::test_a_provider_that_is_not_the_jobs_checkout_is_left_where_it_is`, `scripts/test/test_private_provider.py::test_every_action_a_job_names_still_resolves_after_setup`
Ran on: ci-tree 115b26eb2331 full all exit 0

Defect kind and siblings checked: a tool reading the provider's files as the tenant's (siblings: Vitest, Jest, ESLint and Docker affected; pytest, go, tsc, ruff and oxlint not). What the fix does not cover: `PVT-2`, and the design's Out of scope.
Tests added: `scripts/test/test_private_provider.py`, 3 tests, 7 cases.
Reproduced before fixing: yes — the `ts-react` job, locally; `ts-react-pnpm` from its GitHub run.
Mutation-checked: yes — 153 of 153 selected catalogue mutations, four of them new
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt by `agentsmith gate kg build`.
Performance measured: n/a.
Security gates: not run here beyond `ruff check .`; `supply-chain.yml` runs them in CI.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: `ruff check .` (0.15.20), `mypy` (1.14.1) and the pillar checks; the full suite through `scripts/ci_tree.py`; the scratch tenants' own CI steps (above).

Build loop (Group 12): `narrow-locally-broad-in-ci` — two test files while building; `one-command-before-push` — the full suite through `ci_tree.py` after the last gated edit; `rebuild-dont-add` — both graphs rebuilt by their command; `dont-redo-finished-work` — a mutant already caught was not run again; `split-by-measured-cost` — mutants split across exports; `generator-reads-the-tree` — nothing rendered changes; `triggers-name-inputs` — no trigger added; `debt-ratchet` — no duplicate added.

Levers reviewed: `grep-for-siblings`, `independent-oracle`, `guards-must-be-able-to-fail`, `test-that-cannot-fail`, `docs-match-behaviour`, `honest-assurance`, `generated-not-reported`, `each-entry-mutated`, `pin-unremovable-duplicates`, `run-the-gates-ci-lists`, `one-command-before-push`

KG query: kg:74f0dcd10a1c

## Pass 4 — findings: 0

A repair asked for by the stop hook, not a change. The hook ran the main checkout's gate code (`cdf04e1`), which predates
`RUNS` edges, so for `1164ae4` it computes the scope `kg:c43b6aab0adb` where the sign-off carries `kg:7416030077f1`, the
scope the commit's own code computes. `1164ae4` passes `process_gate.py ci` from this checkout and from the machine
install. The hook's other line, that `docs/build-loop-playbook.md` is undeclared, has the same cause: `templates/governance.json`
declares it here and not there. `private-provider`'s Pass 5 is the same case. This commit carries `Repairs: 1164ae4105`
and touches only this record and the graph that holds it: no gated file, code, test or verdict.

## Pass 5 — findings: 0

Rebuilt on `main` at `0253697` (`sync-keeps-tenant-record`) by cherry-pick, before any push; `1164ae4` and its repair are
now one commit, so Pass 4's trailer names a commit this branch no longer holds. Two files conflicted: `CHANGELOG.md`, where
both entries stay, and the trace graph, rebuilt by its command. The setup action, `agentsmith/adopt.py` and
`scripts/test/test_private_provider.py` are byte-identical to what Passes 1–3 reviewed. `0253697` adds no reader of the
provider's checkout. On the new tree the full suite ran again (the sign-off's `Ran on:`, 4393 passed, 23 skipped) and so did
this change's four mutants, each caught by its own test; the other 149 were not run again and are CI's.

## Pass 6 — findings: 0

A repair asked for by the stop hook, not a change. The stop hook ran the main checkout's gate code (`cdf04e1`), which predates `RUNS` edges and
so computes another scope (`kg:04b4e95046dc`) than the commit's own code does (`kg:74f0dcd10a1c`). `6fa2050d67` passes `process_gate.py ci` from
this checkout. No gated file, code, test or verdict changes. The hook's line about `docs/build-loop-playbook.md` has the same
cause. This commit carries `Repairs: 6fa2050d67`.

## Pass 7 — findings: 0

`split-heavy-suites` (`.agent-rfc/designs/split-heavy-suites.md`) changes files this design's scope overlaps: the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: the setup action, `agentsmith/adopt.py` and `scripts/test/test_private_provider.py` are unchanged. This design's four mutants stay in the `framework_sync` suite, unedited; the suite now runs in four processes with `test_private_provider.py` before the slow files, and all four are still caught. Its own review is `.agent-rfc/reviews/split-heavy-suites.md`. Nothing new.

## Pass 8 — findings: 0

`scratch-app-format` (`.agent-rfc/designs/scratch-app-format.md`) changes files this design's scope overlaps: both graph fixtures. Checked against `docs/review-levers.md`: the setup action and its tests are unchanged. Its own review is `.agent-rfc/reviews/scratch-app-format.md`. Nothing new.

## Pass 9 — findings: 0

`build-loop-cost` C5 (`.agent-rfc/designs/build-loop-cost.md`) changes files this design's scope overlaps: the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: one suite is added; no composite action or template changes. Its own review is `.agent-rfc/reviews/build-loop-cost.md`, Pass 11 on. Nothing new.
