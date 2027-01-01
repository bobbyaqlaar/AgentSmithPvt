# Review: per-suite-judges

Design: `.agent-rfc/designs/per-suite-judges.md`. A suite may have a judge role of its own; two groundedness
specialists can judge the hallucination suite; a cited document that was never retrieved is flagged without a judge;
the judge prompt no longer shows a value a model can copy; a role sets its own timeout.

Built to Group 12, "The build loop": narrow runs while building (the 13 judge-related test files, then the two new
ones), the mutation gate only for the suites that mutate a file this change edits, on disposable copies, and the
full suite through `scripts/ci_tree.py` after the last edit.

Existing tests changed: nine files, 22 lines each way, all of them stub signatures widened to take the new `cfg` and
`suite` arguments. Before the change to them, 35 tests failed and each failure was a `TypeError` from a stub, none an
assertion; no expected value moved.

## Pass 1 — findings: 6

By re-reading the whole diff against `docs/review-levers.md`, with a probe for each suspicion.

1. **A `judge_style` that is not a string crashed instead of being refused** (`untrusted-input-is-hostile`, P15).
   `judge_style: [halluguard]` reached a dictionary lookup and raised `TypeError: unhashable`. It is now compared as
   text and refused by name; the case is in `BAD` of `test_groundedness_judge.py`.
2. **A hallucination suite of planted cases alone failed without saying why** (`one-verdict`, `honest-assurance`). A
   specialist's planted cases are left out of the average, so with nothing else there was no average; the scorecard
   said "missed a bar" and named none. Failing is right, since such a suite never shows a grounded answer passing.
   `run-evals.py` and the evals port now say to add clean cases
   (`test_a_suite_of_controls_alone_fails_and_says_why`).
3. **A caught planted case was listed under "Failing cases", and marked below the bar** (`one-verdict`). When a
   specialist's suite failed for another reason, the cases it had got right were in the list of culprits. Both
   places now use the rows the average uses.
4. **The calibration hint dropped its warning when two roles got one bar each** (`grep-for-siblings`). "Keep any
   other suite's value" was printed by how many suites were measured, not by how many went to that role. Asserted in
   `test_calibration_measures_each_suites_judge_and_names_its_role`.
5. **Guardian at the default `num_ctx` does not fit the machine it was chosen for** (found by the live run). 8192
   loads 6.8 GB and puts a third of the model on the CPU of an 8 GB Mac. The default stays, because a longer window
   refuses fewer cases; the manual's example sets 4096 and says what it trades.
6. **14 `ruff` findings**, line length and two seeded generators in tests. Fixed; the HalluGuard instruction list
   has the same digest before and after its long lines were split.

Checked and not a finding:

- *JSON mode breaks a hosted judge.* OpenRouter's and Groq's documents describe `response_format` with `json_object`;
  Google's OpenAI-compatibility page says a parameter it does not list is ignored. OpenAI's needs the word JSON in
  the prompt, and both judge prompts carry it. A declared `endpoint` keeps the old body.
- *The citation pattern is slow on hostile input.* 16 ms for the worst 300-character token tried.
- *`[v1.2]` or `[Dec-2025]` in an answer is read as a citation.* Yes: it has the shape of an id. The check reports
  the token by name, so a wrong flag is visible; the manual says what it reads as an id.
- *The runner exports credentials to a specialist.* It is local and takes none; the native route passes the same
  boundary check as `/v1` (`_admit`).
- *Two judges in one repository make a mixed scorecard.* One role is resolved per run and a scorecard is per suite.

Older than this change, filed in the backlog: a rubric judge that leaves `hallucination` out is not counted, so the
suite passes as `NOT MEASURED` even with a planted case.

## Pass 2 — findings: 3

After the first full run of the suite (4248 passed, 3 failed) and the mutation run.

