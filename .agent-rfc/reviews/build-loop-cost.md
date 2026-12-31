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

## C5 — a merge does not repeat a run its tree already passed

**Built (2027-01-01), out of order by the owner's choice.** Self-Test loses its `push` trigger and gains `workflow_call`; each
pull-request run records its tree as the artifact `tested-tree-<tree>`. `.github/workflows/post-merge.yml` runs on a push to `main`:
the process gate over `before..sha` always, `scripts/post_merge.py` beside it, and Self-Test unless that script wrote `tested=true`.

**Checked before building.** *The premise:* for #180, #182, #183, #184, #185 and the 4.1.4 release, the merge commit each run checked out
(from its checkout log) has the tree `main` had after the rebase: six of six. *What depended on the push run:* no workflow is
triggered by it and there is no badge; `release.yml` builds its own provider evidence; `scratch-tenants.yml` and `supply-chain.yml` have
their own triggers. The portal's dev record did, and moves with the gate. *The API's shape:* read from this repository's real runs
and artifacts; `_refusal` accepts run 53037296028 (a passed pull-request run) and refuses 53031350310 (a push run).

## Pass 11 — findings: 5

- `gate-integrity` / `untrusted-input-is-hostile` — the design counted any successful `pull_request` run of Self-Test. A fork's pull request
  runs the workflow file the fork wrote, so it could record any tree and succeed. A run counts only when this repository's own
  branch started it; the design says so.
- `ambiguous-signals` — a run being repeated can still carry its last `success`. The rule asks for `status: completed` too.
- `untrusted-input-is-hostile` — words from the API reach the log, where a line that starts with `::` is a command. The script
  prints one line.
- `honest-assurance` — the design did not say what a skipped merge leaves out. It now does: mutation suites the pull request did not
  select, those of a pull request opened against another branch, and an old pass's runner image. The weekly run covers all three.
- `docs-match-behaviour` / `grep-for-siblings` — eight statements said "every push" or "`main`": two rows in `docs/scratch-tenants.md`, the CI-gate
  row in `docs/process-gates.md`, a comment in `self-test.yml`, a test docstring, `docs/DESIGN.md` (no "when it runs"), and the mechanism of
  `SEC-AUDIT-002` in the control registry and in `run-security-checks.py`. All corrected.

## Pass 12 — findings: 0

The whole change again, against `docs/review-levers.md`, group by group, Group 12 included:

- `gate-integrity` / `guards-must-be-able-to-fail` — one definite "skip": a listed artifact of the exact name, not expired, whose run is this
  repository's Self-Test, started by its own pull request, completed, successful. Everything else is "run", in three layers: the script
  answers `false`, a script that dies writes no output, a lookup job that dies fails the workflow's `!= 'true'` with `!cancelled()`. Cancelling
  the Post-merge run by hand leaves that tree untested, as cancelling Self-Test did.
- `judge-the-ends` — the decision reads the pushed commit's tree and the recorded one; how `main` got there changes nothing.
- `out-of-order-and-repeated` — every candidate run is asked about before deciding, so an API error answers "run" in any order. A re-run of
  a pull request's jobs checks out the same commit and overwrites the same record.
- `test-that-cannot-fail` — each generated history asserts that its trees are equal or different as intended, and that both answers occurred.
- `pin-unremovable-duplicates` — the two process-gate jobs cannot share a workflow without renaming the required check, so a test compares
  them step for step.
- `least-privilege-by-construction` / `secrets-have-one-home` — `actions: read` and `contents: read`; the called run gets no secrets, so the
  portal is sent one record.
- `no-query-from-a-value` — the tree is matched whole before it enters an address, run ids are integers, no `run:` holds an expression.
- `failure-mode-visibility` — a record that cannot be written shows as a warning on the pull request, and the merge then runs everything.
- `docs-match-behaviour` — the required jobs, their names and their conditions are unchanged; the "no `if:`, no `needs:`" assertion moved from
  `test_mutation_check_scope.py` to `test_required_check_name.py`, where the design puts it.
- `honest-assurance` — not proven here: GitHub has not run `post-merge.yml`. The workflow files were read against GitHub's rules, not checked by
  a workflow linter (none is installed). The first merge after this one is the proof.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the lookup uses `gh`, not a new HTTP client; the duplicated gate job is pinned by a test.
