# Review: tenant-upgrade

Design: `.agent-rfc/designs/tenant-upgrade.md`, slice 1. A tenant's release is named once, in
`.agenticframework/providers.json`. Every workflow calls a local action, `.github/actions/governance-provider`, that
reads it there, and `sync` moves it in place. `agentsmith upgrade` is slice 2 and is not here.

**Not proven yet, and said so in the design: the action has not run on GitHub.** That a nested
`uses: ./.agentsmith-provider/…` resolves after the checkout beside it was read in the runner's source, not run. The
scratch tenants prove it once this branch is pushed, before slice 2 starts.

**What was run instead**

| Check | Result |
|---|---|
| `scripts/check_tenant_upgrade.sh v4.1.4` on this tree | a tenant 4.1.4 made, by `init` and by `adopt`, syncs to this tree, commits through its own gates, and a second sync changes nothing |
| A `go` tenant made from this tree, its "AgentSmith gates" job run step by step by a script that puts the action's own steps in place of its call | green; the workspace keeps only the action definitions, `git status` is clean |
| The same tenant's "Security (declared provider)" job | reaches the provider, and fails on the two placeholder files a new repository is documented to fail on |
| The gates job with `"gate": "none"` | green, nothing installed, and both steps say the repository is ungoverned |

The script copied this tree where the workflow checks the provider out, and skipped `actions/setup-python`.

## Pass 1 — findings: 6

Against `docs/review-levers.md`, by re-reading the diff and with the new tests. All fixed.

1. **`…setup-agentsmith@v1@evil/repo` was read as the release `evil/repo`** (`untrusted-input-is-hostile`). The script cut
   at the last `@`. It now cuts at the first, and the pattern refuses the rest. Found by the declaration table.
2. **A repository that declares `"gate": "none"` would have gone red** (`grep-for-siblings`). Its gates workflow passes
   today and says it is ungoverned. The action stopped because there was no release to read. It now says so and installs
   nothing.
3. **`tenant adopt` ignored a provider the repository had already declared** (`single-source-of-truth`). It rendered
   AgentSmith's setup step whatever `providers.json` said, and its summary named AgentSmith's release. This was there
   before, in the gates workflow. Here the action would have stopped every job.
4. **A declaration at gate contract 1 or 2 with no `setup` was left alone without the reason** (`ambiguous-signals`). Its CI
   can no longer find a release, and the action's message sent the reader to `agentsmith sync`, which leaves that file
   alone. Both now say to add the line.
5. **An install without the action's template would still point the gates workflow at it** (`partial-is-not-complete`).
   `sync` now leaves the workflows as they are and says to re-run the installer.
6. **Three comments described the old way** (`docs-match-behaviour`): in the gates template, `setup-agentsmith` and
   `adopt._provider_checkout`.

Checked and not a finding:

- *The record's hash and an edited declaration.* After one sync the record vouches for a declaration the tenant edited, so
  its hash then reads as AgentSmith's. A re-render at the next sync would have dropped the tenant's keys. That is why the
  file is edited in place from contract 3, and the byte test syncs twice, through a minor and a major.
- *An escaped key.* `"\u0073etup"` is `setup` to a JSON reader and not to the action, so the two could disagree. Whoever
  can write that line can write the workflow beside it. Both are gated, and the action can still only pick a release of
  AgentSmith's own repository.
- *A CD run uses the commit's own action and release.* The job already runs that commit's `.githooks/process-gate` with the
  same secrets, so nothing new is trusted. A commit from before the change has no such action and its deploy stops. The
  design says to convert `develop` first.
- *`tenant.yaml`'s `framework.version` and the header of `.cursorrules` still name a release.* Slice 3. The test lists
  both by name, so nothing else can join them.
- *A tenant whose own edited gates workflow is left alone also gets the action.* Unused until that workflow moves. `sync`
  names the workflow.

Mutation results: all 51 in the `framework_sync` suite are caught, 12 of them new. 49 were caught in one run on the tree
before Pass 2. Two did not run there because their search text no longer matched the code; it was corrected, and they ran
on their own. The five on the action ran again after Pass 2's edit, against `test_private_provider.py`. Every catalogue
entry's search text was then counted: all match. The 13 other suites `--changed-since HEAD` selects ran on the final code:
126 mutations, all caught. `security_contract`'s baseline first failed on the harness's 120-second limit, on the slow
whole-repository test earlier reviews record (95 seconds alone); its 16 ran again with a 900-second limit.

## Pass 2 — findings: 1

The whole diff re-read, and every workflow template checked for what it needs after the local step.

1. **An ungoverned repository's Python CI and deploys would have failed with no reason given** (`grep-for-siblings`). Pass
   1's second fix looked only at the gates workflow. `ci-python-fastapi.yml`, `cd-staging.yml` and `cd-production.yml` run
   helper actions from the checkout that step no longer makes when the gate is `"none"`. Such a repository can name the
   release under another port, which the action already read, and the notice now says how. A table row covers it.