1. **`agentsmith.gateway_registry.judge_role` had no caller but a test** (`identity-not-label`). The orphan sweep goes
   by name and `scripts/_shared.py` has a function of the same name, so it did not see it. Deleted; `bound_role`, which
   the gateway calls, is the rule the test holds the scripts to, and the design's Approach and `docs/DESIGN.md` name it.
   That is the only change of substance to the design since the code was written; at the commit, seven pillar answers
   were given the path or test the gate asks them to name.
2. **The manual printed HalluGuard's labels in code marks, and the documentation sweep read two of them as environment
   variables** (`test_every_documented_env_var_is_read_somewhere`). The table now says what they mean.
3. **The first mutation run said nothing about `evals_contract`** (`outage-is-not-a-finding`). Its baseline failed twice:
   once from tests timing out while a 6.8 GB model shared the machine, once because the copy it ran in tracked no
   files and `test_the_widget_names_no_host_that_does_not_exist` asks git. In a copy with the files staged and no model
   loaded the baseline passes, and that is the run counted below.

The third failure of the full run, `test_the_committed_graph_is_what_the_tree_builds`, is the graph not yet rebuilt.
`test_every_public_function_has_a_caller` passed once `scripts/groundedness_judge.py` was tracked.

Mutation results, `scripts/mutation_check.py --allow-dirty`: `per_suite_judges` 17 of 17 caught, `circuit_breaker` 5 of
5, `env_file_credentials` 6 of 6, `evals_contract` 14 of 14. These are the suites that mutate a file this change edits;
the other 38 `select_suites` picks (because `_shared.py` is imported nearly everywhere) are CI's.

What the live run showed (a tenant's fixtures on a scratch copy, 8 GB M3, Ollama 0.40.22, one judge at a time):

| Judge | Suite | Result | Seconds a call |
|---|---|---|---|
| phi4-mini:3.8b (`judge`) | golden, 12 cases, 3 runs | 0.958 each time, no malformed reply (0.917 with the old prompt) | 6-8 |
| phi4-mini:3.8b (`judge`) | fairness, 4 cases, 2 runs | 1.000 | 8-9 |
| phi4-mini:3.8b | calibration, 52 calls | calibrated: shadow kappa 0.85, golden 1.00, 0 malformed (1 with the old prompt) | 6.4 |
| HalluGuard-4B, `think: false` | hallucination, 7 cases | passed, 7 of 7: it called the ghost citation grounded, and the citation check overruled it | 26 |

A first Guardian run was stopped: it shared the machine with a mutation run, and one case came back "no verdict", not
as a pass. It is measured again alone, and the figures go in the hand-over note and the judge baseline.

Also filed, older than this change: `calibrate_judge.py` recommends a golden bar of 1.00 for a judge with no variance.

## Pass 3 — findings: 1

The diff once more, asking of each new behaviour which test fails without it.

1. **`verify_judge_route.py --suite` and the three new span attributes had no test** (`guards-must-be-able-to-fail`).
   Added `test_the_route_check_wants_both_labels_from_a_specialist`, which must refuse a judge whose polarity is
   reversed, and `test_the_evals_span_names_the_role_that_judged`. The route check was also run live against
   HalluGuard: both labels read correctly, exit 0.

`agentsmith models --judge` in the scratch tenant said the judge could not be resolved: `ops._shared` takes the machine
install's copy of `scripts/_shared.py` first, and that one is 4.1.3. With no older install it prints both ids. Known
(backlog, "`agentsmith/machine/ops.py::_shared` imports …"); the hand-over says to update the install with the release.

## Pass 4 — findings: 0

The two new tests and the edits of Passes 2 and 3 re-read; `ruff check .` and `mypy` clean; the change's own 17 mutants
caught again on the code as it stands. Nothing new.

## Pass 5 — findings: 4

A second commit, by the owner's decision of 2026-12-30: a rubric judge that leaves out the `hallucination` it was asked
for is a judge error (design I6). Reproduced first with only the model call replaced: absent, null, text, NaN and a
negative number each passed the suite, also when only the planted case was unread. The ten new cases failed on the old
code. One expected value moved, in `test_a_ghost_is_flagged_for_a_rubric_judge_and_clears_no_error`: a reply of a score
alone used to be a verdict once the citation check had flagged it, and is now an error that keeps its flag.

1. **The error quoted the judge, and `run-evals.py` reads errors for signs of a withdrawn model** (`one-verdict`,
   `untrusted-input-is-hostile`). `"hallucination": "the cited policy does not exist"` turned the suite red with advice to
   repoint the role. The error now names the type it got, and that reply is one of the test's cases. The same confusion for
   a reply that is not JSON is older; it is in the backlog with its reproduction.
2. **Two messages gave the wrong cause** (`honest-assurance`). With every case unanswered, `run-evals.py` said the judge was
   unreachable and the evals port that it did not answer. Both now allow for a reply that could not be used.
3. **A number over 1 was nearly made an error too** (`guards-must-be-able-to-fail`). It counts as flagged today, so an error
   would have turned a red suite into one with no verdict. Left as it is; `test_an_answered_hallucination_field_is_still_a_verdict`.
4. **Four ruff findings**: `zip` without `strict`, and lines too long. Fixed.

Siblings, reproduced and filed in the backlog, not changed: `fairness` left out of a reply, and a tenant rubric that never
asks for `hallucination`. A golden case that sets `score_hallucination` goes through the same check, and so does calibration.

Mutation results on copies of the staged tree: `per_suite_judges` 19 of 19 caught, two of them new; `evals_contract` 14 of 14.

## Pass 6 — findings: 0

The diff re-read after Pass 5's fixes, and the reproduction run again: every unanswered form gives NO VERDICT, 8 still
fails, the two filed siblings behave as filed. `ruff check .` and `mypy` clean.

## Pass 7 — findings: 4

A third commit, by the owner's second decision of 2026-12-30: the three older faults Pass 5 filed are fixed (design I6
widened, I7, I8). Each was reproduced through `run_scorecard` first; 41 of the new cases failed on the old code. The I6 tests
of Pass 5 moved from `test_hallucination_evals.py` to `scripts/test/test_unanswered_judge.py`, where they run for both
suites; `test_a_judge_that_leaves_its_question_unanswered_cannot_pass` is the same test under a wider name.

