---
status: active
scope:
  - agentsmith/sync.py
  - agentsmith/cli.py
  - agentsmith/cli_scaffold.py
  - agentsmith/architectures.py
  - scripts/gate_records.py
  - scripts/gate_change.py
  - scripts/check_tenant_upgrade.sh
  - scripts/mutation_catalogue.py
  - scripts/test/test_framework_sync.py
  - scripts/test/test_sync_workflow.py
  - workflow-templates/agentsmith-sync.yml
  - .agent-rfc/fixtures/knowledge_graph.json
  - .agent-rfc/fixtures/trace_graph.json
---
# A sync keeps what the tenant's record says

## Problem

`agentsmith sync` treats every tenant as an adopted one that is not agentic. On a tenant `tenant init --agentic` made, syncing
to 4.1.3 and again to 4.1.4 made the same mistakes, each corrected by hand (reproduced in a scratch tenant, 4.1.3 to `main`):

1. `agentsmith/sync.py` calls `write_scaffold_records(..., None, False, ...)`, so `.agenticframework/scaffold.json` goes from
   `"agentic": true` to `false`. The same call resets `"architecture"` to `null`, for an adopted tenant too.
2. The same call names `.agent-rfc/designs/adoption.md` and `adopted=True`, so a repository that was never adopted gets a new
   document saying it was, and that it is "not an agentic application".
3. `write_scaffold_records` carries an earlier `files` entry over only while the file still has the recorded hash. A tenant that
   moves the pins in its seven `tenant init` CI, CD and eval workflows (which `sync` leaves to it) loses all seven entries at the next
   sync, without a word. An unedited workflow keeps its entry: the edit is what triggers the drop.

## Approach

**What the record is for decides fault 3: keep the entry, with the hash the framework wrote.** `files` has two readers.

- *The hash check* (`gate_records.manifest_problems`, `vouched_files.vouched`): a file is vouched for only while its bytes match.
  An entry whose file was edited vouches for nothing, exactly like no entry, so keeping it exempts nothing from review.
- *Ownership* (`sync.ownership`): matching bytes are ours to refresh, different bytes are the tenant's edit, no entry was never
  ours. Here the drop does harm: it turns "edited" into "never ours". `.cursor/hooks.json` edited by a tenant is named by one sync
  ("Revert it and re-run to take the framework's version"), and after that sync is neither named nor refreshed, even once reverted.

So an entry stays while its file exists, and its hash changes only when the framework writes the file. The tenant's bytes are never
recorded as the framework's. An entry leaves only when its file is gone, and the run prints that. Because an edited file now stays
"edited", `plan_sync` first asks whether the file already holds what the framework would write; such a file is current, not named.

**The record says which design covers a sync.** `scaffold.json` gains `design`, the path of the arming design. `sync` carries
`architecture` and `agentic` over as recorded and takes the design from the first of these that answers:

1. `design`, when it is one of the three paths below;
2. `generated_by`: `agentsmith tenant init` or `agentsmith tenant adopt`;
3. (a record an earlier sync rewrote, which lost that) `scaffold.md` holding `tenant init`'s own line, so a tenant that
   committed the untrue `adoption.md` is still known as init-made; then an existing `adoption.md`.

| The repository was | Its sync's design |
|---|---|
| made by `tenant init` | `.agent-rfc/designs/scaffold.md`, its `scope:` extended as `adoption.md`'s is today |
| adopted | `.agent-rfc/designs/adoption.md`, unchanged |
| neither, as far as anything here shows (armed by hand) | `.agent-rfc/designs/framework-sync.md`, a new record that says only what a sync did |

**The commit.** `commit_command` and `agentsmith-sync.yml` name that design. The workflow reads it from `scaffold.json`.

**The tenant's old workflow makes one more commit.** The copy of `agentsmith-sync.yml` running in a tenant today has
`Design: .agent-rfc/designs/adoption.md` written into it and runs the *new* `sync`. Without help, the first sync pull request of every
init-made tenant would name a design that is not there and be refused. So the gate reads the `Design:` trailer of a commit whose
review is `n/a: framework sync` and which names `adoption.md` as the design the commit's own `scaffold.json` names. That design is
then checked in full, scope included, and the note says which one was read. One function (`design_trailer`) serves the verdict and
the Dev record, so they cannot disagree.

Rejected: writing `adoption.md` as a pointer (still an adoption record in a repository nobody adopted); accepting the missing
design (weakens the gate); a one-time manual step per tenant (the weekly job would fail until someone read why).

