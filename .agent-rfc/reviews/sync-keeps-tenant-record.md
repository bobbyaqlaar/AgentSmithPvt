# Review — a sync keeps what the tenant's record says

Design: `.agent-rfc/designs/sync-keeps-tenant-record.md`.

Reproduced first, in a scratch tenant 4.1.3 made with `tenant init --agentic --architecture layered` and synced by `fa8de35`: `agentic`
became `false`, `architecture` became `null`, `adoption.md` was written, and the seven workflow entries were dropped only when
those workflows had been edited. Of the tests written before the code, 30 failed on `fa8de35`.

## Pass 1 — findings: 4

The whole diff read against `docs/review-levers.md`, Groups 1–4, 6, 8, 11 and 12.

1. **The new tests set their scenes with git hooks turned off**, in fixture repositories whose gates are the thing under test.
   They now commit through the tenant's own gate, as a change of a few lines. (`gate-integrity`)
2. **`framework-sync.md` said a sync "refreshes files this repository already has"**; a sync also adds missing hooks. It now says a
   sync writes only files AgentSmith owns. (`docs-match-behaviour`)
3. **The design claimed `docs/UserManual.md` changes.** It was read, nothing in it is made untrue, and the design says so. (`honest-assurance`)
4. **`scripts/check_tenant_upgrade.sh` made every sync commit with `adoption.md` written in**, so from the next release it would test
   a workflow no tenant has. It now takes the design from the tenant's own workflow, and from the record where that asks it.
   (`test-the-contract`)

Checked and clean:

- `grep-for-siblings`: every use of `adoption.md`, `commit_command` and `write_scaffold_records` outside the tests. Only `sync` passed fixed values.
- The two readers of `files`: `vouched_files.vouched` and `gate_records.manifest_problems` compare hashes, so an entry
  kept for an edited file is refused as before, with a truer reason ("its hash differs", not "is not part of").
- `scaffold.md` has held `tenant init`'s own line since 2.0.0 (every tag's `architectures.py` read), so a record an earlier sync
  rewrote is still recognised.
- `gate_change` and `describe_records` are the only callers that resolve a `Design:` trailer; both use `design_trailer`.

## Pass 2 — findings: 1

Re-read after Pass 1's fixes, looking for inputs none of the tests give.

1. **A `scaffold.json` that is JSON but not an object stopped `sync` with a traceback**, as on `fa8de35`, where the design's P16 answer says
   an unreadable record is handled. It is now read as no record; the unknown-origin test runs with no file, with text that is not JSON,
   and with a list and a string, and the last two failed first. (`validate-on-the-receiving-side`)

Checked and clean: a `design` that is not a string or not a known path, a tenant that keeps its records in `docs/DESIGN.md` (it was refused
before and still is), an adopted tenant with a `scaffold.md` of its own, a `tenant init` run again over edited files, a tenant already mis-synced.

A scratch clone of a real `tenant init --agentic` tenant, on 4.1.3, was synced with this code after its seven workflows were edited: `agentic` stayed `true`, the seven
hashes stayed as they were, no `adoption.md` appeared, and its own gate accepted the commit the 4.1.3 workflow makes, at
the commit hook and in `ci`. `scripts/check_tenant_upgrade.sh` passes from `v4.1.3` and from `v4.1.4`.

## Pass 3 — findings: 0