1. **Null or text for `fairness` crashed the run** (`untrusted-input-is-hostile`). The average added a number to a string. The
   unusable value is now dropped with the error, and each form is a test case.
2. **Asking for `fairness` is not the same as owing it** (`one-verdict`). A golden case tagged with a protected attribute is
   asked too, and nothing in that suite gates on the answer, so demanding it would have cost golden its verdict for
   nothing. It is owed where the rubric scores it (`test_only_an_answer_a_gate_reads_is_owed`).
3. **The withdrawn-model confusion had more ways in than the one filed** (`grep-for-siblings`). A judge's text also reaches
   `error` through a `score` that is not a number, an `error` field of the reply's own, and a specialist's quoted reply. The
   row now records whether the judge replied, so no text of the judge's is matched, whichever way it got there.
4. **An infinite `hallucination` was let through by I6 as first written**. It is on no scale; it is now an error like NaN.

Filed in the backlog, not changed, all reproduced and older: the fairness suite passes when both members of a pair are
scored unfair, when a pair is scored 0.9 and 0.1, and when it has no pairs at all. Each is a new bar on the bias gate,
which is the owner's to set.

Mutation results on a copy of the staged tree: `per_suite_judges` 25 of 25 caught, six of them new.

## Pass 8 — findings: 0

The diff re-read after Pass 7's fixes, and both earlier reproductions run again: every filed case now gives NO VERDICT, a
number off the scale still fails, and the provider's own 404 still fails. `ruff check .` and `mypy` clean.

## Pass 9 — findings: 3

A fourth commit, by the owner's third decision of 2026-12-30: a pair scored unfair on both sides fails the fairness suite
(design I9). Reproduced first: a judge that scored `fairness` 0 on every case passed the suite at an average of 1.0, and the
new suite, contract and evidence tests failed on the old code. The other two parity cases stay filed, as the owner
chose; the same probe shows both still pass.

