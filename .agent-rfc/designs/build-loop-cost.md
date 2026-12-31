---
status: active
scope:
  - agentsmith/cli.py
  - agentsmith/cli_parser.py
  - agentsmith/test/test_cli.py
  - scripts/gate_sync.py
  - scripts/test/test_gate_sync.py
  - scripts/dry_check.py
  - scripts/test/test_dry_check.py
  - scripts/code_health.py
  - scripts/test/test_code_health*.py
  - scripts/trace_graph.py
  - scripts/test/test_trace_graph.py
  - .agent-rfc/fixtures/trace_graph.json
  - .agent-rfc/fixtures/knowledge_graph.json
  - scripts/ci_tree.py
  - scripts/collection_check.py
  - scripts/_shared.py
  - scripts/test/test_ci_tree.py
  - scripts/test/test_collection.py
  - scripts/mutation_check.py
  - scripts/mutation_seconds.json
  - scripts/mutation_catalogue.py
  - scripts/test/test_mutation_check_scope.py
  - scripts/test/test_mutation_shard.py
  - scripts/process_gate.py
  - scripts/gate_change.py
  - scripts/test/test_process_gate.py
  - .github/workflows/self-test.yml
  - .github/workflows/post-merge.yml
  - scripts/post_merge.py
  - scripts/run-security-checks.py
  - fixtures/security/control_registry.json
  - scripts/test/test_required_check_name.py
  - scripts/test/test_post_merge.py
  - workflow-templates/ci-python-fastapi.yml
  - workflow-templates/ci-ts-react.yml
  - portal/eslint.config.mjs
  - portal/test/**
  - .agenticframework/process-gates.json
  - templates/governance.json
  - scripts/generate-ide-config.py
  - scripts/third_party_notices.py
  - templates/agent-rules.yaml
  - scripts/test/test_build_loop_playbook.py
---
# Build loop cost: derived files at commit, each check once, a mechanical DRY and size check

Owner's brief (2026-12-28, before A2): cut build time, Actions minutes and tokens while raising quality. Three
changes, approved in outline; the decisions **OD1–OD4** and the lever conflicts were settled by the owner on 2026-12-28
(`## Owner decisions`).

## Problem

Measured over PRs #172–#175 (B2, A6, A7, A1), 2026-12-24..28.

**CI.** One PR costs ≈ 24 min wall. On #175 (run 52152908414) the four mutation shards took 921, 1077, 922 and
1410 s — 4330 of 5171 job-seconds, **84 %**. The merge then ran everything again on `main` (run 52028410747, the
push of 8aec649): 36 min wall, shards 738–2153 s, 80 % mutations — on a tree that, after a rebase merge, is often
byte-identical to the tree the PR already passed. Actions minutes per slice ≈ 150–200.

- *Shard imbalance.* `mutation_check.MINUTES` was measured once (run 38470842052, 2026-10-14); 10 of today's 41 suites
  are missing from it and weigh a default 1.0 min (`ci_tree`, `gate_steps`, `hook_payload`, `kg_drift_gate`,
  `kg_rebuild`, `knowledge_graph`, `ran_on`, `record_blocks`, `scratch_build`, `trace_graph`). Measured from the step
  logs: `hook_payload` took 348–434 s (weighs 60), `ci_tree` 306 s (weighs 60), `security_contract` 845–1345 s (weighs
  282), `framework_sync` 840–909 s (weighs 600). The longest shard sets the wall time.
- *Over-selection.* #175 ran all 41 suites (320 mutations) on its PR because `requirements.lock` is in
  `SHARED_TRIGGERS`: every suite's trigger list matches it (checked: 41/41).

**Local.** The A1 slice ran the full suite four times (5–11 min each with `-n auto`), partly because a run with the
wrong flags (`-p no:cacheprovider`) was not the push stamp and had to be repeated; and the broad mutation run
(`--changed-since origin/main`) took ≈ 5 h serially (320 mutations / 41 suites), again because of the lock trigger.

**Drift, found late.** Derived files went stale and were caught by CI, the full suite or the push stamp, never at
the commit that staled them:

| Derived file | Built by | Stale in |
|---|---|---|
| `.agent-rfc/fixtures/trace_graph.json` | `scripts/trace_graph.py` | B2, A6, A7 (CI), A1 (push stamp) — 4 of 4 slices |
| gates table in `docs/validation-checklist.md` | `generate-ide-config.py --gates` | ×1 |
| `docs/DESIGN.md` tree, design `## Dependencies`, a docstring naming one edge type | by hand | ×3 |
| `.agent-rfc/fixtures/knowledge_graph.json` | `agentsmith gate kg build` | caught at push (A1's `graphs_current`) |
| `THIRD_PARTY_LICENSES.md` | `scripts/third_party_notices.py` | see below |
| `templates/governance.json` | `generate-ide-config.py --registry` | — |

The trace graph stales on record edits because it copies them: each review node carries `passes` (every
`## Pass N — findings: K`) and `signoff`, and each file node carries `loc`. A new review pass, or any edit to any
source file, changes the graph. Nothing reads those three fields: `grep` finds no consumer in `scripts/`,
`agentsmith/`, `portal/` or `contract/`, and `summary` uses none of them.

`THIRD_PARTY_LICENSES.md` is **not a function of the tree**. Run on a clean `origin/main` (3fbe42a) in this
machine's Python, `third_party_notices.py` rewrote 11 licence strings (`annotated-types` "MIT" → "MIT License",
`cffi` "MIT-0" → "MIT", …): it reads installed package metadata. Regenerating it at every commit would commit the
committer's environment.

Catalogue anchors (`Mutation.before`, counted against `expect`) moved in 3 slices; a moved anchor is reported only
when that suite runs, after its baseline — minutes into a run.

**Review yield.** Findings came 23 from review passes, 4 (+6 nits) from one independent Opus review, 5 from full
runs in the one-commit tree, 2 from curated mutants, 1 from hand mutants. One was a DRY lapse no check could see:
the `testpaths` parser is copied in `scripts/ci_tree.py:225` and `scripts/collection_check.py:47`. The two functions
differ (one reads `git show <tree>:pytest.ini`, one a file), so a whole-function hash misses it; their `for` blocks
are identical. Size and complexity budgets (D5) are warnings: Ruff's `C901,PLR0911,PLR0912,PLR0913,PLR0915` finds
180 breaches in AgentSmith's own non-test code today, and `workflow-templates/ci-python-fastapi.yml` says the
warning "fails from 4.2.0".

## Approach

### 1. Derived files are generated, never edited, and checked at the commit

- **One command: `agentsmith gates sync`** (`scripts/gate_sync.py`, a new verb under the existing local `gates`
  group, beside `repair`, `list` and `run`; not under `gate`, which is the tenant-neutral provider protocol). It
  exports the index to a temporary tree (`ci_tree.export`, the same function the push stamp uses), builds every
  derived file there from nothing, copies each result over the working copy and `git add`s it, so what is staged
  is a function of what is staged — never of unstaged edits. A closed table in `gate_sync.py` names each derived
  file, its builder and its inputs: the knowledge graph (`map_codebase.py --force`), the trace graph
  (`trace_graph.py`), the gates table (`generate-ide-config.py --gates`) and the registry
  (`generate-ide-config.py --registry`). Then it writes the active review's `KG query:` line from
  `gate kg impact --staged` (only that line, and only where the last `## Sign-off` exists). `--check` builds and
  compares without writing. Measured: graph + trace graph ≈ 4 s, impact 0.35 s.
- **`THIRD_PARTY_LICENSES.md` is the exception, stated**: `sync` rebuilds it only when a `requirements*.lock` or
  `portal/package-lock.json` is staged, and only after checking that the running environment's installed versions
  equal the lock's pins; otherwise it reports "licences not rebuilt: environment differs from the lock (N packages)"
  and does not write. CI's existing check stays the authority for it.
- **The commit gate refuses a stale derived file; it does not regenerate (OD1).** With `derived` on in
  `process-gates.json`, the commit verdict runs `gate_sync --check` on the staged tree and refuses. What the
  refusal says depends on who builds the file (owner, OD1): in a repository whose declared gate provider is
  AgentSmith it names one command, `agentsmith gates sync`; for a derived file the repository declares itself
  (a `derived` entry with its own `build` command), and in a repository that has not opted in to AgentSmith,
  it lists each stale file with the exact command that rebuilds it and the `git add` to follow — instructions,
  not an AgentSmith verb. The portable playbook (C0) carries the same instructions for repositories with no
  AgentSmith at all. Reasons: (1) git hands a pre-commit hook a temporary index for `git commit -a` and
  `git commit <paths>`, so staging from a hook works in one route and silently not in another; (2) a hook that
  writes the review record (`KG query:`) is a tool writing the reviewer's record; (3) the commit is then exactly
  what the committer staged, which every other rule assumes; (4) the cost of refusing is one ≈ 5 s command,
  named in the refusal, that `gates ready` (below) runs anyway.
- **The trace graph stops copying records**: review nodes keep `id` and `type` and lose `passes` and `signoff`;
  file and test nodes lose `loc`. A review pass, a sign-off and a source edit no longer change the graph; adding or
  removing a file, an import or a design still does, and `sync` rebuilds it. This keeps the owner's 2026-11-14
  decision (the trace graph stays committed, `invariants-not-instances.md` › "Out of scope"): it narrows what the
  graph holds, not whether it is committed.
- **Catalogue anchors are checked statically**: `mutation_check.py --anchors` counts every mutation's `before` in
  its file against `expect` for all 320 mutations without running pytest (< 1 s), and `sync --check` runs it, so a
  moved anchor is refused at the commit that moved it.

### 2. Each check runs once, in the place that decides

- **(a) No full re-run after a merge of a tree already tested (OD2).** Self-Test's `push: branches: [main]` trigger
  moves to a new `.github/workflows/post-merge.yml`. Every pull-request run of Self-Test records the tree it
  checked out (`git rev-parse HEAD^{tree}` of the merge ref, an artifact named `tested-tree-<tree>`). On a push to
  `main`, `post-merge.yml` always runs the process gate over `before..sha` (13 s, and the portal's dev record),
  then looks for a successful `pull_request` run of Self-Test that recorded `HEAD^{tree}`; found, it stops; not
  found — or the lookup fails for any reason — it calls Self-Test as a reusable workflow (`workflow_call`) and runs
  everything. The required checks keep no `if:` and no `needs:` (`mutation-shards-required.md`: GitHub passes a
  skipped required check), because the skip lives in another workflow that no PR requires. With `strict` off, a PR
  that passed on an older `main` rebases to a new tree, and that tree is untested, so it gets the full run.
  The weekly schedule and `workflow_dispatch` still run the full catalogue.
  *As built (C5, 2027-01-01):* the lookup is `scripts/post_merge.py`, which asks the API through the runner's `gh`.
  It counts a run only if this repository's own branch started it: a fork's pull request runs the workflow file the
  fork wrote, so it could record any tree it likes. The record is best effort: if it cannot be written, the pull
  request still passes and the merge gets the full run. Checked before building: for the six pull requests merged from
  2026-12-30 to 2027-01-01 (#180 to #185 and release 4.1.4), the tree each run checked out equals `main`'s tree after the
  rebase. A pull request runs only the mutation suites its files can affect, so a skipped merge leaves the others to
  the weekly run (OD2). The same residue covers two rarer cases: a pull request opened against another branch and later
  merged to `main` had its mutation suites chosen against that branch, and an old pass was earned with the runner image
  and actions of its day (a record lasts 90 days). Every other job is the same whatever the base. Caches written by a pull request are not shared with others, so after a lock change they
  download again until a run on `main` fills the cache: slower, never a different result.
  Two statements that a control is checked "on every push" now say "on every pull request"
  (`scripts/run-security-checks.py`, `fixtures/security/control_registry.json`).
- **(b) Shards balanced by measured seconds.** `MINUTES` becomes `scripts/mutation_seconds.json`, written by
  `mutation_check.py --record-seconds PATH` (each suite's wall seconds, baseline included) and refreshed from the
  weekly full run's artifact. A suite with no measurement weighs its mutation count × the median seconds per
  mutation of the measured ones, not 60 s. The plan stays greedy longest-first (LPT), deterministic for every
  shard. Expected: #175's longest shard ≈ 1100 s instead of 1410 (4330 s / 4, longest suite 909 s).
- **(c) Local mutation runs are the commit's own; CI's are the PR's.** Per commit, locally:
  `mutation_check.py --changed-since HEAD` (the suites whose files this commit changes; the validation checklist
  and the review sign-off say so). The broad `--changed-since <base>` run is CI's four PR shards only. The same
  holds for `agentsmith gates run` (owner, 2026-12-28): it runs the mutation gate with `--changed-since HEAD`, says
  the branch-wide run is CI's, and the generated gates table's "Locally" column reads "this commit's suites" for it
  (`generate-ide-config.py --gates`), so neither the command nor the habit of running every listed gate before a
  push starts the 5 h run. And
  `requirements*.lock` and `requirements*.txt` leave `SHARED_TRIGGERS` (OD3). Verified against
  `select_suites`/`triggers`: selection is path matching, and a lock or requirements change alters none of a suite's
  inputs — the files it mutates, its tests, what they import — so it cannot change *which* mutants run or what they
  edit. It can change a *verdict*: in CI the environment is installed from the lock, and a library upgrade could
  make a mutant survive. That residue is bounded by the full suite on the same PR (the baseline) and the weekly full
  catalogue (≤ 7 days). Locally the lock is not even installed by the run (`sys.executable`), so the trigger bought
  nothing there. `requirements*.txt` must go too: A1 changed both, and either alone selects all 41 suites.
- **(d) `agentsmith gates ready`: sync → refuse if anything changed → stamp, once.** In order: `gates sync --check`
  (a stale derived file stops it with "run `agentsmith gates sync`, then amend or commit"); refuse if the index or
  working tree differs from `HEAD` in a gated path (the stamp is of `HEAD`'s tree); then
  `scripts/ci_tree.py -- <verified_tree.command>`, reading the command from `process-gates.json` so it is never
  retyped with other flags. It prints the `git push` to run and does not push. The full suite then runs once per
  push, with the flags the stamp needs.

### 3. A mechanical DRY and size check, failing on what a change adds

- **Duplicate blocks (`scripts/dry_check.py`, standard library `ast` + `hashlib`).** Every compound statement
  (`for`, `while`, `if`, `with`, `try`, and function bodies of ≥ 2 statements, docstring dropped) with ≥ 6
  statements in its subtree is hashed from `ast.dump(node, annotate_fields=False)`; only the outermost match of a
  nested pair is reported. A block in a line the change adds or modifies (in a changed `.py` file, tests
  excluded) whose hash occurs anywhere else in tracked Python fails, naming both places. Calibrated on today's
  tree (346 files): 3 duplicate groups at ≥ 6 statements — the `testpaths` loop (fixed by this change: one
  `_shared.testpaths(text)` both callers use), `agentsmith/config.py:96` ≡ `scripts/_shared.py:272`, and
  `agentsmith/_stdlib.py:131` ≡ `templates/onprem-deploy/scripts/_env.py:27`. The last two are listed in a
  `dry.allow` list in `process-gates.json` with why (the on-prem scripts ship standalone; `agentsmith/` does not
  import `scripts/`), and that list only shrinks, as `pillars.allow` does. Gate rule: commit, sweep and CI.
- **Size and complexity budgets to failure, as a ratchet (OD4).** AgentSmith's own code: `scripts/code_health.py`
  runs Ruff's five D5 rules over the changed files at base and at head and fails on a breach the head adds — a new
  function over budget, or one that was within it and now is not; the 180 existing breaches are listed and
  counted, not failed. Portal: `eslint.config.mjs` moves the D5 rules from `warn` to `error`, with the current
  count pinned by `--max-warnings`-style ratchet if any remain. Tenants: the two templates' code-health steps fail
  instead of warning, which `ci-python-fastapi.yml` already promises "from 4.2.0" — so this ships in 4.2.0 and the
  CHANGELOG says what newly fails and how to see the list first (`ruff check --select …`).

### Expected effect (estimates, to be measured on the first two slices after)

| | Now | After |
|---|---|---|
| CI wall per PR | ≈ 24 min | ≈ 15 min (balanced shards; lock-free selection) |
| Full re-run after a rebase merge | every merge, ≈ 36 min | only when the merged tree was not tested |
| Actions minutes per slice | ≈ 150–200 | ≈ 60–80 |
| Local per slice (suite + mutations) | ≈ 1 h of suite runs, ≈ 5 h broad mutation | ≈ 30–45 min |
| Derived-file drift found | in CI or at push | at the commit that caused it |

### Order of work

Done in this design's own commits (docs, ungated): lever Group 12 in `docs/review-levers.md`,
`docs/design-review-checklist.md` and `docs/review-lever-notes.md`, with three levers folded into
`rebuild-dont-add` and `dont-redo-finished-work` (owner, 2026-12-28).

C0 portable playbook: `docs/build-loop-playbook.md`, generated by `generate-ide-config.py --playbook` from the lever
docs (Group 12, the two widened levers, their build-time reframes) plus OD1's manual instructions and a
standard-library pre-commit snippet, which its test runs as a real hook on both commit routes; declared as reference
documentation in `templates/agent-rules.yaml`; a drift test fails when it differs from a fresh render. It names no
AgentSmith command, so any repository can copy it ·
**release 4.1.3** (docs-only patch: Group 12 + C0; its own `release-4-1-3` design) · **tenant sync PRs**
(KycSentinel, oil-price-demo: framework pin to `v4.1.3` and `agentsmith sync`; Tenant B stays frozen; scratch repos are
outputs) · C1 trace graph narrowed + `--anchors` · C2 `gates sync` + commit rule (`derived`) · C3 `gates ready` ·
C4 shard seconds + local selection + triggers + `gates run` · C5 `post-merge.yml` · C6 `dry_check` + `testpaths`
fix · C7 code-health ratchet + templates (closes backlog B7, burn-down `s50`; the template flip ships in 4.2.0).
One slice per session; C1–C3 first after the release, since every later slice pays less with them.

## Invariants

- I1 — after `agentsmith gates sync`, every derived file in the index equals what its builder writes from nothing over an export of that index, and the commit gate refuses an index where one differs
  - oracle: each builder run directly by the test in a fresh `git archive` of the index, with no cache and no prior output, then a byte comparison — none of it through `gate_sync.py`
  - cases: generated repositories from steps D1–D8 (add, edit, rename, delete a source file; add a review pass; edit a design; stage part of a file; leave an unstaged edit) over ten seeds, each step followed by sync and by an unsynced commit attempt
  - enforcement: the commit gate's `derived` rule (commit-msg, sweep, CI), and `ready`'s `sync --check` before the stamp
- I2 — the trace graph is unchanged by any edit confined to review records or to the bodies of existing source files
  - oracle: the graph built before and after the edit, compared as JSON; and a field scan asserting no node holds `passes`, `signoff` or `loc`
  - cases: generated edits — append a pass, add a sign-off, change a finding count, add and remove lines in N source files, rename a symbol inside a function — mixed with control edits that must change it (new file, new import, new design)
  - enforcement: `scripts/test/test_trace_graph.py` in the required Python job, and the push stamp's `graphs_current`
- I3 — `post-merge.yml` skips the full run only when a successful `pull_request` run of Self-Test recorded the same tree as the pushed `main` commit; every other answer, including an error, runs it
  - oracle: `git rev-parse <sha>^{tree}` in the test's own repository, against a table of recorded runs the test writes; the decision is compared with that table, not with the script's lookup
  - cases: generated histories — rebase onto an unchanged base (same tree), onto a moved base (different tree), a run that failed, was cancelled or is still running, two runs for one tree, an API error, a missing or expired artifact, a `pull_request` run of another workflow, a run a fork started
  - enforcement: `scripts/test/test_post_merge.py` in the required Python job; `test_required_check_name.py` asserts the required jobs carry no `if:` or `needs:` and Self-Test has no `push` trigger
- I4 — no shard's planned load exceeds 4/3 of the optimal makespan for the measured seconds, and every catalogue suite has a weight derived from a measurement
  - oracle: brute-force optimal partition of the same weights (exhaustive for ≤ 12 suites, written in the test)
  - cases: generated weight lists — uniform, one dominant suite, many equal, a zero, unmeasured suites mixed in — for N = 1 to 6 shards; plus the live catalogue against `mutation_seconds.json` for coverage
  - enforcement: `scripts/test/test_mutation_shard.py` in the required Python job
- I5 — a suite is selected exactly when a changed path matches its own inputs or a shared trigger, and a change to only `requirements*.lock` or `requirements*.txt` selects none
  - oracle: a reachability walk over the suite's mutated files, tests and their imports, written in the test from `ast` without calling `triggers()`
  - cases: generated change sets over the live catalogue — each suite's own files one at a time, each shared trigger, each requirements file, untracked files, renames, an unknown base
  - enforcement: `scripts/test/test_mutation_check_scope.py` in the required Python job, and a curated mutant per `SHARED_TRIGGERS` entry
- I6 — every block of six or more statements that a change adds and that also occurs elsewhere in tracked Python is reported, and nothing else is
  - oracle: a token-stream comparison (`tokenize`, comments and docstrings stripped) over the same files, sharing no code with the `ast` hasher
  - cases: generated pairs — the same block in two files, renamed function around it, different indentation, a comment added, a one-statement difference, a block of five statements, a nested duplicate, an allow-listed pair, a duplicate only in tests
  - enforcement: the gate rule on commit, sweep and CI, and a curated suite `dry_check` with one mutant per rule branch
- I7 — the code-health check fails exactly when a changed function breaches a budget at head that it did not breach at base
  - oracle: Ruff run by the test on the two revisions of a generated file, its JSON diffed by the test
  - cases: generated functions at budget − 1, at budget and over it for each of the five rules, renamed, moved between files, deleted, and an existing breach left untouched
  - enforcement: `scripts/code_health.py` as a required step in the Python job, and the templates' step failing in the scratch-tenant build
- I8 — `docs/build-loop-playbook.md` states every Group 12 lever, `rebuild-dont-add` and `dont-redo-finished-work` with the text the lever docs give them, and names no AgentSmith command
  - oracle: the test's own parse of `docs/review-levers.md` and `docs/design-review-checklist.md` (a regex over the lever lines, not the generator's reader), and a list of AgentSmith verbs the playbook must not contain
  - cases: generated edits to the lever docs — a lever added to, removed from or reworded in Group 12, one of the two widened levers reworded, a slug renamed — each followed by the drift test without and with a re-render
  - enforcement: `scripts/test/test_build_loop_playbook.py` in the required Python job, which runs `generate-ide-config.py --playbook --check-only` on the committed tree — where the gates table (`test_gate_steps.py`) and the registry (`test_gate_models.py`) are held too; Self-Test has no separate drift step for them, so none is added (each check once)

## Pillars

- P1 applies — the owner's 2026-12-28 brief and the measurements in `## Problem` (runs 52152908414, 52028410747) are the requirement; this note precedes any code, and OD1–OD4 are confirmed by the owner first.
- P2 applies — reuses `ci_tree.export`, `agentsmith gate kg build/impact`, `generate-ide-config.py` and `mutation_check.select_suites`; adds `scripts/gate_sync.py`, `scripts/dry_check.py`, `scripts/code_health.py`, `scripts/post_merge.py` and `.github/workflows/post-merge.yml`, standard library only; Ruff is already pinned in `requirements-lint.txt`.
- P3 applies — `gates sync`, `gates ready`, the `derived` and `dry` rules run inside the existing `agent.gate` spans of `scripts/process_gate.py`; the two new CLI verbs emit one `agent.gate.sync` / `agent.gate.ready` span each with the repository and the files rebuilt.
- P4 applies — I1–I7 each have a generated-case test against an independent oracle (`scripts/test/test_gate_sync.py`, `test_trace_graph.py`, `test_post_merge.py`, `test_mutation_shard.py`, `test_mutation_check_scope.py`, `test_dry_check.py`, `test_code_health.py`); the closed tables (derived files, `SHARED_TRIGGERS`, D5 rules) get one curated mutant per entry.
- P7 applies — Python 3.11 (`.python-version`) standard library (`ast`, `hashlib`, `tokenize`, `json`); new config keys validated in `scripts/gate_config.py` and `scripts/gate_models.py` (Pydantic V2) as `verified_tree` is; the workflow is YAML with pinned actions.
- P8 n/a — no telemetry wire change; the new spans use the existing gate span attributes.
- P9 n/a — no orchestration.
- P10 n/a — no model call; "tokens" here are the coding agent's, saved by fewer runs and smaller outputs.
- P11 applies — `post-merge.yml` reads artifact names and run conclusions from the GitHub API: the tree hash is matched as 40 hex characters exactly, never interpolated into a shell command, and anything else is "not tested"; a run a fork started is not proof, since the fork wrote the workflow that recorded the tree.
- P12 applies — `post-merge.yml` uses `GITHUB_TOKEN` with `actions: read` and `contents: read` only; no new secret; the full run is a `workflow_call`, so no `actions: write` is needed.
- P13 applies — no check gets weaker: the post-merge full run is skipped only on proof the same tree passed every required check, the weekly full catalogue stays, lock triggers move to the full suite plus the weekly run (OD3, stated as a residue), the `dry.allow` list only shrinks, and new commit rules (`derived`, `dry`, code health) are added in `enforce` and judged on the whole before-and-after state.
- P14 applies — the trace graph loses `passes`, `signoff` and `loc` and is rebuilt from nothing; `mutation_seconds.json` replaces `MINUTES` and pins seconds only (a stale value costs balance, never a result); `THIRD_PARTY_LICENSES.md` is rebuilt only in the lock's environment.
- P15 applies — `post-merge.yml` has one definite "skip" (a successful run recorded this tree); not found, failed, cancelled, in progress and an API error are all "run"; `sync --check` reports "not rebuilt: environment differs" for licences, never "current".
- P16 applies — a failed `sync` leaves the index as it was (it writes into a temporary export and stages only after every builder succeeded); a failed lookup in `post-merge.yml` falls to the full run; a failed `ready` stops before the stamp and names the step.

## Owner decisions

Settled 2026-12-28, asked one at a time with the trade-offs above:

- **OD1 — refuse at the commit; never regenerate and stage.** AgentSmith repositories are told to run
  `agentsmith gates sync`; a repository that has not opted in to AgentSmith gets the per-file rebuild instructions.
- **OD2 — skip the post-merge full run when a successful PR run tested the identical tree.** The process gate runs
  on every `main` push; any doubt runs everything; the weekly full catalogue stays.
- **OD3 — remove `requirements*.lock` and `requirements*.txt` from `SHARED_TRIGGERS`.** The residue (a library
  upgrade changing a mutant's verdict) is bounded by the PR's full suite and the weekly run.
- **OD4 — the code-health ratchet now for AgentSmith's own code; the tenant templates fail from 4.2.0.** Backlog B7
  and burn-down `s50` fold into C7: one item, not two.
- **The local mutation gate** runs this commit's suites (`--changed-since HEAD`) in `agentsmith gates run` too;
  `run-the-gates-ci-lists` points at `narrow-locally-broad-in-ci`.
- **Overlapping levers merge:** `verdict-keyed-by-tree` into `dont-redo-finished-work`; `derived-at-the-commit` and
  `derived-holds-only-what-it-is-for` into `rebuild-dont-add`. Group 12 keeps six.
- **Distribution:** a PR to AgentSmith `main` (merge by rebase on the owner's word), a docs-only release 4.1.3,
  sync PRs in the active tenants, and the portable playbook (C0) for repositories without AgentSmith.

## Deviations

none

## Dependencies

none — standard library (`ast`, `hashlib`, `tokenize`, `json`, `subprocess`) and tools already pinned (Ruff in
`requirements-lint.txt`, ESLint 9.39.5 in `portal/package-lock.json`). No lock file changes.

## Levers

- `generator-reads-the-tree` — `THIRD_PARTY_LICENSES.md` is rebuilt only in the lock's environment; every other derived file is a function of the index.
- `dont-redo-finished-work` — `post-merge.yml` reuses a PR run's pass by tree hash; any doubt runs everything (I3).
- `split-by-measured-cost` — shard weights from `mutation_seconds.json`, unmeasured suites estimated from their mutation count (I4).
- `narrow-locally-broad-in-ci` — local mutation runs `--changed-since HEAD`; the branch-wide run is CI's four shards.
- `triggers-name-inputs` — the requirements files leave `SHARED_TRIGGERS`; the residue is stated and covered by the weekly run (I5, OD3).
- `one-command-before-push` — `gates ready` runs sync, the clean-tree check and the stamp, in that order, with the configured command.
- `debt-ratchet` — `dry_check` and `code_health` fail what a change adds and list what was there (I6, I7).
- `rebuild-dont-add` — every derived file is built from nothing over an export of the index and compared with that build; `gates sync` is the one command and the `derived` rule refuses a stale file at the commit that staled it; the trace graph drops `passes`, `signoff` and `loc`, which no reader uses (I1, I2).
- `fixture-truth` — the trace graph stops holding values that change with every record edit (`passes`, `signoff`, `loc`), so two correct builds of one tree are byte-equal and a review pass no longer stales it (I2).
- `one-verdict` — a check's answer on a tree is reused, not recomputed: the post-merge run trusts the PR run that recorded the same tree (I3).
- `judge-the-ends` — the post-merge decision reads only the tree before and after; the code-health ratchet reads only base and head (I3, I7).
- `guards-must-be-able-to-fail` — the post-merge skip has one definite case and falls to "run" on every other (I3).
- `gate-integrity` — the derived-file rule compares against a fresh build, not against the sync it checks (I1); `dry_check` is checked by a tokenizer it shares no code with (I6).
- `independent-oracle` — each invariant's oracle is named above and shares no code with the change.
- `generated-not-reported` — the A1 lock case and the `testpaths` case are outputs of the I5 and I6 generators, not the tests.
- `run-the-gates-ci-lists` — `gates ready` runs the stamp with the configured command, once, so the local run is the one the push hook checks.
- `no-copy-paste` — made mechanical by `dry_check`; the `testpaths` copy is merged into `_shared.py`.
- `parameterize-dont-clone` — one `testpaths(text)` parser for both callers; one table of derived files for sync and check.
- `pin-unremovable-duplicates` — the two allow-listed duplicates are pinned by `dry.allow` with a reason, and the list only shrinks.
- `measure-at-real-volume` — shard weights come from measured seconds (dated, from a named run), not a hand table.
- `honest-assurance` — the lock-trigger removal states its residue (a verdict change from a library upgrade, bounded by the PR's full suite and the weekly run) instead of claiming none.
- `small-verified-slices` — seven slices C1–C7, each with its own review.

## Out of scope

- Splitting one heavy suite across shards (`security_contract`, 845–1345 s, sets the floor of a full-catalogue
  run); a follow-up if the weekly run's wall time matters.
- The mutation job's unpinned `pip install pytest pytest-asyncio pydantic …` after the hashed lock install: its
  environment is not exactly the lock's. Filed as a follow-up, not changed here.
- Near-duplicate detection with renamed variables (alpha-normalised hashes); measured later against the false
  positives it would add.
- Hand-written drift (`docs/DESIGN.md` tree, design `## Dependencies`, docstrings): `DESIGN.md` already has a drift
  test; the others are review work.
