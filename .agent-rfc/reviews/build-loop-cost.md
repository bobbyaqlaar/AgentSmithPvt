# Review — build loop cost

Design: `.agent-rfc/designs/build-loop-cost.md`. The design and lever Group 12 were committed ungated
(`e0d00b9`, `9e07ae9`, `da7b751`, `4e48072`, merged by rebase as PR #176); this record starts with slice **C0**, the first gated one.

## C0 — the portable build-loop playbook

**Built (2026-12-28).** `scripts/generate-ide-config.py --playbook` renders `docs/build-loop-playbook.md` from the
build-loop group of `docs/review-levers.md` and `docs/design-review-checklist.md`: the group's introduction and its
reframe, each of its six levers and the two its introduction names from other groups (`rebuild-dont-add`,
`dont-redo-finished-work`) as rule and build-time reframe, then OD1 by hand ("Derived files at the commit, by hand")
and a standard-library pre-commit hook. The two widened levers are not listed in the generator: they are the
backticked slugs of the group's introduction that are levers outside it, so renaming one in the docs renames it in
the playbook. The render refuses a playbook that would name an AgentSmith command or path, and `--playbook` is
dispatched before the rules-file lookup, so `--check-only` cannot "skip" in a repository without
`templates/agent-rules.yaml`. Declared in `templates/agent-rules.yaml` › `artifacts.reference` (without it,
`process_gate.py artifacts` refuses the file as a stray: checked by staging it against a registry without the
entry); `templates/governance.json` regenerated; `docs/DESIGN.md`'s tree names the file (and says 12 groups, not 11).

The design changed first, before C0's code: I8's enforcement named "the drift step beside `--gates`" in
Self-Test, and there is none — the gates table (`test_gate_steps.py`) and the registry (`test_gate_models.py`) are
held by tests in the required Python job. `test_build_loop_playbook.py` runs `--playbook --check-only` the same way,
and no workflow step is added (`dont-redo-finished-work`: one check, one place).

## Pass 1 — findings: 4

- `no-copy-paste` / `grep-for-siblings` — the new mode's compare-and-diff block was the third copy of the one in
  `_registry_mode` and `_gates_mode`. All three now call `_write_or_compare(target, expected, source, flag,
  check_only)`. The gates message reads "validation-checklist.md matches the `# agentsmith:gate` tags" instead of
  "… gates table matches the workflow tags"; nothing reads either (grep over `scripts/`, `agentsmith/`, `docs/`,
  `.github/`). `_compliance_mode` compares two files with one message and is left as it is.
- `when-the-fallback-fails` / `screens-tell-the-truth` — the published hook let `FileNotFoundError` escape when a
  builder's program is not installed: the commit was refused, but by a traceback that names neither the file nor
  the command, which is the one thing the hook promises. `OSError` is now "its build failed" with both;
  `test_a_builder_that_is_not_installed_refuses_the_commit_and_says_so`.
- `test-that-cannot-fail` — the oracle compared rule text as a substring, so a rule that kept the docs' dating mark
  (`**(2026-12-28)** A committed generator's …`) still "contained" it: that hand mutant survived every test but the
  drift test. `mismatches` now compares the whole labelled line (`**Rule.** <text>`, `**When you build.** <text>`).
- `each-entry-mutated` — the render's forbidden list had nine entries and the refusal test injected three, so
  removing `"gates ready"` from it would have survived. The generator's list and the test's (written separately)
  now hold the same sixteen terms, and the refusal test injects each of the test's terms into a lever line, so a
  term removed from the generator fails its own case.

Also: `_render` in the test re-inserted `scripts/` into `sys.path` on each of its 45 calls; it is one module-level
import now (`every-line-earns-its-place`).

## Pass 2 — findings: 0

Over the whole change, against `docs/review-levers.md`:

- `runnable-docs` — the hook is run as the playbook prints it (the fenced block, only `DERIVED` filled in) in a
  fresh repository with its own `HOME`, no system git config, no inherited `GIT_*` and `core.hooksPath` set to its
  own folder, so no machine-wide hook runs: refused stale on `git commit`, `git commit -a` (a temporary index) and
  `git commit <paths>` (the working tree current, the index not), accepted after the rebuild and `git add` it names,
  refused when the builder fails or is missing.
- `rebuild-dont-add` / `generator-reads-the-tree` — the playbook is a function of the two lever docs only: no clock,
  no environment, no counts or line numbers; the docs' dating marks are dropped, so a lever re-dated does not
  change it unless its text does.
- `independent-oracle` — the test reads the docs line by line with its own patterns (`_group`, `_RULE`, `_REFRAME`),
  not the generator's `_section` / `_LEVER_LINE`, and finds the two named levers its own way.
- `generated-not-reported` — five edit families (lever added, removed, reworded in the group, a named lever
  reworded, a slug renamed) over three seeds; each must change what the oracle expects, drift (`--check-only` exit
  1 and the oracle's mismatch) and match again after a re-render.
- `gate-integrity` — the CLI's `--check-only` is checked in a repository with no rules file, where every other
  `--check-only` mode prints "skipped" and exits 0.
- `docs-match-behaviour` — the CHANGELOG bullet, the design's C0 paragraph and the playbook's own instructions say
  what the tests run; the design's I8 enforcement line now names where the check runs.
- `honest-assurance` — what the hook does not cover is said in the playbook: a builder whose output depends on the
  machine stays out of its table. Not said, and not claimed: it exports the whole index per commit (cost grows with
  the repository) and does not export submodules.
- `implemented-not-invoked` — `--playbook --check-only` runs from `test_build_loop_playbook.py`, collected by the
  required Python job's `pytest scripts/test/`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one `_write_or_compare` for the registry, the gates table and the playbook; the two widened levers are read from the group's introduction, not listed twice.
Group 2 · Quality / safety — [x] checked — the hook refuses on a failed or missing builder and names the command; the render refuses an AgentSmith term and writes nothing.
Group 3 · Architecture / hygiene — [x] checked — standard library only; the playbook is declared reference documentation; `docs/DESIGN.md`'s tree names it.
Group 4 · Process — [x] checked — the design's I8 changed first, before the code; one slice; the owner's OD1 is what the playbook states by hand.
Group 5 · Intuitive UI — [x] n/a — no screen; each refusal names the command to run and the file to add.
Group 6 · Signal integrity — [x] checked — `--check-only` cannot skip without a rules file; the oracle compares whole lines; 26 hand mutants, all caught.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] checked — the hook runs only the commands its owner writes into `DERIVED`, as argument lists (no shell); the tests' git runs with an isolated `HOME`, no system config and its own hooks path.
Group 9 · Regulation & compliance — [x] n/a — no data, evidence or AI judgement change.
Group 10 · Code optimisation — [x] checked — the edit families call the mode in-process (45 calls) and keep the CLI for the three cases that need it; the file runs in about 5 s here.
Group 11 · Invariants, not instances — [x] checked — I8: `independent-oracle` (a line reader and verb list of the test's own), `generated-not-reported` (five families × three seeds), `each-entry-mutated` (each forbidden term injected), `rebuild-dont-add` (a from-nothing render compared byte for byte), `claim-names-its-test`.
Oracle: `scripts/test/test_build_loop_playbook.py::test_the_playbook_states_every_build_loop_lever_as_the_docs_give_it`, `scripts/test/test_build_loop_playbook.py::test_the_committed_playbook_is_a_fresh_render`, `scripts/test/test_build_loop_playbook.py::test_a_lever_edit_drifts_until_the_playbook_is_rendered_again`, `scripts/test/test_build_loop_playbook.py::test_the_playbook_names_no_agentsmith_command`, `scripts/test/test_build_loop_playbook.py::test_a_lever_that_names_an_agentsmith_command_stops_the_render`, `scripts/test/test_build_loop_playbook.py::test_the_hook_reads_the_index_git_commit_paths_hands_it`
Ran on: ci-tree d92fea649351 full all exit 0

Defect kind and siblings checked: a document derived from others and kept by hand (siblings: the gates table and the registry, already generated and held by tests; the playbook's own hook, run as printed); a check that passes where its input is missing (sibling: every `--check-only` mode skips without a rules file — the playbook's does not; the others are out of this slice's scope, and in this repository the rules file exists).
Tests added: `scripts/test/test_build_loop_playbook.py` (12 functions, 41 cases).
Reproduced before fixing: yes — before the render existed, `--playbook --check-only` exited 1 with "is missing"; the four Pass 1 findings were each made to fail first (the hand mutants, the missing builder's traceback).
Mutation-checked: yes — 26 hand mutants, all caught: 10 of the generator and the published hook (the forbidden check removed, the named levers dropped, the dating mark kept, the reframe printed as the rule, `--playbook` dispatched after the rules-file skip, `--check-only` writing, the hook reading the working tree, never comparing, ignoring a failed build, letting a missing builder crash) and one per forbidden term (16, each dropped from the render's list); `scripts/mutation_check.py --allow-dirty --changed-since HEAD` (this commit's suites, `AGENTSMITH_DIR` the checkout): 28 mutations in `tenant_adopt` (18), `rules_contract` (7) and `launcher_declaration` (3), all caught, exit 0
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` rebuilt from nothing from the staged tree.
Performance measured: `test_build_loop_playbook.py` ≈ 5 s alone here (2026-12-28); the push stamp (`python3 -m pytest -q -n auto` in the one-commit export, `AGENTSMITH_DIR` the checkout) 3847 passed, 23 skipped, 0 failed in 493 s, on `origin/main` 4e48072 plus this change.
Security gates: `ruff check .` (0.15.20) and `mypy` (`requirements-lint.txt`, Python 3.11) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: the push stamp above; `ruff check .`; `mypy`; `mutation_check.py --changed-since HEAD`; `process_gate.py artifacts`; `generate-ide-config.py --playbook --check-only`, `--registry --check-only`, `--gates --check-only`; the commit hook.

Levers reviewed: `runnable-docs`, `rebuild-dont-add`, `generator-reads-the-tree`, `independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `gate-integrity`, `test-that-cannot-fail`, `no-copy-paste`, `grep-for-siblings`, `when-the-fallback-fails`, `docs-match-behaviour`, `honest-assurance`, `implemented-not-invoked`

KG query: kg:5b4ef0e51a9a

## Pass 3 — findings: 0

A repair, as A1's Pass 68 was (`invariants-not-instances.md`): the Stop hook's sweep ran the main checkout's gate
code (`cdf04e1`), which predates B2 and counts `IMPORTS` edges only, so for `232c70b` it computes the scope
`kg:8c56726d0b36` where the sign-off carries `kg:5b4ef0e51a9a`, the scope this checkout's code computes with `RUNS`
edges. `232c70b` passes under the rules it ships: the commit hook, `process_gate.py ci --base origin/main --head
HEAD`, the sweep with `AGENTSMITH_DIR` this checkout, and the push rule (the stamp `ci-tree d92fea649351 full all
exit 0` matches `HEAD`). The same old code also reads its own `templates/governance.json`, which lacks the new
`docs/build-loop-playbook.md` reference entry, so it reports the playbook as a stray; that clears when the main
checkout's code is updated, and no commit here can change it. This commit carries `Repairs: 232c70b22c`, touches
only this record and the trace graph that holds it (no gated file, so the stamp still matches), and changes no
code, test or verdict.

## Pass 4 — findings: 0

Release `4.1.3` (`release-4-1-3`, `.agent-rfc/designs/release-4-1-3.md`): moved C0's `## [Unreleased]` entry into `## [4.1.3]` and rebuilt both graph fixtures (overlapping this design's scope). Checked against `docs/review-levers.md`; `scripts/test/test_version_consistency.py`, `scripts/test/test_requirement_ranges.py` and the full suite through `scripts/ci_tree.py` pass on the staged tree; no change to this design's code, tests or invariants. Nothing new.

## Pass 5 — findings: 0

A repair, released with 4.1.3 (`release-4-1-3`): the main checkout's gate code (`cdf04e1`) and the machine install both predate B2 and count `IMPORTS` edges only, so their sweep computes for `2b757df` the scope `kg:8c56726d0b36`, where the sign-off carries `kg:5b4ef0e51a9a`, the scope the commit's own code computes with `RUNS` edges. `2b757df` passes under the rules it ships (this checkout's `check_commits` over `v4.1.2..origin/main`: 29 commits, 0 failing). C0 landed on `main` by rebase, and its repair (`2b14f9b`, Pass 3) names the pre-rebase `232c70b22c`. This commit carries `Repairs: 2b757dff75`, touches only review records and the trace graph that holds them (no gated file, so the release's stamp still matches), and changes no code, test or verdict.

## Pass 6 — findings: 0

Release `4.1.4` (`.agent-rfc/designs/release-4-1-4.md`): version strings, release notes and rebuilt graph fixtures only (overlapping this design's scope). Checked against `docs/review-levers.md`; the full suite through `scripts/ci_tree.py` passes on the staged tree; no change to this design's code, tests or invariants. Nothing new.

## Pass 7 — findings: 0

`sync-keeps-tenant-record` (`.agent-rfc/designs/sync-keeps-tenant-record.md`) changes files this design's scope overlaps: `agentsmith/cli.py`, `scripts/gate_change.py`, the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: no check, trigger, shard or CI step is added or moved; eleven mutants join the `framework_sync` suite. Its own review is `.agent-rfc/reviews/sync-keeps-tenant-record.md`. Nothing new.

## Pass 8 — findings: 0

`provider-outside-workspace` (`.agent-rfc/designs/provider-outside-workspace.md`) changes files this design's scope overlaps: the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: no check, trigger, shard or CI step is added or moved; four mutants join the `framework_sync` suite, and both graphs are rebuilt by their command. Its own review is `.agent-rfc/reviews/provider-outside-workspace.md`. Nothing new.

## Pass 9 — findings: 0

`split-heavy-suites` (`.agent-rfc/designs/split-heavy-suites.md`) changes files this design's scope overlaps: `scripts/mutation_check.py`, the mutation catalogue, `scripts/test/test_mutation_check_scope.py` and both graph fixtures. Checked against `docs/review-levers.md`: C4 (measured seconds) is not built by it; the weights stay in `MINUTES`, and C4's I4 will weigh the pieces `plan()` deals, as that design says. No trigger, check name or CI step changes. Its own review is `.agent-rfc/reviews/split-heavy-suites.md`. Nothing new.

## Pass 10 — findings: 0

`scratch-app-format` (`.agent-rfc/designs/scratch-app-format.md`) changes files this design's scope overlaps: `.github/workflows/self-test.yml` and both graph fixtures. Checked against `docs/review-levers.md`: one command joins the existing ruff step; no trigger, job, shard or check name changes. Its own review is `.agent-rfc/reviews/scratch-app-format.md`. Nothing new.
