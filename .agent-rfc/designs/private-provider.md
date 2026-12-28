---
status: active
scope:
  - agentsmith/adopt.py
  - agentsmith/sync.py
  - agentsmith/cli_tenant.py
  - agentsmith/cli.py
  - agentsmith/test/test_cli.py
  - install-ai-stack.sh
  - workflow-templates/agentsmith-sync.yml
  - workflow-templates/cd-staging.yml
  - workflow-templates/cd-production.yml
  - workflow-templates/ci-python-fastapi.yml
  - contract/gate/v2/providers.schema.json
  - contract/gate/v3/providers.schema.json
  - .github/actions/setup-agentsmith/action.yml
  - scripts/verify_system.py
  - scripts/mutation_catalogue.py
  - pyproject.toml
  - scripts/test/test_private_provider.py
  - scripts/test/test_tenant_adopt.py
  - scripts/test/test_framework_sync.py
  - scripts/test/test_scratch_tenants.py
  - scripts/test/test_vendoring_retired.py
  - scripts/test/test_ci_package_managers.py
  - scripts/test/test_workflow_template_wiring.py
  - scripts/test/test_release_install.py
  - scripts/test/test_release_artifact_contract.py
  - scripts/test/test_sync_workflow.py
  - .agent-rfc/fixtures/trace_graph.json
  - .agent-rfc/fixtures/knowledge_graph.json
---
# The private repository is the provider every tenant runs on

## Problem

Owner's decision (2026-12-28): the public `bobbyaqlaar/AgentSmith` becomes launch and marketing only — docs and
videos per major release, no usable code. The private `bobbyaqlaar/AgentSmithPvt` is the harness, and the owner's
tenant repositories, private **and** public, run on it. Launch is Wednesday 2026-12-30.

The code still names the public repository as the provider. `agentsmith/adopt.py`'s `SETUP_ACTION` is
`bobbyaqlaar/AgentSmith/.github/actions/setup-agentsmith`; every workflow `tenant adopt`, `tenant init` and `sync`
writes `uses:` it, or another AgentSmith action, at a pinned ref; the installer downloads from the public
repository's releases; the sync workflow checks the public repository out.

It already fails. The scratch tenants' "AgentSmith gates" have failed since 2026-12-27 with "Unable to resolve action
`bobbyaqlaar/agentsmith@3fbe42a…`": that commit exists only in AgentSmithPvt's history, and the public repository is
a one-commit snapshot. Pointing the same `uses:` at AgentSmithPvt does not fix it for most of them: **a public
repository cannot `uses:` an action stored in a private one**, and seven of the eight scratch tenants are public.
Measured 2026-12-28 with `gh`: AgentSmithPvt is private and its Actions access level is `none`; the scratch tenants
`python`, `python-uv`, `adopted`, `go`, `ts-react` and `ts-react-pnpm` are public, `dubai-gov` and KYC Sentinel
private.

Two routes reach a private action:

- **Checkout.** The job checks AgentSmithPvt out with a token that can read it (`AGENTSMITH_READ_TOKEN`, Contents:
  read) and runs the action from that local path. Works for any tenant.
- **Actions access.** AgentSmithPvt's Settings → Actions → Access allows repositories of the same owner, and a
  **private** tenant `uses:` the action by name with no token. Never works for a public tenant.

## Approach

### One route for every tenant: check the provider out

Every workflow the framework writes reaches AgentSmith through a checkout of AgentSmithPvt at the pinned ref, into
`.agentsmith-provider/`, with `${{ secrets.AGENTSMITH_READ_TOKEN || github.token }}` (the sync template's existing
pattern), and runs each AgentSmith action as `uses: ./.agentsmith-provider/.github/actions/<name>`. The setup action
already finds its root from `github.action_path`, so it runs unchanged from a local path.

Not the Actions-access route for private tenants, because:

1. every tenant needs `AGENTSMITH_READ_TOKEN` anyway — the sync workflow checks the provider out to run `sync`, and
   `github.token` cannot read another private repository — so the checkout adds no secret;
2. a tenant whose visibility changes keeps working; with two routes, making a private tenant public silently breaks
   its CI;
3. the render reads nothing about the tenant (no API call for its visibility), so one tree renders one workflow on
   any machine (`generator-reads-the-tree`), and there is one form to test.

