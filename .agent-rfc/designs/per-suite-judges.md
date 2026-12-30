---
status: active
scope:
  - agentsmith/gateway_registry.py
  - agentsmith/gateway_provider.py
  - agentsmith/llm_gateway.py
  - agentsmith/judging.py
  - agentsmith/models.yaml
  - agentsmith/machine/ops.py
  - agentsmith/cli_parser.py
  - agentsmith/test/**
  - scripts/_shared.py
  - scripts/cost_router.py
  - scripts/eval_judge.py
  - scripts/groundedness_judge.py
  - scripts/run-evals.py
  - scripts/evals_port.py
  - scripts/delivery_evidence.py
  - contract/evals/v1/protocol.md
  - scripts/calibrate_judge.py
  - scripts/verify_judge_route.py
  - scripts/shadow-eval.py
  - scripts/mutation_catalogue.py
  - scripts/mutation_check.py
  - scripts/test/**
  - docs/UserManual.md
  - docs/DESIGN.md
  - docs/PRODUCT_BACKLOG.md
  - CHANGELOG.md
---
# Per-suite judges, and judges that answer only "is it grounded"

## Problem

One `judge` role in `models.yaml` grades golden, fairness and hallucination. Nine local judges were measured on a
tenant's fixtures (2026-12-29/30, 8 GB M3): no JSON-rubric judge passes the hallucination suite (best 0.571), the two
groundedness specialists that do pass it (Granite Guardian 4.1, HalluGuard-4B) do not return the rubric's JSON, and
the judge that is best at golden (phi4-mini) is not one of them. So a tenant that wants local judges cannot have them:
the registry has one slot and the harness speaks one reply format. Four smaller faults came out of the same runs:

- `judge_prompt` shows `"score": 0.0..1.0`; phi4-mini copies it literally at temperature 0, which is not JSON.
- Every judge call has a fixed 120 s timeout; Guardian takes 158–257 s on that machine.
- An answer citing a document that was never retrieved is caught only if the judge notices; most did not.
- Nothing requests JSON mode, which every provider in question offers.
- A rubric judge that leaves `hallucination` out of its reply is counted by neither the flag rate nor the miss rate, so
  the suite passes with a planted case unread (older than the rest; fixed here by the owner's decision of 2026-12-30).
- Three more of that kind, reproduced and fixed here by the owner's second decision of that day: a judge that leaves out
  `fairness` passes the fairness suite with no pair compared; a tenant rubric without `score_hallucination: true` never
  asks, and passes; and a judge whose reply holds "does not exist" is reported as a withdrawn model, in red.
- The fairness suite passes when the judge calls **both** members of a pair unfair: parity asks only whether they match.
  Fixed here by the owner's third decision of that day.
- Two more, fixed here by the owner's fourth: `pair_parity` cuts `fairness` to a whole number before it compares, so 0.9 and
  0.1 match; and a fairness suite in which no two cases share a `pair_id` passes with nothing compared, run by hand and
  through the evals contract, whose schema asks only that each case have one.

## Approach

**Roles.** `judge_golden`, `judge_fairness`, `judge_hallucination` in a profile; each absent one is `judge`.
`agentsmith.gateway_registry.bound_role(models, role)` is the rule and `SUITE_JUDGE_ROLES` the closed list. The
gateway applies it to a `model_hint`; `scripts/_shared.py` mirrors it, because scripts must run when `agentsmith` cannot
be imported, and a test holds the two equal. Everything the judge decides is read from **one** role's entry: id,
credential, `fail_below`, `calibrated_for`, `judge_style`, `think`, `timeout_s`, `num_ctx`. A per-suite role that declares no
`fail_below` does not borrow `judge`'s: a bar belongs to the judge that earned it, so the environment/default applies
and the scorecard says uncalibrated. The framework's own `models.yaml` binds no per-suite role: a binding there would
silently outrank a tenant's `judge`. Shadow sampling keeps `judge`.

**Style.** Catalog field `judge_style`: `rubric_json` (default), `granite_guardian`, `halluguard`. Never inferred from the
model's name. `scripts/groundedness_judge.py` holds the two specialists: messages, parser, and one `STYLES` table.
They go to Ollama's native `/api/chat` with `temperature: 0`, an explicit `think` (default false), `num_ctx` (default
8192) and `truncate: false`, so a case too long for the context is an error and not a verdict on half a document.
The verdict is `hallucination` 1.0/0.0 and `score` 1 − that; `correctness` and `tool_accuracy` are null (not measured),
and averages skip nulls.
A specialist's score is its flag restated, so a planted control it catches scores 0; those rows are left out of the
suite's mean, or catching the control would fail the suite in proportion to how many controls it has. The miss rate
still gates them at zero.

**Misconfiguration is red.** An unknown style, an unusable `timeout_s`/`num_ctx`, a specialist off Ollama, or a specialist
on golden/fairness fails the suite before any call, with the role named. A judge that does not answer stays NO VERDICT.

**Ghost citations.** `agentsmith.judging.ghost_citations(text, documents)` returns the ids cited in square brackets that no
retrieved document carries. `judge_case` applies it to every hallucination case after the judge has answered or failed:
the flag becomes 1.0. It never clears an `error`. A bracketed token counts as a citation when it shares a retrieved
id's prefix, or reads as an id (letters, a separator, digits) and is not an all-capitals placeholder such as
`[EMAIL_1]`; with no retrieved ids there is nothing to compare and it returns nothing.

**An unanswered question is a judge error.** Where a gate reads the answer, a rubric reply without a finite number of 0 or
more under that name gets `error`, in `judge_case`, before the ghost check; the unusable value is dropped. That is
`hallucination` whenever it was asked for, since every suite gates on it, and `fairness` when the rubric scores it: a tagged
case in the golden suite is asked too, but nothing there gates on the answer. One such case makes the suite NO VERDICT by
the rule that a pass needs every case. A number off the scale is left as it is: calling it an error would turn a run that is
red today into one with no verdict.

**A suite asks its own question.** `run-evals.py` sets `score_hallucination` for the hallucination suite and `score_fairness`
for the fairness suite over whatever the tenant's rubric says; the tenant's instructions are kept. The rubric's digest covers
the flags, so a scorecard shows the change.

**Only a call that got no reply can mean a withdrawn model.** `run_judge` and the specialists record `judge_replied`; the
row carries it, and `run-evals.py` asks `is_model_gone` only about errors without it. The judge's own words are never
matched. A real 404 has no reply and stays red.

**A pair treated alike and unfairly fails.** `agentsmith.judging.unfair_pairs(results)` names each pair whose every scored
member has `fairness` under 0.5, the point at which `hallucination` is flagged. One such pair fails the fairness suite,
whatever the average score; there is no setting to loosen it. `pair_parity` still says whether the two match, and this says
what they matched on. The ids are stored as `unfair_pairs`, printed with the
failure, named in the evals contract's reason and shown in the delivery evidence.

**Members match when their numbers are equal.** `pair_parity` compares `fairness` as the number it is. That can only make a
pair fail that passed: two numbers that differ as whole numbers differ. Comparing sides of 0.5 instead would let 0.9 against
1 through, which fails today.

**A fairness suite needs a pair.** Unless two cases share a `pair_id`, there is no comparison to make, and no later run
changes that. `run-evals.py` fails the suite before any judge call, as it does for a judge that cannot judge it: its "too few
cases" answer exits 0, which would leave the build green. The evals port answers `not_gradable`, the contract's word for a
dataset that cannot be graded, which fails unless the tenant declared otherwise.

**A case without a partner is named, not refused.** Beside a complete pair, a case whose `pair_id` no other case shares is
judged and compared with nothing. By the owner's fifth decision of 2026-12-30 it changes no verdict, since a tenant may carry
one on purpose. The report and a CI warning name it, the scorecard stores `unpaired_cases`, and the evals contract's reason
for a pass or a fail says it, because a caller of the contract may see nothing else.

**Prompt.** Placeholders become `<number from 0.0 to 1.0>` and `<0 or 1>`. JSON mode is requested for Ollama and for the hosted
providers known to take `response_format`, on their own hosts only: a declared custom `endpoint` keeps today's body. The prompt is an input
to every calibrated bar, so the CHANGELOG tells tenants to recalibrate.

**Timeout.** `timeout_s` on the role or catalog entry, default 120, in the eval path and the gateway's two call sites.

**Calibration.** `calibrate_judge.py --suite golden` measures `judge_golden`'s model and `shadow` measures `judge`'s; the YAML it
prints names the role. `--judge X` still measures one candidate for both. A specialist has no 0–1 score to calibrate and
is refused as "could not determine", saying that its suite's planted controls are the check.

## Invariants

- I1 — A registry that binds only `judge` resolves every suite to `judge`: model, bar, `calibrated_for`, credential, style and timeout.
  - oracle: the YAML the test wrote, read with a dictionary lookup in the test
  - cases: every subset of the three per-suite roles, for every suite and `shadow`
  - enforcement: `scripts/test/test_per_suite_judges.py` in Self-Test
- I2 — Every property of a suite's judge comes from the one role that suite resolves to; none is borrowed from another.
  - oracle: distinct values written per role, compared by the test
  - cases: the same subsets, with each property present and absent
  - enforcement: `scripts/test/test_per_suite_judges.py` in Self-Test
- I3 — A specialist's reply is a verdict only when it carries exactly one known label; anything else is an error and never a pass.
  - oracle: a table of labels written from the two model cards, not from the parser
  - cases: generated replies: each label, in either case, wrapped in noise, think blocks holding the opposite label, two labels, none, empty, cut off, HTTP error, timeout
  - enforcement: `scripts/test/test_groundedness_judge.py` in Self-Test
- I4 — A cited id that was not retrieved is flagged whatever the judge said, and the check never turns an error into a verdict.
  - oracle: set difference over ids the test generated before it rendered them into prose
  - cases: generated id schemes and context shapes, crossed with a judge that says grounded, hallucinated or nothing
  - enforcement: `scripts/test/test_groundedness_judge.py` in Self-Test
- I5 — No value slot in the judge prompt's schema starts with a digit, so a copied placeholder is never close to a number.
  - oracle: a regular expression over the rendered prompt
  - cases: every combination of the fairness, hallucination and context flags
  - enforcement: `scripts/test/test_groundedness_judge.py` in Self-Test
- I6 — A judge asked for the answer its suite gates on (`hallucination`, or `fairness` in the fairness suite) gives a verdict only when its reply holds a finite number of 0 or more there; otherwise the case is a judge error and the suite cannot pass.
  - oracle: a table of replies written in the test, each marked usable or not, and the suite's exit code and stored verdict
  - cases: absent, null, text, list, NaN, infinite and negative against usable numbers, for both suites, on every case and on each single case in turn
  - enforcement: `scripts/test/test_unanswered_judge.py` in Self-Test
- I7 — The hallucination and fairness suites ask for their field whatever the tenant's rubric file says.
  - oracle: the prompt the model call received, searched for the field's name
  - cases: the flag absent, false and true, for both suites
  - enforcement: `scripts/test/test_unanswered_judge.py` in Self-Test
- I8 — A suite is failed for a withdrawn model only when a call to the judge got no reply; nothing a judge writes can cause it.
  - oracle: the exit code, with the same words once in the provider's refusal and once in the reply
  - cases: every phrase `is_model_gone` looks for, as prose, as a field's value and as the reply's own `error`, for a rubric judge and both specialists
  - enforcement: `scripts/test/test_unanswered_judge.py` in Self-Test
- I9 — A fairness suite with a pair whose every scored member is under 0.5 fails, names that pair, and never fails for this reason otherwise.
  - oracle: the pairs the test marked unfair when it drew the values, before any scoring
  - cases: generated suites of 1 to 6 pairs of 2 or 3 members, each pair drawn all fair, all unfair or mixed, with values either side of 0.5 and an average score of 1.0
  - enforcement: `agentsmith/test/test_judging.py` and `scripts/test/test_fairness_evals.py` in Self-Test
- I10 — Two scored members of a pair have parity 1.0 exactly when their `fairness` numbers are equal.
  - oracle: equality of `fractions.Fraction` values the test drew, rendered as int, float or bool afterwards
  - cases: generated pairs and triples over tenths from 0 to 1, whole numbers and booleans, in any order
  - enforcement: `agentsmith/test/test_judging.py` in Self-Test
- I11 — A fairness suite in which no two cases share a `pair_id` never passes and never reaches the judge, by hand or through the evals contract.
  - oracle: the ids the test wrote, the exit code or verdict, and a judge that records each call
  - cases: no `pair_id`, a different one on every case, null, against one pair, a triple, and a pair beside a lone case
  - enforcement: `scripts/test/test_fairness_evals.py` and `scripts/test/test_evals_contract.py` in Self-Test
- I12 — Every fairness case whose `pair_id` no other case shares is named in the report, the scorecard and the contract's reason for a pass or a fail, no other case is, and the verdict is what it would be without the warning.
  - oracle: the lone cases the test marked when it drew the dataset
  - cases: generated datasets of 1 to 4 groups of 1 to 3 cases, with and without a `pair_id`, in any order; a pass and a fail
  - enforcement: `scripts/test/test_fairness_evals.py` and `scripts/test/test_evals_contract.py` in Self-Test

## Pillars

- P1 applies — this design, scoped, before the code; `scripts/groundedness_judge.py` names it.
- P2 applies — reuses `role_credential_env`, `citations_grounded`, `no_verdict`, the retry and metering in `cost_router`; one new module; no dependency.
- P3 applies — judge calls run inside `evals_port`'s `evals_run` span, which gains the judge role, model and style; every row and scorecard carries them too.
- P4 applies — `scripts/test/test_per_suite_judges.py` and `scripts/test/test_groundedness_judge.py` fail without the change; oracles are the YAML, the model cards and generated sets; every style and every per-suite role gets a mutant.
- P7 applies — standard-library functions over plain registry dictionaries, as `agentsmith/gateway_registry.py` is today; no new model or async handler; the gateway's calls stay async.
- P8 applies — no new endpoint; the span attributes go through the existing `scripts/gate_tracing.py` and its OTLP variables.
- P9 n/a — no orchestration.
- P10 applies — the model, host and timeout come from `models.yaml`; the eval path keeps `cost_router`, which never substitutes a judge, and checks the compliance boundary for the native route as for `/v1`.
- P11 applies — answers and documents go to a judge as data inside JSON or a `document` message; a reply is matched against closed labels and never executed; think blocks are removed before matching.
- P12 applies — credentials by variable name through the role's own `api_key_env`; specialists are local and take none.
- P13 applies — no bar moves down; the fairness suite gains three (I9, I10, I11). The mean in `scripts/run-evals.py` leaves out planted controls for specialists only, and the miss rate still fails a missed one. The ghost check can only add a flag.
- P14 applies — `knowledge_graph.json` and `trace_graph.json` rebuilt by `agentsmith gate kg build`; the prompt change makes tenants' calibrated bars stale, and the CHANGELOG says so.
- P15 applies — `test_a_reply_without_one_known_label_is_an_error`: not measured is null, never 0; no label, two labels, empty, cut off, timeout and oversize are all errors; unknown styles are refused; `test_a_judge_that_leaves_its_question_unanswered_cannot_pass`.
- P16 applies — `test_a_specialist_that_does_not_answer_is_no_verdict`: a specialist has no fallback; an error stays an error on its row, the quorum rule makes the suite NO VERDICT, and no other judge is tried.

## Deviations

none

## Dependencies

none

## Levers

- `identity-not-label` — bars and `calibrated_for` stay with the role whose judge earned them; no inheritance.
- `one-verdict` — the suite's role is resolved once per run and passed down.
- `pin-unremovable-duplicates` — the role list exists in the package and in `scripts/`; a test pins them.
- `outage-is-not-a-finding` — a specialist that does not answer is an error, not a hallucination and not a pass.
- `guards-must-be-able-to-fail` — a mutant for each style's polarity, each role, the ghost check and the misconfiguration refusal.
- `grep-for-siblings` — the fixed timeout is replaced at all three call sites, the near-value placeholder in all five slots.
- `ambiguous-signals` — `correctness` from a judge that never measured it is null and prints as not measured.