## Pass 3 — findings: 1

The full suite on the staged tree.

1. **`docs/DESIGN.md`'s directory tree did not list `workflow-templates/governance-provider/`**
   (`run-the-gates-ci-lists`; `test_every_tracked_second_level_entry_is_in_the_tree` failed). Added. Eight sentences in
   `README.md`, `docs/DESIGN.md`, `docs/UserManual.md` and `docs/process-gates.md` still said the workflows carry the pin,
   and now say the declaration does.

## Pass 4 — findings: 0

What changed since Pass 2's reading was read again: one notice, one table row, the docs of Pass 3 and the record. The full
suite then passed on the staged tree (4474 passed, 23 skipped), and the 4.1.4 tenant move passed before the docs of Pass 3.
Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one action replaces the provider steps in every workflow; `adopt.provider_file` is the one place all three commands render it, and `sync._workflow_template` is gone.
Group 2 · Quality / safety — [x] checked — the declaration edit is parsed and compared before it is written; a repository's own action of that name stops `init`, `adopt` and `sync` before anything is written.
Group 3 · Architecture / hygiene — [x] checked — no new dependency; the action uses bash and `grep`, which every runner has.
Group 4 · Process — [x] checked — the owner approved the design and OD1–OD3 on 2027-01-02, before code; CHANGELOG, backlog, `docs/DESIGN.md`, `docs/UserManual.md` and `contract/gate/v3/protocol.md` updated.
Group 5 · Intuitive UI — [x] n/a — no screen or control; the action's errors name the file and what to do.
Group 6 · Signal integrity — [x] checked — no release, two, or an unreadable one stops the job; ungoverned says so and is not shown as checked.
Group 7 · Auth & session integrity — [x] n/a — no cookie, bearer or session.
Group 8 · Security engineering — [x] checked — the repository is written in the action, so a declaration cannot send the token elsewhere; the release is matched against an allow-list and passed as an input; `persist-credentials: false` stays.
Group 9 · Regulation & compliance — [x] n/a — no personal data, AI judgement or audit evidence.
Group 10 · Code optimisation — [x] checked — the same checkout and setup as before, and one `grep`.
Group 11 · Invariants, not instances — [x] checked — I1, I2 and the in-place half of I4 are held by tables and edits the tests write themselves; I3 and I5–I7 are slice 2's.
Oracle: `scripts/test/test_private_provider.py::test_only_the_declaration_and_the_record_name_the_release`, `scripts/test/test_private_provider.py::test_ci_runs_exactly_the_declared_release_or_stops`, `scripts/test/test_framework_sync.py::test_a_sync_moves_the_pin_and_keeps_every_other_byte_of_the_declaration`
Ran on: ci-tree 7e3f5d33e28b full all exit 0

Defect kind and siblings checked: a value copied where it should be read (siblings: every workflow template, the helper actions, both refresh paths, `tenant.yaml`, `.cursorrules`). What this does not cover: workflows already in tenants keep their copies until slice 2; `framework.version` until slice 3.
Tests added: 13 tests, in `scripts/test/test_private_provider.py` and `scripts/test/test_framework_sync.py`; four other test files updated to the new layout.
Reproduced before fixing: yes — each Pass 1 finding but the comments has a test that failed, or a case added for it.
Mutation-checked: yes — 177 of 177 selected catalogue mutations, 12 of them new
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt by `agentsmith gate kg build`.
Performance measured: n/a.
Security gates: `ruff check .` with its `S` rules; `supply-chain.yml` runs the rest in CI.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: `ruff check .` (0.15.20), `ruff format --check` on the sample apps, `mypy` (1.14.1), `check_tenant_upgrade.sh`, and the full suite through `scripts/ci_tree.py`.

Build loop (Group 12): `narrow-locally-broad-in-ci` — the changed test files while building; `one-command-before-push` — the full suite through `ci_tree.py` after the last gated edit; `rebuild-dont-add` — both graphs rebuilt by their command; `split-by-measured-cost` — the mutation suite split across two copies; `generator-reads-the-tree` — the action is a template file, not text in the renderer; `triggers-name-inputs` — no trigger added; `debt-ratchet` — one renderer fewer.

Levers reviewed: `single-source-of-truth`, `grep-for-siblings`, `untrusted-input-is-hostile`, `allow-list-not-deny-list`, `independent-oracle`, `guards-must-be-able-to-fail`, `ambiguous-signals`, `partial-is-not-complete`, `docs-match-behaviour`, `minimal-host-dependency`, `small-verified-slices`, `honest-assurance`

KG query: kg:411753ffbfa6
