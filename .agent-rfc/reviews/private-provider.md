# Review: private-provider

Design: `.agent-rfc/designs/private-provider.md`. Every workflow `tenant adopt`, `tenant init` and `sync` write now
checks `bobbyaqlaar/AgentSmithPvt` out at the pinned release and runs AgentSmith's actions from that checkout; the
installer reads a private release through the API with `AGENTSMITH_READ_TOKEN`.

Built to Group 12, "The build loop": while building, only the suites this change reaches ran (the nine test files of
adopt, sync, init, the templates and the installer; 451 passed, then 296 and 247 on the files touched later); the
mutation gate ran this change's suites only, on an export (`ci_tree.py --no-stamp`), never the branch-wide run; the
full suite runs once, after the last edit, through `scripts/ci_tree.py`, and is not run again on the same tree.

## Pass 1 — findings: 4

Against `docs/review-levers.md`, by re-reading the diff and with hand mutants (eight of `render_provider`, two of the
installer).

1. **A provider URL ending in `/` or `.git` built a wrong API path** (`untrusted-input-is-hostile`, P11). The slug was
   `FRAMEWORK_REPO` with its `https://github.com/` prefix cut, so `…/o/r.git` asked `repos/o/r.git/releases`. Now an
   explicit `https://github.com/*/*` case strips a trailing `/` and `.git`, and anything else takes the release-base
   route. The installer test runs all three forms.
2. **The sync template's exclude step assumed `.git/info` exists.** It now makes the directory first, as the step the
   renderer writes does.
3. **A test that could not fail** (`test-that-cannot-fail`): the check that the token's header file did not outlive
   the run globbed the test's own directory, but `mktemp -d` writes under the system `TMPDIR`. The test now sets
   `TMPDIR` to an empty directory of its own and asserts it is empty after the run.
4. **A mutant survived: the checkout inserted one line late** (`guards-must-be-able-to-fail`). For a `- uses:` step
   the shift is equivalent (a slice past the end appends); for a step written `- name:` then `uses:` — the first
   AgentSmith step of a CD job when another provider's setup is declared — it splits the step, and the resolver still
   resolved every `uses:`. Added `test_the_render_adds_one_checkout_per_job_and_keeps_every_step`: for every template
   and setup, each job is its template's steps, unchanged but for `uses:` moving to the checkout, plus at most the
   checkout and its exclude step. The mutant is now killed; the other seven hand mutants and both installer mutants
   were killed from the start.

Checked and not a finding:

- *The checkout runs before the job's own checkout and is cleaned away.* Every template checks the tenant out first;
  the resolver in the test asserts it for every job.
- *The token is left in `.agentsmith-provider/.git/config`.* `persist-credentials: false` on the inserted checkout and
  the sync workflow's; the resolver requires it.
- *A declared ref is written into YAML.* It is matched as `[^"\s]+`, from the tenant's own declaration, and lands in a
  quoted `with:` value and a step name: no shell.
- *A legacy name in another case.* GitHub names ignore case; the scratch runs failed on `bobbyaqlaar/agentsmith`. I2's
  generated cases cover random casings and the near names `AgentSmithX` and `AgentSmithPvtFork`.
- *`grep-for-siblings`.* `git grep -cI 'bobbyaqlaar/AgentSmith'` after the change: every remaining hit is the legacy
  constant, a comment saying the public repository holds launch material, a test of either, history (CHANGELOG,
  archive, closed designs and reviews, the 2026-11 backlog decision), or one of the five the owner kept
  (`NOTICE`, `portal/lib/legal.ts` and its test, the widget header, `pyproject.toml`'s `Homepage`, the issue
  template). They are listed in the backlog as `PVT-1`.

## Pass 2 — findings: 2

The catalogue's mutation suites this change reaches, run on exports of the staged tree, and the full suite once.

