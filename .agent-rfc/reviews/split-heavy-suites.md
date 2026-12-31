# Review — a heavy mutation suite no longer sets how long CI takes

Design: `.agent-rfc/designs/split-heavy-suites.md`

Measured before the change, on #182's run 52783095851: shard 1 ran `framework_sync` alone for 63 minutes (a baseline of about 3.7,
35 mutations in about 59.5), the other shards 7, 14 and 11. Twelve of the new test cases fail on the old runner. `main`'s full run after
the merge (52794822995) took 41 minutes on shard 1 and 15 to 24 on the others.

## Pass 1 — findings: 3

Against `docs/review-levers.md`, the diff read line by line and 16 hand mutants, each run on its own copy.

1. **A failed build hid its own error** (`when-the-fallback-fails`). `_copied` named an original by how many exist, so after a builder
   raised, the next test met `FileExistsError` instead of the builder's error. It now takes a fresh directory each time; held by
   `test_a_build_that_fails_says_so_to_every_test_that_needs_it`.
2. **Nothing held what a piece weighs** (a mutant giving each piece its whole suite's minutes survived). The weights are now compared with
   the arithmetic done by hand in `test_a_suite_heavier_than_a_shards_share_is_split_and_a_lighter_one_is_not`.
3. **The stale-index check could not fail** (`test-that-cannot-fail`; a mutant dropping `update-index --refresh` survived). The test asked
   `git status` first, which repairs the index. `diff-index` is now asked first.

## Pass 2 — findings: 3

The suite's real mutations, run through the new dealing on scratch clones, with each run's time and first failing test kept.

1. **With workers, a mutation caught early took a whole run** (222 s here for one the third test catches). `pytest-xdist` hands each
   worker a block of tests and a worker finishes its block after `-x`. `--maxschedchunk=1` stops that (68 s in the next run); held by
   `test_with_workers_too_a_caught_mutation_stops_the_run`, which fails without the flag.
2. **Quick files ran after the slow one**, so the mutations only they catch waited for all of it. Listed first, one that took 235 s takes 7.
3. **`test_tenant_adopt.py` was then listed before `test_framework_sync.py`**, which made every mutation the second catches wait for the
   first (76 s against 33 s). One mutation of 35 needs it, so it is last.

## Pass 3 — findings: 0

The fixes re-read, both surviving hand mutants run again and caught, and these looked at and found right:

- *A patched scaffolder.* `test_an_adopted_config_naming_this_installs_paths_is_moved_to_provider_and_still_passes` patches the scaffolder and
  calls `_adopted` itself, so its tenant never enters the store. The other callers of `_adopted` (`test_agent_tokens.py`,
  `test_private_provider.py`) import the builder and are unchanged.
- *A mutation and the store.* A mutation run is a new pytest process, so each builds its tenants from the mutated code.
- *Two pieces of one suite on one shard* are joined, so its baseline runs once there (`test_the_shards_run_every_mutation_exactly_once`).
- *The first diagnosis was wrong in one point.* The plan had been to install `pytest-timeout` in CI; the job's log shows 2.4.0 is already
  installed from the lock, with 120 s per test. Nothing was changed for it.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the dealing rule stays in one place (`plan`), which `shard` reads; one plugin check serves both plugins; the three tenant fixtures share one copier and one environment helper.
Group 2 · Quality / safety — [x] checked — a developer tool; its only inputs are the catalogue and two integers.
Group 3 · Architecture / hygiene — [x] checked — `docs/DESIGN.md`, `docs/PRODUCT_BACKLOG.md` and `CHANGELOG.md` updated; no dependency added.
Group 4 · Process — [x] checked — measured, then design, then failing tests, then code; the design was amended when the real run showed the block and order faults.
Group 5 · Intuitive UI — [x] checked — command output only: a shard prints "n of m mutations" for a piece.
Group 6 · Signal integrity — [x] checked — no mutation or test removed; a survivor still runs every test with workers; a failed tenant build shows its own error to every test.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] n/a — no input from outside the repository, no secret.
Group 9 · Regulation & compliance — [x] n/a — no compliance catalogue, profile or evidence code changed.
Group 10 · Code optimisation — [x] checked — measured before and after, below.
Group 11 · Invariants, not instances — [x] checked — `independent-oracle` (a `Counter` of what the shards run), `generated-not-reported` (everything, each suite alone, 40 seeded selections, two weight tables, 1 to 7 shards).
Oracle: `scripts/test/test_mutation_check_scope.py::test_the_shards_run_every_mutation_exactly_once`, `scripts/test/test_mutation_check_scope.py::test_workers_do_not_change_a_verdict`, `scripts/test/test_framework_sync.py::test_a_copied_tenant_stands_alone`
Ran on: ci-tree 156dbae85d81 full all exit 0