1. **The delivery evidence would have shown a failed suite with a perfect parity and no cause** (`one-verdict`). Every place
   that names a missed fairness bar was listed: the report, the stored scorecard, the evals contract's reason and the
   evidence. All four name the pairs. The notifier says "failed an aggregate gate (parity …)", which stays true.
2. **A `pair_id` that is a number would have crashed the report** (`untrusted-input-is-hostile`), since a run by hand checks no
   contract. The ids are returned as text.
3. **The design's scope did not list `scripts/delivery_evidence.py`**, which this commit edits. The commit gate refused it; the
   file is now in scope.

`pair_parity` is left as it is: tenants call it, and its answer, that the two match, is still right.

Mutation results on copies of the staged tree: `per_suite_judges` 27 of 27 caught, two of them new; `evals_contract` 14 of 14.

## Pass 10 — findings: 0

The diff re-read after Pass 9's fixes: a pair with one unanswered member is not called unfair, a pair of three with one
errored and two unfair is, and the parity floor and the quality bar set to nothing do not let such a pair through.
`ruff check .` and `mypy` clean.

## Pass 11 — findings: 3

A fifth commit, by the owner's fourth decision of 2026-12-30: `fairness` numbers match only when equal (I10), and a fairness
suite with no pair does not pass (I11). Both reproduced first; six of the new cases failed on the old code.

1. **The backlog was wrong that the evals contract refuses a dataset with no pairs** (`honest-assurance`). It checks that each
   case has a `pair_id`, not that two share one: three cases with three ids passed there. The port now answers
   `not_gradable`, and the protocol says so.
2. **Answering "too few cases" by hand would have left the build green** (`outage-is-not-a-finding`). `run-evals.py` turns that
   answer into exit 0. An unpaired dataset is a fault no later run clears, so it is red, like a misconfigured judge, and an
   earlier run's scorecard is removed.
3. **`test_a_suite_asks_its_own_question` ran the fairness suite on cases with no pair**, which is now refused. Two of its four
   cases keep their pair; the other two still show that the suite asks an untagged case.

Considered and not done: comparing on which side of 0.5 each number falls. It would let 0.9 against 1 pass, which fails today.
Filed: a case alone in its `pair_id` beside a complete pair is compared with nothing and passes.

Mutation results on copies of the staged tree: `per_suite_judges` 29 of 29 caught, `evals_contract` 15 of 15; three of them new.

## Pass 12 — findings: 0

The diff re-read after Pass 11's fixes, and the probes run again by hand and through the port: 0.9 against 0.1 fails, three
different ids are refused on both routes before any call, one pair passes. `ruff check .` and `mypy` clean.

## Pass 13 — findings: 1

A sixth commit, by the owner's fifth decision of 2026-12-30: a fairness case with no partner is named and changes no verdict
(design I12). Eight of the new and changed cases failed on the old code, one of them through the evals contract.

1. **The design promised more than the code does** (`honest-assurance`): that the contract's reason names a lone case, always. A
   no-verdict answer does not, and need not, since it claims nothing about bias. The design now says "for a pass or a fail";
   the report and the scorecard name the case on every run that was judged.

`no_pair_problem` now asks `unpaired_cases`, so "no pair at all" and "no partner" are one rule and cannot disagree.

Mutation results on copies of the staged tree: `per_suite_judges` 31 of 31 caught, `evals_contract` 16 of 16; three of them new.

## Pass 14 — findings: 0