1. **A test read the installer's assets from one form only** (`grep-for-siblings`).
   `test_release_artifact_contract.py::test_every_asset_the_installer_fetches_is_built` collects what the installer
   fetches from `${RELEASE_BASE}/<name>`; the assets are now named to `fetch_release_asset`, so it found none and
   failed. Its pattern now reads both forms, so the API route's assets are held to the build as the release base's
   are. The mutation baseline of `installed_machine` found it; my narrow runs had not included that file.
2. **The full suite ran before the derived files were rebuilt** (`one-command-before-push`, `rebuild-dont-add`). The
   trace graph was built before the last test and record edits, so the first full run failed one test,
   `test_trace_graph.py::test_the_committed_graph_is_what_the_tree_builds` (4107 passed). The graphs are now rebuilt
   after the record's last structural edit, and the suite runs once more, which is the run `Ran on:` quotes. The
   cost: one extra eight-minute run, from doing the steps out of their dependency order.

Mutation results, `scripts/mutation_check.py --allow-dirty` with `AGENTSMITH_DIR` at the export: the 20 suites
`select_suites` picks for the staged change, 184 mutations. A serial run was stopped after three suites (21
mutations, all caught) when it was plainly going to take hours on one core of eight; the other 17 suites ran as four
parallel shards (`--shard k/4`, split by the measured `MINUTES`): 24, 39, 45 and 55 mutations. 168 were run, all
caught, including the eight new ones in `framework_sync` and `installed_machine`.

Not run: `security_contract`'s 16. Its baseline fails here because
`test_security_contract.py::test_agentsmith_passes_the_security_contract` runs past `mutation_check`'s 120-second
per-test limit: 118.75 s on `origin/main`'s tree on an idle machine, 89 s on this change's tree measured the same way,
393 s in a `ci_tree` export (which links `node_modules` in, and the test walks it), and over 120 s whenever another
run shares the machine. It is not this change's: the suite's mutants are in files this change does not touch, and
CI's shards run them. Filed below as a follow-up.

Also seen, not this change's: `scripts/test/test_installer_templates.py::test_the_code_reads_the_templates_this_test_is_about`
fails in this checkout only, because it skips any source whose path contains `/test`, and this worktree's directory
is named `test-time-research-…`. It passes in the export and in CI.

## Pass 3 — findings: 0