Defect kind and siblings checked: one suite setting the wall time. `tenant_adopt` and `security_contract` are the next heaviest; they are split by the same rule when they exceed a share, and keep one process until someone measures that workers help them. What this does not cover: the time in CI, which only a run there shows, so `MINUTES["framework_sync"]` is an estimate; and a baseline on this machine failed one test, on both of two concurrent runs, at a load average near 110. The runner did not keep the test's name. The same tree passed every run since (four baselines, and the full suite), so it is put down to load, not proven.
Tests added: 11 functions in `scripts/test/test_mutation_check_scope.py` (one replaced), 2 in `scripts/test/test_framework_sync.py`.
Reproduced before fixing: yes — the CI log's timestamps, and twelve new test cases failing on the old runner.
Mutation-checked: yes — 16 hand mutants of the runner, the catalogue entry and the tenant store, on copies, all caught (two only after Pass 1's fixes), and `--maxschedchunk=1` removed, caught; all 35 mutations of `framework_sync` run through four shards with workers, all caught. The two changes of file order came after that run: four mutations were run again, two of them in the final order, all caught.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build`.
Performance measured: here, on a shared machine: fixtures 589 to 74 test-seconds in one run of the suite; a mutation caught only in a quick file 235 s to 7 s; one caught early in `test_framework_sync.py` 33 s with workers, 42 s without. Not measured in CI.
Security gates: `ruff check .` and `mypy` on Python 3.11 with `requirements.lock`.
Compliance evidence: n/a.
Manual-only levers: `docs-match-behaviour`, `honest-assurance`, read over every changed line.
Gates run: the full suite through `scripts/ci_tree.py` (4406 passed, 23 skipped); `ruff check .`; `mypy`; `scripts/verify_system.py --check-kg`; `scripts/trace_graph.py --check`; `generate-ide-config.py --gates --check-only`; `process_gate.py artifacts`; the commit hook.

Levers reviewed: `gate-integrity`, `split-by-measured-cost`, `ambiguous-signals`, `test-the-contract`, `honest-assurance`, `when-the-fallback-fails`, `test-that-cannot-fail`, `independent-oracle`, `generated-not-reported`, `narrow-locally-broad-in-ci`

KG query: kg:0c72122bc9d3

## Pass 4 — findings: 0

Rebuilt on `main` at `dc7f077` (`provider-outside-workspace`) by cherry-pick. Six files conflicted: five review records, where both
passes stay and this change's is renumbered to come last, and the trace graph, rebuilt by its command. The added and removed lines of
the runner, the catalogue, both test files, the changelog and the docs are the ones Passes 1–3 reviewed. `main` brings four mutants
into `framework_sync` (now 39) and new tests into `test_private_provider.py`, which this change runs in four processes and earlier:
each test has its own `tmp_path`, and the module's copy of the provider is made once per process and only read.
On the new tree the full suite passes (the sign-off's `Ran on:`, 4413 passed, 23 skipped) and the four new mutants are caught with
workers. The other 35 were not run again and are CI's. A first full run failed two tests, `test_process_gate.py`'s
`test_session_start_says_when_gate_spans_are_not_emitted` and `test_vendoring_retired.py`'s `test_the_provider_setup_installs_what_kg_check_imports`:
the shell had this checkout on `PYTHONPATH`, which supplies what both tests take away. Both pass without it and fail with it.

First measurement in CI (the branch before this rebuild, `6f3cfc6`): the four shards took 19, 24, 19 and 20 minutes, against 63, 7, 14
and 11. `framework_sync` took 16.9 minutes with its 35 mutants, on one shard: at an estimated 13.0 it is lighter than a share, so
nothing was split. Writing 16.9 alone into `MINUTES` was tried on that run's own timings and is worse, 29 minutes for the slowest shard,
because the other weights date from October and suites added since weigh one minute each. All of them measured gives 20. That is
`build-loop-cost` C4, so the 13.0 stays, marked as an estimate.

The change's scope is now `kg:0c72122bc9d3` (the sign-off's): the rebuild adds `provider-outside-workspace`'s record and
`test_private_provider.py`, both read in this pass.

## Pass 5 — findings: 0

A repair asked for by the stop hook, not a change. The stop hook ran the main checkout's gate code (`cdf04e1`), which predates `RUNS` edges and
so computes another scope (`kg:235c6cdfad68`) than the commit's own code does (`kg:0c72122bc9d3`). `89959b969d` passes `process_gate.py ci` from
this checkout. No gated file, code, test or verdict changes. The hook's line about `docs/build-loop-playbook.md` has the same
cause. This commit carries `Repairs: 89959b969d`.

## Pass 6 — findings: 0

`scratch-app-format` (`.agent-rfc/designs/scratch-app-format.md`) changes files this design's scope overlaps: both graph fixtures. Checked against `docs/review-levers.md`: the mutation runner, its catalogue and its tests are unchanged. Its own review is `.agent-rfc/reviews/scratch-app-format.md`. Nothing new.

## Pass 7 — findings: 0

A repair asked for by the stop hook, not a change. Merging #184 by rebase gave Pass 5's commit a new id, `ad666939ea`, which Pass 5's trailer
does not name. The cause is the same: the main checkout's gate code (`cdf04e1`) predates `RUNS` edges and computes `kg:235c6cdfad68`
where the commit's own code computes `kg:0c72122bc9d3`. `ad666939ea` passes `process_gate.py ci` from this checkout. No gated
file, code, test or verdict changes. This commit carries `Repairs: ad666939ea`.

## Pass 8 — findings: 0

`build-loop-cost` C5 (`.agent-rfc/designs/build-loop-cost.md`) changes files this design's scope overlaps: the mutation catalogue, `scripts/test/test_mutation_check_scope.py` and both graph fixtures. Checked against `docs/review-levers.md`: `plan()` and the weights are untouched; the new suite is unmeasured and weighs one minute, until C4 measures it; the four shards and their names are the same. Its own review is `.agent-rfc/reviews/build-loop-cost.md`, Pass 11 on. Nothing new.
