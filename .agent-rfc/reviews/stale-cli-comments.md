# Review — Point stale `agentsmith/cli.py` pointers at the sibling that defines the symbol

Design: `.agent-rfc/designs/stale-cli-comments.md`. Branched from `origin/main` `234de7c` (split-cli merged). Follow-up deferred by `.agent-rfc/reviews/split-cli.md` Pass 4.

## Pass 1 — findings: 1

1. `allow-list-not-deny-list` / `docs-match-behaviour` — **The new test exempted itself by file name.** `_tracked_text()` skipped `scripts/test/test_cli_symbol_homes.py` because its own sample lines spell the stale forms, while the design's P13 line says the check has no exemption list. **Fix:** the samples build the path (`"agentsmith/" + "cli.py"`), so the file is scanned like any other and the only exclusions are by kind (Markdown, `.agent-rfc/`).

Checked and not findings: no file hashes or pins `contract/intake/v1/record.schema.json` (its mirrors, `agentsmith/intake.py` and `portal/lib/intakeParse.ts`, copy `const`/`pattern`/`enum` values, which are unchanged), so the description edit moves no contract version; `.githooks/process-gate` is not vendored (3.0.0) and nothing checksums it, and `bash -n` passes; `agentsmith/machine/ops.py`'s "agentsmith/cli.py wires them to argparse" still holds (`cli.py` imports and dispatches `ops`) and the test does not flag it; the remaining `agentsmith/cli.py` mentions name the console script or the package.

## Pass 2 — findings: 0

Checked against `docs/review-levers.md` (`grep-for-siblings`, `docs-match-behaviour`, `prove-it-fails-first`, `allow-list-not-deny-list`, `independent-oracle`, `every-line-earns-its-place`, `run-the-gates-ci-lists`): the oracle is each module's `ast` (top-level bindings only, imports excluded), separate from the regex that finds mentions; `test_the_oracle_sees_the_split` fails if the sibling set reads empty; `test_the_mention_reader_finds_each_form` covers the five forms seen in the tree, including the portal's `pythonTuple("…cli.py", "STACKS")` that failed CI on #169; non-UTF-8 files are skipped, never counted clean.

## Sign-off

Group 1 · DRY & shared code — [x] n/a — no shared code added.
Group 2 · Quality / safety — [x] checked — comment and message text only; contract values, hook logic and test assertions unchanged (`bash -n`, JSON parse, the touched tests pass).
Group 3 · Architecture / hygiene — [x] checked — pointers name the file that defines each symbol (`docs-match-behaviour`).
Group 4 · Process — [x] checked — design before edits; Pass 1's finding fixed, Pass 2 clean; `scripts/process_gate.py ci --base origin/main --head HEAD` passes.
Group 5 · Intuitive UI — [x] n/a — no UI.
Group 6 · Signal integrity — [x] checked — the new check answers only for names the syntax tree proves moved; it cannot pass on an empty oracle (`ambiguous-signals`).
Group 7 · Auth & session integrity — [x] n/a — no auth code.
Group 8 · Security engineering — [x] checked — `ruff check .` (0.15.20) clean; pinned `mypy` 1.14.1 clean.
Group 9 · Regulation & compliance — [x] n/a — no compliance obligation changed; the intake contract's validation is unchanged.
Group 10 · Code optimisation — [x] n/a — one stdlib test, 0.2 s.
Group 11 · Invariants, not instances — [x] checked — the six instances are fixed and the class is held by `test_no_file_names_cli_py_as_home_of_a_moved_symbol` over every tracked file, with an AST oracle independent of the fix.

Tests added: `scripts/test/test_cli_symbol_homes.py` (3 tests); proved failing first on `234de7c` with exactly the six pointers.
Mutation-checked: n/a — no list with per-entry behaviour; the oracle guard (`test_the_oracle_sees_the_split`) covers the check passing on nothing.
Defect kind and siblings checked: a moved symbol still named at its old file; every tracked non-Markdown file searched by the test itself.
Reproduced before fixing: yes — the new test failed on `234de7c` listing `.githooks/process-gate:627`, `contract/intake/v1/record.schema.json:12`, `scripts/security/runners/delegating.py:100`, `scripts/test/test_workflow_template_wiring.py:10,17,81`.
Performance measured: n/a.
Security gates: `ruff check .` 0 errors; `mypy` 1.14.1 clean.
Compliance evidence: n/a.
Manual-only levers: `grep-for-siblings`, `docs-match-behaviour`, `every-line-earns-its-place`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` (unchanged nodes keep their `origin/main` `last_modified`); `.agent-rfc/fixtures/trace_graph.json` rebuilt after staging.
Levers reviewed: `grep-for-siblings`, `docs-match-behaviour`, `prove-it-fails-first`, `allow-list-not-deny-list`, `independent-oracle`, `every-line-earns-its-place`, `run-the-gates-ci-lists`.
Gates run on the branch tree: `scripts/test/test_cli_symbol_homes.py` failed on `234de7c` (the six pointers) and passes after; `scripts/test/test_workflow_template_wiring.py`, `agentsmith/test/test_intake.py`, `scripts/test/test_record_contract.py` 77 passed; `ruff check .` (0.15.20) clean; `mypy` 1.14.1 clean; `scripts/trace_graph.py --check` and `scripts/process_gate.py ci --base origin/main --head HEAD` pass; full `pytest` on a one-commit export of the commit.
Ran on: n/a — `ci_tree.py` arrives in A1; full `pytest` run on a one-commit export of the commit.

KG query: kg:9ae4c8a02909
