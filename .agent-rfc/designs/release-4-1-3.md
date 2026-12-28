---
status: active
scope:
  - pyproject.toml
  - install-ai-stack.sh
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Release 4.1.3

## Problem

Burn-down `s70`: the build-loop design (`build-loop-cost`, #176, owner decisions OD1–OD4) chose to distribute its
first results as a release `4.1.3`, which the three local tenants then sync to (`s71`, Tenant B included, owner
2026-12-28). Since `v4.1.2` (2026-12-18), `main` (`8014450`) carries, all merged by rebase:

- the Phase B slices already under `## [Unreleased]` before the invariants build (DRY helpers, the four splits,
  portal code-health cleanup, `stale-cli-comments`, invariants B1);
- B2 (#172, the `## Invariants` section and sign-off Groups 8–11, `"invariants"` key), A6 (#173, the knowledge graph
  built from nothing), A7 (#174, `RUNS` edges), A1 (#175, `scripts/ci_tree.py` and `verified_tree`);
- the build-loop design and lever Group 12 (#176), the portable playbook C0 (#177);
- the private provider (#178): every tenant checks AgentSmith out of `bobbyaqlaar/AgentSmithPvt` with
  `AGENTSMITH_READ_TOKEN`.

`pyproject.toml`, `install-ai-stack.sh`, `docs/DESIGN.md`, `README.md` and `docs/UserManual.md` still declare
`4.1.2`, and all of the above is under `## [Unreleased]`.

## Approach

- **4.1.3, a PATCH number (owner, 2026-12-28).** #178 and the gate rules are features, which semver would call a
  minor; the owner kept `4.1.3` because `4.2.0` is already promised (README, the tenant CI templates' "fails from
  4.2.0", `portal/eslint.config.mjs`) as the release where code-health budgets fail and the invariants build lands.
  Every new gate rule defaults off for a tenant (`invariants`, `verified_tree`), so only #178 asks a tenant to act:
  the `AGENTSMITH_READ_TOKEN` secret. The `4.1.x` row of the Compatibility Matrix gains a **4.1.3** clause saying so,
  plus the one-time graph regeneration (A6) and `KG query:` change (A7), byte-identical in `CHANGELOG.md` and
  `docs/DESIGN.md`.
- **Version strings:** `4.1.2` → `4.1.3` in `pyproject.toml` (`version` and the install comment), `install-ai-stack.sh`
  (`FRAMEWORK_VERSION`), `docs/DESIGN.md`'s header, `README.md` (latest release, its summary, the
  `setup-agentsmith@v4.1.3` example) and `docs/UserManual.md`'s `pip install …@v4.1.3`.
  `scripts/test/test_version_consistency.py` pins the first three and requires `[4.1.3]` in `CHANGELOG.md`. Test data
  that uses `v4.1.2` as an example tag (`scripts/test/test_private_provider.py`) and historical markers stay.
- **CHANGELOG:** `## [Unreleased]` becomes `## [4.1.3] — 2026-12-28` under a fresh empty `## [Unreleased]`.
- **Backlog & archive:** `docs/PRODUCT_BACKLOG.md` "Current state" says 4.1.3 is cut and what follows (`s71`);
  `docs/PRODUCT_ARCHIVE.md` gains `## Release 4.1.3 (2026-12-28)` at the top (append-only).
- **Graphs:** both fixtures rebuilt from nothing by their commands after the review is staged (`rebuild-dont-add`).
- **Verification:** the push stamp `scripts/ci_tree.py -- python3 -m pytest -q -n auto` once on the staged tree,
  `ruff check .`, `mypy`, `verify_system.py --check-kg`, `trace_graph.py --check`, and
  `process_gate.py ci --base origin/main --head HEAD`.
- **Not in this change:** pushing, the PR, its merge, tag `v4.1.3` (each on the owner's word); the private provider's
  open owner items (backlog `PVT-1`).

## Invariants

none — a release cut changes version strings, release notes and derived graphs, and no behaviour; the one property
it must keep, one version everywhere it is declared, is already held by `scripts/test/test_version_consistency.py`.

## Pillars

- P1 applies — `.agent-rfc/designs/release-4-1-3.md` records the version, why it is a patch number, scope and checklist before any gated file changes.
- P2 applies — no package is added, removed or changed; `requirements.lock` and `requirements-pipeline.lock` do not change, and `scripts/test/test_requirement_ranges.py` holds `pyproject.toml` to them.
- P3 n/a — no telemetry emitter or span code changes.
- P4 applies — `scripts/test/test_version_consistency.py`, `scripts/test/test_requirement_ranges.py` (matrix rows),
  `scripts/test/test_release_artifact_contract.py` and the full suite through `scripts/ci_tree.py` on the staged tree.
- P7 n/a — no stack-specific runtime or UI code changes.
- P8 n/a — no OTLP transport or telemetry contract changes.
- P9 n/a — no multi-agent orchestration changes.
- P10 n/a — no LLM routing changes.
- P11 n/a — no parser of untrusted content changes.
- P12 applies — no credential added or printed; the release notes name the one secret a tenant now needs
  (`AGENTSMITH_READ_TOKEN`, Contents: read on `AgentSmithPvt`) and nothing else.
- P13 applies — the commit carries `Design:`/`Review:` trailers, a complete sign-off with `Ran on:` naming this
  commit's gated digest, and passes `process_gate.py ci --base origin/main --head HEAD`; overlapping active reviews
  gain a pass.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are rebuilt
  from nothing by their commands, checked by `verify_system.py --check-kg` and `trace_graph.py --check`.
- P15 applies — the CHANGELOG's 4.1.3 clause states the one action a tenant must take, and that `invariants` and
  `verified_tree` stay off unless set.
- P16 applies — `.github/workflows/release.yml` publishes only on a `vX.Y.Z` tag; a tenant pinned to `v4.1.2` is
  unaffected until it syncs.

## Deviations

none

## Dependencies

No package added, removed or changed, direct or transitive.

## Levers

- `docs-match-behaviour` — every current-version declaration and the release notes match `main` at `8014450`.
- `pin-unremovable-duplicates` — the `4.1.x` matrix row stays byte-identical in `CHANGELOG.md` and `docs/DESIGN.md`.
- `grep-for-siblings` — `4.1.2` grepped across the tree; each hit is moved or stated as historical.
- `run-the-gates-ci-lists` — the push stamp, lint, type and graph checks and the process gate run locally.
- `rebuild-dont-add` — both graphs rebuilt by their commands, never edited.
- `one-command-before-push` — the full suite once, after the last edit, through `scripts/ci_tree.py`.