The diff re-read after Pass 13's fix: the verdict and exit code are the same with and without a lone case, for a suite that
passes and one that fails; a suite with only pairs prints nothing new. `ruff check .` and `mypy` clean.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one `timeout_s`, one `bound_role`, one `STYLES` table; the role list exists twice because `scripts/` runs without the package, and a test holds the two equal; `ollama_chat` shares admission, retry and metering with `call`.
Group 2 · Quality / safety — [x] checked — no label, two labels, empty, cut off, timed out, refused and too long are all judge errors, and so is a rubric reply without the answer its suite gates on; a judge that cannot judge the suite is refused before any call.
Group 3 · Architecture / hygiene — [x] checked — one new module; no dependency; the framework's profiles bind no per-suite role.
Group 4 · Process — [x] checked — design first; CHANGELOG, manual, design document and backlog updated; no owner step taken.
Group 5 · Intuitive UI — [x] checked — each refusal names the role and the field; `n/a` where a judge does not measure; the scorecard names role, model and style.
Group 6 · Signal integrity — [x] checked — not measured is null; a missed planted case still fails; the citation check only adds a flag and never clears an error.
Group 7 · Auth & session integrity — [x] checked — two roles on one model keep their own credential; the specialist route sends none.
Group 8 · Security engineering — [x] checked — the native route passes the URL rule and the compliance boundary; replies are matched against closed labels, with thinking removed first.
Group 9 · Regulation & compliance — [x] checked — a local judge keeps answers and documents on the machine; both specialists are Apache-2.0.
Group 10 · Code optimisation — [x] checked — no extra judge call; the citation check is set membership.
Group 11 · Invariants, not instances — [x] checked — `independent-oracle` (the YAML the test wrote, labels from the model cards, ids drawn before the prose), `generated-not-reported` (every subset of roles, every flag combination, generated id schemes and replies, every unanswered form at every position in the suite), `each-entry-mutated` (every style's polarity and every per-suite role), `guards-must-be-able-to-fail` (31 mutants).
Oracle: `scripts/test/test_per_suite_judges.py::test_every_property_of_a_suites_judge_comes_from_its_one_role`, `scripts/test/test_groundedness_judge.py::test_each_label_reads_as_its_card_says`, `scripts/test/test_groundedness_judge.py::test_a_reply_without_one_known_label_is_an_error`, `scripts/test/test_groundedness_judge.py::test_ghosts_are_the_cited_ids_less_the_retrieved_ones`, `scripts/test/test_groundedness_judge.py::test_no_placeholder_can_be_copied_as_a_number`, `scripts/test/test_unanswered_judge.py::test_a_judge_that_leaves_its_question_unanswered_cannot_pass`, `scripts/test/test_unanswered_judge.py::test_a_suite_asks_its_own_question`, `scripts/test/test_unanswered_judge.py::test_nothing_a_judge_writes_makes_it_look_withdrawn`, `agentsmith/test/test_judging.py::test_unfair_pairs_are_the_ones_drawn_unfair`, `agentsmith/test/test_judging.py::test_members_match_exactly_when_their_numbers_are_equal`, `scripts/test/test_fairness_evals.py::test_a_fairness_suite_with_no_pair_fails_before_the_judge`, `scripts/test/test_fairness_evals.py::test_the_cases_without_a_partner_are_the_ones_drawn_alone`
Ran on: ci-tree f18b9cdbf39f full all exit 0

Defect kind and siblings checked: a value read from a role that did not judge (siblings: model, bar, `calibrated_for`, credential, timeout, style, the calibration hint, every message that names the role); a placeholder that looks like a value (all five slots; the shadow prompt has none); a fixed timeout (all three call sites); a question the judge left unanswered (`hallucination`, `fairness`, and a rubric that never asks); a judge's words read as the provider's (prose, `score`, `error`, both specialists); a bar that compares two answers and not what they say (`fairness`; a pair's scores have the average for a floor). Not covered: a citation without brackets, and a retrieved set without ids.
Tests added: `scripts/test/test_per_suite_judges.py` and `scripts/test/test_groundedness_judge.py`; stub signatures widened in nine existing files; I6 to I8 in `scripts/test/test_unanswered_judge.py`; I9 to I12 in `agentsmith/test/test_judging.py`, `scripts/test/test_fairness_evals.py` and `scripts/test/test_evals_contract.py`.
Reproduced before fixing: yes — the unanswered field by a probe and ten failing tests (Pass 5), the other three by failing tests (Pass 7), the pair unfair on both sides by a probe and failing tests (Pass 9), the last two likewise (Pass 11); the copied placeholder, the missed ghost citation and the 120 s timeout were measured on 4.1.3 before the design.
Mutation-checked: yes — 42 mutants in the four suites that mutate a file this change edits, all caught (Pass 2); 33 in the two the second commit touches, all caught (Pass 5); 25 in the one the third touches, all caught (Pass 7); 41 in the two the fourth touches, all caught (Pass 9); 44 in the two the fifth touches, all caught (Pass 11); 47 in the two the sixth touches, all caught (Pass 13)
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json`, rebuilt from nothing by `agentsmith gate kg build`.
Performance measured: seconds a judge call per model, Pass 2.
Security gates: `ruff check .` and `mypy` 1.14.1 on Python 3.11 with `requirements.lock`.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: the full suite through `scripts/ci_tree.py`; `ruff check .`; `mypy`; the mutation suites above; the commit hook.

Build loop (Group 12): `narrow-locally-broad-in-ci` — this change's mutation suites only, on copies; `one-command-before-push` — the full suite after the last edit, and once before it, which found Pass 2's findings; `rebuild-dont-add` — both graphs rebuilt by their command; `dont-redo-finished-work` — suites already caught were not run again.

Levers reviewed: `grep-for-siblings`, `identity-not-label`, `one-verdict`, `outage-is-not-a-finding`, `ambiguous-signals`, `pin-unremovable-duplicates`, `independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `guards-must-be-able-to-fail`, `untrusted-input-is-hostile`, `honest-assurance`, `rebuild-dont-add`

KG query: kg:eaadd1968266

## Pass 15 — findings: 0

Release `4.1.4` (`.agent-rfc/designs/release-4-1-4.md`): version strings, release notes and rebuilt graph fixtures only (overlapping this design's scope). Checked against `docs/review-levers.md`; the full suite through `scripts/ci_tree.py` passes on the staged tree; no change to this design's code, tests or invariants. Nothing new.

## Pass 16 — findings: 0

`sync-keeps-tenant-record` (`.agent-rfc/designs/sync-keeps-tenant-record.md`) changes files this design's scope overlaps: the mutation catalogue and two files under `scripts/test/`. Checked against `docs/review-levers.md`: no judge, evals or gateway code changes; no mutant of its suites is touched. Its own review is `.agent-rfc/reviews/sync-keeps-tenant-record.md`. Nothing new.

## Pass 17 — findings: 0

`provider-outside-workspace` (`.agent-rfc/designs/provider-outside-workspace.md`) changes files this design's scope overlaps: the mutation catalogue, `scripts/test/test_private_provider.py`, `docs/DESIGN.md`, `docs/UserManual.md`, the backlog and the changelog. Checked against `docs/review-levers.md`: no judge, evals or gateway code changes; no mutant of its suites is touched. Its own review is `.agent-rfc/reviews/provider-outside-workspace.md`. Nothing new.

## Pass 18 — findings: 0

`split-heavy-suites` (`.agent-rfc/designs/split-heavy-suites.md`) changes files this design's scope overlaps: `scripts/mutation_check.py` and the mutation catalogue. Checked against `docs/review-levers.md`: the `per_suite_judges` suite, its tests and its mutations are unchanged; it may be dealt to another shard. Its own review is `.agent-rfc/reviews/split-heavy-suites.md`. Nothing new.

## Pass 19 — findings: 0

`scratch-app-format` (`.agent-rfc/designs/scratch-app-format.md`) changes files this design's scope overlaps: `CHANGELOG.md`. Checked against `docs/review-levers.md`: no judge, evals or gateway code changes. Its own review is `.agent-rfc/reviews/scratch-app-format.md`. Nothing new.

## Pass 20 — findings: 0

`build-loop-cost` C5 (`.agent-rfc/designs/build-loop-cost.md`) changes files this design's scope overlaps: the mutation catalogue and tests under `scripts/test/`. Checked against `docs/review-levers.md`: one suite, `post_merge`, is added; no judge, eval script or mutant of this design's changes. Its own review is `.agent-rfc/reviews/build-loop-cost.md`, Pass 11 on. Nothing new.