The cost is a checkout of AgentSmithPvt per job that uses an AgentSmith action (a shallow clone of one ref, seconds),
and one secret per tenant, which the sync workflow already required. AgentSmithPvt's Actions access stays `none`.

### The declaration keeps a pinned reference; the writer resolves it

`providers.json`'s `gate.setup` stays what the contract says it is — "the provider's own CI setup step, pinned", read
by whatever writes the workflow and never executed — now `bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith@<ref>`.
The templates keep naming AgentSmith actions in that remote form (`{{PROVIDER_SETUP}}`,
`bobbyaqlaar/AgentSmithPvt/.github/actions/<name>@{{AGENTSMITH_REF}}`), so a template still reads as what it pins.

One function, `adopt.render_provider(text, setup, ref)`, replaces the three places that substitute today
(`adopt.provider_workflows`, `sync`'s refresh, `cli_tenant.render_workflow`). It substitutes the placeholders, then
rewrites every step whose `uses:` names an AgentSmith action at a ref into the local form, inserting before the first
such step of each job:

- the checkout of `bobbyaqlaar/AgentSmithPvt` at that ref into `.agentsmith-provider`, named for the secret it
  needs, so a failed run says what to set;
- a step that adds `/.agentsmith-provider/` to the job's `.git/info/exclude`, so the tenant's own steps (`ruff check
  .`, `git status`, `git add -A`) never see the provider's files.

The insertion goes before the step, after the job's own `actions/checkout` (which would otherwise clean the
provider away): every template checks the tenant out first, and the test asserts it.

Another provider's declared `setup` is still written verbatim and never rewritten (contract/gate/v3). A setup under
AgentSmith's **old** public name (`bobbyaqlaar/AgentSmith/.github/actions/setup-agentsmith@…`, any case — GitHub
names are case-insensitive, and the failing scratch runs spell it `agentsmith`) is AgentSmith's: `sync` moves it to
AgentSmithPvt at the new release, as it moves any of its own pins. The match is the whole owner/repository segment,
so `bobbyaqlaar/AgentSmithX/…` stays another provider's.

### The sync workflow

It already checks the provider out with the token pattern. It names `bobbyaqlaar/AgentSmithPvt` in its release
lookup and checkout, uses the same `.agentsmith-provider` path and excludes it — today its `.agentsmith-framework`
checkout is untracked in the tenant's tree, so `git status --porcelain` is never clean and `git add -A` would stage
it as an embedded repository. The error text says the secret is needed (it is, for a private provider), without
stating the provider's visibility as a fact (`test_a_template_does_not_state_the_provider_is_private`).

### The installer

- `FRAMEWORK_REPO` defaults to `https://github.com/bobbyaqlaar/AgentSmithPvt`.
- Outside a checkout, with a token — `AGENTSMITH_READ_TOKEN`, given explicitly (`"$(gh auth token)"` is one way;
  the installer never picks a credential up on its own) — and a github.com repository, the two release assets are fetched through the REST API (`releases/tags/v<version>`, then
  the asset with `Accept: application/octet-stream`). The token goes to curl in a header file of mode 600 in the
  installer's private temporary directory, never in argv (where `ps` shows it), and only to the API host; curl does
  not resend `Authorization` across the redirect to the asset store. `AI_STACK_GITHUB_API` overrides the API base
  (a GitHub Enterprise host, or the test's server).
- Without a token it downloads from `${FRAMEWORK_REPO}/releases/download/…` as before (a public mirror still works);
  a failure there now also says to set `AGENTSMITH_READ_TOKEN`. `AI_STACK_RELEASE_BASE` still wins over both.
- The checksum check is unchanged: the archive is verified against its `.sha256` whichever way it came.
- The usage lines name the token route (`AGENTSMITH_READ_TOKEN=… bash install-ai-stack.sh`, or `gh release
  download`) instead of `curl … | bash` from the public repository.

### The rest of the references

Changed to AgentSmithPvt: the providers schemas' example (v2, v3) and their protocol text, the setup action's usage
comment, `verify_system.py`'s replacement hint, `pyproject.toml`'s install comment, the install and clone lines in
`README.md`, `CONTRIBUTING.md`, `docs/UserManual.md`, `docs/team-observability.md`, `docs/scratch-tenants.md`
(which gains the `AGENTSMITH_READ_TOKEN` setup step for each scratch tenant), `docs/process-gates.md` and
`docs/DESIGN.md`.

Left, as the owner asked, and listed as open: `NOTICE`, `portal/lib/legal.ts` and its test, the widget's licence
header, `pyproject.toml`'s `Homepage` (all the AGPL source offer), and `.github/ISSUE_TEMPLATE/config.yml` (where
vulnerabilities are reported is a public-face decision). Historical text — `CHANGELOG.md` entries, `PRODUCT_ARCHIVE`,
closed designs and reviews, the backlog's 2026-11 decision — stays as written.

