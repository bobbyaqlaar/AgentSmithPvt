---
status: active
scope:
  - .github/scratch-tenants/apps/python-dubai-gov/app/workflows.py
  - .github/workflows/self-test.yml
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# The sample Python apps pass their own tenant's format check

## Problem

The scratch tenant `python-dubai-gov` is red at "Format check (ruff format)" (tenant run 53034978348, on `cc3f34b2`):
`Would reformat: app/workflows.py`. One line of it is longer than ruff's default 88 columns. It came with `f9726d46`
(2026-12-15). GitHub billing had been stopping the tenant's jobs before any step ran, which hid it.

Nothing here could see it. This repository's CI runs `ruff check .`, which lints the sample apps at this repository's
120 columns and never asks for their formatting. A tenant's CI runs `ruff format --check .` with ruff's defaults.

The tenant's three refused evals (golden, hallucination, fairness) are expected: `expect_ungraded` in
`.github/workflows/scratch-tenants.yml`.

## Approach

- **Reformat the file** with the pinned ruff (0.15.20, the version in `requirements-lint.txt` and in the tenant's CI).
- **The existing ruff step also runs `ruff format --check --isolated .github/scratch-tenants/apps`.** `--isolated` leaves out this
  repository's `pyproject.toml`, so the apps are held to the defaults a tenant's CI uses. The step keeps its name and
  its gate tag, and no job is added.

Not done: a pytest test (the test jobs do not all install ruff, and a test that skips without it would prove nothing there); formatting this
repository's own code, which it has never claimed.

## Invariants

none — a formatting fix and one ruff command; ruff decides, and no code here computes the answer.

## Pillars

- P1 applies — `.agent-rfc/designs/scratch-app-format.md` is written from the tenant's CI log, before the edit.
- P2 applies — one line in an existing step of `.github/workflows/self-test.yml`; ruff is already installed there. No dependency is added.
- P3 n/a — no service path.
- P4 applies — `.github/workflows/self-test.yml` runs the new check in a required job, and it is shown failing on the old file.
- P7 n/a — formatting only; the app's code is the same.
- P8 n/a — no telemetry.
- P9 n/a — no agent code.
- P10 n/a — no model call.
- P11 n/a — the inputs are this repository's own files.
- P12 n/a — no secret is read.
- P13 applies — `.github/workflows/self-test.yml` keeps the step's name, its `agentsmith:gate` tag and `ruff check .`; the step only gets stricter.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are rebuilt by their command.
- P15 applies — the check in `.github/workflows/self-test.yml` names the file it would reformat.
- P16 n/a — a failed check changes nothing; `ruff format` on the named file repairs it.

## Deviations

none

## Dependencies

None added, removed or changed.

## Levers

- `gate-integrity` — the step gains a check and loses none.
- `grep-for-siblings` — all three Python sample apps are checked, not the one that failed.
- `honest-assurance` — what ran locally and what only GitHub can show are said apart.
