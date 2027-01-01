# AgentSmith — Remaining To-Do Items

**Last reviewed:** 2026-12-30 for "Current state" (4.1.4 cut); 2026-12-28 for the 4.1.3 cut; 2026-12-18 for the launch plan (4.1.2 cut); 2026-12-15 for Stage 1/2, "Glaring gaps", and the `sys.stdin.read()` line numbers; 2026-11-11 for the requirements table's older entries; 2026-11-09 for the entries the `dubai-gov` profile changed; 2026-11-03 for the rest, when every entry was checked against the code and CI. What that closed is in
`docs/PRODUCT_ARCHIVE.md`.

> **Scope:** this document owns only *not-yet-done* work. Completed build history lives in
> `docs/PRODUCT_ARCHIVE.md`; the formal specification is `docs/DESIGN.md`; operator procedures are
> `docs/UserManual.md`; release notes are `CHANGELOG.md`.
>
> If an entry here says something is missing, check it still is. On 2026-11-03 this file said "the release
> install works for anyone", on the strength of a 200 and a checksum. Run from scratch, a stranger's first commit
> was refused.

## Current state (2026-12-30)

**2026-12-30, scratch tenants:** `ts-react` and `ts-react-pnpm` failed on 4.1.4 because their Vitest collected the provider's own tests from `.agentsmith-provider/`; fixed by `provider-outside-workspace` (`.agent-rfc/designs/provider-outside-workspace.md`), not yet merged or released. `python-dubai-gov` stays red until the owner settles billing: GitHub refuses its private repository's jobs.

**2026-12-30, release 4.1.4:** #180 (`per-suite-judges`) is merged by rebase and **4.1.4 is cut** on `release/4.1.4` (`.agent-rfc/designs/release-4-1-4.md`): a patch number by the owner's choice, as for 4.1.3. `v4.1.3` stays the latest tag until the release PR merges by rebase and `v4.1.4` is tagged with `release.yml` green. Next for a tenant that wants the new judges: sync to `v4.1.4` first, then bind the roles and recalibrate; the groundedness judges have not been timed on a CPU-only runner.

**2026-12-28, release 4.1.3 (`s70`):** #176 (build-loop design), #177 (C0, the portable playbook) and #178 (every tenant runs AgentSmith from `AgentSmithPvt`) are merged by rebase; `main` is `8014450`. **4.1.3 is cut** on `release/4.1.3` (`.agent-rfc/designs/release-4-1-3.md`): a patch number by the owner's choice, since 4.2.0 is promised as the release where code-health budgets fail. `v4.1.2` stays the latest tag until the release PR merges by rebase and `v4.1.3` is tagged with `release.yml` green. Next: `s71`, the three local tenants (Tenant B included) synced to `v4.1.3`, one session each, each with the `AGENTSMITH_READ_TOKEN` secret; then C1–C7 and A2.

**2026-12-28:** `v4.1.2` is tagged. The invariants build (`s44`) has landed B2 (#172), A6 (#173), A7 (#174) and A1
(#175); `main` is `3fbe42a`; A2 (claims cite their test) is next. **Before A2, the build loop (owner, 2026-12-28;
design `.agent-rfc/designs/build-loop-cost.md`, owner decisions OD1–OD4 settled):** review-lever Group 12 "The build
loop" is written (`docs/review-levers.md`, with three levers folded into `rebuild-dont-add` and
`dont-redo-finished-work`); then C0 a portable playbook any repository can copy, a docs-only release 4.1.3, sync PRs in
the active tenants, and C1–C7 (derived files checked at the commit, one command before a push, the post-merge run
skipped for a tested tree, shards by measured seconds, a duplicate-block check, the code-health ratchet). B7 folds
into C7. Measured cost it answers: CI ≈ 24 min per PR (84 % mutation shards), a 36 min re-run after every merge,
≈ 150–200 Actions minutes and ≈ 5 h of local mutation runs per slice. The paragraph below is as of 2026-12-18.

**Where to pick up:** Phase A (`v4.1.1`, PR #156 `287c2fd`, published 2026-12-15) and the Launch patch slices per D7 & D8 are complete — **P1** (#157 `9e1023e`, `install-conformance-and-trace-flush`), **P2** (#158 `92696fc`, `portal-audit-coverage-evidence`, closing `OB-AUDIT-COVERAGE`), and **P2b** (#159 `314224c`, `portal-html-login`) — and **release 4.1.2** is cut on `release/4.1.2` (base `314224c`). `v4.1.1` remains the latest tagged release until the 4.1.2 PR merges by rebase and `v4.1.2` is tagged with `release.yml` green; next is the second-machine test (`s26`) and the launch post (`s27`, `s28`), then Phase B (4.2.0, `s44`–`s51`). The historical summary below this paragraph is as of 2026-12-10 except where the launch plan replaces it.

**v4.1.0 is the latest release**, tagged on 2026-12-10 after #129 merged by rebase. The plan of 2026-11-23 (4.1.0
with the invariants build, and Stage 2 on owned hardware) missed its Wednesday 25 November target: a weekly usage
limit stopped the work on 24 November. On 29 November the owner chose to cut 4.1.0 from the work that is green and
to move the rest to 4.2.0.
- **4.1.0 is:** `main` at `a374fad`: `main` as of `3875798` (2026-12-05) plus the release PR (#129).
- **Moved to 4.2.0:** the invariants build (#121's PR-2 to PR-4) and the `approval-binding` design (an approval counts
  only when it is new and names what it unlocks). The `invariants-not-instances` design stays `status: active` until
  that build lands, so the stop hook still flags uncommitted work under its scope (`scripts/test/**` among it).

**On `main` since 2026-11-29, all merged by rebase:**
- #122 (30 Nov): the status update for the cut.
- #120 (2 Dec): Ruff's security (`S`) rules, and tokens kept on https.
- #121 (2 Dec): the invariants design with the owner's 27 decisions. Design only; its build is in 4.2.0.
- #118 (2 Dec): the traceability-graph design (requirement to operation). Design only; its build is not in 4.1.0.
- #124 (1 Dec): the scratch-token docs, landed by rebase and closed by hand because GitHub answered 502.
- #126 (3 Dec): review records' passes numbered 1..N again in four records.
- #125 (4 Dec): the four `Curated mutations (shard N/4)` checks are required in branch protection, and the Python job
  no longer waits for them. Its independent review's six findings are closed; one became backlog `BP-1` (nothing
  re-reads that `main` still requires its checks).
- #127 (5 Dec): the six Dependabot patch and minor bumps (#96, #97, #98, #99, #102, #105) in one gated PR on current
  `main`; the six are closed as superseded. Its independent review found 0 blockers, 1 minor and 2 nits, all fixed.
- #128 (5 Dec): six shipped designs marked `status: done` (they had stayed `active` and held the stop hook).
- #129 (10 Dec): the 4.1.0 release, reviewed in 20 passes to a clean sign-off; tagged `v4.1.0`.

**Open pull requests (2026-12-12):** Dependabot only: #130 to #138, and the older majors #93 to #95, #100, #101 and
#106. They are Phase B work. #137 (Ruff 0.15.20 → 0.17.6) will need lint fixes, as Ruff is pinned.

**Then:** the launch plan below. Counsel's licence and IP text still does not hold anything (owner, 2026-11-06).

**Test time (measured 2026-11-23 on an 8 GB M3).** The full suite takes 980 s serially and 211–220 s with
`pytest -n auto`. Selecting tests by the knowledge graph would have missed a needed test in 30 of 30 replayed commits.
So the owner chose a push stamp that runs the whole suite in parallel (decision 4, revised 2026-11-26), with
`pytest-xdist` and `pytest-timeout` added to the lock. It is not built: it is part of the invariants build, so it
moves to 4.2.0.

