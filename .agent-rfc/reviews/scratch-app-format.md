# Review — the sample Python apps pass their own tenant's format check

Design: `.agent-rfc/designs/scratch-app-format.md`

## Pass 1 — findings: 0

Against `docs/review-levers.md`, the diff read line by line. Looked at and found right:

- *The app is the same code.* The old and new `workflows.py` parse to the same syntax tree.
- *The check can fail.* On the old file it exits 1 and names the file. Without `--isolated` it passes that file, because this repository's
  120 columns apply, so the flag is what makes it the tenant's check.
- *Siblings.* All three Python apps are covered (11 files); the other two were already formatted.
- *Is anything else red behind it?* The generated tenant at `cc3f34b2` with this one file reformatted passes, here, the steps that follow in
  its Guardrails job: `ruff check .`, `ruff format --check .`, the code health step, `kg check` against the provider, and its test
  (1 passed, on Python 3.11 with its own `requirements.txt`). Not run here: the coverage upload.
- *The three red evals* are the ones `expect_ungraded` names, and `expect-ungraded.sh` accepts only those.

## Sign-off

Group 1 · DRY & shared code — [x] checked — the check joins the existing ruff step and uses its pinned ruff.
Group 2 · Quality / safety — [x] checked — formatting only; the syntax tree is unchanged.
Group 3 · Architecture / hygiene — [x] checked — `CHANGELOG.md` updated; no dependency, file or job added outside the records.
Group 4 · Process — [x] checked — read from the tenant's log, then design, then the check shown failing, then the fix.
Group 5 · Intuitive UI — [x] n/a — no interface.
Group 6 · Signal integrity — [x] checked — the step keeps its name, gate tag and `ruff check .`; the new command fails with the file's name.
Group 7 · Auth & session integrity — [x] n/a — no auth or session code changed.
Group 8 · Security engineering — [x] n/a — no input from outside the repository, no secret.
Group 9 · Regulation & compliance — [x] checked — the profile's app only changes layout; its catalogue, evidence and refusals are untouched.
Group 10 · Code optimisation — [x] n/a — one ruff call over 11 files.
Group 11 · Invariants, not instances — [x] checked — the check covers every sample app, not the line that failed.
Oracle: n/a — no invariant is declared; ruff itself is the check.
Ran on: ci-tree 798572ac3e72 full all exit 0

Defect kind and siblings checked: a sample app held to this repository's settings instead of its tenant's. Lint has the same gap in principle: `ruff check .` here uses this repository's rules, a tenant's uses ruff's defaults; all three apps pass both today. What this does not cover: the tenant's CI on GitHub, which runs only after a merge.
Tests added: none; the check itself is the CI step.
Reproduced before fixing: yes — `ruff format --check --isolated .github/scratch-tenants/apps` on the old file, exit 1.
Mutation-checked: yes, by hand — the old file fails the check, and the check without `--isolated` misses it.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build`.
Performance measured: n/a.
Security gates: `ruff check .` and `mypy` on Python 3.11 with `requirements.lock`.
Compliance evidence: n/a.
Manual-only levers: `docs-match-behaviour`, `honest-assurance`, read over every changed line.
Gates run: the full suite through `scripts/ci_tree.py` (4413 passed, 23 skipped); `ruff check .`; `ruff format --check --isolated .github/scratch-tenants/apps`; `mypy`; `scripts/verify_system.py --check-kg`; `scripts/trace_graph.py --check`; `generate-ide-config.py --gates --check-only`; `process_gate.py artifacts`; the commit hook.

Levers reviewed: `gate-integrity`, `grep-for-siblings`, `honest-assurance`, `test-that-cannot-fail`, `docs-match-behaviour`

KG query: kg:4f9a8dff49c4

## Pass 2 — findings: 0

`build-loop-cost` C5 (`.agent-rfc/designs/build-loop-cost.md`) changes files this design's scope overlaps: `.github/workflows/self-test.yml` and both graph fixtures. Checked against `docs/review-levers.md`: the ruff step and its format check of the sample apps are unchanged; a push to `main` now runs them only for a tree no pull request passed. Its own review is `.agent-rfc/reviews/build-loop-cost.md`, Pass 11 on. Nothing new.
