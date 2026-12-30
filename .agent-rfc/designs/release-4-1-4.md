---
status: active
scope:
  - pyproject.toml
  - install-ai-stack.sh
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Release 4.1.4

## Problem

`per-suite-judges` (#180) is the only change since `v4.1.3` (2026-12-28), and it sits under `## [Unreleased]`. A tenant can
use a judge per suite only from a release, because it installs AgentSmith at a pinned tag.

## Approach

- **4.1.4, a PATCH number (owner, 2026-12-30).** #180 adds features, which semver would call a minor. 4.2.0 is already
  promised as the release where code-health budgets fail, so this follows the 4.1.3 precedent. A registry with only `judge`
  resolves as before, but some suites that passed may now fail; the `4.1.x` row of the Compatibility Matrix gains a
  **4.1.4** clause saying so, byte-identical in `CHANGELOG.md` and `docs/DESIGN.md`.
- **Version strings:** `4.1.3` becomes `4.1.4` in `pyproject.toml` (`version` and the install comment),
  `install-ai-stack.sh` (`FRAMEWORK_VERSION`), `docs/DESIGN.md`'s header, `README.md` and `docs/UserManual.md`'s
  `pip install` line. Historical mentions stay.
- **CHANGELOG:** `## [Unreleased]` becomes `## [4.1.4] — 2026-12-30` under a fresh empty `## [Unreleased]`.
- **Backlog and archive:** the "Current state" entry and a `## Release 4.1.4 (2026-12-30)` section.
- `release-4-1-3` is marked `done`: it is tagged and published.
- **Order:** the release PR merges by rebase only after #180 has, with every check green; then tag `v4.1.4` on the merged
  commit, which makes `release.yml` publish.
- **Not in this change:** the machine install and any tenant sync, each the owner's own step.

## Invariants

none — a release cut changes version strings, release notes and derived graphs, and no behaviour; the one property
it must keep, one version everywhere it is declared, is already held by `scripts/test/test_version_consistency.py`.

## Pillars

- P1 applies — `.agent-rfc/designs/release-4-1-4.md` records the version, why it is a patch number and the order of steps.
- P2 applies — no package is added, removed or changed; `scripts/test/test_requirement_ranges.py` holds `pyproject.toml` to the locks.
- P3 n/a — no telemetry emitter or span code changes.
- P4 applies — `scripts/test/test_version_consistency.py`, `scripts/test/test_requirement_ranges.py`,
  `scripts/test/test_release_artifact_contract.py` and the full suite through `scripts/ci_tree.py` on the staged tree.
- P7 n/a — no stack-specific runtime or UI code changes.
- P8 n/a — no OTLP transport or telemetry contract changes.
- P9 n/a — no multi-agent orchestration changes.
- P10 n/a — no LLM routing changes.
- P11 n/a — no parser of untrusted content changes.
- P12 applies — no credential added or printed: the only gated edits are the version strings in `pyproject.toml` and `install-ai-stack.sh`.
- P13 applies — the commit carries `Design:`/`Review:` trailers and a complete sign-off, and passes
  `process_gate.py ci --base origin/main --head HEAD`; overlapping active reviews gain a pass.
- P14 applies — both graphs are rebuilt by their commands, checked by `verify_system.py --check-kg` and `trace_graph.py --check`.
- P15 applies — the 4.1.4 clause in `CHANGELOG.md` names each kind of suite that may stop passing, and that every judge needs recalibrating.
- P16 applies — `release.yml` publishes only on a `vX.Y.Z` tag; a tenant pinned to `v4.1.3` is unaffected until it syncs.

## Deviations

none

## Dependencies

No package added, removed or changed, direct or transitive.

## Levers

- `docs-match-behaviour` — every current-version declaration and the release notes match what `main` holds after #180.
- `pin-unremovable-duplicates` — the `4.1.x` matrix row stays byte-identical in `CHANGELOG.md` and `docs/DESIGN.md`.
- `grep-for-siblings` — `4.1.3` grepped across the tree; each hit is moved or stated as historical.
- `run-the-gates-ci-lists` — the push stamp, lint, type and graph checks and the process gate run locally.
- `rebuild-dont-add` — both graphs rebuilt by their commands, never edited.
- `one-command-before-push` — the full suite once, after the last edit, through `scripts/ci_tree.py`.
