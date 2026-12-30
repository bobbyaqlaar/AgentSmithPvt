---
status: active
scope:
  - .github/actions/setup-agentsmith/action.yml
  - agentsmith/adopt.py
  - scripts/mutation_catalogue.py
  - scripts/test/test_private_provider.py
  - .agent-rfc/fixtures/trace_graph.json
  - .agent-rfc/fixtures/knowledge_graph.json
---
# The provider leaves the tenant's workspace once it is set up

## Problem

The scratch tenants `ts-react` and `ts-react-pnpm` fail in their own CI at "Unit tests" (run 52753902256, on 4.1.4).
The tenant's one test file passes; the 32 failing files are AgentSmith's:
`.agentsmith-provider/portal/test/*.test.ts` and `.agentsmith-provider/templates/in-app-widget/test/widget.test.mjs`.

Since `private-provider`, each job checks AgentSmithPvt out into `.agentsmith-provider/`, **inside** the tenant's
workspace, because `actions/checkout` allows no other place. That design kept it out of the tenant's tree with
`.git/info/exclude`, which only tools that read git's ignore rules honour. Vitest and Jest do not: `vitest run` walks
the directory, finds AgentSmith's own tests and runs them without the portal's dependencies.

Reproduced locally by building both tenants with `build.sh` and running the rendered workflow's own steps in order.
That showed the tests are one symptom of the provider's files being in the workspace:

- **Code health** (`eslint .`, warning only until 4.2.0) reports 5 problems on the tenant, 4 of them in the
  provider's files. In 4.2.0 it blocks, and every TS tenant would fail on code it does not own.
- **A tenant whose own `lint` script is `eslint .`** lints the provider in the blocking "Lint" step. ESLint's flat
  config reads neither `.gitignore` nor `.git/info/exclude`. (The scratch apps use oxlint, which does.)
- **The CD templates** run the setup step and then build the image with Docker context `.`. `.git/info/exclude` is
  not a `.dockerignore`, so a tenant's `COPY . .` would copy the private provider's source into the tenant's image.

Not affected: `pytest` skips directories starting with a dot, `go ./...` does too, `tsc` globs do too, and ruff and
oxlint read the exclude file.

History, so the red weeks are not put down to this alone: from 2026-12-18 to 2026-12-28 every job of these tenants failed
at "Set up job", because a public tenant could not resolve the provider's action. `private-provider` fixed that, and
the first run after it (52329627719) is the first to fail at "Unit tests". The third red job, `python-dubai-gov`, is
not code: its repository is private and GitHub refuses its jobs over account billing.

## Approach

`setup-agentsmith` moves the checkout out of the workspace, to `$RUNNER_TEMP/agentsmith-provider/src`, before it
installs anything. The CLI shim and `AGENTSMITH_DIR` point there. Only the action definitions,
`.agentsmith-provider/.github/actions/`, are put back, because the job still needs them:

- later steps run other AgentSmith actions by local path (`install-python-deps`, `gcp-auth`, `build-push-ghcr`, …);
- the runner reads a local action's `action.yml` again for its post step (`ActionRunner.RunAsync` calls `LoadAction`
  at every stage), so removing the directory would fail the job at the end.

No other action reads files beside itself (`action_path` appears only in `setup-agentsmith`), so the definitions are
all they need. `actions/checkout`'s post step returns early when the checkout's `.git/config` is gone; the token was
never stored there (`persist-credentials: false`).

It moves only a checkout at exactly `$GITHUB_WORKSPACE/.agentsmith-provider`, the path `adopt.render_provider`
writes. An action used by remote reference already lives outside the workspace, and AgentSmith's own repository, where
the action's root *is* the workspace, must never be moved. A second setup step in one job finds only the definitions
left and uses the copy already moved.

Rejected:

- **`vitest run --exclude …` in the template, or in the scratch app's config.** The template is runner-agnostic; the
  app's config would hide from us what every real tenant hits. Neither covers ESLint or Docker.
- **A sparse checkout without `portal/` and the tests.** A list that grows with every new test file, and `eslint .`
  and `COPY . .` would still see the rest.
- **Moving it in the step the renderer inserts.** It puts the logic in every tenant's workflow file, which `sync` does
  not refresh for `ci-<stack>.yml`; in the action it travels with the pinned release.

### Order of work

1. This design.
2. The action, with tests that run its own script.
3. Curated mutants; both tenants rebuilt from nothing and their CI steps run.
4. Docs and CHANGELOG; review passes; graphs rebuilt; the full suite once.

## Invariants

- I1 — after `setup-agentsmith` has run in a job, the workspace holds no file of the provider except the action definitions under `.agentsmith-provider/.github/actions/`, every tenant file is unchanged, and the installed `agentsmith` runs from the moved copy
  - oracle: the test's own walk of the workspace before and after, compared as path-to-bytes maps, which knows nothing of how the action moves files
  - cases: the action's real script over a checkout of the provider's own files, for a tenant holding dotfiles, tests and a `portal/` of its own; run once and twice in one job; a workspace reached through a symlink and with a space in its path
  - enforcement: `scripts/test/test_private_provider.py` in the required Python job; curated mutants in the `framework_sync` suite
