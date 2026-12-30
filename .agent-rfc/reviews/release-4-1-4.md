# Review — release 4.1.4

Design: `.agent-rfc/designs/release-4-1-4.md`. Release cut on top of #180, the only change since `v4.1.3`; a patch number by
the owner's word of 2026-12-30.

## Pass 1 — findings: 1

Checked every changed line against `docs/review-levers.md` (`docs-match-behaviour`, `pin-unremovable-duplicates`,
`grep-for-siblings`, `honest-assurance`, `run-the-gates-ci-lists`):

1. **`release-4-1-3` was still an active design with this one's scope**, so an edit to `pyproject.toml` was covered by a release
   that has shipped. Marked `done`, as `release-4-1-2` was. (`docs-match-behaviour`)

Checked and clean: `4.1.3` grepped across the tree. `pyproject.toml` (`version`, the install comment), `install-ai-stack.sh`,
`docs/DESIGN.md`'s header, `README.md` (latest release, the `setup-agentsmith@v4.1.4` example, the rehearsal still to do) and
`docs/UserManual.md`'s `pip install` line moved. What stays is history: the matrix row's 4.1.3 clause, `README.md`'s
"In 4.1.3", the archive and the backlog. The `4.1.x` rows are byte-identical. Each statement of the 4.1.4 clause was read
against its `## [4.1.4]` entry, which is moved from `## [Unreleased]`, not rewritten.

## Pass 2 — findings: 0

Re-read the clause in both copies, the README lines and the design after Pass 1's fix. Nothing new.

## Pass 3 — findings: 1

1. **The design's P12 and P15 answers named nothing a reader can look up**, and the commit gate refused them; Pass 2 had missed
   it. Each now names its file. (`honest-assurance`)

## Pass 4 — findings: 0

Every pillar answer in the design re-read after the fix. No gated file changed, so the full-suite stamp still holds.

## Sign-off

Group 1 · DRY & shared code — [x] checked — no code; the `4.1.x` matrix row is the one deliberate copy, held byte-identical in `CHANGELOG.md` and `docs/DESIGN.md` by `scripts/test/test_requirement_ranges.py`.
Group 2 · Quality / safety — [x] checked — `scripts/test/test_version_consistency.py`, `scripts/test/test_requirement_ranges.py`, `scripts/test/test_release_artifact_contract.py` and the full suite through `scripts/ci_tree.py` on the staged tree.
Group 3 · Architecture / hygiene — [x] checked — version strings, release notes and rebuilt graphs only; no package or lock file changed.
Group 4 · Process — [x] checked — design before the first gated edit; this record ends in a 0-finding pass; overlapping active reviews gain a pass; both graphs rebuilt from nothing after this record was staged; `process_gate.py ci --base origin/main --head HEAD` run before asking to push.
Group 5 · Intuitive UI — [x] n/a — no screen or control changed.
Group 6 · Signal integrity — [x] gap: `README.md`'s "Latest release: 4.1.4" and `setup-agentsmith@v4.1.4` name tag `v4.1.4`, which exists only once the release PR merges by rebase and the owner pushes the tag; `docs/PRODUCT_BACKLOG.md` says `v4.1.3` stays the latest tag until then, and `release.yml`'s published-release check closes it.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] checked — no credential added or printed; `ruff check .` and `mypy` on the staged tree.
Group 9 · Regulation & compliance — [x] n/a — no compliance catalogue, profile or evidence code changed.
Group 10 · Code optimisation — [x] n/a — no runtime code path changed.
Group 11 · Invariants, not instances — [x] checked — the design states none (a release cut changes no behaviour); the one property it keeps, one version wherever it is declared, is held by the version tests named below, run on this tree.
Oracle: `scripts/test/test_version_consistency.py::test_installer_and_package_agree`, `scripts/test/test_version_consistency.py::test_specs_header_matches_the_installer`, `scripts/test/test_version_consistency.py::test_changelog_has_an_entry_for_the_current_version`
Ran on: ci-tree 6e9d2a5b9487 full all exit 0

Tests added: none — the version, matrix and release-asset contract tests cover every bumped string.
Mutation-checked: n/a — no Python or TypeScript logic changed (version strings, release notes, docs and graphs).
Defect kind and siblings checked: a stale version string (siblings: every `4.1.3` in the tree, listed in Pass 1). What this does not cover: the tag itself, Group 6's gap.
Reproduced before fixing: n/a — a release cut; `scripts/test/test_version_consistency.py` refuses a bumped version without its `CHANGELOG.md` section.
Performance measured: n/a — no runtime code changed.
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: `docs-match-behaviour`, `pin-unremovable-duplicates`, `grep-for-siblings`, `honest-assurance` checked over every changed line.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build` and `scripts/trace_graph.py` in an export of the index.
Gates run: the full suite through `scripts/ci_tree.py` (Python 3.11 with `requirements.lock`, `-n auto`: 4352 passed, 23 skipped, 350 s); `ruff check .`; `mypy`; `scripts/verify_system.py --check-kg`; `scripts/trace_graph.py --check`; `scripts/process_gate.py ci --base origin/main --head HEAD`.

Build loop (Group 12): `narrow-locally-broad-in-ci` — the version tests while editing, the full suite once; `one-command-before-push` — one `ci_tree.py` run after the last gated edit; `rebuild-dont-add` — both graphs rebuilt by their commands; `dont-redo-finished-work` — no mutation run, as no logic changed.

Levers reviewed: `docs-match-behaviour`, `pin-unremovable-duplicates`, `grep-for-siblings`, `honest-assurance`, `run-the-gates-ci-lists`, `rebuild-dont-add`, `one-command-before-push`

KG query: kg:6dcd5f3d7b78