Pass 2's two fixes re-read: the artifact test's pattern finds exactly the two assets the installer fetches, and a
name the build does not make would fail it. The graphs rebuilt from nothing after the record's last pass heading;
the full suite run once on the staged tree, passing. `git grep -cI 'bobbyaqlaar/AgentSmith'` gives the same list as
Pass 1. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one `render_provider` for adopt, init and sync replaces three substitutions; one `is_agentsmith_setup` for the workflow, the downgrade check and init; the setup action and the sync template's token pattern reused unchanged.
Group 2 · Quality / safety — [x] checked — a missing secret fails at a step named for it; a token that cannot read the repository, or a release without the asset, installs nothing.
Group 3 · Architecture / hygiene — [x] checked — the declaration keeps the contract's meaning (a pinned reference); only the writer knows the checkout; no new dependency.
Group 4 · Process — [x] checked — design first; CHANGELOG and backlog (`PVT-1`) updated; the owner's out-of-scope files left and listed.
Group 5 · Intuitive UI — [x] checked — the checkout step's name and the installer's errors say which secret to set and what it must read.
Group 6 · Signal integrity — [x] checked — the resolver in the test is shown failing on the remote form; every hand and catalogue mutant run was caught.
Group 7 · Auth & session integrity — [x] checked — `persist-credentials: false`; the token only to `actions/checkout` in CI, and only to the API host from the installer.
Group 8 · Security engineering — [x] checked — the token never on a command line, in a mode-600 file removed on exit, not sent across the redirect; the asset URL accepted only as the API's own `/releases/assets/<digits>`.
Group 9 · Regulation & compliance — [x] n/a — the AGPL source offer and NOTICE are left to the owner, as asked, and listed.
Group 10 · Code optimisation — [x] checked — one shallow checkout per job that uses AgentSmith, seconds; no new CI trigger.
Group 11 · Invariants, not instances — [x] checked — `generated-not-reported` (every template × five setups × two visibilities; generated casings), `independent-oracle` (a resolver from GitHub's rules over parsed YAML; an HTTP server and a curl wrapper outside the installer), `each-entry-mutated` (eight new catalogue mutants), `guards-must-be-able-to-fail` (the oracle fails on the remote form and on each mutant).
Oracle: `scripts/test/test_private_provider.py::test_every_rendered_template_resolves_for_either_tenant`, `scripts/test/test_private_provider.py::test_the_render_adds_one_checkout_per_job_and_keeps_every_step`, `scripts/test/test_private_provider.py::test_agentsmiths_own_setup_is_told_from_another_providers`, `scripts/test/test_private_provider.py::test_sync_moves_a_tenant_pinned_to_the_public_name_onto_the_private_provider`, `scripts/test/test_release_install.py::test_with_a_token_the_release_comes_through_the_api_and_the_token_stays_off_the_command_line`
Ran on: ci-tree 5f62b194e5af full all exit 0

Defect kind and siblings checked: a reference a public tenant cannot resolve (siblings: every template, the sync workflow's own checkout, the installer's release URL, the docs' install lines, the contract's example); a secret that leaks (siblings: argv, the redirect, `.git/config`, the temporary directory).
Tests added: `scripts/test/test_private_provider.py` (7 tests, 296 cases); four in `scripts/test/test_release_install.py` (six cases); eight existing tests updated from the public name.
Reproduced before fixing: yes — the remote form fails the resolver for a public tenant (`test_the_remote_form_fails_the_resolver_for_a_public_tenant`), as the scratch tenants' runs failed.
Mutation-checked: yes — 168 of the 184 catalogue mutations the change selects, all caught, and ten hand mutants (Pass 1); `security_contract`'s 16 not run here (Pass 2)
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build`.
Performance measured: the full suite 466 s with `-n auto` here; the inserted checkout is a depth-1 clone of one ref.
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: the full suite through `scripts/ci_tree.py`; `ruff check .`; `mypy`; `bash -n install-ai-stack.sh`; the mutation suites above; the commit hook.

Build loop (Group 12): `narrow-locally-broad-in-ci` — narrow runs while building, this change's mutation suites only, in parallel shards; `one-command-before-push` — the full suite once after the last edit (twice in fact: Pass 2, finding 2); `rebuild-dont-add` — both graphs rebuilt by their command; `dont-redo-finished-work` — the suites already caught in the stopped serial run were not run again; `split-by-measured-cost` — the shards split by `MINUTES`; `generator-reads-the-tree` — the render reads no tenant visibility; `triggers-name-inputs` — no trigger added; `debt-ratchet` — three copies became one.

Levers reviewed: `grep-for-siblings`, `independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `guards-must-be-able-to-fail`, `test-that-cannot-fail`, `untrusted-input-is-hostile`, `parameterize-dont-clone`, `honest-assurance`, `narrow-locally-broad-in-ci`, `one-command-before-push`, `rebuild-dont-add`, `dont-redo-finished-work`, `generator-reads-the-tree`

KG query: kg:b6ae1e2b8ffe

Follow-ups, not this change's: `security_contract`'s whole-repository test sits at `mutation_check`'s 120-second limit
on this machine and walks the `node_modules` a `ci_tree` export links in (backlog `LOOP-2` is the same suite's
weight); `test_installer_templates.py` reads a `/test` anywhere in the absolute path as a test directory.

## Pass 4 — findings: 0

Release `4.1.3` (`release-4-1-3`, `.agent-rfc/designs/release-4-1-3.md`): bumped `pyproject.toml` (`version` and the install comment's `AgentSmithPvt@v4.1.3`) and `install-ai-stack.sh`'s `FRAMEWORK_VERSION` to `4.1.3`, moved this design's `## [Unreleased]` entry into `## [4.1.3]` with a matrix clause saying when a tenant needs `AGENTSMITH_READ_TOKEN`, and rebuilt both graph fixtures (overlapping this design's scope). Checked against `docs/review-levers.md`; `scripts/test/test_version_consistency.py`, `scripts/test/test_requirement_ranges.py` and the full suite through `scripts/ci_tree.py` pass on the staged tree; no change to this design's code, tests or invariants. Nothing new.

## Pass 5 — findings: 0

A repair, released with 4.1.3 (`release-4-1-3`): the main checkout's gate code (`cdf04e1`) and the machine install both predate B2 and count `IMPORTS` edges only, so their sweep computes for `8014450` the scope `kg:d4eaa99cc4c0`, where the sign-off carries `kg:b6ae1e2b8ffe`, the scope the commit's own code computes with `RUNS` edges. `8014450` passes under the rules it ships (this checkout's `check_commits` over `v4.1.2..origin/main`: 29 commits, 0 failing). #178 was rebuilt on `main` as one commit without the repair it had needed before, so nothing on `main` names it. This commit carries `Repairs: 8014450a33`, touches only review records and the trace graph that holds them (no gated file, so the release's stamp still matches), and changes no code, test or verdict.

## Pass 6 — findings: 0

Release `4.1.4` (`.agent-rfc/designs/release-4-1-4.md`): version strings, release notes and rebuilt graph fixtures only (overlapping this design's scope). Checked against `docs/review-levers.md`; the full suite through `scripts/ci_tree.py` passes on the staged tree; no change to this design's code, tests or invariants. Nothing new.

## Pass 7 — findings: 0

`sync-keeps-tenant-record` (`.agent-rfc/designs/sync-keeps-tenant-record.md`) changes files this design's scope overlaps: `agentsmith/sync.py`, `agentsmith/cli.py`, `workflow-templates/agentsmith-sync.yml`, two test files and the mutation catalogue. Checked against `docs/review-levers.md`: the provider checkout, its token and the pinned refs are untouched, and `scripts/test/test_private_provider.py` passes; the workflow's commit step alone changes, in how it names the design. Its own review is `.agent-rfc/reviews/sync-keeps-tenant-record.md`. Nothing new.

## Pass 8 — findings: 0

`provider-outside-workspace` (`.agent-rfc/designs/provider-outside-workspace.md`) changes files this design's scope overlaps: the setup action, `agentsmith/adopt.py` (a docstring), `scripts/test/test_private_provider.py` and the mutation catalogue. Checked against `docs/review-levers.md`: the checkout step, its token and the pinned refs are untouched, and every `uses:` a job names still resolves, now tested after setup too. One statement of this design is superseded: the `.git/info/exclude` entry does not keep every tenant tool off the provider, only those that read it, so setup now moves the checkout out of the workspace. Its own review is `.agent-rfc/reviews/provider-outside-workspace.md`. Nothing new.

## Pass 9 — findings: 0

`split-heavy-suites` (`.agent-rfc/designs/split-heavy-suites.md`) changes files this design's scope overlaps: the mutation catalogue, `scripts/test/test_framework_sync.py` and both graph fixtures. Checked against `docs/review-levers.md`: no provider code or workflow changes, and the mutations of the provider's checkout are still caught, by the same tests. Its own review is `.agent-rfc/reviews/split-heavy-suites.md`. Nothing new.

## Pass 10 — findings: 0

`scratch-app-format` (`.agent-rfc/designs/scratch-app-format.md`) changes files this design's scope overlaps: both graph fixtures. Checked against `docs/review-levers.md`: no provider code, workflow template or checkout step changes. Its own review is `.agent-rfc/reviews/scratch-app-format.md`. Nothing new.

## Pass 11 — findings: 0

`build-loop-cost` C5 (`.agent-rfc/designs/build-loop-cost.md`) changes files this design's scope overlaps: the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: one suite is added; no workflow template, setup step or token use changes. Its own review is `.agent-rfc/reviews/build-loop-cost.md`, Pass 11 on. Nothing new.