Group 2 · Quality / safety — [x] checked — any doubt runs everything; the recording step cannot fail a pull request.
Group 3 · Architecture / hygiene — [x] checked — standard library and `gh`; `docs/DESIGN.md`, `docs/process-gates.md`, the backlog and `CHANGELOG.md` say what now runs when.
Group 4 · Process — [x] checked — premise and dependents checked first; the design changed before the code; one slice.
Group 5 · Intuitive UI — [x] n/a — no screen; the log line names the run relied on, or why there is none.
Group 6 · Signal integrity — [x] checked — "not tested", "not finished" and "could not ask" each have their reason and one outcome.
Group 7 · Auth & session integrity — [x] n/a — no session; the job token is read-only.
Group 8 · Security engineering — [x] checked — a fork's record is not proof; the tree is matched as 40 hex characters; argument lists, no shell, a time limit.
Group 9 · Regulation & compliance — [x] checked — `SEC-AUDIT-002`'s mechanism now says when CI proves it; its status and runner are unchanged.
Group 10 · Code optimisation — [x] checked — the slowest test is last, so a mutant is caught by a fast one first.
Group 11 · Invariants, not instances — [x] checked — I3: `independent-oracle` (git and a table the test writes), `generated-not-reported` (eight seeds of six merges), one mutant per condition.
Oracle: `scripts/test/test_post_merge.py::test_a_merge_is_skipped_only_when_its_own_tree_passed`, `scripts/test/test_post_merge.py::test_only_a_successful_pull_request_run_of_self_test_is_proof`, `scripts/test/test_post_merge.py::test_an_api_error_runs_everything_even_beside_a_pass`, `scripts/test/test_required_check_name.py::test_a_push_to_main_does_not_start_self_test`
Ran on: ci-tree 5783d8368303 full all exit 0

Defect kind and siblings checked: a check repeated on a tree it already passed. Siblings: `supply-chain.yml` also runs on pull requests and on `main`; it is short, and its advisories change without the tree changing, so it stays. What this does not cover: the mutation suites a pull request did not select, left to the weekly run (OD2).
Tests added: `scripts/test/test_post_merge.py` (11 functions, 39 cases); `scripts/test/test_required_check_name.py` (2 functions, one of them moved).
Reproduced before fixing: yes — PR #184 and PR #185 were each tested twice on one tree (runs 53028715191 and 53031350310; 53037296028 and 53040405763).
Mutation-checked: yes — `scripts/mutation_check.py post_merge` as four shards, each through `scripts/ci_tree.py --no-stamp`: 13 mutations, all caught. `self-test.yml` is a trigger every suite shares, so CI runs the whole catalogue on the pull request; no other suite's own files changed.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build`.
Performance measured: before, 23 minutes of Self-Test after the merge of #185 (run 53040405763); after, to be read from the first merge on GitHub.
Security gates: `ruff check .` (0.15.20, the `S` rules included).
Compliance evidence: n/a.
Manual-only levers: `honest-assurance`, `docs-match-behaviour`, read over every changed line.
Gates run: the push stamp, `python3 scripts/ci_tree.py -- python3 -m pytest -q -n auto` on Python 3.11 with only `requirements.lock`: 4454 passed, 23 skipped, 0 failed, 444 s (a first run in the machine's framework environment failed two tests that need `agentsmith-runtime` absent; it is installed there and not in CI); `ruff check .`; `scripts/verify_system.py --check-kg`; `scripts/trace_graph.py --check`; `generate-ide-config.py --gates --check-only`, `--registry --check-only`, `--playbook --check-only`; `process_gate.py artifacts`; the commit hook. Not run: `mypy`, whose scope (`agentsmith/`) did not change.

Levers reviewed: `gate-integrity`, `guards-must-be-able-to-fail`, `independent-oracle`, `generated-not-reported`, `judge-the-ends`, `dont-redo-finished-work`, `untrusted-input-is-hostile`, `pin-unremovable-duplicates`, `test-that-cannot-fail`, `docs-match-behaviour`, `honest-assurance`

KG query: kg:a65bf653342a

## Pass 13 — findings: 0

A repair asked for by the stop hook, not a change. The main checkout's gate code (`cdf04e1`) refuses C5's commit `15832181db` for two
reasons, both its age: it reads the `KG query:` of this record's first sign-off (C0's, `kg:5b4ef0e51a9a`) where today's gate reads the last
(`kg:a65bf653342a`), and it predates `RUNS` edges, so it computes `kg:60b2086660dd`. `15832181db` passes `process_gate.py ci` from this
checkout. The same old code calls `docs/build-loop-playbook.md` a stray, as Pass 3 says. No gated file, code, test or verdict changes, so the
push stamp still matches. This commit carries `Repairs: 15832181db`.
