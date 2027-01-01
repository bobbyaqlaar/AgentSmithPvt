---
status: active
scope:
  - agentsmith/upgrade.py
  - agentsmith/sync.py
  - agentsmith/adopt.py
  - agentsmith/cli.py
  - agentsmith/cli_parser.py
  - agentsmith/cli_scaffold.py
  - agentsmith/cli_tenant.py
  - workflow-templates/**
  - .github/actions/setup-agentsmith/action.yml
  - .github/workflows/scratch-tenants.yml
  - .github/scratch-tenants/build.sh
  - scripts/check_tenant_upgrade.sh
  - scripts/mutation_catalogue.py
  - scripts/test/test_tenant_upgrade.py
  - scripts/test/test_framework_sync.py
  - scripts/test/test_private_provider.py
  - scripts/test/test_sync_workflow.py
  - scripts/test/test_tenant_adopt.py
  - scripts/test/test_workflow_template_wiring.py
  - scripts/test/test_vendoring_retired.py
  - scripts/test/test_scratch_tenants.py
  - agentsmith/test/test_cli.py
  - .agent-rfc/fixtures/trace_graph.json
  - .agent-rfc/fixtures/knowledge_graph.json
---
# A tenant names its AgentSmith release once, and a script moves it

**Approved by the owner on 2027-01-02**, with the recommended answers to OD1–OD3 below. Slice 1 is built first, locally;
each push, pull request and merge still waits for the owner's word.

## Problem

Owner, 2027-01-02: "The tenant repos should be independent of AgentSmith. When version changes for AgentSmith, it
should be possible to upgrade the impacts on the tenants with a script. They should not be coupled."

The contracts (C1–C9) took AgentSmith's code out of its tenants. They left the release number, copied by hand.
Measured on the move to 4.1.4, a patch release, on 2026-12-30:

| Tenant | Files naming the release, edited by hand | AgentSmith modules its app imports |
|---|---|---|
| Tenant B | 9: eight workflows and `providers.json` | 0 |
| An agent application | 6: three workflows, `providers.json`, `requirements.txt`, one docstring | about 14 |
| The scaffolded demo | 9, of which `sync` wrote two | 1 |

Each move also needed a hand-written design, a hand-written review and a rebuilt knowledge graph. Tenant B's pull
request then conflicted with its own `main` in two days, on the graph alone.

Why the release is in so many places:

1. **Every workflow carries its own pin.** `adopt.render_provider` writes the provider checkout, release included, into
   each job. `sync` refreshes only the gates and sync workflows, so every other copy is the tenant's to chase
   (`PVT-1` in the backlog).
2. **`sync` gives up on a declaration the tenant edited.** `providers.json` is judged by its whole-file hash, so one
   local key freezes its pin (the backlog's "`sync` and declarations a tenant edited").
3. **A third copy rots unseen.** `tenant.yaml`'s `framework.version` reads `3.0.0`, `4.1.x` and `4.1.0` in three tenants
   that all run 4.1.4. Only the library's start-up check reads it, and only for the major.
4. **What a release asks of a tenant is prose.** "Recalibrate every judge" in 4.1.4 is a clause in a `CHANGELOG.md`
   table row. Nothing tells a tenant whether it applies to them.
5. **The library and the governance move together by accident.** The agent application's CI installs `requirements.txt`
   and then `pip install -e` the governance checkout over it, so it tests a library it does not ship.

## Approach

### 1. The release has one home: `providers.json`

`gate.setup` already holds it (`…/setup-agentsmith@v4.1.4`). Every workflow stops carrying a copy and calls one local
action, `.github/actions/governance-provider/action.yml`, which AgentSmith writes and `sync` refreshes:

```yaml
- uses: ./.github/actions/governance-provider
  with:
    token: ${{ secrets.AGENTSMITH_READ_TOKEN || github.token }}
```

The action does what the copied steps do today, in the same order:

1. read the release from `.agenticframework/providers.json`;
2. check the provider out at it, into `.agentsmith-provider/`, and exclude that path from git;
3. run `./.agentsmith-provider/.github/actions/setup-agentsmith`.

**What it will not do.** The repository is written into the action, never read from the declaration. A changed
declaration can therefore choose a release, but cannot send the token's checkout to another repository. The release
must match `[A-Za-z0-9][A-Za-z0-9._/-]*` and be found exactly once, or the step stops and says what it read. Reading
uses `grep`, so a self-hosted runner needs nothing new.

**An ungoverned repository** (`"gate": "none"`) gets a notice and nothing installed, so its gates workflow passes and
says so, as today. Its Python CI and its deploys still run AgentSmith's helper actions, which now come from the checkout
this step makes, so such a repository names their release under another port: `"actions": {"setup": "…@<release>"}`. The
notice says that. `sync` does not move that line; `agentsmith upgrade` (slice 2) has to.

**Another provider.** Its `setup` is written verbatim into the local action, as today into the gates workflow.
Changing provider changes that file and the declaration. The deploy helpers are still AgentSmith's, and such a
declaration names no AgentSmith release, so a CD workflow there keeps its own checkout at the release that wrote it,
as today.

**A tenant's own action of that name** is never overwritten and never called for AgentSmith's: `init`, `adopt` and
`sync` refuse, and name the file to move.

**The release comes from the commit a job checks out.** A CD run deploys `head_sha`, so it uses the release that commit
declares, and a commit from before the conversion has no local action and its deploy stops. Convert `develop` first,
then promote, which is the order a change takes anyway.

**`providers.json` in place.** From contract 3, `sync` edits the setup reference and, across a major, the ranges of
AgentSmith's own ports. It parses the result and writes it only when nothing else changed. It never re-renders the
file: once the record vouches for an edited declaration, its hash no longer says who wrote it. A declaration with
changes nobody has committed is left alone and named, because the sync's commit would vouch for them unreviewed.

**Why this can work.** In GitHub's runner source (`ActionRunner.cs`, read 2027-01-02), the nested steps of a local
composite action are prepared when it runs, and a nested `./` action is resolved against the workspace at its own
turn, after the checkout before it. `ref:` from a step output is already how `agentsmith-sync.yml` checks a release
out. **Not yet run on GitHub:** slice 1 proves it on a scratch tenant before anything depends on it.

### 2. `agentsmith upgrade`

One command, run from the release being moved **to**, because only the new release knows what it changed:

```
agentsmith upgrade [--root DIR] [--check] [--yes] [--pr] [--major] [--library]
```

1. **Refuse early.** Not a governed repository, AgentSmith itself, uncommitted changes, an older release than the
   declared one, or a new major without `--major`. Nothing is written.
2. **Move the release** in `providers.json`, in place: the `gate.setup` reference, and with `--major` the `^N` ranges.
   Every other byte stays, so a declaration the tenant edited moves too. This gives the `version` range its first reader.
3. **Run `sync`**, unchanged in what it owns: hooks, rule files, IDE configs, its own workflows, the local action.
4. **Run the release's steps** (below).
5. **Commit** on a branch of its own, with the trailers the gate accepts by hash.
6. **Check** that commit through the tenant's own launcher: `ci`, `rules check`, `kg check`, `security check`. The
   tenant's tests and judged evals run in its pull request, where their keys are.
7. **Report four lists:** moved; needs a person, with the reason; left alone, with the reason; still naming another
   release, from a scan of tracked files for an AgentSmith reference with a version. Exit 0 only when nothing needs a
   person, nothing still names another release and every check answered yes. Exit 1 means a person has something to
   do, 2 that it was refused.

With `--pr` it then pushes the branch and opens the pull request, its body the report. It never merges.

`--check` does all seven in a temporary worktree, removes it, and leaves the repository's files and branches as they
were. It answers "what would this release cost me?" before anyone decides.

`sync` stays as the part that refreshes files. `agentsmith-sync.yml` runs `upgrade --yes --pr` and loses its own 40
lines of commit and pull-request shell, so there is one implementation. It proposes the newest release inside the
tenant's declared range and names a newer major without moving to it. In 4.0.0 the weekly run followed the latest
release across a major and failed in every 3.x tenant.

The name returns: an `agentsmith upgrade` that refreshed vendored code was removed in 3.0.0. This one copies no code.

### 3. What a release asks of a tenant, as data

`agentsmith/upgrade.py` holds one ordered table, `STEPS`. Each entry has the release, a slug, why, `applies(root)` and
either `change(root)` or the instruction for a person. `applies` reads the tenant's tree and returns its evidence, so
"recalibrate your judge" is shown only to a tenant that declares a judge, and names the file.

- A step with a `change` runs whenever it applies, whatever the starting release: a tenant that skipped three releases
  gets all of them, and a second run finds nothing to do.
- An instruction is shown once, when the move crosses its release.
- **Every release from 4.2.0 has an entry, or says `nothing asked`.** A test compares the table with the changelog's
  release headings, so a release cannot be cut with its impact left in prose only.

The first entry converts a tenant to the local action. It replaces the provider steps `render_provider` wrote, matched
as exact text at the declared release, and the older remote `uses:` form. Measured on the three tenants' `main`:

| Tenant | Workflows naming AgentSmith | Converted by exact match | By the remote form | Left for a person |
|---|---|---|---|---|
| Tenant B | 8 | 8 | 0 | 0 |
| The agent application | 3 | 2 | 0 | 1: its `ci.yml` checks AgentSmith out its own way |
| The scaffolded demo | 9 | 1 | 7 | 0 (`agentsmith-sync.yml` is refreshed whole) |

### 4. Who vouches for what

The gate accepts a sync's commit by hash because AgentSmith wrote every file in it. A tenant's own workflow is not
such a file, and a script must not approve its own edit of it. So `upgrade` makes up to two commits:

- **what AgentSmith owns**, vouched by hash, as now. `providers.json` joins the files where it owns a region;
- **what the tenant owns**, only when a step changed it, with a design written from the step's own text and a review
  left for a person. The gate refuses this commit until somebody has reviewed it, so `upgrade` leaves it staged and
  prints the commands. With `--pr`, the first commit is proposed and the body lists the rest.

After the conversion no workflow of the tenant's names a release, so an ordinary release makes the first commit only:
no design, review or graph by hand.

### 5. The library is an ordinary dependency (OD1)

A tenant that imports `agentsmith` pins `agentsmith-runtime` in its own requirements, and that pin answers to the
application, not to governance. `upgrade` leaves it alone and reports both releases. It asks for a person only when
the majors differ. `upgrade --library` moves that pin alone. `tenant init` stops writing `framework.version` for a
tenant that imports no library. Where it stays, it describes the library, which is what its one reader checks.

### What stays coupled, on purpose

- `providers.json`, one local action and one secret name AgentSmith: that is the declaration.
- Copies of the hooks and rule files, refreshed by `sync` and vouched by hash. Git must find hooks in the repository.
- The deploy helper actions, run from the provider checkout at the declared release (OD2).
- The library, for an application that chose to import it.

### Order of work

One session and one pull request per slice; each push, pull request and merge on the owner's word.

1. **The local action**, the renderer writing it, and `providers.json` edited in place. Proven on GitHub by the
   scratch tenants before slice 2 starts. If nested resolution fails there, the fallback is the same action rendered
   with the release in it, which is two homes written by one command, and this design is amended first.
2. **`agentsmith upgrade`**, `STEPS`, the conversion step, and the weekly workflow.
3. **The library**: `--library`, `framework.version` (and the `.cursorrules` header rendered from it), and the manual's page on moving a tenant.
4. **Release 4.2.0**, then one last reviewed pull request per tenant, made with the command.

The release after 4.2.0 is the proof: each tenant moved by the command, with no file edited by hand.

## Owner decisions

Settled 2027-01-02: the recommended answer to each.

- **OD1 — does the library move separately from governance?** Yes. Governance can then move weekly
  without changing what an application runs. The cost is that the two can differ within a major, which AgentSmith
  already promises to support.
- **OD2 — do the helper actions stay in the provider checkout?** These are `gcp-auth`, `build-push-ghcr`,
  `deploy-placeholder` and `rollback-notify` for deploys, and `install-python-deps` in CI. Yes, for now.
  Nothing is copied, as C9 decided. The cost is that a tenant's deploy needs AgentSmith to be readable at that moment:
  an expired `AGENTSMITH_READ_TOKEN` stops a deploy as well as a check. The alternative gives each tenant its own copy
  of about 400 lines that no release updates.
- **OD3 — are majors moved only on request?** Yes, `--major` by a person, with the weekly run naming the
  new major and staying in range.

## Invariants

- I1 — in everything AgentSmith writes into a tenant it governs, the release appears only in `.agenticframework/providers.json` and the record `.agenticframework/scaffold.json`
  - oracle: a text scan by the test for a release number it chose itself, over every file of the rendered repository, without the renderer's help
  - cases: `tenant init` for each stack, `tenant adopt`, and both upgraded from 4.1.4; a tag, a commit and a branch as the declared release. `tenant.yaml`'s `framework.version`, and the `.cursorrules` header that repeats it, stay until slice 3
  - enforcement: `scripts/test/test_private_provider.py` in the required Python job; a curated mutant that writes the release into one workflow
- I2 — the local action checks out AgentSmith's own repository at exactly the declared release, or stops before any checkout
  - oracle: a table the test writes of declaration text against the release expected or a refusal, run through the action's real script
  - cases: a tag, a 40-hex commit, a branch with a slash; no setup, two setups, an empty one, a newline, a leading dash, `..`, a shell substitution, another repository's name, a file that is not JSON
  - enforcement: `scripts/test/test_private_provider.py`; curated mutants that drop the pattern and that take the first of two; the scratch tenants' real runs on GitHub
- I3 — a tenant made by an earlier release and upgraded holds the same AgentSmith-owned files as one made new at the target release
  - oracle: a second repository rendered from nothing by the target release, compared byte for byte
  - cases: releases 4.0.1, 4.1.0 and 4.1.4 as starting points, by `init` and by `adopt`, with each IDE choice
  - enforcement: `scripts/check_tenant_upgrade.sh` in Self-Test, for the last release; `scripts/test/test_tenant_upgrade.py` for the rest
- I4 — `upgrade` changes nothing of the tenant's except what a step names: every other byte of every tracked file is as it was
  - oracle: the test's own line diff of the repository before and after, each changed line checked against the region it planted or the file's entry in the record
  - cases: generated edits — keys added to and removed from `providers.json`, comments and steps added around the provider steps, a provider step altered by one character, reordered jobs, CRLF line ends, a tenant's own action of the same name
  - enforcement: `scripts/test/test_tenant_upgrade.py`; curated mutants for the in-place edit and the exact match
- I5 — a second `upgrade` to the same release changes nothing, and one that stopped part-way can be run again to the same end
  - oracle: `git status --porcelain` and the tree hash, compared with an uninterrupted run
  - cases: every case of I3 run twice; a failure injected after each numbered step
  - enforcement: `scripts/test/test_tenant_upgrade.py`; `scripts/check_tenant_upgrade.sh`, which already runs a second sync
- I6 — exit 0 means no instruction, no leftover reference and no failed or unanswered check
  - oracle: the test plants each kind of leftover and counts them itself
  - cases: each alone, each pair, and none; a check that fails, one that crashes and one with no provider to answer
  - enforcement: `scripts/test/test_tenant_upgrade.py`; one curated mutant per condition
- I7 — every release from 4.2.0 states in `STEPS` what it asks of a tenant, or that it asks nothing
  - oracle: the release headings the test reads from `CHANGELOG.md` with its own pattern
  - cases: the live table; a heading without an entry, an entry without a heading, two entries with one slug
  - enforcement: `scripts/test/test_tenant_upgrade.py` in the required Python job, so a release pull request fails without it

## Pillars

- P1 applies — the owner's words of 2027-01-02 and the 4.1.4 measurements are the requirement; `.agent-rfc/designs/tenant-upgrade.md` precedes the code.
- P2 applies — `agentsmith/upgrade.py` drives `plan_sync`, `sync`, `render_provider` and the existing launcher; the commit and pull-request shell in `workflow-templates/agentsmith-sync.yml` is removed, not copied; no new dependency.
- P3 applies — `upgrade` runs inside one `agentsmith.upgrade` span in `agentsmith/upgrade.py`, with the two releases and the count in each list, and no file content.
- P4 applies — I1–I7 each have generated cases against an independent oracle in `scripts/test/test_tenant_upgrade.py` and `scripts/test/test_private_provider.py`, with curated mutants in `scripts/mutation_catalogue.py`.
- P7 applies — Python 3.11 standard library in `agentsmith/upgrade.py`; bash with `set -euo pipefail` in the action.
- P8 n/a — the telemetry wire is untouched; `agentsmith.framework.version` still reports the library that runs.
- P9 n/a — no orchestration.
- P10 n/a — no model call; the judged evals stay in the tenant's own CI.
- P11 applies — the declaration is a file a pull request can change: the local action takes one release from it, matched against an allow-list pattern, and passes it to the checkout as an input, never into a shell line; `agentsmith/upgrade.py` runs nothing a tenant's file names except its declared provider's launcher, which its hooks already run.
- P12 applies — `AGENTSMITH_READ_TOKEN` reaches the local action as an input and goes only to `actions/checkout` for a repository written into the action; nothing prints it. `--pr` uses the `gh` login or the workflow's own token.
- P13 applies — no gate is weakened: `scripts/gate_records.py` still vouches by hash only for what AgentSmith wrote, and a step's edit of a tenant's file needs a person's review.
- P14 applies — `.agent-rfc/fixtures/trace_graph.json` and `.agent-rfc/fixtures/knowledge_graph.json` are rebuilt by their commands; a tenant's graph is redrawn by `sync`, as now.
- P15 applies — `agentsmith/upgrade.py` keeps "nothing to do", "a person must act", "refused" and "a check could not answer" apart in its text and its exit code.
- P16 applies — a tenant goes back by not merging the pull request or by reverting it; `agentsmith/upgrade.py` refuses uncommitted changes, so nothing of the tenant's is lost if it stops part-way.

## Deviations

none

## Dependencies

none — standard library, `git`, and `gh` where `agentsmith-sync.yml` already needs it.

## Levers

- `single-source-of-truth` — the release has one home; the workflow copies and the governance use of `framework.version` go.
- `two-owners-two-cadences` — governance and the library are versioned apart, and the declared range says what may move alone (OD1, OD3).
- `declared-vs-enforced` — the `version` range gets its first reader, and I7 gives the changelog's "what a tenant will notice" a check.
- `search-before-writing` — `upgrade` drives `sync` and replaces the weekly workflow's shell; it is not a third implementation.
- `judge-the-ends` — I3 compares the upgraded tree with a fresh one, not the steps between.
- `independent-oracle` — each oracle above shares no code with what it checks.
- `allow-list-not-deny-list` — the release pattern, and the conversion's exact match: anything else is left and named.
- `partial-is-not-complete` — one leftover of any kind is a non-zero exit (I6).
- `out-of-order-and-repeated` — every step reads the tree, so a repeated or interrupted run ends the same (I5).
- `irreversible-needs-confirmation` — it proposes and a person merges; majors are asked for.
- `small-verified-slices` — the one assumption not yet run on GitHub is proven first, alone.

## Out of scope

- **A checked public surface for the library.** "Compatible within a major" has no test behind it, and an application
  imports about 14 modules on that promise. It needs its own design. Trigger: before the first release that renames or
  removes a module, and at the latest before 5.0.0.
- **Moving several tenants in one run.** A shell loop over `--root` does it for three. Trigger: a fourth active tenant.
- **Deploy helpers as the tenant's own files**, unless OD2 is answered that way.