**Stage 2, the sovereign proof, on one owned machine (on `main` with #123).**
- The stack runs locally: portal, Phoenix, Postgres, a Temporal dev server, and `ollama serve` with cloud off (S2-16).
- Every role of the reference example uses a local model. The judge is `gemma3:4b`, calibrated twice with identical
  results: shadow κ 0.67 and golden κ 0.92, with thresholds of 0.80 and 0.95. The framework's default judge,
  `falcon3:3b`, gave no verdict on 15 to 19 of 48 cases, and the default is unchanged (S2-15).
- Done, with screenshots in `docs/assets/stage2/`:
  - one human-in-the-loop round trip through the portal;
  - a run linked to its commit, its design and its review;
  - shadow evals on a labelled staging run (`shadow-eval.py --environment staging`).

  A shadow-eval verdict and a promoted case each say which environment they came from.
- Listeners answer this machine only, unless a deployment says otherwise (`listeners-on-loopback`). That covers the
  replay webhook (S2-13), Phoenix's OTLP gRPC port, and the example worker's health server (S2-19).
- Checked during the runs (2026-11-27): no worker, webhook, Ollama or Temporal socket had a peer outside the machine.
- Open:
  - a live production-trace shadow-eval run (the signal — `S2-1`, `S2-21`, `S2-22` — shipped in 4.1.1 A3 `#148`);
  - one case promoted into the golden suite with `agentsmith promote` (the owner's call);
  - the second-machine test (`s26`, on 4.1.1);
  - KYC Sentinel on the stack (not in 4.1.0).
- The open findings are in Stage 2 › "What standing up Stage 2 on one Mac found". Fixed `S2-*` rows (`S2-1`…`S2-3`,
  `S2-5`…`S2-8`, `S2-10`, `S2-11`, `S2-13`, `S2-16`, `S2-18`, `S2-19`, `S2-21`, `S2-22`) are in
  `docs/PRODUCT_ARCHIVE.md`. Among the open ones:
  - S2-20: the commit gate reads `Design:` and `Review:` on any line, but git reads trailers only from the last
    paragraph (Phase B).

### State on 2026-11-11 (superseded where the section above differs)

**v4.0.1 is the latest release**, and `release.yml` runs the Quick Start on its published URL. The governance
contracts C1–C9 are complete. **AgentSmith is public (AGPL-3.0)**; KYC Sentinel and Tenant B are
private. KYC is on 4.0.0 with green CI, and Tenant B on 3.0.0 with red CI, on 69 ruff errors in its frozen core and
two security controls awaiting its own content: do not use it as a showcase.

**For release 4.1.0 on Friday 13 November:** on `main`, the opt-in `dubai-gov` compliance profile, gaps 1, 2, 7, 9 and 10, the tenant-upgrade test with its sync fixes, fewer tokens on both sides with each commit made from Claude Code recording its agent and what it spent (gap 6), and the CI runner as a setting, and the fixes from the 4.1.0 release review (PR #115). A tenant cannot pin any of it until the release is cut.

**The owner's principle (2026-11-10): sovereign first.** AgentSmith exists to let a team build and run AI apps on its own servers with local open-weight models. A production proof needs no cloud deployment and no closed-weight model. AgentSmith passing its own standards is a corollary, not the product.

**The owner's decisions on the gaps (2026-11-10).** Gap 5: sign gate verdicts with a key the tenant holds. Gap 6: yes, record the agent on each commit (done). Gap 11: wait for real sessions and say so. Gaps 12 and 13: enforce in tenant apps, with every agent registered in the tenant's identity store and tied to a named human owner. Token use is a goal in its own right. The paper "AgentSmith: Salient Features and the Path to Full Enforcement" sets out how each will be enforced.

**Picking this up in a new session, or on another model.** Read the section above, then this one, then
`CHANGELOG.md` `[Unreleased]`, then the active designs in `.agent-rfc/designs/` (status `active`) with their reviews in `.agent-rfc/reviews/`. Scope
any change with `agentsmith gate kg impact` before opening files; the graph is
`.agent-rfc/fixtures/knowledge_graph.json`, and `python3 scripts/verify_system.py --check-kg` says whether it is
current. The gates enforce the rest.

**In flight (2026-11-11).** PRs #113, #114 and #115 merged: fewer tokens on both sides, gap 6, the `sync` fix for
rule files a 4.0.1 `tenant init` left unrecorded, the CI runner as a setting, this backlog's requirements table, and
the fixes for the 30 defects the 4.1.0 release review found (11 major, 19 minor). One of those
fixes refused the `dubai-gov` scratch tenant's fixture drill, dated 2099, and turned the Scratch tenants run on `main`
red; #116 dated it at build time. A second review pass (2026-11-11, the owner's local `review-4.1.0-pass2.md`) found 27 more, 4 major and 23 minor; R9, R14 and R17 of the first review did not hold. The four majors are fixed in the PR after #116 (an author guard that only looked like one, a Temporal gate that could not be answered for a dataclass or date input, an SBOM of the wrong software, provider evidence that was never produced). The same PR fixes two minors the owner asked for: the scratch tenant's signatures are dated at build time (they would have lapsed on 8 December, P2-R24), and a commit made in a linked worktree carries `Agent-Tokens:` (P2-R4, fixed on `main` by #119); and two more: a stream that cannot be built gives back its reservations (P2-R1), and a flood of invented names can no longer reset the sign-in lockout (P2-R18); and two more: a decision names the request it answers, on the store path too (P2-R14), and a resume is written with its record (P2-R15); and two more: Self-Test runs the compliance database tests (P2-R23), and SEC-CIAGENT-001 reports a whole event object (P2-R6); and two more: every role's token caps are read when the gateway starts (P2-R2), and the token guards the first fixes added each have a test (P2-R3); and two more: `OB-SUPPLY-CHAIN` counts only an audit that can fail (P2-R8), and the template audits every project, not only the root (P2-R9); and two more: the image check reads the final stage (P2-R10), and MCP pinning reads Codex's file and commented VS Code files and pins a tool's annotations (P2-R11); and two more: an agent may edit the compliance declaration, a weakening needs the owner's approval and every change is logged (P2-R12, the owner's decision of 2026-11-13), and a database test proves a purge, stop and resume commit with their record (P2-R16); and two more: each app has its own document id space on the profile (P2-R17), and the stop control shows the app's own state (P2-R19); and two more: the portal and the port judge a signature by one rule (P2-R20), and the incident controls send once and say when they fail (P2-R21). The other 3 minors follow the release. Then release 4.1.0 (version, CHANGELOG section, `release.yml`) on Friday 13 November. After the release, in order: gap 5, gap 12 (ASI03), gap 13 (ASI05, then ASI07), the remaining token
work, the code-health check, the test-order leak, and Stage 2 on owned hardware (steps 15 to 17).

### The requirements, and where each stands

The owner's purpose: while a tenant app is built with coding agents, enforce observability, security, cost and
token use, explainability, and guards against AI slop; in production, monitor the app against global and UAE
standards and laws; and do both on the tenant's own machines with local open-weight models. "Shipped" means on
`main` and tested; "4.1.0" means on `main`, not yet released.

| Requirement | Where it stands | Evidence | Open |
|---|---|---|---|
| Design before code, review before done | Shipped: edit, stop, commit and CI gates; designs answer 14 pillars; reviews run until a pass finds 0 | `docs/process-gates.md`, `scripts/process_gate.py` | Edit-time only on Claude Code and Cursor; other agents are stopped at commit and in CI (gap 11, waiting on real sessions) |
| Observability, build side | Shipped: gate spans, dev records per commit | `scripts/process_gate.py`, `scripts/send_dev_record.py` | Spans spool locally when no OTLP endpoint is set |
| Observability, production | Shipped: OTel traces with `llm.*` and GenAI names, run records, portal Ops (preview). 4.1.1 (A3, `#148`): redacted input/output on LLM spans and `environment` on spans and the Ops wire (`S2-1`, `S2-21`, `S2-22`) | `agentsmith/llm_gateway.py`, `portal/` | GenAI names pinned to a development commit (gap 7); the chain is shown on one owned machine on a labelled staging run (4.1.0, #123), not yet on a live production-trace run or a second machine (`s26`) |
| Security | Shipped: security harness and `SEC-*` controls, supply-chain template, OWASP LLM and Agentic grading in evidence packs. 4.1.0: `SEC-CIAGENT-001` accepts only an author guard that restricts, and reads whole event objects; 4.1.1 (A5 `#150`, A6 `#153`): MCP drift check in the gate for every tenant (gap 3), off-profile kill switch (gap 4, D2), https-or-loopback on model egress, and ESLint (`eslint-config-next`, `npm run lint`) wired into `portal/` and Self-Test | `docs/security-framework-map.md` | ASI03, ASI04, ASI05, ASI07 (gaps 1, 12, 13); live HTTP `mcp-verify` testing (gap 3 rest) |
| Cost and token use | Shipped: cost budgets in the gateway. 4.1.0: per-role input and output caps (each fallback tier held to its own), per-run token and tool-call limits, trajectory `max_tokens` (`not_gradable` when a trace reports no usage), per-commit `Agent-Tokens:` counted per session, from the main checkout or a linked worktree, rule-file and session-start budgets | `agentsmith/token_limits.py`, `scripts/agent_tokens.py` | Cache, summarisation, routing by difficulty, per-run and per-agent aggregation ("Use fewer tokens, the rest") |
| Explainability | Shipped: commit, design, review and approvals linked; a run reports `APP_COMMIT`. 4.1.0: `Agent:` on each commit made from Claude Code; other agents' commits carry none, and CI does not check it (gap 6) | `.agent-rfc/`, portal run view | Gate verdicts unsigned (gap 5, tenant-held key); who judged a change (gap 6, rest) |
| Guards against AI slop | Shipped: review levers, curated and hand mutation checks, knowledge-graph impact, design-tree and drift tests, code-health check v1 (4.1.1 A6, warning-only per D5) | `docs/review-levers.md`, `scripts/mutation_check.py` | Code-health check moving from warning to failure: `build-loop-cost` C7, which closes B7 (D5, OD4 2026-12-28) |
| Monitoring against standards | Shipped: six eval suites, evidence packs, the opt-in `dubai-gov` profile (DESC ISR, NIST AI RMF, ISO 42001, UAE laws), a preview in 4.1.0 with the third review's open minors as its known limits (CHANGELOG); 4.1.0: its checks read what the evidence does, recurring signatures expire on the catalogue's period, and leaving an enforced profile needs an approval; 4.1.1 (A4 `#149`, A7 `#154`): judge `calibrated_for` mismatch visibility and Article 50 marking wired into runtime server, reference example and `dubai-gov` scratch tenant | `contract/compliance/v1/`, `scripts/compliance_checks.py` | Trajectory approvals and CI (gap 9); EU AI Act Article 19 gate-read retention period (gap 8 rest); a calibrated in-border judge by default (`gemma3:4b` is calibrated for the reference example in 4.1.0 with `scripts/calibrate_judge.py`; the framework default, `falcon3:3b`, could not be, S2-15); `OB-AUDIT-COVERAGE` cites a route, not a test: it is the one named known gap in AgentSmith's provider evidence (`scripts/compliance_port.py provider-evidence`, run by Self-Test and attached to each release), and a tenant reads it as `pending`, until a test proves every sign-in and human action is audited; attestation lines are unsigned (gap 5) |
| Human in the loop | Shipped: HITL v1 in the portal and runtime. 4.1.0: on the profile, a decision answers only the request it names (its record and its input's digest), on the Temporal and store paths alike, and `requested_by` must be a sign-in email; one real round trip through the portal on owned hardware (#123, `docs/assets/stage2/`) | `agentsmith/`, `portal/` | The queue's query is held by a text test, its database test not yet written |
| Sovereign: own machines, local models | Shipped: Compose stack, Ollama route, sovereign template. Build side: the CI runner as a setting (4.1.0), and the manual names what the workflows still reach outside. 4.1.0: the reference example on one owned machine with local models and a calibrated local judge, its listeners on loopback (#123) | `docker-compose.yml`, `workflow-templates/`, `docs/UserManual.md` | The second-machine test, on the Phase A release; the promotion and KYC Sentinel (step 17); no air-gapped runner: the templates name GitHub-hosted actions and the AgentSmith repository with no mirror setting, the CD templates push images to `ghcr.io` (not yet named in the manual), and read PyPI, npm and the Go proxy; no Compose file starts Ollama or Temporal; the named coding agents still use vendor cloud models (said in the README) |

---

## The launch plan: Phase A, B and C (owner, 2026-12-12)

The owner's aim: the launch is a production-usable platform that covers the basics of every pillar, not 4.1.0 as cut.
A review of this backlog against the code on `main` (`b53046c`, 2026-12-12) found every pillar with working basics
except two: nothing measures AI slop in a tenant's code, and the default stack cannot record a human decision until a
key it never asks for is set. It also found three gaps partly built: the kill switch and the MCP drift check work on
the `dubai-gov` profile only (gaps 3, 4), and `compliance.marking_headers()` exists but no template uses it (gap 8).

**The owner's decisions (2026-12-12):**

| # | Decision |
| --- | --- |
| D1 | The launch post waits for Phase A and the release that carries it: **4.1.1** (owner, 2026-12-12). |
| D2 | Kill switch off the profile: the stop flag lives in the Ops database when one is declared; where there is no flag store, an environment flag stops the app, and the gateway refuses its calls (gap 4). |
| D3 | `PG-1`: `psycopg[binary]` in `requirements-pipeline.txt` and a rebuilt lock, the same choice the runtime made with `psycopg2-binary`. |
| D4 | First-run friction: build the scope-derived pillar subset in 4.2.0 (Phase B). The hold is lifted. |
| D5 | The code-health check warns in the first release that ships it (Phase A) and fails from the release after. *2026-12-28 (OD4): AgentSmith's own code fails on breaches a change adds now; the tenant templates fail from 4.2.0; B7 is `build-loop-cost` C7.* |
| D6 | The baseline introspection (owner, 2026-11-29) runs after Phase B and before Phase C. |

**Phase A, before the launch post.** Each has a row on the owner's burn-down (in brackets).
1. **A1 Install check on the published 4.1.0 (s25). Done 2026-12-12.** `check_release_install.sh` passes on macOS
   and in the release workflow on Ubuntu. A fresh install past it hit `DOCTOR-1`, `PG-1`, `S2-10` and no Compose
   service for Ollama or Temporal, plus three new items, now in A2: `doctor` fails on unset `AGENT_OWNER_ID` and
   `AGENT_OWNER_NAME` though the installer resolves the owner from `tenant.yaml` or git (`DOCTOR-2`); a release install
   has no `requirements-pipeline.lock` though `doctor`'s hint asks for it; `agentsmith check` fails until three local
   models are pulled, which the installer never says.
2. **A2 The install and the stack (s36). Done 2026-12-13 (A2a #146 + A2b #147).** `PG-1` (D3), `DOCTOR-1`, `DOCTOR-2`, the
   pipeline lock in a release install, the model-pull step, `S2-10`, Compose services for Ollama and Temporal, `NODE-1`,
   `PIN-1`'s `temporalio` wording, and the on-prem template's floating `envoyproxy/envoy` tag.
3. **A3 Production signal (s37). Done 2026-12-13 (`production-signal`, #148).** Redacted input and output on LLM spans, and
   `environment` on the span and on the Ops wire (`S2-1`, `S2-21`, `S2-22`); the Phoenix export errors (`S2-11`).
4. **A4 Eval verdicts that do not mislead (s38). Done 2026-12-13 (`eval-verdicts`, #149).** A verdict with no score is an error, not 0.0 (`S2-3`); the
   scorecard and launcher say when the judge is not the one the bars were calibrated on; an empty-input case in the
   judge's calibration set (`S2-18`). Default judge (`falcon3:3b`, `S2-15`) unchanged per owner decision.
5. **A5 Safety switches for every tenant (s39). Done 2026-12-13 (`safety-switches`, #150).** The kill switch off the profile (gap 4, D2, DB unreachable = warn and allow); the MCP drift check
   (`mcp_pin.static_problems`) in the gate for every tenant (gap 3); https or loopback only on the gateway's model
   path (`_resolve_endpoint`, `provider_dispatch.build_cloud_request`, `cost_router.call`).
6. **A6 Code-health check v1 (s40). Done 2026-12-14 (`code-health-v1`, #153).** Size and complexity budgets in the tenant CI
   templates (`workflow-templates/ci-python-fastapi.yml` via Ruff `C901`/`PLR0911`/`PLR0912`/`PLR0913`/`PLR0915`;
   `workflow-templates/ci-ts-react.yml` via pinned `eslint@9.39.5` + `typescript-eslint@8.56.0`), warning only (D5),
   plus ESLint (`eslint-config-next`, `npm run lint`, D5 code-health rules at `warn`) wired into `portal/` and Self-Test.
7. **A7 Article 50 marking in use (s41). Done 2026-12-14 (`article50-marking`, #154).** `agentsmith/runtime_server.py`
   (`POST /v1/complete`), `examples/oil-price-agent/` (`run_prediction_activity` and `decide_action_activity`), and
   `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py` pass `compliance.marking_headers()` (`X-AI-Generated`,
   `X-AI-Provenance`) alongside completions (gap 8); `examples/oil-price-agent/` moves to `agentsmith.*` package imports;
   `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges in `.agent-rfc/fixtures/trace_graph.json`.
8. **A8 Backlog refresh (s42). Done 2026-12-15 (`#155`, `e57f843`).** Moved `AGENTIC-1`, `AGENTIC-2`, `DEP-1`, `PG-1`, `DOCTOR-1`, `NODE-1`,
   `S2-10`, the example checkout-import item, and the closed judge-calibration-mismatch item to `docs/PRODUCT_ARCHIVE.md`;
   marked what the launch-plan review found partly built in "Glaring gaps"; ticked Stage 2 step 19 (profile + off-profile
   A5); closed Stage 1 steps 13 and 14 into the burn-down (`s25`/`s26` and `s27`/`s28`); refreshed the `sys.stdin.read()`
   line numbers against `f9726d4`.
9. **A9 The Phase A release — 4.1.1 (s43) & Launch patch 4.1.2 (D7/D8).** `v4.1.1` published 2026-12-15 (`#156`, `287c2fd`, `release.yml` green). Launch patch slices P1 (`#157`, `9e1023e`), P2 (`#158`, `92696fc`), and P2b (`#159`, `314224c`) merged by rebase; **4.1.2 cut 2026-12-18 (`release-4-1-2`, awaiting owner merge + `v4.1.2` tag).** Next once `v4.1.2` is tagged and `release.yml` is green: the second-machine test on it (`s26`), then the launch post (`s27`, `s28`).

**Phase B, 4.2.0.** The invariants build (#121's PR-2 to PR-4, with the parallel full-suite push stamp); the
`approval-binding` design; the gate's version in the record (gap 6); one bounded stdin reader for the seven callers;
`S2-20`'s trailer parsing; the scope-derived pillar subset (D4); the code-health check moves from warning to failure
(D5; since 2026-12-28 slice C7 of `build-loop-cost`); the Dependabot pull requests. **Inserted 2026-12-28, before A2:**
the build loop (`build-loop-cost`: Group 12 levers, C0 portable playbook, release 4.1.3, tenant sync PRs, C1–C7).

**Then the baseline introspection (D6).** On one named commit with both graphs current and the suite green: what was
built and used against where AgentSmith started, and what to keep, change and cut. It can reorder Phase C.

**Phase C, the owner's build order of 2026-11-10.** Gap 5 (gate verdicts signed with a tenant-held key), then ASI03
(gap 12), ASI05 and ASI07 (gap 13). Until then the evidence packs state the four Agentic entries as uncovered.

**Waiting on their triggers, unchanged:** the rest of "Use fewer tokens", function calling in the gateway, a prompt
template engine, the Memory/RAG extensions, trajectory approvals and CI (gap 9), `ttft` and `shadow` evals suites,
`BP-1`, and the smaller items table.

## The launch: two stages (owner, 2026-11-03)

**Target: Saturday 7 November, end of day** (moved from Friday 6 by the owner). The owner's decisions: AGPL-3.0 stays; the package becomes `agentsmith`;
the repository stays `bobbyaqlaar/AgentSmith`, because `uses: Aqlaar/AgentSmith` would have to be a real repository
under that owner, and `aqlaar` on GitHub is an existing user account; launch in two stages.

### Stage 1: public preview, "governance for building with AI agents"

The claim: *an AI coding agent cannot merge code in a governed repository without a design, a review and a passing
gate, and every decision is on the record.* True today, tested on two tenants and six scratch tenants. Ops is
labelled preview.

| # | Step | Who | Day |
|---|---|---|---|
| 1 | ✅ Installing from a release works (`release-install-path`, merged; first released in 3.0.1) | Claude | Tue 3 |
| 2 | ✅ AGPL notices and community files (`agpl-compliance`, merged) | Claude | Tue 3 |
| 3 | ✅ Release 3.0.1; `release.yml`'s verify job green on the real URL | Claude | Tue 3 |
| 4 | ✅ Private vulnerability reporting on, which `SECURITY.md` relies on | Owner | Tue 3 |
| 5 | ✅ Rename `runtime` to `agentsmith` (`package-agentsmith`, merged); release 4.0.0; move KYC. Distribution stays `agentsmith-runtime`: `agentsmith` on PyPI is an unrelated Neo4j tool, last released 2019 | Claude | Thu 5 |
| 6 | ✅ First run: a new repository's red security job says it is expected, and what to write to get green (`first-run-security-message`; fires the onboarding item below) | Claude | Thu 5 |
| 7 | ✅ Honest coverage: OWASP Agentic Top 10 and EU AI Act mapped in `docs/security-framework-map.md`, with gaps said (gaps 1 and 8) | Claude | Thu 5 |
| 8 | ✅ Small fixes with the release: `PROMPT_DENYLIST_PATH` in the evals port; DLQ **Discard** confirmation; pin `phoenix:latest`; delete `ai-compat.sh`; the widget's dead `cdn.agenticframework.io`; `oil-price-demo` in live docs (the manual's tutorial keeps it as a name the reader creates, from `examples/oil-price-agent`) | Claude | Thu 5 |
| 9 | ✅ Secret scan over **full history**: 568 commits with merge diffs, by our own patterns, not gitleaks. Only placeholders and throwaway test tokens; no env, key or credential file was ever committed | Claude | Thu 5 |
| 10 | ✅ README leads with the three audiences and states its limits: edit-time enforcement on Claude Code and Cursor only (rule files and CI elsewhere), Windows untested, yarn, bun and Poetry unsupported, Ops in preview | Claude | Thu 5 |
| 11 | Confirm with counsel: copyright holder in `NOTICE` (Aqlaar Tech FZE LLC, assigned?), `TRADEMARK.md` (names Bobby Rajagopal), and what AGPL means for a tenant importing the runtime. Counsel's answer does not hold the launch (owner, 6 Nov). Naming answered 6 Nov: KYC stays named; the other private tenant and the GCP project are not named, and `scripts/test/test_private_names.py` keeps them out | Owner | Thu 5 |
| 12 | ✅ Set the repository's description and topics to what it does; `eu-ai-act` and `iso-42001` left out, as coverage is partial | Owner, or say go | Thu 5 |
| 13 | ✅ Closed into the Phase A burn-down (2026-12-15): `check_release_install.sh` passed on 4.1.0 (A1 / `s25`, 2026-12-12); second-machine walkthrough tracked on 4.1.1 as `s26` | Claude and owner | Fri 6 |
| 14 | ✅ Closed into the Phase A burn-down (2026-12-15): launch post waits for Phase A and 4.1.1 (owner decision D1), tracked as `s27` / `s28` | Owner | Fri 6 |

### Stage 2: "the DevOps platform for AI-infused and agent apps"

The claim needs evidence a preview does not: a real app, on real traffic, traced back to the design that shaped it.
**Rewritten on 2026-11-11 for the owner's sovereign principle:** the proof runs on owned hardware, with no cloud and
no closed-weight model. The earlier plan used KYC Sentinel's cloud staging (Cloud SQL, Gemini and OpenRouter keys).

| # | Step | Who |
|---|---|---|
| 15 | Provide a machine or server for the local stack | Owner |
| 16 | ✅ Stand it up: portal, Phoenix and Postgres from `docker-compose.yml`, plus Temporal and Ollama, with open-weight models for every role, the judge included; calibrate the local judge and set the eval thresholds against it. Falcon 3 could not be calibrated (S2-15); the reference example's judge is `gemma3:4b` (#123) | Claude |
| 17 | One real HITL round trip through the portal, a run linked to its commit, shadow evals, and one production case promoted, with screenshots; then KYC Sentinel run on the same stack. **Done (#123):** the round trip, the run linked to its commit, and shadow evals on a labelled staging run (`S2-1` production-trace signal shipped in 4.1.1 A3 `#148`). **Open:** live production-trace run, the promotion (owner) and KYC Sentinel | Claude and owner |
| 18 | ✅ **The accountability chain (gap 2):** a run carries its commit, so a production run links to its commit, design and approvals | Claude |
| 19 | ✅ **A kill switch (gap 4):** an app or agent stopped from the portal, the gateway refusing its calls — shipped on the `dubai-gov` profile in 4.1.0 (`compliance-build`) and off-profile in 4.1.1 (`safety-switches`, A5 `#150`, D2) | Claude |
| 20 | Publish the article, with the screenshots from step 17 | Owner |

#### What standing up Stage 2 on one Mac found (2026-11-23, track B)

Found while running the reference example on owned hardware (M3, 8 GB, Ollama, no cloud key). Each is open unless
marked; the evidence is in `.agent-rfc/reviews/judge-calibration.md` and the Stage 2 notes. A row leaves this table
when it is fixed: S2-2, S2-5…S2-8, S2-13, S2-16 and S2-19 are in `docs/PRODUCT_ARCHIVE.md` › "Fixed — Stage 2
findings on one Mac", with the design that fixed each. Numbers are never reused.

| # | Finding | Where | Status |
|---|---|---|---|
| S2-4 | The eval judge is reached through `scripts/cost_router.py`, not `agentsmith/llm_gateway.py`: same registry and boundary check, different code path | eval scripts | Open — decide whether evals move onto the gateway |
| S2-9 | A single-machine install cannot declare its replay webhook through the Ops `settings` message (https only), so the URL is set in the database by hand; a portal in Docker reaches the host as `host.docker.internal` | `agentsmith/ops_contract.py`, `docs/UserManual.md` | Open |
| S2-12 | The edit gate refused a write to `.agenticframework/compliance.json` in a directory outside this repository that has no gates: it matches by path name | `scripts/process_gate.py` (pre-edit) | Open |
| S2-14 | The shared portal database holds about thirty `audit-test-*` apps written by test runs | portal DB tests | Open |
| S2-15 | The framework's default judge, `falcon3:3b`, cannot be calibrated on Ollama 0.40.17: it gave no verdict to 19 of 48 calibration calls at temperature 0; a trial at 0.2 with a fixed seed still left 15 of 48 empty (identical across runs), so it was not kept. `gemma3:4b` calibrated (shadow kappa 0.67, golden 0.92, two identical runs) and is the reference example's judge; the framework default is unchanged. The judge prompt's copyable placeholder is fixed and JSON mode is requested since (`per-suite-judges`, 2026-12-30); falcon3 has not been measured again | `agentsmith/models.yaml` (judge), `scripts/eval_judge.py` | Open |
| S2-17 | Reference example: given an empty price feed, `run_prediction_activity` still asks the model for a forecast; phi4-mini answered 70.0 at confidence 0.85, so the run completed without asking a human (run `stage2-shadow-4`, 2026-11-27) | `examples/oil-price-agent/workflows/activities.py` | Open |
| S2-20 | The commit gate reads `Design:` and `Review:` anywhere in a message (`trailer()` in `scripts/process_gate.py` matches `^Design:` on any line), while git reads trailers only from the message's last paragraph. Tenant commit `dcf5cdf` (one `-m` per trailer, so a blank line between them) passed the gate, yet `git log --format='%(trailers:key=Design)'` finds no `Design`. `tenant init`'s own suggested first commit has the same shape (four `-m`: git sees only `Refs:`). For track A's invariants work: the hook, CI and git must agree on what a trailer is | `scripts/process_gate.py` (`trailer`), `agentsmith/cli.py` (init's printed commit) | Open |

### KYC Sentinel "Running live": the earlier, cloud plan (superseded 2026-11-11)

Kept for its lessons on judge quotas and Cloud Run; the live proof now runs on owned hardware (Stage 2, step 16).

**Goal:** take the tenant from offline/smoke-job to serving real traffic, so
the observability, HITL and promotion loops are exercised end-to-end rather
than asserted.

**Trigger:** fired — everything upstream of it is done.

**Blocked on:** standing up infrastructure and providing credentials. Not a
code blocker; deliberately deferred when the deploy pipeline was proven.

**What it needs** (from `KYC_Sentinel/DEVLOG.md` 2026-07-22):

1. Cloud SQL (`BUDGET_BACKEND=postgres`, `IDEMPOTENCY_BACKEND=postgres`),
   a Temporal server, Ollama for the sovereign `intake` route, and Phoenix.
2. Real provider keys: whichever variable the tenant's `judge` role declares —
   `GEMINI_API_KEY` as of 2026-08-19, when the judge moved back to
   `gemini-3-flash-preview` after Groq decommissioned the whole Llama family
   and `llama-3.3-70b-versatile` began 404ing on every call. It is **not** a
   fixed name and has now changed three times, so read it off the merged
   registry rather than this list — this line itself was four days stale.
   Plus the actor routes' key, `OPENROUTER_API_KEY` (research and analyst).
   No actor route uses Groq — that is deliberate, so exhausting an actor's
   quota cannot also take out its reviewer.

   Setting the judge key no longer turns all three judge-backed gates on at
   once: golden runs on every push, fairness and hallucination on alternating
   crons, because the three together need 22 judge calls against a free tier
   that allows 20 a day (KYC `DEVLOG.md` 2026-08-08).

   **This contradicts the judge binding's own note** in KYC `models.yaml`, which
   says the quota constraint "no longer binds" after a full 22-call cycle
   completed on 2026-08-19, and tells you not to restore the split without
   re-measuring. Re-measured 2026-08-23: the limit is real and hard —

       429 RESOURCE_EXHAUSTED
       quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier
       quotaValue: 20   model: gemini-3-flash

   so the split stands. The daily budget resets at midnight America/Los_Angeles,
   which is the only thing that clears it; probing says nothing about how much of
   the day's 20 remain, only that the per-minute window is open.
3. Swap `cd-staging.yml`'s Cloud Run **Job** for a `gcloud run deploy` of
   `worker.py` as a long-running service (`--no-cpu-throttling
   --min-instances=1`, docs/UserManual.md › Deploy via GitHub CI/CD), pointed at the real
   `TEMPORAL_ADDRESS`.
4. Then, in order: Phoenix/Ops Portal wiring → widget embed → first HITL
   round-trip through the portal → shadow-eval sampling on → first production
   golden case promoted.

Append progress to `KYC_Sentinel/DEVLOG.md` as you go.


---

## Where the industry is, and how AgentSmith stands ahead

Researched 2026-11-03. Most sources are vendor write-ups, so market claims are directional. Check anything quoted
externally against the primary source.

**The market has split into camps, and none joins Dev to Ops:**

| Camp | Examples | What they do | What they do not |
|---|---|---|---|
| GRC suites | Credo AI, IBM watsonx.governance, ServiceNow AI Control Tower, OneTrust | Inventory, policy packs, reports for auditors | See how the code was built |
| Agent control planes | Microsoft Agent 365, Kore.ai | A registry and controls for agents in production | Govern the change that produced them |
| Runtime security | Zenity, Noma; **Microsoft Agent Governance Toolkit** (open source, maps all ten OWASP agentic risks) | Policy enforcement while agents run | Say why the agent is built this way |
| LLM observability and evals | Langfuse, LangSmith, Phoenix, Braintrust | Traces, scores | Stop a merge on a missing design |
| Coding-agent security | Pillar, Endor Labs, OX | Controls on Claude Code, Cursor, Codex | Follow the code into production |

**AgentSmith's position:** the one record from design to production run, in git, for any stack, under published
contracts someone else could implement. Its own history is the demonstration: every commit in a public repository
carries its design and review. To stand ahead: finish the chain (gap 2), sign what it records (gap 5), answer the checklist buyers now bring (gaps 1, 3, 8), and say it plainly.

**What to lean on, because it is true and rare:** the gates fail closed, where hook-based tools are commonly reported
to fail open; guardrails are mutation-tested, so they are shown to be able to fail; "this suite proved nothing"
is reported as such; CI re-checks what the IDE hook checked; self-hosted, with sovereign routing.

### Glaring gaps, in order

Each was checked absent from the code on 2026-11-03. Re-checked in the 2026-12-12 launch-plan review (`b53046c`) and
updated after Phase A (2026-12-15): gaps 3, 4 and Article 50 of gap 8 were found partly built in 4.1.0 and closed in
Phase A (4.1.1); gaps 6, 7, 8 (Article 19), 9, 10, 11 and 14 are partly built.

1. **Four of the OWASP Agentic Top 10 have no control** (ASI03, ASI04, ASI05, ASI07). Evidence packs grade the list and say so; gaps 12 and 13 are what would close them.
2. **The accountability chain needs a real production run to prove it.** **Partly built:** a run reports `APP_COMMIT`, the portal links it to its commit, design and approvals (Stage 2 step 18 ✅, `#123` on owned hardware on a labelled staging run), and A3 (`#148`) wired production-trace signal (`S2-1`/`S2-21`/`S2-22`). Still open: a live production run and KYC Sentinel on the local stack. *Stage 2, step 17.*
3. **MCP and tool supply chain ungoverned.** **Partly built in 4.1.0 on `dubai-gov`; closed off-profile 2026-12-13 (`safety-switches`, Phase A A5 `#150`):** `scripts/process_gate.py` now runs `mcp_pin.static_problems` on every commit and in CI for every tenant (on or off a compliance profile). Live HTTP `mcp-verify` testing remains open.
4. **No kill switch off the profile.** **Partly built in 4.1.0 on `dubai-gov`; closed off-profile 2026-12-13 (`safety-switches`, Phase A A5 `#150`, D2):** `compliance.require_running` (called by both `LLMGateway.complete` and `complete_stream`) now enforces `AGENTSMITH_STOP` everywhere and checks `compliance_stop` in `DATABASE_URL` when declared off-profile (warn-and-allow if DB unreachable; fail-closed on profile).
5. **Gate verdicts are not signed.** **Partly built:** release builds are attested (`release.yml`), and the profile's run records are chained and keyed, but a gate record is still a JSON file and a commit. **Owner's decision (2026-11-10):** a CI step signs each verdict as an in-toto statement with a key the tenant holds (its key store, or an on-site HSM through a self-hosted runner, reached by federated login); the portal and `agentsmith verify` check it with the public key. Not GitHub attestations (Enterprise-only on private repositories) and not Sigstore keyless (a public log). *Phase C.*
6. **Who judged a change is not recorded.** **Partly built:** which agent wrote it is — since 4.1.0 a commit made from Claude Code carries `Agent:` and `Agent-Tokens:`. Still open: the gate's version in `contract/record/v1`, so a backfill judges old commits by the rules of their day, and the agent shown in the portal. *Phase B.*
7. **GenAI names are optional beside `llm.*`.** **Partly built:** emitted since 4.1.0, pinned to a development commit of `open-telemetry/semantic-conventions-genai`. **Trigger:** upstream marks them stable, then a telemetry contract version 2 makes them required.
8. **EU AI Act Article 50 and Article 19: part done.** Mapped in `docs/security-framework-map.md`, dates confirmed in
   Regulation (EU) 2026/1744. **Partly built in 4.1.0 (`compliance.marking_headers()` existed without template callers);
   Article 50 marking in templates and reference example closed 2026-12-14 (`article50-marking`, Phase A A7 `#154`):**
   every gateway completion carries an Article 50(2) mark (`provenance`, `agentsmith/compliance.py`) on or off the
   profile, `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/`, and
   `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py` emit `compliance.marking_headers()`, and
   `scripts/trace_graph.py` surfaces `marking_callers`. Still open: for Article 19, the profile declares
   `retention_days` and `agentsmith ops purge` applies it to run history, but that obligation is attested and no gate
   reads the period. **Fix:** a declared retention period the gate reads. *After launch.*
9. **Trajectory evals stop short of approvals and CI.** The `trajectory` suite grades a run's tool calls (order, required, forbidden, count). Still open: "approved before", which needs human decisions on spans, and a template CI job that runs the suite. **Trigger:** a tenant with a trajectory dataset.
10. **Text laundered past `SEC-CIAGENT-001`.** The control reads workflows for attacker-controlled event text reaching a coding agent. It does not follow step outputs, files or scripts a workflow calls. **Trigger:** a report of one of those routes in use.
11. **Edit-time enforcement on two of six IDEs.** Copilot, Codex, Gemini CLI and Antigravity read the rule files and are stopped at commit and in CI. **Owner's decision (2026-11-10):** wait for real sessions to confirm each hook format, and say so in the documentation (done in 4.1.0). The token trailer waits for the same confirmation. **Trigger:** a real session of one of them.
12. **Agents have no identity of their own (ASI03).** **Owner's decision (2026-11-10):** every agent is registered in the tenant's identity store as a workload identity tied to a named human owner, observable and explainable in production. To build: `agentsmith agents register` with an identity-store adapter (Keycloak first, for on-premises), short-lived tokens checked by the gateway and sidecar, delegation by token exchange, a CI control for undeclared agents, an Agents view in the portal, and suspension when the owner leaves. *After 4.1.0.*
13. **Nothing contains code an agent runs (ASI05), and nothing secures messages between agents (ASI07).** **Owner's decision (2026-11-10):** AgentSmith enforces both in tenant apps. ASI05: code tools declared in the allowlist, run only in a throwaway sandbox with no network or secrets, refused otherwise, plus a CI control against running model output outside it. ASI07: messages in a signed envelope (sender, receiver, time, one-time number, body, trace context), checked at the receiver against the manifest's allowed pairs, then run through the prompt guard. *After 4.1.0.*
14. **`SEC-AGENCY-001` reads a declaration off the profile.** On `dubai-gov`, `scripts/compliance_checks.py` checks each `needs_hitl` action reaches a real
    `run_with_hitl_gate(..., compliance=True)`. Elsewhere the row claimed the harness verified the gate was wired; it never did, and the
    row now says so. **Fix:** check each `needs_hitl` action against a real `run_with_hitl_gate` call. *After launch.*

Sources: [Gartner AI governance platforms](https://www.gartner.com/reviews/market/ai-governance-platforms) ·
[Gartner agent management platforms](https://www.gartner.com/reviews/market/ai-agent-management-platforms) ·
[Microsoft Agent Governance Toolkit](https://opensource.microsoft.com/blog/2026/04/02/introducing-the-agent-governance-toolkit/) ·
[State of MCP security, Microsoft](https://techcommunity.microsoft.com/blog/microsoft-security-blog/the-state-of-mcp-security-in-2026/4531327) ·
[MCP tool poisoning, CSA](https://labs.cloudsecurityalliance.org/research/csa-research-note-mcp-tool-poisoning-auto-execution-20260701/) ·
[EU AI Act Omnibus, Gibson Dunn](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/) ·
[Omnibus finalised, Orrick](https://www.orrick.com/en/Insights/2026/07/EU-AI-Act-Update-Digital-Omnibus-Finalizes-8-Compliance-Changes) ·
[OTel GenAI status](https://dev.to/azena-ai/opentelemetrys-genai-semantic-conventions-are-not-stable-yet-heres-what-actually-shipped-in-2026-3mke) ·
[AI provenance, TODO Group](https://todogroup.org/blog/2026-07-14-verifiable-provenance-ai-assisted-contributions/) ·
[Coding-agent controls, Endor Labs](https://www.endorlabs.com/learn/critical-controls-coding-agents)

---

## After Stage 2, in order

**Use fewer tokens, the rest (owner, 2026-11-10).** Shipped in 4.1.0: per-commit agent token trailers, a context note, rule-file and session-start budgets, per-role caps, per-run token and tool-call limits, trajectory `max_tokens`, and tokens in the portal. Still open: an exact-match cache for deterministic calls and a prompt layout for local prefix caching; summarising long conversations; routing by difficulty to the smallest capable local model, gated by the evals; tokens per run and per agent aggregated in the portal; a token-regression check that re-runs the app rather than reading recorded traces. On the commit trailer: subagents' tokens are not counted. They are in `<session>/subagents/agent-*.jsonl` beside the transcript, and a subagent commits under its parent's session id, so its commit carries only the parent's spend (trigger: the next token slice). A Claude Code that does not set `CLAUDE_CODE_SESSION_ID` gets no `Agent-Tokens:` while a repository has two sessions recorded.

**A code-health check (Phase B: move warning → failure, B7).** AI slop is held back by process (designs, reviews, mutation tests) and not measured. **Shipped in 4.1.1 (A6, `code-health-v1`):** size and complexity budgets in tenant CI (`workflow-templates/ci-python-fastapi.yml` via Ruff `C901`/`PLR0911`/`PLR0912`/`PLR0913`/`PLR0915`, `workflow-templates/ci-ts-react.yml` via ESLint `complexity`/`max-lines`/`max-lines-per-function`/`max-depth`/`max-params`/`max-statements`) warning-only per **D5**, plus ESLint in `portal/` (`npm run lint` in Self-Test). **Open for Phase B (B7, now `build-loop-cost` C7, owner 2026-12-28):** a ratchet on AgentSmith's own code (a breach a change adds fails; the 180 existing ones are listed), the tenant templates failing from 4.2.0, and the duplication budget as `scripts/dry_check.py` (a block-level AST hash; 3 duplicate groups repo-wide today).

**A test leaks state across files.** `scripts/test/test_compliance_checks.py` fails three tests when `scripts/test/test_vendoring_retired.py` runs first, and passes alone and in CI's alphabetical order. Found 2026-11-11. **Fix:** find what the vendoring tests leave behind (a mode or install state) and reset it in a fixture.


**First-run friction.** All 14 pillars for a one-line change is the most likely reason a newcomer gives up. *Scope-derived
pillar subset:* ask only the pillars a change's paths implicate, each still carrying evidence. Held until G4, which has
shipped, and its impact query is trusted. **Owner's decision (2026-12-12, D4):** the hold is lifted; build it in 4.2.0
(Phase B).

**A day-one tenant's CI is red on every stack, by design.** Stage 1 step 6 explains it. Whether it should stay red for a new
repository is still worth asking once outsiders try it. Do not relax strict merely to get green.

**The gate's own loose ends:**

### The stop gate cannot tell a mutation harness's edit from an unreviewed change

**Update 2026-11-01:** the *other* half of that day's confusion — "the stop gate is
slow" — turned out to be `sys.stdin.read()` waiting for an EOF nobody sent, and is
fixed (`hook-answers-without-its-payload`). This item is unaffected: the harness
really does hold gated files mid-run, and the gate really does read that as
unreviewed work. Two separate defects that presented as one symptom.

Raised 2026-11-01, while `scripts/mutation_check.py` was running in the background
as a turn ended. The stop gate refused with

> `agentsmith/cli.py`: no complete active design note covers it

and it was right about the file and wrong about the cause: the harness had
`agentsmith/cli.py` mutated in place at that instant (`tenant_scaffold`, `quoted_id`
→ `tenant_id`) and would restore it a second later. The design that covers
`agentsmith/cli.py` is `done`, correctly, because nothing in the slice changes it.

So a long catalogue run and a turn boundary cannot coexist: the gate reads a
transient edit as unreviewed work and blocks. Worse than the noise is the habit it
teaches — the remedy that looks right is to re-open a finished design, or to stop
running the harness.

The harness already knows which files it is holding: it writes pristine copies to
a backup directory and keeps a journal, which is how it restores a file after a
killed run (`♻️ restored agentsmith/idempotency.py`).

**Fix:** have the harness publish the set of files it currently holds — the journal
it already keeps is enough — and have `scripts/process_gate.py` treat a file listed
there as held rather than unreviewed, naming it as such in the output rather than
staying silent. Both halves matter: a gate that silently ignores a path is worse
than one that blocks on it.

### Seven more unbounded `sys.stdin.read()` calls, same defect as the gate's

Raised 2026-11-01 in Pass 2 of `hook-answers-without-its-payload`, by sweeping the
data rather than the directory. Recounted 2026-11-09 (the four in `agentsmith/cli.py`
are gone, and two more arrived in the hook) and line numbers refreshed 2026-12-15
against `origin/main` (`f9726d4`):

| file | lines |
|---|---|
| `scripts/rules_port.py` | 211 |
| `scripts/security_port.py` | 237 |
| `scripts/evals_port.py` | 370 |
| `.githooks/process-gate` | 221, 409, 512, 561 (inline `python3 -`) |

Each waits for an EOF its caller may never send. The three ports are contract
endpoints the launcher invokes with a pipe it closes, so none is known to hang
today. That is a statement about the callers in this repository, not about the
code, which is exactly the reasoning this slice had to retract for the gate's two
`--decision` paths.

**Why it is not fixed here:** `_payload_text` lives in `scripts/process_gate.py`,
and the gate deliberately does not import its own modules. Sharing it means
putting it in `scripts/_shared.py` (or beside it) and having three modules plus four
inline hook scripts take it from there — a different change from bounding the
gate's own read, with its own tests per caller. Doing it inside this slice would
have meant five more gated files under a design written for one.

**Fix:** move the helper to a shared module, point all seven at it, and give each
caller the held-open-pipe test the gate now has.

### "caught" does not say which test caught it

Raised 2026-11-01 while cataloguing the mutants for `kg_drift_gate`, `gate_steps`
and the three `agentsmith/cli.py` additions (`curated-mutations-for-todays-gates`).

`scripts/mutation_check.py` prints `caught` when **any** test in the suite fails.
A mutation that breaks the file outright — a bad parse, a missing import — reads
identically to one caught by the test that asserts the property, so a catalogue
entry can look like evidence while proving only that the file still has to
compile. It matters most for a multi-statement entry, which is the kind most
likely to break something unrelated.

For the 11 entries added on 2026-11-01 this was closed by hand: each was applied
on its own and the failing test names read off, and each failed the test named in
its own entry with the rest of the suite still passing. That check is not
re-runnable, which is the same shape of gap the 11 entries themselves closed.

**Fix:** record the expected failing test per `Mutation` (optional field) and have
the runner report `caught by an unexpected test` as its own verdict, distinct
from `caught` and from `survived`. Small and additive; the runner already parses
pytest's output.

### `MINUTES` is measured in CI and goes stale silently

**Folded into `build-loop-cost` C4 (owner, 2026-12-28).** Weights become measured seconds in
`scripts/mutation_seconds.json`, refreshed from the weekly full run; an unmeasured suite weighs its mutation count ×
the median seconds per mutation. Measured on #175: 10 of 41 suites missing, `hook_payload` 348–434 s at a 60 s
weight, shard 3 at 1410 s against 921–1077.
Since 2026-12-30 a suite above a shard's share is dealt in pieces (`split-heavy-suites`); C4 weighs those pieces.

Raised 2026-11-01, same slice. `scripts/mutation_check.py::MINUTES` holds per-suite
CI durations measured once, on Self-Test run 38470842052 (2026-10-14), and a suite
missing from it weighs one minute. `vendoring_retired` has since grown from 9
mutations to 12 — three of them full tenant scaffolds — while its entry still says
0.7, and `kg_drift_gate`, `gate_steps`, `knowledge_graph` and `scratch_build` are
absent. A local measurement cannot be mixed into a CI-measured table honestly, so
nothing was changed here.

Costs shard balance only, never a result — the module's own comment says so, and it
is right. **Fix:** refresh the whole table from one weekly full run rather than
patching single rows, and note the run id beside it as the current comment does.


**Evals credibility:**

### Rubric versions: shipped

A score records the rubric that produced it (`criteria_digest`, `f9b7e20`, `docs/DESIGN.md`), and a scorecard mixing digests fails.

**Related gaps from the same critique, deliberately NOT scheduled** — recorded so
the boundary is explicit rather than accidental: no confidence interval per score
(variance informs where a bar sits, but is not reported per run); no coverage or
decay measurement of the golden set against production traffic; case selection is
failure-driven rather than uncertainty-driven (no active learning); no linkage
from eval scores to business outcomes. The first is cheap and worth doing; the
last needs holdouts and traffic volume this project does not have.

**Open — over-quota contract run emits duplicate warnings (found 2026-10-07, KYC).** (The judge calibration-mismatch
half of this item closed in 4.1.1 A4 `#149` `87f15ba` and is in `docs/PRODUCT_ARCHIVE.md`.) An over-quota contract run
still raises two warnings: the launcher's and `run-evals.py`'s own annotation fired inside the provider — one verdict
should speak once.

**Open — evals-port suites for live latency and shadow comparison (found 2026-10-13, C9).**
`eval-ttft-live.yml` and `shadow-eval.yml` left the templates in 3.0.0: they ran `verify_ttft.py` and
`shadow-eval.py` by path and had no port. Tenant B ran the TTFT one (opt-in). Fix: `ttft` and `shadow` suites
in the evals contract, so a tenant asks for them like the others.

**Open — human feedback into a tenant's own evaluation data (found 2026-10-11, C8).**
`sync-ui-feedback.py` promoted negative Phoenix annotations into the golden dataset from tenant CD
and opened a PR with them; C8 retired it from CD (it was not an Ops record, and wrote cases without
the `actual_output` the evals contract requires). It stays the first half of `agentsmith evals` on a
developer's machine. Fix: a feedback feed the tenant pulls — from its portal or its trace store — into
cases the evals contract can grade, as an evals-data feature.

**`sync` and declarations a tenant edited.** Found on every tenant move. `sync` leaves a hand-edited `providers.json` at its
old setup pin and `^N` range, and a gates workflow a tenant wrote; `ownership()` and the rules check disagree on whose
`.cursorrules` is; hooks a tenant already holds uncommitted stay out of its commit list. Fix: a file the declared provider
renders is the provider's for `sync`, and it names what it left and why.
**Part fixed 2027-01-02** (`tenant-upgrade`, slice 1): `sync` moves the pin and range of an edited `providers.json` in place,
and the gates workflow names no release. Open, all in `.agent-rfc/designs/tenant-upgrade.md`: prove the local action on the
scratch tenants before slice 2 starts; slice 2, `agentsmith upgrade`, which also converts the older workflows (`PVT-1`)
and moves the release an ungoverned repository names under `actions`;
slice 3, the library's pin and `framework.version`.

**`agentsmith mode off` and the bypass policy have nothing left to mute** (found 2026-10-13). `mode off` records a state only
`status` and `check` read, and `DISABLE_AI_STACK` is read by nothing. Gap 4 gives it a meaning, or retire it.

**Open — `tenant init` offering the rule files' `.gitignore` in a public repository (found 2026-10-13, C9).**
The machine-wide `post-checkout` asked, for a repository it judged public, whether to gitignore the rule
files (system-prompt content). It retired in 3.0.0 and `tenant init` does not ask. Fix: a non-interactive
flag (`--public`) that writes the block, and a line in the plan when the remote looks public.

**Open — a signed bundle of the provider and the org policy (found 2026-10-13, C9).**
The Enterprise Pack's signed hook bundle retired with the machine-wide hooks. IT now distributes
`install-ai-stack.sh` and the policy by its own means. Fix: a signed, versioned bundle of both, verified
before install, as the hook bundle was.

**Smaller, each with its trigger:**

| Item | Trigger |
|---|---|
| A clone made before 3.0.0 keeps the machine hooks in `.git/hooks`; where it never adopted the gates, `post-commit` still tags and pushes. The CHANGELOG says how to remove them | A report of an unexpected tag; then `agentsmith doctor --fix` |
| husky's `prepare` points `core.hooksPath` back at `.husky`, disarming the gates; `tenant adopt` warns | The first adopted repository using husky |
| Portal: Ops answers 404 for an app outside a user's grants, Dev shows two screens. Align them | The next change to an Ops page |
| A pointer by heading name dies when the heading is renamed, and nothing reads it | The next dead pointer |
| `tenant.yaml` is outside the IDE-config gitignore block; it may hold real endpoint URLs | A public tenant carrying them |
| Rule files are gitignored here, so a clone's copies go stale when `agent-rules.yaml` changes | Agents in this repository read stale rules again |
| `mutation_check.py --list` runs the journal recovery, so listing suites during a live run restores the file under mutation, and that mutant can read as a false survivor (hit 2026-11-03). The journal should name its owner's pid, and `--list` should not recover | Do with the next change to the runner |
| Two agents in one checkout: a lock. It recurred 2026-10-17, and the mutation journal makes it small | Owner request, or the next collision |
| KYC Sentinel moves to `records: single` | KYC's next governance change |
| Self-Test's security job installs `requirements.txt` ranges, not the lock, through a tenant-facing action | A harness run that differs by dependency version |
| The framework environment assumes a POSIX venv layout; there is no Windows runner | The first native Windows install |
| npm and pnpm only; pip and uv only. Yarn and bun fail by name, Poetry and Pipenv get a warning | A tenant on one; add a scratch app first |
| `AGENT_SHARED_RFC_DIR`: specified once, never built, and now documented as such. Sharing stays within one organisation | A team asks for RFCs across repositories |
| `agentsmith/mcp_pin.py::_fetch_http` sends the MCP config's `headers`, which can carry `Authorization`, with no transport rule. Loopback http MCP servers are common, so it needs a rule keyed on whether the headers carry a credential | The first MCP server configured with an `Authorization` header over http |
| `agentsmith/llm_gateway.py::_report_run_status`'s deprecated shared-token route drops run status silently when `outbound_allowed` refuses the portal (outside the declared boundary); the scheme refusal next to it is said | The next change to `_report_run_status` |
| `docker-compose.auth.yml` publishes the Phoenix auth sidecar (`${PHOENIX_AUTH_PORT:-6007}:80`) on all interfaces, so basic-auth credentials can cross the LAN in clear text when the TLS front in `docs/team-observability.md` › TLS / HTTPS is skipped. Binding it to `127.0.0.1` behind a host TLS front is a compose behaviour change that needs its own decision | The next change to `docker-compose.auth.yml`, or a team server deployed without §3 |
| `agentsmith/machine/ops.py::_shared` imports `scripts/_shared.py` from `~/.agent-framework` before `AGENTSMITH_DIR`, and `sys.modules` keeps that copy, so in one process a later `import _shared` gets the machine install's copy, which may be stale, whatever `sys.path` says. The `sys.path` fix (`cli.framework_scripts_on_path`) does not reach the module cache | A test or command that reaches `required_ollama_models` / `judge_model` before something imports `_shared`, or any change to `_shared`'s lookup order |
| `scripts/gate_tracing.py::ship` sends gate spans with no `OTEL_EXPORTER_OTLP_HEADERS`, so behind the Phoenix auth sidecar (`docs/team-observability.md` › Update developer endpoints) they are refused with 401 and stay spooled; session start says so. Sending the header needs a parser for the OTLP header format and the no-redirect opener (`compliance.NoRedirect`), since a credential would then ride on the request | A team server behind the auth sidecar that wants gate spans, or the next change to `ship` |
| `agentsmith/machine/ops.py::_http_ok` health-checks `AGENT_PHOENIX_ENDPOINT` with a bare GET: a URL carrying userinfo raises `InvalidURL` in urllib, and an auth-sidecar URL answers 401, so `agentsmith check` reports a running team Phoenix as offline | The first team install whose `agentsmith check` reports its Phoenix offline |
| `compliance.is_web_url` accepts an address whose credential cannot be separated from it (`https://ops:123/pw@host`: urlparse reads host `ops`, port 123, and the password goes as the request path). `display_url` already masks it, and the docs no longer put a credential in an address. Refusing an `@` after the netloc in both copies would make the rule agree with the display — an owner call, since it changes what the rule accepts | The owner decides the rule should refuse it, or an operator reports a request sent to a host named like a user |
| `calibrate_judge.py` recommends `golden: 1.00` when the judge gives every passing case 1.00 (no variance, so its two-standard-error margin is 0), and one 0.50 in a real suite then fails it. Seen with `phi4-mini:3.8b` on 2026-12-30: calibrated at 1.00, while a correct application's 12 golden cases average 0.958 | The next change to `summarise`, or a tenant that declares a bar of 1.00 |
| A groundedness specialist's speed on a CPU-only CI runner is unmeasured (`per-suite-judges`). Granite Guardian takes minutes a call on an 8 GB Mac's GPU, so CI may need HalluGuard with `think: false` | The first tenant that runs its hallucination suite on a local judge in CI |
| `scripts/send_dev_record.py` now imports `_shared` from `scripts/`, so anything that loads it by file path from elsewhere must add `scripts/` to `sys.path` (the egress test already does) | The next caller that loads it by path rather than running it |

**Known gaps from the 1.1.0 review:**

- **`SEC-TOOL-001` verifies the mechanism, not your allowlist.** Its runner
  smoke-tests `ToolRegistry` deny-by-default against the shipped *template*,
  so a tenant's green SEC-TOOL-001 says the enforcement works — not that the
  tenant's own `tool_allowlist.yaml` is sane. **Trigger:** an auditor reads the
  evidence pack as a statement about the tenant's tools.
- **A tenant that removes its controls removes the gate with them.** Both
  detection gates are conditional on the control existing: the fairness parity
  floor applies only `if min_parity is not None`, and the hallucination
  detection-miss floor only `if hallucination_miss is not None`. Delete the
  `pair_id`s from a fairness fixture, or the planted case from a hallucination
  one, and the suite still passes on `avg_score` alone having measured no bias
  and no detection. Both report the absence honestly — "NOT MEASURED", "no
  positive control in this suite" — so this is a reporting-is-right,
  gate-is-silent split, not a false green.

  The framework's own fixtures are guarded by tests (`test_fairness_evals.py`
  asserts pairs exist, `test_hallucination_evals.py` asserts a positive control
  does), so this is reachable only through a tenant override. Left alone
  deliberately: making it hard-fail would red-build every tenant whose fixture
  predates the control, which is a release decision, not a fix.
  **Trigger:** a tenant's fairness or hallucination gate is green and someone
  asks what it measured. Found in the 2026-08-24 review pass.


---

## Later: confirmed gaps, each waiting on its trigger

### Traceability from requirement to operation — proposed, awaiting the owner (2026-11-13)

The owner's intent: the knowledge graph should give the traceability matrix from requirements to design, build, test
and operate, for AgentSmith and every tenant, with the tenant's viewer in the Ops Portal to find defects in production.
The proposal is `.agent-rfc/designs/traceability-graph.md` (status `proposed`): a separate trace document per commit
(`contract/trace/v1`) with the code graph as one layer, requirement ids, links typed as observed, declared, derived or
inferred, and a matrix, defect trace and graph view in the portal. Phase 0, report only, is on `main` for 4.1.0
(`scripts/trace_graph.py`); four more phases, each its own design once the owner approves.
Trigger: the owner's decisions D1–D7 in that design.

### `PVT-1` What the private provider leaves to the owner (2026-12-28)

`private-provider` moved every tenant onto `bobbyaqlaar/AgentSmithPvt`, checked out with `AGENTSMITH_READ_TOKEN`. Open:

- **The secret, per tenant.** The scratch tenants hold no `AGENTSMITH_READ_TOKEN` (KYC Sentinel does), so their runs
  fail at the provider checkout until it is set (`docs/scratch-tenants.md`, setup step 3). An owner action.
- **`tenant init`'s CI/CD workflows already in tenants** (`ci-<stack>.yml`, `cd-*.yml`, the eval workflows) still name
  `bobbyaqlaar/AgentSmith/.github/actions/…`: `sync` refreshes only the gates and sync workflows. Re-render them by
  hand, or wait for `agentsmith upgrade` (`tenant-upgrade`, slice 2). Trigger: the first real tenant on a `tenant init` scaffold syncing to the next release.
- **The public face.** `NOTICE`, the portal's AGPL source offer (`portal/lib/legal.ts`), the widget's licence header,
  `pyproject.toml`'s `Homepage` and `.github/ISSUE_TEMPLATE/config.yml`'s security link still name the public
  repository, which will hold no code. The owner's (and counsel's) call.

### `PVT-2` Where the provider can still be in a tenant's workspace (2026-12-30)

`provider-outside-workspace` moves the provider's checkout out of the workspace in `setup-agentsmith`. Open:

- **A job with another provider's setup and AgentSmith's other actions** (the CD templates of a tenant whose declared
  gate provider is not AgentSmith): the move does not run, so the checkout stays in the image build's context. Trigger:
  the first tenant declaring another gate provider.
- **The TS scratch apps exceed the code-health budget** (`src/App.tsx`, one 110-line function; the limit is 60). It
  warns today and turns both TS scratch tenants red when 4.2.0 makes the check fail. Trigger: that change (B7).

### `LOOP-1` The mutation job installs packages outside the lock (2026-12-28)

`.github/workflows/self-test.yml`'s mutation step installs `requirements.lock` with `--require-hashes`, then runs
`pip install pytest pytest-asyncio pydantic pyyaml httpx tenacity tiktoken` unpinned. An already-satisfied package is
not upgraded, so today it changes nothing; a package the lock drops would arrive at whatever version is newest. Found
while verifying OD3 of `build-loop-cost`. Trigger: C4 of that design, which edits the same step.

### `LOOP-2` One suite sets the floor of a full mutation run (2026-12-28)

`security_contract` took 845–1345 s on its own (runs 52152908414, 52028410747), more than a quarter of the whole
catalogue's seconds on `main`, so no balancing brings a full run's wall time under it. Splitting a suite's mutations
across shards (the baseline then runs once per shard) would. Trigger: the weekly full run's wall time mattering, after
C4 and C5 of `build-loop-cost` land.

### `GATE-D1` An active design the gate counts as incomplete (2026-12-28)

`.agent-rfc/designs/compliance-readiness.md` is `status: active` and has no `## Invariants` section, so with
`invariants: enforce` the gate reports it incomplete and it unlocks no edit in its scope. Either add the section or
set it `done`. Trigger: the next change in its scope, or the owner's word that it is finished.

### `BP-1` Nothing re-reads that `main` requires its checks (2026-12-04)

`main`'s branch protection names the eleven contexts Self-Test must report, four of them the mutation shards
(`.agent-rfc/designs/mutation-shards-required.md`, P13). A person read that setting back on 2026-12-03; nothing reads
it again. The workflow's names are pinned by `scripts/test/test_required_check_name.py`, but if a name is dropped from
the setting, CI does not notice, and a red check of that name no longer blocks a merge. Before #125 the Python job
also enforced "every shard passed" inside the file; now the setting alone does. Two shapes, the owner's choice: a
scheduled job with an `Administration: read` token that compares the protection's contexts with the rendered job
names, with a missing token reported as a named skip; or a line in the release checklist to read the setting back.
Trigger: the owner's choice of shape.

### `INV-B2` Review nits left by PR #172's Opus review (2026-12-22)

The independent review of invariants B2 (`.git/agentsmith/review-pr172.md`) found two should-fix defects, a crash
and a duplicate message; all four are fixed in #172 (review record, Pass 53). These stay open:
- **N1 — `test_id_resolves` matches loosely.** The class in `file::Class::method` is ignored; a `def` in a docstring
  or comment counts; any function counts, test or not. It misses a class-only id, a parametrize id containing `::`
  and TypeScript titles in single quotes or backticks (six portal tests use backticks). Trigger: A2's claims, which
  reuse the resolver.
- **N2 — a symlink can take an `Oracle:` id outside the repository on the stop route** (the working-tree reader
  follows it; git's does not), so stop and commit can disagree. Fix: resolve the path and refuse one outside the root.
- **N4 — two refusals name the wrong thing.** A part indented four spaces or with a tab is skipped and reported as
  missing, not as mistyped; an `Oracle:` written as a bullet list is refused although `_field` reads lists.
- **N6 — the mode can be lowered too easily.** `""`, `false`, `0` and `null` read as `off` with no config problem,
  and until A5 any reviewed commit can lower `enforce` to `off`; `docs/process-gates.md` does not say so.
- **P1 — per-commit fields still read from the first sign-off.** `Gates run` and `Tests added` change per commit as
  `Mutation-checked` does, but are read from the first sign-off, by the design's choice. Trigger: the owner's call.

### `INV-A6` Left by invariants A6, the graph built from nothing (2026-12-24)

- **A machine install older than A6 fails one test locally.** `tenant init` maps a scaffold with the installed
  framework (`~/.agent-framework`), so where that predates A6 the scaffold's graph still carries `created_at`, and
  `scripts/test/test_vendoring_retired.py::test_kg_check_fails_a_stale_graph_and_passes_once_regenerated` fails its
  first check against this checkout's `kg check`. CI has no older install, so it is local only; `AGENTSMITH_DIR=<checkout>`
  or re-running `install-ai-stack.sh` clears it. Trigger: the next time a slice changes what the mapper writes.
- **`_git_tracked_files` splits `git ls-files` on whitespace** (`scripts/verify_system.py`), so a tracked path holding
  a space is never in the compared set, and its node is not checked. Fix: `ls-files -z`, as `map_codebase._mapped` does.
- **The generated rebuild test takes about 14 s** (ten seeds of twelve steps, two `git` calls per build). A1's
  `pytest-xdist` spreads it across workers.

### `PIN-1` Installs outside the locks that predate 4.1.0 (2026-12-07)

The 4.1.0 release review (Passes 10 and 11 of `.agent-rfc/reviews/release-4-1-0.md`) moved the manual's "production
runtime extras", the developer pipeline's errors and `verify_system.py`'s hints onto the hashed locks. These installs
of the same kind are older than 4.1.0 (each is in `v4.0.1`) and were left, on the owner's call (2026-12-07), out of the
release:

- **CI steps with unpinned tools:** `.github/workflows/eval-security.yml:37` (pytest, pytest-asyncio, pyyaml, pydantic,
  jsonschema); `.github/workflows/self-test.yml:93` (after the hashed install, so a no-op when the lock already holds
  them) and `:205` (pytest, pyyaml); `pip install --upgrade pip` in `.github/actions/install-python-deps/action.yml:21`;
  and the tenant template `workflow-templates/ci-python-fastapi.yml:63` (pytest, pytest-asyncio, pytest-cov, httpx),
  which a tenant's CI copies.
- **A floor with no ceiling:** `scripts/local_knowledge_graph.py:68`, `pip install 'networkx>=3.0'`.

Considered and left: the runtime's hints that name a bounded range (`agentsmith/otlp.py:157`,
`agentsmith/embeddings.py:139`, `docs/rag-memory.md:40`), the form a library's user installs; and the pinned `uv` in
`.github/actions/install-python-deps/action.yml`. A tenant's runtime is installed as `agentsmith-runtime`, so its
messages would name an extra (`temporal`: `temporalio>=1.5,<2.0`, held to the lock's range by
`scripts/test/test_requirement_ranges.py`); the checkout's own instructions and CI would name `requirements.lock`.
**Fix:** those wordings, and a test that finds a `pip install` of a package with no bounded range, or a CI step outside
the lock, across `*.py`, `*.md`, `*.sh` and `*.yml`. **Trigger:** the next change to any file listed here.
**Status (2026-12-13):** partial — Phase A item A2b (PR #147 `880a1a4`, `.agent-rfc/designs/documented-minimums-and-temporalio-pin.md`)
replaced all eleven bare `pip install temporalio` wordings with `agentsmith-runtime[temporal]` / hashed
`requirements.lock` and added the repo-wide test in `scripts/test/test_requirement_ranges.py` (zero bare
`temporalio`; remaining CI steps and `networkx>=3.0` held on a shrinking baseline).

### `IMG-1` Floating container tags in the stack and the on-prem template (2026-12-12)

A2a pinned the images it added or moved: `ollama/ollama` and `temporalio/temporal` by digest in `docker-compose.yml`,
and the Envoy overlay to the exact `v1.31.10` (the air-gapped bundle pulls it at its digest). Still floating:
`postgres:16-alpine` (`docker-compose.yml`), `caddy:2-alpine` (`docker-compose.auth.yml`), `traefik:v3.1` and
`pgvector/pgvector:pg16` (the on-prem overlays and `bundle-airgapped.sh`), `pgvector/pgvector:pg16` and `postgres:16`
in the Helm values, and `node:22-alpine` in `portal/Dockerfile`. `scripts/test/test_fresh_install.py` holds the stack's
list (`FLOATING`, which only shrinks). On-prem images are pinned by exact tag in Compose and by digest in the bundle,
because `docker load` on Docker's classic image store keeps a tag but not a digest. **Fix:** pin each, and extend the
test to the on-prem overlays and the Helm values; run the opt-in `ollama` service as a user of its own (its image runs
as root, and its model volume is created root-owned). **Trigger:** the next change to any of those images, or before the
on-prem template is offered to a customer.

### Compliance gap status boards (pointers, not copies)

Live status for the two compliance tracks is maintained in one place each — do
**not** duplicate their tables here:

- **UAE Regulatory:** [`docs/uae-regulatory.md`](uae-regulatory.md) +
  [`docs/iso-42001-control-map.md`](iso-42001-control-map.md). Still
  open there: live verification against a *named* UAE sovereign API (beyond the
  verified Ollama Falcon 3 pattern), and org-level certification work (never
  framework-owned).
  **Trigger:** a bid requires live sovereign-endpoint verification, or an
  auditor demands a licensed clause-ID matrix beyond the thematic pack.
- **Government readiness (DESC ISR, OWASP LLM 2025, NIST, ISO/IEC 42001, UAE instruments):**
  the programme is `.agent-rfc/designs/compliance-readiness.md`. The opt-in `dubai-gov` profile is built (`.agent-rfc/designs/compliance-build.md`).
  Backlog gaps 5 (in part) and 14 above are closed on the profile only; gaps 3 and 4 are closed off-profile too in 4.1.1 (A5, `#150`).
  **Owner's to close:** AgentSmith's own declaration and signatures, the Dubai AI Security Policy, a licensed ISO/IEC 42001, counsel and a penetration test.
  **In-border judge model.** Eval suites on the profile fail until they are judged, so a passing eval run needs datasets and a judge model inside the boundary. The scratch tenant asserts the refusal instead (`.github/scratch-tenants/expect-ungraded.sh`); a passing run is unproven.
  **Trigger:** the owner directs each phase, or provides an in-border judge endpoint.
- **Enterprise Delivery Model:**
  [`docs/delivery-model.md`](delivery-model.md). v1 soft pack shipped.
  Still open: hard-fail enterprise mode; auto-inject `delivery.*` defaults from
  `agentsmith tenant init`; a CD step uploading the evidence pack as a release artifact.
  **Trigger:** an org wants promote blocked when a platform isn't approved.

### The portal's unresolved-issues view has no sender

`.agent-history.log` MAJOR/CRITICAL entries reach the portal only through `/api/sync/history`, which is deprecated and
which nothing AgentSmith ships calls since `scripts/sync-portal-history.py` was retired. A new app's unresolved-issues
view stays empty. **Fix:** a `history` message on the Ops contract, sent with the app's Ops token. **Trigger:** the first
app that wants its agents' MAJOR/CRITICAL entries in the portal, or Stage 2's HITL round trip. Found by
`repo-review-and-archive`.

### Tool Orchestration — provider function-calling wire-up

**Shipped:** `agentsmith/tool_registry.py` (`@tool` + YAML allowlist,
`SEC-TOOL-001`, tenant-attributed spans). MCP stays **bring-your-own**.

**Remaining gap:** `llm_gateway.complete()` still does not emit provider
function-calling request fields — the registry is allowlist/schema extraction,
not a tool-choice runtime.

**Trigger:** a tenant needs the LLM to choose among tools dynamically inside
the gateway request, not only fixed activity sequences.

### Perception & Input Parsing — prompt templating

**Shipped:** `agentsmith/structured_output.py` (`parse_llm_json`,
`SEC-OUTPUT-001`).

**Remaining gap:** no reusable prompt-template engine; prompts are inline
f-strings (KYC Sentinel has four such prompts across its agents).

**Trigger:** 2+ real call sites sharing the same prompt structure.

**Fix sketch:** `agentsmith/prompt_templates.py` — a minimal Jinja2 or
`string.Template` wrapper.

### Memory / RAG — remaining extensions (v1 shipped)

Shipped: `conversation_memory.py`, `embeddings.py`, `vector_store.py`
(memory / pgvector). See [`docs/rag-memory.md`](rag-memory.md).

**Remaining:** summarization eviction; auto-RAG in the gateway; ingest/chunk
CLI; a live pgvector CI job (the extension is often absent in bare Postgres).

**Trigger:** a tenant needs summarization or gateway-native retrieve.

### HITL self-correction — remaining extensions (v1 shipped)

**Remaining:** tenant-specific policies for which error classes opt in.
Multi-turn planner/tool-choice correction stays out of scope.

### Eval suites — remaining extensions (v1 shipped)

- **Hallucination:** expand golden cases beyond seed pairs; a human review UI
  for flagged cases.
- **Fairness:** domain-specific sets beyond seed pairs; statistical
  disparate-impact metrics beyond judge + pair parity.
- **TTFT:** portal chat UI streaming; TTFT on the non-stream path (not
  measurable without a fake first token). Not wired into KYC Sentinel's CI —
  it needs a live streaming provider.

### Input guardrail — remaining extensions (v1 shipped)

**Remaining:** tenant-specific PII vocabularies beyond the default patterns
(Emirates ID, email, phone, Luhn cards). Content moderation (toxicity) stays
out of framework scope — tenants declare a `moderation.hook`.

---

**Settled design decisions (do not re-open without a concrete reason):**
- MCP integration stays tenant-owned (BYO): the framework ships no MCP client or server. Rationale in
  docs/DESIGN.md › Architecture by Layer. **Governing a repository's MCP declarations is a different thing,
  and shipped in 4.1.1 (gap 3, A5 `#150`).**
- LLM self-correction is a separate opt-in method
  (`run_with_self_correction`), never inserted in front of the human DLQ path.
- The default model registry is local-only. Cloud tiers are a deliberate
  per-tenant opt-in, not something a budget breach can reach.

---

## Appendix — Lessons (do not repeat)

Operational lessons distilled from past phases; full incident context in
`docs/PRODUCT_ARCHIVE.md` and `CHANGELOG.md`.

- **Review the branch, not the diff — and run the CI job list before pushing.**
  On 2026-08-24 three review passes over `scripts/` reported clean, and the push
  found `main` had been red for three commits: the portal could not build
  (`node:crypto` reached the Edge bundle via `middleware → authz → constantTime`),
  `SEC-RBAC-001` failed on a missing loader, and docs/DESIGN.md was missing
  `agentsmith/security_paths.py`. None were in the reviewed diff; all three were in
  what the branch was about to ship.

  Two habits would have caught all of them, and both are cheap:

  1. **Scope the review by what CI checks, not by what you edited.**
     `.github/workflows/self-test.yml` is the repo's definitive statement of
     "done". Every one of the three failures is a job in it, and all three
     reproduce locally in about ninety seconds. Read it as a checklist BEFORE
     pushing, not as a debugging aid after.
  2. **When a fix lands at "both" call sites, grep for the third.** The archive
     entry recording the loader fix said it was "now on both scripts" — one
     `git grep experimental-strip-types` printed twelve lines with the missed
     Python call site four lines below the fixed one. This is the same lesson as
     `return 2` for graceful skip, which is already in this list. It recurs
     because the fix always *looks* complete from inside the file you fixed.

  Note which pillar the miss maps to: pillar 15 (Ambiguous Signals) was applied
  hard and found real defects; pillar 2's five-step check — *what does this
  affect, are there downstream consumers* — covers four of the five misses and
  was not run at all. Working one pillar is not working the list.

  **A local run is only equivalent to CI if the git state matches.** The guard
  written for lesson 2 above passed locally and failed on the first push,
  because it swept `git ls-files` — and it was itself still untracked, so it
  never examined itself. Anything that derives its input from git sees a
  different repo before and after the commit. Sweeps should use
  `git ls-files --cached --others --exclude-standard`, which is the set that is
  about to be committed rather than the set already committed.

  Guards added rather than resolutions: `scripts/test/test_ts_runner_invocations.py`
  fails when any invocation of `node --experimental-strip-types` omits the
  loader, and `portal/test/edgeSafety.test.ts` fails when anything reachable
  from `proxy.ts` imports a Node-only builtin — that one is only visible to
  `next build`, since `tsc --noEmit` and `npm test` both pass on it.

- **A verification step must not regenerate the thing it verifies.**
  `verify_system.py --check-kg` called `map_codebase.run_map()` and then
  asserted the graph was non-empty and held known nodes — every assertion about
  the file it had just written, so it could only fail if the mapper broke. The
  committed graph was 703 lines stale with the gate green throughout.

  Two things fell out of fixing it, both worth keeping:
  - **Compare shape, not bytes.** `actions/checkout` stamps working-tree mtimes
    at checkout time, and the mapper walks the FILESYSTEM, so a committed graph
    also carries build output (`portal/next-env.d.ts`) and Guardrail nodes with
    ABSOLUTE paths. Comparing all of it red-built every CI run, which is worse
    than the weak gate — a gate that always fails gets deleted. Compare only
    git-tracked, reproducible content.
  - **An incremental cache cannot repair what it never re-reads.** `run_map`
    skips files whose stored mtime matches, so a graph wrong for any reason
    other than a file edit — a hand edit, a bad merge, a truncated write —
    survives every subsequent run. A corrupted graph reached a public repo this
    way. `run_map(force=True)` / `map_codebase.py --force` exists now, and any
    caller that VERIFIES the graph forces; the post-commit hook keeps the fast
    path.

- **A test double must never be more capable than the real thing.** KYC
  Sentinel's original fake gateway aliased `complete_stream` to `complete`,
  hiding a production crash on the analyst's own route. `agentsmith/testing.py`'s
  shipped double now refuses to stream what the real gateway can't.
- **A guard assertion inside the `try` it guards is not a guard.** Two F-scenario
  drivers raised `AssertionError` inside a block caught by
  `except Exception`, so they reported their control proven while it was
  broken — through CI and a Cloud Run smoke job.
- **Config that is read from two places will disagree.** There were four
  copies of "which model is the architect tier", a judge id in a constant
  *and* in models.yaml, and a security pack that was a byte-copy of its own
  template. Every one had drifted. Read from one source; guard it with a test.
- **cwd-relative vs install-relative is a real distinction.** The security
  harness resolved the tenant pack from its install location, so every tenant
  graded the framework's pack. Two roots that coincide during self-test hide
  this completely.
- **"Skip gracefully" means exit 0.** `return 2` from `run_scorecard()` still
  failed the CI step, so every fresh tenant went red for not yet having a
  golden dataset. This lesson was recorded here and applied to only one of two
  call sites for months.
- **A CI callee must ship with its caller.** `ci-python-fastapi.yml`
  referenced `eval-security.yml`, which `ai-tenant-init` never copied — GitHub
  rejects the whole workflow as invalid, not just the missing job.
- **GitHub Actions rejects YAML anchors.** They parse fine locally and fail on
  the runner.
- **Groq 429 retry needs FULL JITTER** — `(2**attempt)*5 + random.uniform(0, 3)`.
  A bare `2**n * 5` gives concurrent CI jobs identical waits. Baked into
  `scripts/cost_router.py`.
- **Cloud SQL from Cloud Run** — use the Auth Proxy
  (`--add-cloudsql-instances`, Unix-socket `DATABASE_URL`), never
  `sslmode=no-verify`; grant the Compute SA `roles/cloudsql.client` and
  `roles/secretmanager.secretAccessor` per secret.
- **New GCP projects grant the default compute SA nothing.** Cloud Run
  `--source` deploys use it via Cloud Build; it needs
  `roles/storage.objectViewer`, `roles/artifactregistry.writer`,
  `roles/logging.logWriter` before a first deploy will work.
- **WIF attribute condition is one expression** — adding a repo means updating
  `==` to `in [...]`, or the new repo gets
  `unauthorized_client: rejected by attribute condition`.