**Not in this change.** `sync` still does not refresh the seven workflows (`docs/PRODUCT_BACKLOG.md`, `private-provider` row). A record an
earlier sync already set to `"agentic": false` stays so: nothing tells that from a tenant that is not agentic. The changelog says how
to put it right. No tenant repository is edited.

## Invariants

- I1 — a sync changes none of `tenant`, `stack`, `architecture`, `agentic` in `scaffold.json`
  - oracle: `scripts/test/test_framework_sync.py::test_a_sync_keeps_the_facts_the_record_holds` compares the parsed file before and after with literals, sharing no code with `sync`
  - cases: made by init and by adopt, each with and without a style and the agent layer
  - enforcement: that test, and the init tenant of `scripts/check_tenant_upgrade.sh`
- I2 — after a sync, every file the record listed that still exists is listed, and an entry's hash differs from before only if the sync wrote that file
  - oracle: `scripts/test/test_framework_sync.py::test_an_edited_file_keeps_the_hash_the_framework_wrote` diffs the two `files` maps against the paths `sync` returned and `git status`
  - cases: every file `tenant init` recorded, all edited but those a sync rewrites
  - enforcement: that test
- I3 — a sync creates `adoption.md` only where `tenant adopt` ran, and the tenant's own gate accepts the commit it prints and the one an older workflow makes
  - oracle: `scripts/test/test_framework_sync.py::test_only_an_adopted_tenant_gets_an_adoption_record` looks at the files on disk and at `git commit`'s exit code under the tenant's own hooks
  - cases: init-made, adopted, init-made and already mis-synced, armed by hand with no record
  - enforcement: that test, and `scripts/check_tenant_upgrade.sh` for the last release's real workflow

## Pillars

- P1 applies — `.agent-rfc/designs/sync-keeps-tenant-record.md` is written after the reproduction and before any code.
- P2 applies — `extend_design_scope`, `write_scaffold_records` and `render_scaffold_design` are reused; new are one resolver in `agentsmith/sync.py`, one renderer in `agentsmith/architectures.py` and one trailer reader in `scripts/gate_records.py`. No dependency.
- P3 n/a — no new execution path: the same command writes the same files, and `sync` emits no span today.
- P4 applies — `scripts/test/test_framework_sync.py` syncs both an init-made and an adopted tenant and fails on `fa8de35`; `scripts/mutation_catalogue.py` gains one mutant per rule.
- P7 n/a — no stack-specific code changes.
- P8 n/a — no telemetry changes.
- P9 n/a — no orchestration changes.
- P10 n/a — no model call is added or routed.
- P11 applies — `scaffold.json` is repository content: `sync` accepts `design` only when it equals one of three known paths, and `scripts/gate_records.py` passes the value through the same `resolve_record` as any trailer, which refuses a path outside `.agent-rfc/designs/`.
- P12 n/a — no credential is read or written.
- P13 applies — `scripts/gate_change.py` reads another design only for a sync commit that names `adoption.md`; that design gets every check, and `manifest_problems` still hashes every gated file. An entry kept for an edited file has the old hash, so it still fails that check (tested).
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` are rebuilt by their commands; the mutants in `scripts/mutation_catalogue.py` that quote a changed line are re-pinned.
- P15 applies — `agentsmith/sync.py` keeps an absent `agentic` as `null`, not `false`: "not recorded" is not "not agentic". An edited file and one that was never ours stay two answers.
- P16 applies — `agentsmith/sync.py`: with no readable record, `sync` writes `framework-sync.md`, which claims no origin; a trailer the gate cannot resolve is judged as written, so it is refused as today.

## Deviations

none

## Dependencies

None added, removed or changed.

## Levers

- `identity-not-label` — a tenant's origin is read from its record or from what the command wrote, not assumed from which command runs now.
- `ambiguous-signals` — "edited here" no longer decays into "never ours"; "not recorded" is not written as `false`.
- `single-source-of-truth` — `scaffold.json`'s `design` is what the printed command, the workflow and the gate read.
- `gate-integrity` — the gate change picks which design is checked, never whether one is.
- `grep-for-siblings` — `architecture` had the same fault as `agentic`; `commit_command` and the workflow both named the wrong design.
- `docs-match-behaviour` — `docs/process-gates.md` and `docs/DESIGN.md` change with the code; `docs/UserManual.md` was read and says nothing this makes untrue.