- I2 — a provider that is not at `$GITHUB_WORKSPACE/.agentsmith-provider` is never moved or changed
  - oracle: the same before-and-after map, taken over the provider's own directory
  - cases: the action by remote reference, outside the workspace; AgentSmith's own repository as the workspace; the provider checked out in the workspace under another name
  - enforcement: `scripts/test/test_private_provider.py`; a curated mutant that moves any root
- I3 — every AgentSmith action a rendered job names after its setup step still resolves once the provider has moved
  - oracle: the local `uses:` paths of every rendered template, parsed with `yaml.safe_load` and looked up in the workspace the action left behind
  - cases: every workflow template; plus no action but `setup-agentsmith` reads `action_path`
  - enforcement: `scripts/test/test_private_provider.py`; a curated mutant that puts no definitions back

## Pillars

- P1 applies — the failing scratch runs are the requirement; `.agent-rfc/designs/provider-outside-workspace.md` precedes the code.
- P2 applies — `.github/actions/setup-agentsmith/action.yml` already resolves its root and writes the shim; the move is a few lines there, with no new file or dependency.
- P3 n/a — no decision path, span or model call.
- P4 applies — I1–I3 run the action's real script in `scripts/test/test_private_provider.py`, with curated mutants in `scripts/mutation_catalogue.py`.
- P7 applies — bash with `set -euo pipefail` in the action; the tests use the standard library and the PyYAML they already use.
- P8 n/a — the telemetry wire is untouched.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 n/a — the action takes no input; the paths it uses come from the runner.
- P12 applies — the private provider's source no longer sits in the Docker build context of `workflow-templates/cd-production.yml` and `workflow-templates/cd-staging.yml`; no secret is added.
- P13 applies — no gate is weakened: `workflow-templates/ci-ts-react.yml` runs the same test command over the same tenant files, without files that are not the tenant's.
- P14 applies — `.agent-rfc/fixtures/trace_graph.json` and `knowledge_graph.json` are rebuilt by their commands; no hand edit.
- P15 applies — a failed move stops `.github/actions/setup-agentsmith/action.yml` at that step (`set -e`), never leaves a half-moved provider in use.
- P16 applies — the move is confined to `.github/actions/setup-agentsmith/action.yml`: reverting its commit restores the old layout, and a tenant goes back by pinning the earlier release in `.agenticframework/providers.json`.

## Deviations

none

## Dependencies

none

## Levers

Group 12, the build loop:

- `generator-reads-the-tree` — nothing rendered changes: the same template renders the same workflow.
- `narrow-locally-broad-in-ci` — while building, only the suites this change reaches run (`ci_tree.py --print-selection`).
- `triggers-name-inputs` — `scratch-tenants.yml` already runs on `.github/actions/**`, so the landing push rebuilds the tenants this fixes; no trigger is added.
- `one-command-before-push` — the full suite runs through `scripts/ci_tree.py`, which writes the stamp the push checks.
- `debt-ratchet` — no code is duplicated; the path the action compares with is held to `adopt.PROVIDER_CHECKOUT` by a test that runs it there.
- `split-by-measured-cost` — not engaged: no shard is added.
- `rebuild-dont-add` — both graphs are rebuilt by their commands, never edited.
- `dont-redo-finished-work` — the stamp is keyed by the tree; a suite that passed on an unchanged tree is not run again.

Others:

- `grep-for-siblings` — every tool the templates run over the workspace was checked, not only Vitest: ESLint and Docker are affected; pytest, go, tsc, ruff and oxlint are not. Every action was checked for `action_path`.
- `guards-must-be-able-to-fail` — each invariant's test is shown failing on a mutant.
- `independent-oracle` — the tests compare file maps they take themselves.
- `docs-match-behaviour` — `docs/UserManual.md`, `docs/DESIGN.md` and `docs/scratch-tenants.md` say where the provider is.
- `honest-assurance` — what this does not reach is under Out of scope.

## Out of scope

- **A job that uses AgentSmith's actions but another provider's setup** (a CD job of a tenant whose declared gate
  provider is not AgentSmith). `setup-agentsmith` does not run there, so the checkout stays in the workspace and in
  the Docker context. No tenant is in that position today.
- **`agentsmith-sync.yml`'s own checkout** (`.agentsmith-framework`): that job runs only `sync`, which reads git's
  view of the tree, and no tenant tool.
- **Existing tenants' `ci-<stack>.yml`**: they get this when the release they pin is moved, as with any action change.
- **`python-dubai-gov`**: blocked by billing on a private repository, which only the owner can settle.