The diff re-read after Pass 2's fix, with the changelog and both documents against the code. Every statement in the changelog's five
entries is held by the test it names. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one resolver for the design in `sync`, one for the trailer in the gate; `extend_design_scope`, `write_scaffold_records` and `render_scaffold_design` reused; `_ADOPTION_DESIGN` repeats `adopt.py`'s constant because `scripts/` runs without the package, and `test_only_an_adopted_tenant_gets_an_adoption_record` fails if they differ.
Group 2 · Quality / safety — [x] checked — the record chooses between three known paths and cannot point a write elsewhere; the gate resolves the name like any trailer.
Group 3 · Architecture / hygiene — [x] checked — `scaffold.json`'s `design` is the one source for the printed command, the workflow and the gate; `docs/process-gates.md`, `docs/DESIGN.md` and `CHANGELOG.md` updated; no dependency.
Group 4 · Process — [x] checked — reproduced, then design, then failing tests, then code; no tenant repository was edited; nothing pushed.
Group 5 · Intuitive UI — [x] checked — command output only: a file that leaves the record is named, an edited file is named by every sync until reverted, and one that already holds the framework's version is not.
Group 6 · Signal integrity — [x] checked — "edited" no longer turns into "never ours"; an absent `agentic` stays `null`; the gate says which design it read.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — the workflow reads one field of a file in its own repository into a quoted variable; no secret is touched.
Group 9 · Regulation & compliance — [x] n/a — no compliance catalogue, profile or evidence code changed.
Group 10 · Code optimisation — [x] n/a — no path whose size grows with use; a sync hashes only the files it wrote, where it hashed every recorded one.
Group 11 · Invariants, not instances — [x] checked — `independent-oracle` (the parsed record, the files on disk, `git commit`'s exit code), `generated-not-reported` (both origins by style by agent layer; every file `tenant init` records, not the seven reported), `each-entry-mutated` (one mutant per rule of the resolver).
Oracle: `scripts/test/test_framework_sync.py::test_a_sync_keeps_the_facts_the_record_holds`, `scripts/test/test_framework_sync.py::test_an_edited_file_keeps_the_hash_the_framework_wrote`, `scripts/test/test_framework_sync.py::test_only_an_adopted_tenant_gets_an_adoption_record`
Ran on: ci-tree b7d69ed42f55 full all exit 0

Defect kind and siblings checked: a command that writes what it assumes over what is recorded (siblings: `architecture`, `adoption.md`, the printed commit, the sync workflow's trailer). What this does not cover: a record an earlier sync already set to `"agentic": false`, which nothing tells from a tenant that is not agentic (the changelog says to correct it by hand), and the seven workflows' own pins, which `sync` still leaves to the tenant (`docs/PRODUCT_BACKLOG.md`).
Tests added: 13 functions (34 cases) in `scripts/test/test_framework_sync.py`; the trailer test in `scripts/test/test_sync_workflow.py` now runs the workflow's own line; `scripts/check_tenant_upgrade.sh` checks an agentic tenant's record.
Reproduced before fixing: yes — above.
Mutation-checked: yes — 12 mutants on a copy of the staged tree, all caught: the 11 added to `framework_sync` and the one re-pinned. They ran before Pass 2's one-line fix, which has its own failing-first test. The suite's other mutants are left to CI.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build`.
Performance measured: n/a — no path that grows with use.
Security gates: `ruff check .` and `mypy` on Python 3.11 with `requirements.lock`.
Compliance evidence: n/a.
Manual-only levers: `docs-match-behaviour`, `honest-assurance`, `grep-for-siblings`, read over every changed line.
Gates run: the full suite through `scripts/ci_tree.py` (Python 3.11 with `requirements.lock`: 4386 passed, 23 skipped); `scripts/check_tenant_upgrade.sh` from `v4.1.3` and from `v4.1.4`, on the staged tree; `ruff check .`; `mypy`; `scripts/verify_system.py --check-kg`; `scripts/trace_graph.py --check`; the commit hook.

Build loop (Group 12): `narrow-locally-broad-in-ci` — only this change's mutants ran locally; `one-command-before-push` — a `ci_tree.py` run after the last gated edit, and one before Pass 2's fix (4383 passed); `rebuild-dont-add` — both graphs rebuilt by their command.

Levers reviewed: `identity-not-label`, `ambiguous-signals`, `single-source-of-truth`, `gate-integrity`, `grep-for-siblings`, `docs-match-behaviour`, `test-the-contract`, `honest-assurance`, `independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `rebuild-dont-add`

KG query: kg:94f35e546d56

## Pass 4 — findings: 0

`provider-outside-workspace` (`.agent-rfc/designs/provider-outside-workspace.md`) changes files this design's scope overlaps: the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: no sync, record or gate code changes; four mutants join the `framework_sync` suite beside this design's eleven, none of which is edited. Its own review is `.agent-rfc/reviews/provider-outside-workspace.md`. Nothing new.

## Pass 5 — findings: 0

A repair asked for by the stop hook, not a change. The stop hook ran the main checkout's gate code (`cdf04e1`), which predates `RUNS` edges and
so computes another scope (`kg:54586f9b3e71`) than the commit's own code does (`kg:94f35e546d56`). `025369758b` passes `process_gate.py ci` from
this checkout. No gated file, code, test or verdict changes. The hook's line about `docs/build-loop-playbook.md` has the same
cause. This commit carries `Repairs: 025369758b`.

## Pass 6 — findings: 0

`split-heavy-suites` (`.agent-rfc/designs/split-heavy-suites.md`) changes files this design's scope overlaps: the mutation catalogue, `scripts/test/test_framework_sync.py` and both graph fixtures. Checked against `docs/review-levers.md`: no `sync` code changes; its tests now get a copy of a tenant built once, and all 35 mutations the suite had before `provider-outside-workspace`, this design's eleven among them, are still caught. Its own review is `.agent-rfc/reviews/split-heavy-suites.md`. Nothing new.

## Pass 7 — findings: 0

`scratch-app-format` (`.agent-rfc/designs/scratch-app-format.md`) changes files this design's scope overlaps: both graph fixtures. Checked against `docs/review-levers.md`: no `sync`, record or gate code changes. Its own review is `.agent-rfc/reviews/scratch-app-format.md`. Nothing new.

## Pass 8 — findings: 0

`build-loop-cost` C5 (`.agent-rfc/designs/build-loop-cost.md`) changes files this design's scope overlaps: the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: one suite is added; `framework_sync` and what `sync` writes are unchanged. Its own review is `.agent-rfc/reviews/build-loop-cost.md`, Pass 11 on. Nothing new.
