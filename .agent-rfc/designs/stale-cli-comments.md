---
status: active
scope:
  - contract/intake/v1/record.schema.json
  - .githooks/process-gate
  - scripts/test/test_workflow_template_wiring.py
  - scripts/security/runners/delegating.py
  - scripts/test/test_cli_symbol_homes.py
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# Point stale `agentsmith/cli.py` pointers at the sibling that defines the symbol

## Problem

The split of `agentsmith/cli.py` (design `split-cli`, PR #169, main `234de7c`) moved `STACKS`, `ISOLATIONS`, `TENANT_ID_PATTERN`, `WORKFLOWS` and `looks_like_framework` into `agentsmith/cli_tenant.py`; `cli.py` only re-exports them. Importers still work. Anything that reads the source or sends a reader to a file does not: `portal/test/catalogs.test.ts` parsed `STACKS` from `cli.py` and failed CI on #169 (fixed there), and six pointers remain. `contract/intake/v1/record.schema.json:12` (`TENANT_ID_PATTERN`), `.githooks/process-gate:627` (`looks_like_framework`), `scripts/security/runners/delegating.py:100` and `scripts/test/test_workflow_template_wiring.py:10,17,81` (`WORKFLOWS`). split-cli's review Pass 4 deferred the first two because one is a versioned contract and the other ships to tenants.

## Approach

Rewrite each pointer to name `agentsmith/cli_tenant.py`. Comments and one assertion message only; no behaviour changes. Checked first: no file hashes or pins `contract/intake/v1/record.schema.json` (only its `const`/`pattern`/`enum` values are mirrored, by `agentsmith/intake.py` and the portal, and a description is neither), so no contract version moves; `.githooks/process-gate` is not vendored (3.0.0 retired vendoring) and nothing checksums it. Add `scripts/test/test_cli_symbol_homes.py` so the class, not just these six, stays fixed.

## Invariants

- **No tracked non-Markdown file outside `.agent-rfc/` names `agentsmith/cli.py` as the home of a name that a `cli_*.py` sibling defines and `cli.py` does not.** Oracle: each module's own `ast` (top-level `def`/`class`/assignment, never an import), independent of the regex that finds mentions; the reader is checked on all five mention forms seen (`cli.py NAME`, `cli.py's NAME`, `"cli.py", "NAME"`, backticked path). Generated cases: every tracked text file, every sibling, every name. Gate: `pytest` (CI Self-Test), test `scripts/test/test_cli_symbol_homes.py::test_no_file_names_cli_py_as_home_of_a_moved_symbol`; `test_the_oracle_sees_the_split` keeps it from passing on an empty oracle.

## Pillars

- P1 applies — this design (`.agent-rfc/designs/stale-cli-comments.md`), scope above, written before the edits.
- P2 applies — searched every mention of the old path and read the KG impact list; six one-line edits (`contract/intake/v1/record.schema.json`, `.githooks/process-gate`, `scripts/security/runners/delegating.py`, `scripts/test/test_workflow_template_wiring.py`) and one test (`scripts/test/test_cli_symbol_homes.py`); no dependencies.
- P3 n/a — no new execution path.
- P4 applies — `test_cli_symbol_homes.py` fails on `234de7c` with exactly the six pointers and passes after; AST oracle and generated cases as in Invariants; no list for mutation (the check has no per-entry list).
- P7 applies — `scripts/test/test_cli_symbol_homes.py` is stdlib-only and typed; no stack rule at risk.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 n/a — reads only tracked repository files.
- P12 n/a — no credentials.
- P13 applies — no check gets weaker; the new check is one rule over the whole tree, with no exemption list (Markdown and `.agent-rfc/` are history by kind, not by name).
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `trace_graph.json` rebuilt from nothing; unchanged nodes keep their stamps.
- P15 applies — in `scripts/test/test_cli_symbol_homes.py` a file that is not UTF-8 text is skipped, never reported clean by mistake: the check asserts only on what it read, and `test_the_oracle_sees_the_split` fails if the sibling set reads empty.
- P16 n/a — no fallback path.

## Deviations

none

<!-- Any rule you cannot follow: ASK THE OWNER FIRST, then
     `- D1 — P<id> or lever — what and why — approval: A-xxxxxxxx`,
     where the id comes from the owner running `agentsmith approve`. -->

## Dependencies

none

<!-- Packages added, direct and transitive (diff the lock file). -->

## Levers

- `grep-for-siblings` — the portal reader on #169 was one of a class; every mention is found by one search and held by a test.
- `docs-match-behaviour` — pointers name the file that defines the symbol.
- `prove-it-fails-first` — the test fails on main with the six pointers before any edit.
- `allow-list-not-deny-list` — definite only for names the AST proves moved; everything else is not reported.