### Order of work

1. This design.
2. `render_provider` and the legacy-name rule in `adopt.py`; the three call sites; templates' AgentSmith actions to
   the AgentSmithPvt name; the sync template.
3. Tests: `scripts/test/test_private_provider.py` (I1, I2) and the existing tests that pinned the public name.
4. Installer and `test_release_install.py` (I3).
5. References and docs; CHANGELOG.
6. Review passes; graphs rebuilt; the stamp once.

## Invariants

- I1 — every `uses:` in every workflow `tenant adopt`, `tenant init` and `sync` write resolves for a public tenant and for a private tenant of a private AgentSmithPvt whose Actions access is `none`: it is a public action, another provider's declared setup written verbatim, or a local path under `.agentsmith-provider/` preceded in the same job by the job's own checkout and then a checkout of `bobbyaqlaar/AgentSmithPvt` at the declared ref with `secrets.AGENTSMITH_READ_TOKEN || github.token`; nothing written names `bobbyaqlaar/AgentSmith/` or an AgentSmithPvt action by remote reference
  - oracle: a resolver written in the test over `yaml.safe_load` of the output (not the renderer's line scan): per job, per step, in order, it decides whether GitHub would resolve the `uses:` for a tenant of the given visibility — remote private actions only for a private tenant with access granted, which the provider does not grant
  - cases: every workflow template × setup at a tag, at a 40-hex commit, under the legacy public name in generated letter cases, and another provider's × tenant visibility public and private; plus `tenant adopt` and `sync` run end to end on a generated repository, and `tenant init` for each stack
  - enforcement: `scripts/test/test_private_provider.py` in the required Python job; curated mutants in the `framework_sync` suite (no checkout inserted; the remote form left in place; the checkout after the use)
- I2 — a declared setup is AgentSmith's exactly when its owner/repository is `bobbyaqlaar/AgentSmith` or `bobbyaqlaar/AgentSmithPvt` in any letter case and its path is `.github/actions/setup-agentsmith`; AgentSmith's is moved to AgentSmithPvt at the new release by `sync`, any other is written verbatim
  - oracle: the test's own comparison of the lower-cased owner/repository segment against the two names, without calling the module's predicate
  - cases: generated setups — both names in random letter cases, a longer name sharing the prefix (`AgentSmithX`), another owner, another action path, a branch ref, a commit ref
  - enforcement: `scripts/test/test_private_provider.py`; a curated mutant that treats the legacy name as another provider's
- I3 — outside a checkout with a token, the installer fetches both release assets only through the API with the token in a header and never in a command line, and without one it stops before writing anything and names `AGENTSMITH_READ_TOKEN`
  - oracle: a local HTTP server in the test that serves the release JSON and the assets only to a request bearing the token and `Accept: application/octet-stream`, and a `curl` wrapper first on `PATH` that records every argument list before running the real curl
  - cases: token set (verified, then stops later for want of a package index); no token (refused, nothing installed); a wrong token; a release without the asset
  - enforcement: `scripts/test/test_release_install.py` in the required Python job

## Pillars

- P1 applies — the owner's 2026-12-28 decision and the failing scratch runs are the requirement; `.agent-rfc/designs/private-provider.md` precedes the code.
- P2 applies — one renderer, `adopt.render_provider`, replaces three substitution sites; the setup action and the sync template's token pattern are reused unchanged; no new dependency.
- P3 n/a — no new decision path, span or model call; `tenant adopt`, `tenant init` and `sync` keep their existing audit events.
- P4 applies — I1–I3 each have generated cases against an independent oracle in `scripts/test/test_private_provider.py` and `scripts/test/test_release_install.py`; curated mutants in `scripts/mutation_catalogue.py`.
- P7 applies — Python 3.11 standard library and the PyYAML the tests already use; bash with `set -uo pipefail` in the installer.
- P8 n/a — the telemetry wire is untouched.
- P9 n/a — no orchestration.
- P10 n/a — no model call.
- P11 applies — the installer parses the API's release JSON only to find one asset URL, accepted only when it is the configured API's own `/releases/assets/<digits>` path; anything else stops the install.
- P12 applies — `AGENTSMITH_READ_TOKEN` (Contents: read on AgentSmithPvt) is the one secret; in CI it reaches only `actions/checkout`; the installer never puts a token in argv, writes it only to a mode-600 file in its own temporary directory removed on exit, and sends it only to the API host.
- P13 applies — no gate is weakened: `workflow-templates/agentsmith-gates.yml` runs the same steps from the same release; the change is where the release's files come from.
- P14 applies — `.agent-rfc/fixtures/trace_graph.json` and `knowledge_graph.json` are rebuilt from nothing by their commands for this design and its review; no hand edit.
- P15 applies — the checkout `agentsmith/adopt.py` inserts is named for the secret it needs, so a tenant without it sees why its run failed; `install-ai-stack.sh` says "set AGENTSMITH_READ_TOKEN" rather than only "could not download".
- P16 applies — a tenant reverts by re-running `sync` from an older install (the pin moves back only by an explicit downgrade, which `sync` refuses); the installer keeps `AI_STACK_FRAMEWORK_REPO` and `AI_STACK_RELEASE_BASE`; reverting this change is reverting its commits.

## Deviations

none

## Dependencies

none — standard library, PyYAML already in `requirements.lock`, `actions/checkout@v4` already used by every template.

## Levers

Group 12, the build loop:

- `generator-reads-the-tree` — the render reads the template, the declaration and the version only; it never asks GitHub for the tenant's visibility, so one tree renders one workflow everywhere.
- `narrow-locally-broad-in-ci` — while building, only the suites this change reaches ran (`ci_tree.py --print-selection`); the mutation gate locally runs this commit's suites (`--changed-since HEAD`); the branch-wide shards are CI's.
- `triggers-name-inputs` — no workflow trigger or path filter is added; `SHARED_TRIGGERS` is unchanged.
- `one-command-before-push` — the full suite runs once, after the last commit, as `python3 scripts/ci_tree.py -- python3 -m pytest -q -n auto`, which writes the stamp the push checks.
- `debt-ratchet` — one renderer replaces three copies of the substitution; no block is added that also exists elsewhere (checked by hand: `dry_check` is C6, not built).
- `split-by-measured-cost` — not engaged: no shard or parallel split is added.
- `rebuild-dont-add` — both graphs are rebuilt by `agentsmith gate kg build` and `scripts/trace_graph.py`, never edited.
- `dont-redo-finished-work` — a suite that passed on an unchanged tree is not run again; the stamp is keyed by the tree.

Others:

- `grep-for-siblings` — every tracked file naming `bobbyaqlaar/AgentSmith` (`git grep -cI`) is either changed or listed as left with its reason.
- `parameterize-dont-clone` — one `render_provider` for adopt, init and sync.
- `independent-oracle` — I1's resolver and I2's comparison share no code with the renderer; I3's server and curl wrapper observe the installer from outside.
- `honest-assurance` — what this cannot do is stated: each tenant must hold `AGENTSMITH_READ_TOKEN`, and existing tenants' `tenant init` CI/CD workflows are not refreshed by `sync`.
- `docs-match-behaviour` — the install lines in `README.md` and `docs/UserManual.md`, and `test_release_artifact_contract.py`'s reading of what the installer fetches, follow the token route.
- `guards-must-be-able-to-fail` — each invariant's test is shown failing on a mutant before it is trusted.

## Out of scope

- `NOTICE`, the portal's AGPL source offer, the widget's licence header, `pyproject.toml`'s `Homepage`, and the
  licence wording: the owner's (and counsel's) call.
- `.github/ISSUE_TEMPLATE/config.yml`'s security-advisory link: where to report vulnerabilities is a public-face
  decision.
- Setting `AGENTSMITH_READ_TOKEN` on the scratch tenants and the owner's tenants: an owner action (documented in
  `docs/scratch-tenants.md`). Until then their runs fail at the checkout step, which names the secret.
- Refreshing `ci-<stack>.yml` / `cd-*.yml` that `tenant init` wrote into existing tenants: `sync` refreshes only the
  gates and sync workflows. Existing tenants re-render them by hand, or a later change extends `sync`.
- Publishing releases to the public repository: it holds no code from now on.
