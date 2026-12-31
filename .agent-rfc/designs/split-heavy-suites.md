---
status: active
scope:
  - scripts/mutation_check.py
  - scripts/mutation_catalogue.py
  - scripts/test/test_mutation_check_scope.py
  - scripts/test/test_framework_sync.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# A heavy mutation suite no longer sets how long CI takes

## Problem

On #182 (run 52783095851) the four mutation shards took 63, 7, 14 and 11 minutes. Shard 1 held one suite,
`framework_sync`, read from its log's timestamps: a baseline of about 3.7 minutes, then 35 mutations in about 59.5. Every
change to `agentsmith sync` now waits an hour. No mutation hung: `pytest-timeout` is installed there and stops a test at 120 s.

Three causes, each measured:

1. **A suite cannot be split.** `mutation_check.shard` deals whole suites, so three runners finish and the fourth goes on alone.
2. **Each run uses one process, and the slowest file goes first.** Five mutations are caught only in the quick files that come after
   `test_framework_sync.py` and take 219 to 285 s each. `pytest-xdist` is in the lock and installed in that job, and the job beside
   it runs the same test files with `-n auto`; the runner does not.
3. **The tests rebuild the same tenant.** In one run of the suite's five files, fixtures take 589 of 1394 test-seconds (42 %).
   578 of them are `test_framework_sync.py` adopting or scaffolding the same few repositories 67 times.

## Approach

- **A suite heavier than one shard's fair share is dealt in pieces.** Fair share: the selected suites' total weight over the
  number of shards. A suite above it is cut into as many pieces as shares it fills, at most one per shard, taking every k-th
  mutation, so neighbours of like cost land apart. Pieces are dealt with the whole suites, heaviest first, as today. Pieces of one
  suite that meet on a shard are joined, so a shard never runs one baseline twice. Every piece runs the suite's full baseline
  first: a shard trusts no other shard's result. A shard prints how much of a suite it was dealt.
- **`Suite.workers`: how many processes run that suite's tests.** Default none, which is today's one process. `framework_sync`
  gets 4, what a GitHub runner has. The baseline and the mutations run alike. Declared, not derived from `MINUTES`: a suite that
  got faster would fall under a threshold and go back to being slow. Small suites keep one process, because starting workers
  costs them more than it saves. Workers get one test at a time (`--maxschedchunk=1`): by default each is handed a block of
  dozens and finishes it after `-x` has stopped the run, so a mutation the third test catches took a whole run.
  Without `pytest-xdist` it runs in one process, as the timeout is already optional.
- **`framework_sync` lists its test files in the order that catches soonest:** the three that take seconds, then
  `test_framework_sync.py`, which catches 30 of the 35, then `test_tenant_adopt.py`, which one needs. The same files, so the same
  mutations are caught.
- **`test_framework_sync.py` builds each kind of tenant once per test process and copies it.** Each test still gets its own
  directory, home and git repository. The two builders do not change and never read the store: a test that patches the scaffolder
  calls the builder itself, so no patched tenant can be handed to another test. A mutation run is a new process, so a tenant
  built from unmutated code never reaches it.
- **`MINUTES["framework_sync"]`** is stale (10.0). It gets an estimate, marked as one, until a CI run of this change measures it.

Rejected: dropping or merging mutations or tests (less is defended); picking the likely test first by a per-mutation hint
(a hint goes stale silently; the backlog's "caught does not say which test caught it" is its own change); a fifth shard (a new
required check for the owner to add, and the suite would still sit whole on one).

**Beside `build-loop-cost` C4** (measured seconds instead of `MINUTES`, not built): it replaces the weights this reads, not the
dealing. Its I4 compares a plan with the best partition of whole suites; a plan with pieces can only be compared with the best
partition of the pieces, so C4 takes `plan()`'s pieces as its items.

## Invariants

- I1 — over all shards, every mutation of every selected suite runs exactly once
  - oracle: `scripts/test/test_mutation_check_scope.py::test_the_shards_run_every_mutation_exactly_once` counts (suite, mutation) pairs with a `Counter` against the selection, using nothing of the plan
  - cases: the live catalogue, each suite alone, and seeded random selections and weights, for 1 to 7 shards
  - enforcement: that test, in the required Python job
- I2 — a mutation gets the same verdict from several processes as from one
  - oracle: `scripts/test/test_mutation_check_scope.py::test_workers_do_not_change_a_verdict` runs one toy suite both ways and compares with the literal verdict
  - cases: a caught mutation, a surviving one, a baseline already failing
  - enforcement: that test, in the required Python job
- I3 — a copied tenant shares nothing with the tenant it was copied from
  - oracle: `scripts/test/test_framework_sync.py::test_a_copied_tenant_stands_alone` searches every file for the original's path, asks `git status`, and changes one copy to look at the next
  - cases: adopted and made by init
  - enforcement: that test, in the required Python job

## Pillars

- P1 applies — `.agent-rfc/designs/split-heavy-suites.md` is written from the CI log's timestamps and before any code.
- P2 applies — `pytest-xdist`, `dataclasses.replace` and `shutil.copytree` do the work; `scripts/mutation_check.py` keeps its dealing rule. No dependency is added.
- P3 n/a — a developer tool with no service path.
- P4 applies — `scripts/test/test_mutation_check_scope.py` gets the plan's tests before the code; no test or mutation is removed.
- P7 n/a — no application code.
- P8 n/a — no telemetry.
- P9 n/a — no agent code.
- P10 n/a — no model call.
- P11 n/a — the inputs are this repository's own catalogue and tests.
- P12 n/a — no secret is read.
- P13 applies — `scripts/mutation_check.py` is a required gate: every mutation still runs on some shard (I1), a survivor still runs every test (I2), and the four required check names do not change.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are rebuilt by their command.
- P15 applies — `scripts/mutation_check.py` prints "n of m mutations" for a piece, so a shard's "all caught" is not read as the whole suite's.
- P16 applies — a failed shard is re-run alone from the Actions page and deals the same plan; `scripts/mutation_check.py`, given a suite's name and no `--shard`, still runs all of it in one place.

## Deviations

none

## Dependencies

None added, removed or changed.

## Levers

- `gate-integrity` — less waiting, the same mutations, tests and required checks.
- `split-by-measured-cost` — the split follows each suite's weight against the shard's share, not a suite's name.
- `ambiguous-signals` — a piece says it is a piece.
- `test-the-contract` — the plan is tested by what the shards run, not by how it is computed.
- `honest-assurance` — the time saved is measured in CI, or said to be an estimate.
