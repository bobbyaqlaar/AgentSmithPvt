# Review — release 4.1.3

Design: `.agent-rfc/designs/release-4-1-3.md`. Release cut (burn-down `s70`) from `origin/main` at `8014450`; a
patch number by the owner's answer of 2026-12-28 (4.2.0 stays the release where code-health budgets fail).

## Pass 1 — findings: 1

Checked every changed line against `docs/review-levers.md` (`docs-match-behaviour`, `pin-unremovable-duplicates`,
`grep-for-siblings`, `honest-assurance`, `run-the-gates-ci-lists`):

1. **The 4.1.3 clause said every tenant needs `AGENTSMITH_READ_TOKEN` "before its first run on 4.1.3"; the rendered
   workflows read `${{ secrets.AGENTSMITH_READ_TOKEN || github.token }}`** (`agentsmith/adopt.py`,
   `workflow-templates/agentsmith-sync.yml`), so without the secret a run falls back to its own token, which reads
   `AgentSmithPvt` while that repository is public. Fixed: the matrix clause (both copies) and `README.md` say the
   secret is needed whenever `AgentSmithPvt` is private, and why. (`honest-assurance`, `docs-match-behaviour`)

Checked and clean: `4.1.2` grepped across the tree — `pyproject.toml` (`version`, the install comment),
`install-ai-stack.sh`, `docs/DESIGN.md`'s header, `README.md` (latest release, its summary, the
`setup-agentsmith@v4.1.3` example) and `docs/UserManual.md`'s `pip install` line moved; what stays is history (the
matrix row's 4.1.2 clause, "Builds on 4.1.2", the archive and backlog entries) and example data
(`scripts/test/test_private_provider.py`, which uses `v4.1.2` as a tag to resolve). The `4.1.x` rows in `CHANGELOG.md`
and `docs/DESIGN.md` are byte-identical. `README.md`'s "Moved to 4.2.0" now says "the rest of the invariants build (A2
onwards)", since B1, B2, A1, A6 and A7 ship here. The archive's list of what shipped matches `git log v4.1.2..8014450`
by PR number. No private name in any changed line (`scripts/test/test_private_names.py` passes).

## Pass 2 — findings: 0

Re-read the fixed clause in both copies and the README line, and the whole `## [4.1.3]` section against the PRs it
names: every entry was already under `## [Unreleased]` on `main` and is moved, not rewritten. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — no code; the `4.1.x` matrix row is the one deliberate copy, held byte-identical in `CHANGELOG.md` and `docs/DESIGN.md` by `scripts/test/test_requirement_ranges.py`.
Group 2 · Quality / safety — [x] checked — `scripts/test/test_version_consistency.py`, `scripts/test/test_requirement_ranges.py`, `scripts/test/test_release_artifact_contract.py` and the full suite through `scripts/ci_tree.py` on the staged tree.
Group 3 · Architecture / hygiene — [x] checked — version strings, release notes and rebuilt graphs only; no package or lock file changed.
Group 4 · Process — [x] checked — design before the first gated edit; this record ends in a 0-finding pass; overlapping active reviews gain a pass; both graphs rebuilt from nothing after this record was staged; `process_gate.py ci --base origin/main --head HEAD` run before asking to push.
Group 5 · Intuitive UI — [x] n/a — no screen or control changed.
Group 6 · Signal integrity — [x] gap: `README.md`'s "Latest release: 4.1.3" and `setup-agentsmith@v4.1.3` name tag `v4.1.3`, which exists only once the release PR merges by rebase and the owner pushes the tag; `docs/PRODUCT_BACKLOG.md` says `v4.1.2` stays the latest tag until then, and `release.yml`'s published-release check closes it.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed; the release notes state the one secret a tenant needs and when.
Group 8 · Security engineering — [x] checked — no credential added or printed; `ruff check .` and `mypy` on the staged tree.
Group 9 · Regulation & compliance — [x] n/a — no compliance catalogue, profile or evidence code changed.
Group 10 · Code optimisation — [x] n/a — no runtime code path changed.
Group 11 · Invariants, not instances — [x] checked — the design states none (a release cut changes no behaviour); the one property it keeps, one version wherever it is declared, is held by the version tests named below, run on this tree.
Oracle: `scripts/test/test_version_consistency.py::test_installer_and_package_agree`, `scripts/test/test_version_consistency.py::test_specs_header_matches_the_installer`, `scripts/test/test_version_consistency.py::test_changelog_has_an_entry_for_the_current_version`
Ran on: ci-tree 550e99fff26b full all exit 0

Tests added: none — the version, matrix and release-asset contract tests cover every bumped string.
Mutation-checked: n/a — no Python or TypeScript logic changed (version strings, release notes, docs and graphs).
Defect kind and siblings checked: a stale version string (siblings: every `4.1.2` in the tree, listed in Pass 1) and an overstated tenant requirement (siblings: the matrix row's two copies, `README.md`, the backlog line). What this does not cover: the tag itself, Group 6's gap.
Reproduced before fixing: n/a — a release cut; `scripts/test/test_version_consistency.py` refuses a bumped version without its `CHANGELOG.md` section.
Performance measured: n/a — no runtime code changed.
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: `docs-match-behaviour`, `pin-unremovable-duplicates`, `grep-for-siblings`, `honest-assurance` checked over every changed line.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build` and `scripts/trace_graph.py` in an export of the index.
Gates run: the full suite through `scripts/ci_tree.py` (Python 3.11 with `requirements.lock`, `-n auto`: 4149 passed, 23 skipped, 400 s); `ruff check .`; `mypy`; `scripts/verify_system.py --check-kg`; `scripts/trace_graph.py --check`; `scripts/process_gate.py ci --base origin/main --head HEAD`.

Build loop (Group 12): `narrow-locally-broad-in-ci` — the version tests while editing, the full suite once; `one-command-before-push` — one `ci_tree.py` run after the last gated edit; `rebuild-dont-add` — both graphs rebuilt by their commands; `dont-redo-finished-work` — no mutation run, as no logic changed.

Levers reviewed: `docs-match-behaviour`, `pin-unremovable-duplicates`, `grep-for-siblings`, `honest-assurance`, `run-the-gates-ci-lists`, `rebuild-dont-add`, `one-command-before-push`

KG query: kg:cc43ca22cf82
