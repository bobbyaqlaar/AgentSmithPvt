# Review: invariants-not-instances

The design alone: Part A (five invariants, eight commits) and Part B (the framework carries them), written
2026-11-14 to 2026-11-15 against PR #117 at c7da273, and changed on 2026-11-23 to record the owner's answers to
every pending decision (the launch plan's decisions 3–15 and 6b; the design's "B7 — Owner decisions" and "What
changed on 2026-11-23"). No code changes in this commit; each build commit adds its own pass below.

Before this record: the design passed the gate's design check on 2026-11-15 (Part A and Part B, no errors). After
the 2026-11-23 edits, `active_designs` reports it with no errors on `main` `cdf04e1`.

## Pass 1 — findings: 6

The author's own read of the 2026-11-23 edits, against the owner's decisions and `docs/review-levers.md`.

1. **I4 still said "the tests passed"** on the whole tree, after decision 4 made the push stamp KG-impacted. I4 now
   states the impacted tests, the graphs being builds from nothing, and collection; its oracle and cases name the
   reachability walk and the full-suite triggers.
2. **Invariant 4's "Done means" named only the full-suite command.** Now both the full run (once, for A1's own
   commit) and the `--impacted` run, and the review quotes both last lines.
3. **B6's `Ran on: n/a` rule named B1 and B2 only.** With A6 and A7 moved before A1, they cannot produce the line
   either; the rule now names all four and says the "n/a only when none" rule arrives in A1.
4. **`agentsmith gate tree` did not forward `--impacted`.** The verb now passes the options given before `--`.
5. **`select: impacted` was undefined for tenants.** A tenant's graph is off on day one, so `impacted` with
   `knowledge_graph` off is a config problem, and no onboarding path writes it; AgentSmith's config sets it.
6. **A nested backtick** in the checklist placement sentence (B2) broke the Markdown; reworded.

## Pass 2 — findings: 26

An independent read-only reviewer (Opus 5.5 subagent; Fable 5.2 had no usage credits) against the owner's decisions,
`main` `cdf04e1`, #117's `c2583ff`, and `docs/review-levers.md` Groups 1–10. 12 major, 10 minor, 4 wording. Each
was checked against the code it cites before it was fixed; none was rejected.

1. The selection was always `full` here: records, `CHANGELOG.md` and the fixtures are not graph nodes. Fixed with one
   closed rule: a path that is not a node selects the tests reaching a file that names it (`readers`); a path nothing
   names selects everything. Risks now say that a gated push here still selects most of the suite.
2. `.test.ts` files would be appended to a pytest command. `--impacted` now needs a pytest command and appends only
   `test_*.py`/`*_test.py` under `testpaths`.
3. Equality vs "a full stamp is allowed" contradicted. The rule is now cover: `full`, or `tests` ⊇ HEAD's;
   `select_tests` takes a `treeish`; the stamp keeps `command` and `ran` apart.
4. The graphs rule refused every new tenant's first push. It now applies only where `select` is `impacted`, and the
   trace graph only where the repository tracks it.
5. The cited checks read the working tree and rewrite the fixture. One pure function, `graphs_current(root, treeish)`,
   builds in an export and writes nothing; its test kills "built from the working tree".
6. The plan's research dependency was not followed. A1 ships `select: full`; A1b, after the report, switches to
   `impacted` with the report's triggers and a bound approval.
7. Binding was in the prose only. `Change`, `_bound` and the `Approval:` route in `_config_kept` are now in the code
   shapes; every rule gets only the approvals bound to its change.
8. No generated cases for binding or the removal route. K2b, K8b, K8c, K8d added with their mutants.
9. B2 needed `gated_digest`, which A1 builds. B2 parses `Ran on:`; the digest comparison moves to A1.
10. `select` and `command` could weaken unheld. Both are held by `gate-modes-kept` (K12, K13); any command change
    needs a bound approval.
11. The caller side was contradicted by an older sentence and missed forwarded `inputs.*`. The sentence and docstring
    are corrected; `_call_inputs(workflow)` is passed; a forwarded-inputs family and mutant added.
12. ts-react scaffold branches left choices and could turn the tenant's CI red. Each branch is decided; no
    `package.json` stops `tenant init`; one test case per branch.
13. B7 rows and the body used different numbers. B7 gains a "Plan #" column.
14. Stale text after decision 4 (Approach 4, the invariant's (a), a lever line, Enforcement, `Config`, the refusal,
    the last-line format). All brought in line; one last-line format.
15. Which commit builds the collection check, the TypeScript trigger, `npx` fetching, `node_modules`. A1;
    whenever a `package.json` is tracked; `npx --no-install`; a link beside each `package.json`.
16. The Python scaffold test was ungated; the `go` line format and a missing Go. `test/test_scaffold.py`; `go 1.22`
    as a fixed floor; the relative path stated.
17. The CHANGELOG entry missed what newly fails. Four bullets and their claim lines added.
18. Decision 6 softened in Risks and the runner's message. Both now give the three refactors and the warning.
19. Sign-off groups said both "by number" and "by name". By number, as today; the checklist's "only Groups 1–7"
    sentence is replaced in B2.
20. ruff's S rules land first. Stated in "What changed": PR-2–4 build after ruff-s, with the `noqa` form.
21. "Acceptable is the owner's call" was an open question while the text said nothing was pending. It is B7 row 14,
    open, blocking only A1b.
22. Order rows missed what A1 and B3 now hold. Both rows updated; A1b added.
23. "Rebuilt/complete" was not mapped. One sentence maps them.
24. The design cited `2aee5f3`. It cites `c2583ff` and says what was read where.
25. The walk named the wrong function. "The transitive closure of `gate_kg._dependents`".
26. The caller-side message lacked the file prefix; the guard exemption was unlabelled. Both fixed.

Also found while fixing: `test_id_resolves` comes from A2 but B2 needs it; it is now written in B2.

## Pass 3 — findings: 27

A second independent read-only reviewer (Opus 5.5 subagent, the owner's choice of reviewer), with the design as Pass 2
left it plus the edits from the owner's test-time research report (track C, local `test-time-research.md`, delivered
2026-11-23). 6 major, 19 minor, 2 wording: 8 of Pass 2's fixes were partial, and 19 findings are new. All were
checked against the code they cite at `c2583ff` and `cdf04e1`; none was rejected.

Partial Pass 2 fixes, now complete: #4 (a B3 test that a new tenant's first push with a stamp is allowed); #5
(`export` takes a treeish; `graphs_current` uses `check_kg_fresh`'s comparison without its repair); #7 (the three
`gate_pillars` functions take `bind`; `declaration_weakenings` returns `Weakening(key, before, after, text)` records;
every weakening needs its own bound approval; the `Change` for allow entries and the compliance entry is named);
#10 (K12 and K13 in the modes test, with their mutants); #14 (one `Ran on:` format in the template; Done means
quotes it); #15 (the collection trigger and the `impacted`-needs-a-graph rule are in Invariant 4's `Config`); #17
(P16 lists everything that newly fails); #18 (A4 lists the runner's new failure message, word for word).

New: (1, major) under `select: full` an impacted stamp passed: now refused. (2, major) A1b's and the `-n auto`
change's approvals came before `gate-modes-kept` existed: A1b moves after A5, and `-n auto` is set by A1 only if the
owner approves first. (3, major) decision 4's graph check was limited to `impacted`: it now runs wherever
`knowledge_graph` is on (tenants stay off). (4, major) five routes to a red first push for `ts-react`: the test moves
to `lib/`, npm's default script counts as absent, `node --test` takes the file, a missing lock file stops init, jest
gets a plain `.js`; the test runs the template's type-check. (5) K12's base config was invalid and counts were
stale: fixed. (6) K13 compares the effective command. (7) the stamp records `shlex.join(COMMAND)`. (8) a deletion
is a full-suite trigger. (9) the graph source is named per route and `graphs_current` runs once. (10)
`check_review` gains `read`, `invariants` and `digest`. (11) Invariant 5 calls B2's resolver. (12) the guard
exemption narrowed decision 6b: dropped, and asked as B7 row 17. (13) a whole-file `Change` has `before =
"present"`. (14) `-n` without xdist is refused with a sentence; models are unloaded before the stamp. (15) the
per-commit feedback run has a command before and after A1. (16) the always-run list goes in the repository's
config, and the CI-report sentence is dropped (the stamp is never pushed). (17) row 14 folded into row 15 with the
report's figures. (18) wording of B7's header, the document header, "What changed" and row 1. (19) the report's
review-scoping item is declined here (it changes `gate_kg._GROUPS`) and goes to the backlog.

## Pass 4 — findings: 15

A third independent read-only reviewer (Opus 5.5 subagent). 3 major, 11 minor, 1 wording: four of Pass 3's fixes
were partial, eleven findings are new. All checked against c2583ff; none rejected.

Partial, now complete: N3 (major; decision 4's graph check was still `impacted`-only in a test row, Enforcement, the
CHANGELOG and Risks, and sat inside `tree_verified_problem`: now its own `graphs_current_problem` on both push routes
wherever `knowledge_graph` is on, whatever `verified_tree` is, with mutants for each gate); N8 (a deleted module is a
trigger case, with its mutant); N15 (`--print-selection` is in `main`'s docstring with its output per kind and a
test; labels fixed); N17 (Risks quote the report's 26 %).

New: (1, major) binding an `allow` or compliance entry was unsatisfiable, since the entry holds its own randomly drawn
approval id: `canon(entry)` drops the `approval` field; a deleted declaration has a key. (2) the other callers of the
three functions: `_declaration_change` takes `bind`, its summary keeps text and a list of ids, A5 deletes
`policy_transitions` and `range_transitions`, the existing tests are listed, the `ast` test allows the audit helper.
(3, major) the gate reads the first `## Sign-off`: the new lines are read from the last (`_last_signoff_section`, with a
two-sign-off test). (4) `check_change` carries `digest`; `stop_problems` passes None. (5) the trace graph holds pass
counts, so the per-commit list rebuilds the graphs after the review is written; records are ungated, so the stamp
stands. (6) `export` of a treeish uses `read-tree` + `checkout-index`, not `git archive`; `git add -A --force`. (7)
`always` (K14) and `knowledge_graph` (K15) are held. (8) the command rule applies only once the stamp is on. (9)
ts-react: the template's lock-file list, yarn and bun stopped by name, and the runner asked whether it collects the
scaffold test. (10) `ci_tree.py` and A6's builders import no networkx, with a test. (11) B6: A1b's placement is
labelled the design's, A1b, A5 and A8 have rows, the later `-n auto` change lands in PR-3, "B1, B2, A6 and A7".

## Pass 5 — findings: 12

A fourth independent read-only reviewer (Opus 5.5 subagent). 4 major, 8 minor: four of Pass 4's fixes were partial,
eight findings are new. Also folded in: #117's independent review (Opus 5.5, 2026-11-24, the owner's local
`review-4.1.0-117.md`), whose findings 117-R1 to R3 belong to this design. None rejected.

Partial, now complete: N15 (the per-commit feedback line runs `--co` when nothing is selected, never the whole suite;
`--print-selection`'s test is in the table); Pass 4's 1 (`canon` takes a dict, an `Allowance` passes `model_dump`, a
removed compliance entry is `None` before `canon`); Pass 4's 2 (the audit log's call moves into
`_log_declaration_change`, which joins `summary["approvals"]`); Pass 4's 3 (major: `Mutation-checked:` and
`KG query:` are read from the last sign-off too, one mutant per line).

New: (1, major) a per-commit `Ran on:` digest needed a `ci_tree.py` run per commit, which read as the stamp per
commit: it is named as the per-commit feedback run on that staged tree, separate from the push stamp, and the
tenant's cost is stated. (2, major) the scratch tenants could not push from B3: `build.sh` installs each app's
dependencies (ts-react before `tenant init`) and runs `agentsmith gate tree` before "Push". (3) the `KG query:` hash
was taken before the review was staged: the order is now write, rebuild, stage, hash, paste. (4) `knowledge_graph:
report` prints and allows; an unknown value is a config problem; `tree_verified_problem` takes `graphs_problem`. (5)
K15 newly refuses in existing tenants: listed in B3's row, P16, the CHANGELOG with its claim, and B5's count. (6)
init stops when the runner cannot be run. (7) the networkx test calls `graphs_current`, with its mutant. (8) every
`Change` value is `canon`'d, and a table names the key, before and after for each of the declaration's weakening
sites, held by an `ast` test.

From #117's review: 117-R1 (a merge's weakening skipped by the sweep and by head-only CI) is Invariant 2's new step 5,
with shapes S10 and S11; 117-R2 (an approval cited anywhere in a range) is closed by binding and stated there; 117-R3
(five coercion spellings still read as guards) is Invariant 1's allow-list, already in A3.

## Pass 6 — findings: 12

A fifth independent read-only reviewer (Opus 5.5 subagent). 2 major, 10 minor: four of Pass 5's fixes were partial,
eight findings are new. None rejected.

Partial, now complete: P5-1 (B6's per-commit text now defers to Part A's list; the stamp is per push, with the
hand-typed export standing in for B1–A7); P5-2 (major: each install's place in `build.sh` is named, ts-react before
`tenant init`; `python-uv` gets its own line; the job gains `setup-node` and `setup-go`); P5-6 (the no-`node_modules`
rule is scoped to vitest and jest and has its fixture case); P5-8 (the `ast` test covers the deleted-declaration
`return`; a data class's `before` is `"classified"`; `canon` takes any JSON value and an absent value is `None`).

New: (1, major) Done means 1 judged every merge in a known-base range, against decision 7: it now says merges are
judged one by one only by the sweep and head-only CI. (2) step 7 is labelled a code change, its trigger named, S10
gets assertion 4 and S11 assertion 1, "× 11 shapes", judged merges join the verified store. (3) a merge is judged
with the messages of `m^1..m`, so a sync merge carries its approval; binding keeps that from unlocking anything else.
(4) per-commit runs no longer overwrite the push stamp (`--no-stamp`), and a run without `--impacted` is labelled
`run <n>`. (5) the per-commit line stops when `--print-selection` fails, and deleted test files are not printed. (6)
the claim lines quote each bullet's opening words and carry nothing after the ids. (7) `review_summary` reads the
last `KG query:` too. (8) the collection check runs with COMMAND's interpreter, and pytest's defaults apply without
`testpaths`.

## Pass 7 — findings: 8

A sixth independent read-only reviewer (Opus 5.5 subagent), limited to Pass 6's fixes and defects that would make
the implementer guess or build something wrong. 2 major, 6 minor: three of Pass 6's fixes were partial, five
findings are new. None rejected. No owner decision contradicted.

Partial, now complete: P5-2 (installs are chosen by the app's files, not the matrix stack; the stamp runs after step
5 for every app; the job gains `setup-uv`, and Node 22 and the go app's `go.mod` version are named); Pass 6's 4 (the
portal per-commit line has `--no-stamp`); Pass 6's 8 (how the interpreter is found for a bare `pytest` command).

New: (1, major) assertion 4 could not pass where the merge deletes the config, because the sweep returns early when
the index has no config: the early return now applies only when no candidate's first parent has one either; K9 is
out of S10; the test initialises the store first. (2, major) the `run` label contradicted Done means 1 and left the
stamp's kind undefined: each run's kind and label are stated (`full`, `impacted`, `run <n>`, `collect 0`), only `full`
and `impacted` satisfy a push, and B2's parse accepts exactly those four. (3) the tenant verb forwards `--no-stamp`,
with a test case. (4) S12 (a sync merge of an approved weakening) kills the own-message mutant. (5) merges are listed
by `rev-list --merges`, initialisation records them, and a version-1 store is backfilled without judging old merges.

## Pass 8 — findings: 8

A seventh independent read-only reviewer (Opus 5.5 subagent), limited to Pass 7's fixes. 2 major, 6 minor: five of
Pass 7's fixes were partial. None rejected.

(1, major) `check_commits` refused an approved config removal (K8b) outright: the `config is None` branch now applies
decision 8's rule (the sweep through `transition_errors` with the commit's message; CI leaves it to the range's ends).
(2, major) the narrowed early return fell into code that needs a config: the sweep's order with no config is spelled
out (uninitialised store returns; no configured first parent records and returns; otherwise skip `rearm_hooks` and
`artifacts_report` and judge). (3) S12 applies only to K0, K2, K4, K8b; the test row reads K × {S10, S12}; Done means 2
states the exclusions. (4) merges have their own store file, which pre-A5 code never rewrites, and a 2000 bound. (5)
`Repairs:` does not clear a transition failure, with a case. (6) a stamp whose command equals the configured one is
`full`; node ids and selecting options make a `run`. (7) Done means 1 separates the push stamp's line from each
commit's `Ran on:`. (8) one predicate, `is_pytest_command`, defines a pytest command and its interpreter for all three
uses; any other command skips the Python check and says so.

## Pass 9 — findings: 7

An eighth independent read-only reviewer (Opus 5.5 subagent), limited to Pass 8's fixes. 2 major, 5 minor; none
rejected.

(1, major) a transition failure had no way to be cleared: `check_change` returns transition errors in their own list;
the sweep clears a failing commit when a descendant's `transition_errors(c^1, d, …)` is empty, and records it; the hook
neither asks for nor accepts `Repairs:` for one; a positive case is added. (2, major) CI's "judged by the range" had no
record verdict and contradicted the S9 test: CI records the removal `failed` unless the range cites a bound removal
approval (then `passed` with a note), matching decision 8's paragraph and S9; merges never enter `check_commits`. (3)
the sweep fails a config-less commit on any transition error, as the hook does. (4) the record-and-return step also
requires that no candidate has a config itself. (5) the merge store's cap is `VERIFIED_CAP`, at least 2000. (6)
`ci_tree.py` reads no config; the push gate treats a stamp whose command equals the configured one as `full`. (7) a
bare `pytest`'s interpreter is found through `realpath`, `python` else `python3`, else the check is skipped and says so.

## Pass 10 — findings: 8

A ninth independent read-only reviewer (Opus 5.5 subagent), limited to Pass 9's fixes. 2 major, 6 minor; none
rejected.

(1, major) the configured-command rule made every accepted stamp `full`, so `select` decided nothing: it now applies
to `run` stamps only; an `impacted` stamp keeps its kind. (2, major) assertion 1 could not pass for K8b in CI (the head
has no config, so CI is red by decision 8's own text): K8b is excepted from assertion 1 and its "allow" is proved by
the hook and the sweep, which now kill the trailer-route mutant. (3) CI's approval check calls `transition_errors` with
the range's `befores` and messages, passed into `check_commits`; no second matcher. (4) an approved removal is
`passed_with_notes`, with its note. (5) `check_change` returns `(errors, notes, transitions)`, and `Failures` carry the
transition errors in a fourth field. (6) a transition failure clears only when every branch tip containing it is
clean. (7) the hook's clearing call is stated, with the new message; a commit with both kinds of failure needs both
cleared. (8) the `realpath` rule applies to any first word named `pytest`, path or bare.

## Pass 11 — findings: 5

A tenth independent read-only reviewer (Opus 5.5 subagent), limited to Pass 10's fixes. 2 major, 3 minor; none
rejected.

(1, major) CI matched a phrase `_config_kept`'s error never contains, and the note's id had no source: CI now decides by
the approval itself (`_bound` and `_cited` over the range's messages, per `before`), and names the ids. (2, major) the
trailer-route mutant could not be killed, because the hook oracle runs the same mutated code: the S9 test gains a
second half with typed expected values (an approved removal: hook 0, sweep records it, CI `passed_with_notes`), which
kills it. (3) `commit_verdict` returns `transitions + errors`, code 1 when either is non-empty. (4) the sweep's
config-less failures go in the transition field, never cleared by `Repairs:`. (5) `check_commits`' signature and the
`range_=range_` call are written out.

## Pass 12 — findings: 1

An eleventh independent read-only reviewer (Opus 5.5 subagent), limited to Pass 11's fixes. 0 major, 1 minor; four
of Pass 11's five fixes complete.

(1) the S9 test's second half did not say what history it builds; read as S9 it kept K1, so the hook would refuse and
the test could not pass. It now builds its own history: S9's two commits without K1, the first deleting the config
with a bound, cited approval, the second restoring it.

## Pass 13 — findings: 2

A twelfth independent read-only reviewer (Opus 5.5 subagent), walking the S9 test's second half end to end. 0 major,
2 minor. The walk confirmed each stated expected value follows from the design's rules once the route is fixed.

(1) the restore's route was unstated, and through the hook it would be refused (a 100-line config is over the 20-line
`n/a` limit), so CI could never record the removal: the restore is committed with `--no-verify`, only the removal is
measured, and CI runs with `--json` and the removal's record is read. (2) the sweep's store was never initialised, so
"records the commit" passed whatever the code did: the test initialises the store before the removal.

## Pass 14 — findings: 1

A thirteenth independent read-only reviewer (Opus 5.5 subagent), walking the S9 second half again. Pass 13's two fixes
are in and every expected value follows. 0 major, 1 minor.

(1) step 3 did not say where `base`, `previous` and the transitions call go relative to the early return; read
literally, the lines between them dereference a `None` config on the removal commit. Step 3 now gives the order:
`problems` check, `base`, `previous`, `transitions`, the early return, then the config-dependent lines and
`check_change`. Checked against c2583ff `commit_verdict`.

## Pass 15 — findings: 2

A fourteenth independent read-only reviewer (Opus 5.5 subagent), checking step 3 against c2583ff's `commit_verdict`
line by line. Pass 14's order is fixed; S9's two halves follow. 0 major, 2 minor.

(1) the hook refused a declaration weakening in a repository with no config on either side, where CI says
`before_adoption` and the sweep records it: the early return now returns `(0, [], [])` when the parent has no config
either, as today. (2) the early return skipped the sweep and clearing block, so a config-less commit above an
unrepaired weakening passed the hook while the push refused it: with an adopted parent, the config-less path runs the
same block and returns its errors with `transitions`.

## Pass 16 — findings: 1

A fifteenth independent read-only reviewer (Opus 5.5 subagent), walking step 3's early return. Pass 15's two fixes
are in. 0 major, 1 minor.

(1) the not-adopted return tested only the commit's parent, so a commit above an earlier unapproved config removal
skipped the clearing block while the push refused it. On any config-less index the hook now runs the sweep and
clearing block (a never-adopted repository stops at the sweep's step 1, a retired one at step 2), and adds
`transitions` only when the parent has a config. Not changed, noted: a config-less refusal is not written to the
declaration's change log (`_log_declaration_change` needs the files list); the refusal itself is reported.

## The owner's revision of decision 4 (2026-11-26), recorded between Pass 16 and Pass 17

Not a review pass: the owner revised decision 4 after the test-time research (track C). Recorded in the design:
the push stamp runs the full suite in parallel (`python3 -m pytest -q -n auto`), as CI does; `pytest-xdist` and
`pytest-timeout` join `requirements.lock`, hash-pinned (B7 rows 15 and 16 answered). The selection at push is not
built (Invariant 4, "Not built"): `--impacted`, `verified_tree.select` and its cover rule, `verified_tree.always`, A1b,
K12 and K14. `select_tests` and `--print-selection` stay, for the per-commit feedback run only. Track C's other
recommendations are adopted: per-commit mutations are the hand mutants plus `--changed-since`; CI's curated shards run
`--changed-since <base>` on pull requests and in full on `main` and weekly; reviews scope their reading by the
closure and always cover lever Groups 1, 3 and 6. Pass 17 reviews this together with Pass 16's fix.

## Pass 17 — findings: 4

A sixteenth independent read-only reviewer (Opus 5.5 subagent), checking Pass 16's fix and the owner's revision of
decision 4. Pass 16's fix holds; the revision is faithful to PLAN.md's update and the research report. 0 major, 4 minor.

(1) the sweep's no-config step (2) did not say whether unrecorded merges count, so an unapproved removal made in a merge
escaped after one sweep: step (2) now covers the candidates and the unrecorded merges, and a failing merge stays
unrecorded. (2) "Not built" superseded a whole section that A1 still partly builds: it now names what A1 builds
(`FULL_SUITE_TRIGGERS`, `graphs_current`, `readers`, `select_tests` for `--print-selection`), `--print-selection`
reads the staged graph without `graphs_current`, the stamp's pass rule and `tree_verified_problem(root, config)` are
restated with no selection. (3) the `select` and `always` keys and K12, K14 survived in `Config`, B3's keys block, the
A1 and B6 rows and the modes test: removed; either key in a config is a config problem; the modes test is K11, K13,
K15. (4) rationale that the push selects tests (What changed, the build order, Enforcement, B7 row 1): reworded to the
graphs-current reason; A1b removed.

## Pass 18 — findings: 5

A seventeenth independent read-only reviewer (Opus 5.5 subagent), grepping the whole design for leftover selection
text and re-checking the no-config step. Pass 17's four fixes hold. 0 major, 5 minor.

(1) one `always` survived in `_gate_modes_kept`'s `Change` note: removed. (2) I4 still described a selection at push:
it now states the full test command, the graphs-current rule and collection. (3) a stale "most of ten minutes" cost:
removed. (4) the `-n` check had no place in `main`'s steps and no test: it is step 1b, its spellings are defined, and
`test_a_parallel_command_without_xdist_stops_before_running` holds it. (5) initialisation never said it writes
`verified-merges`, so an S10 merge could be recorded unjudged: initialisation writes both files, the backfill applies
only to a pre-A5 store, and runs before the unrecorded merges are computed. Also, from the reviewer's notes: the
curated shards' install step gains `pytest-timeout`, so the owner's timeout reaches them.

## Pass 19 — findings: 4

An eighteenth independent read-only reviewer (Opus 5.5 subagent), limited to Pass 18's fixes. They hold. 0 major, 4
minor.

(1) the added shard line was wrong: the shards already install `requirements.lock` with `--require-hashes` before the
mutation step (checked at 03175ea `self-test.yml`), so `pytest-timeout` reaches them from the lock; the text now says
so and adds no install. (2) the `-n` test lacked the `--numprocesses 2` spelling: added. (3) the merge backfill had no
test: `test_a_pre_a5_store_backfills_merges_without_judging`, with three mutants. (4) an unreadable `verified-merges` was
undefined: treated as missing, as `load_verified` treats an unreadable `verified`.

## Pass 20 — findings: 3

A nineteenth independent read-only reviewer (Opus 5.5 subagent), limited to Pass 19's fixes; three of four complete.
0 major, 3 minor, all on the backfill test.

(1) the test did not cover the backfill in the no-config step (2): a case with the config deleted at the index is
added, with the mutant "the backfill only in the config path". (2) the mutant "initialisation not writing
`verified-merges`" could not be killed by a test that starts from a pre-A5 store: it moves to the sweep-agrees test,
where S10 × K1 kills it. (3) the setup was underspecified: `verified` as pre-A5 initialisation writes it, the first
merge S4 × K1, the later one S4 × K7 (a value still present), and the test has its own row in Invariant 2's table.

## Pass 21 — findings: 2

A twentieth independent read-only reviewer (Opus 5.5 subagent), walking the backfill test row end to end. The row
holds otherwise. 0 major, 2 minor.

(1) the setup's S4 × K1 merge would be refused by the armed hook, so the test could not be set up: it is an S10 × K1
merge (committed with `--no-verify`), and each case uses a fresh repository. (2) the moved mutant's kill depended on no
sweep running between initialisation and the merge, which the pre-commit hook's own sweep breaks: the kill is now an
assertion right after the initialising sweep that `verified-merges` exists and lists `[]`.

## Pass 22 — findings: 1

A twenty-first independent read-only reviewer (Opus 5.5 subagent), walking the two test rows Pass 21 changed. Both
fixes hold. 0 major, 1 minor.

(1) S12 could become a fast-forward with no merge commit, so the "own message only" mutant would survive: S12's side
branch now has a commit of its own and the merge is made with `--no-ff`, a real two-parent merge.

## Pass 23 — findings: 0

A twenty-second independent read-only reviewer (Opus 5.5 subagent), walking S12 end to end for K0, K2, K4 and K8b
against step 7 and the store rules at `03175ea`. Pass 22's fix holds; each stated outcome follows, and K2 and K8b kill
the "own message only" mutant. Nothing needs a change.

How the passes were scoped: Passes 2–5 read the whole design; Pass 18 searched the whole design for text left over
from the dropped test selection; the other passes from Pass 6 on were limited to what the previous pass's fixes
touched, as the owner chose on 2026-11-24 ("keep running passes"). The reports are in the owner's local notes
(`track-a/a0-design-review-pass<N>.md`).

## Pass 24 — findings: 0

Rebuild on `main` (2026-11-27). #117 merged by rebase as `d2280a9`, whose tree is identical to `03175ea`, the
commit the passes above read. The design was carried over byte for byte (`git cherry-pick --no-commit`, then
compared with the pre-rebuild commit), and so were this record's Passes 1–23. This record gains this pass, and its
sign-off's `Fixtures re-pinned:` and `KG query:` lines change. The graphs were rebuilt: `knowledge_graph.json`
rather than merged, and `trace_graph.json` (now on `main`) gains the design and this review as nodes. The staged set
gained the trace graph, so the KG query is re-read with `agentsmith gate kg impact --staged`. Nothing in the design
needs a change.

## Pass 25 — findings: 3

An independent read-only reviewer (Opus 5.5) read the rebuild (the owner's local `track-a/review-121-118-rebuilds.md`).
Three minor wording slips, all fixed:

1. The commit message, reused from the pre-rebuild commit, still said the record closes at Pass 23 and that only the
   knowledge graph was rebuilt. Fixed when the commit is re-made.
2. `Gates run:` left out `trace_graph.py --check` and `test_private_names.py`, which ran. Fixed.
3. Pass 24 said the design and this record were carried over byte for byte; only the design and Passes 1–23 were.
   Fixed in Pass 24.

Its note, not counted: the design cites `c2583ff`, a head no public branch holds. One sentence in the design's
opening now maps it to `762a935` on `main`; the design is otherwise unchanged. The reviewer confirmed that a
fresh-clone rebuild gives an identical trace graph, that the knowledge graph differs only in `last_modified` (which
the check treats as volatile), and that the KG query matches `gate kg impact` from both `--base d2280a9` and
`--staged`.

## Pass 26 — findings: 2

An independent read-only reviewer (Opus 5.5) checked Pass 25's fixes (the owner's local `track-a/review-121-118-pass26.md`).
Two minor slips, both fixed:

1. The sentence added to the design's opening ended on `762a935`, so the next sentence ("read at that commit") named
   a commit nothing was read at. Fixed: the reading commits are named first ("at those commits"), then the mapping.
2. Pass 24 claimed the `Gates run:` change, which is Pass 25's fix 2. Fixed: Pass 24 no longer names it.

It confirmed:
- the `c2583ff` claim: its patch equals `762a935`'s apart from fixture offsets, and `scripts/` and `agentsmith/`
  are identical at `c2583ff`, `762a935` and `d2280a9`;
- the record passes `check_review` once a closing pass is added;
- the sign-off is complete;
- `KG query: kg:07cf56db021e` matches `gate kg impact --base d2280a9` over the commit's four files.

## Pass 27 — findings: 0

An independent read-only reviewer (Opus 5.5) checked Pass 26's two fixes (the owner's local `track-a/review-121-118-pass27.md`):
- the design's opening names only the commits it was read at, then the mapping;
- Pass 24 now names only the two lines the rebuild changed, which it checked against the pre-rebuild commit;
- Pass 26 records the previous pass accurately.

`check_review` returns no errors with this pass in place, and `trace_graph.py --check` and `--check-kg` pass on the staged tree. Nothing needs a change.

## Pass 28 — findings: 0

Rebuild on `main` (2026-12-01). #123, #122 and #124 landed since the rebuild in Pass 24, so the commit conflicted with
`main` in the two graph fixtures and nowhere else (`git merge-tree` against `a528bcd`). It was rebased onto `a528bcd`.
The design and Passes 1–27 came over byte for byte, compared with `d5db0f7`. Both graphs were regenerated rather than
hand-merged. The knowledge graph keeps `main`'s timestamps on every unchanged node, so its diff from `main` is the two
new nodes, this design and this review. `trace_graph.json` gains the same two nodes and their edges as at `d5db0f7`;
only the totals and this review's list of passes differ. The KG query is still `kg:4bdac5512815` (`agentsmith gate kg
impact --staged`). This record gains this pass, and its sign-off's `Fixtures re-pinned:` line names the new base.
Nothing in the design needs a change.

## Pass 29 — findings: 0

The author of `.agent-rfc/designs/mutation-shards-required.md` (reviewed in `.agent-rfc/reviews/mutation-shards-required.md`)'s check of this design against that change, which edits `.github/workflows/self-test.yml`, `scripts/test/test_mutation_check_scope.py` and `scripts/test/test_required_check_name.py`, all in this design's scope. Design only here, so the text was read for what it says of the shards. I5 and Invariant 5's Enforcement say a required curated-mutations check runs one mutant per entry: that holds, and more directly, since each shard is now required by its own name (`Curated mutations (shard N/4)`) rather than through `Python scripts/runtime/examples`. I3's `--check-kg` step stays in that job, which is still required. Invariant 4's shard selection (`--changed-since`) is unchanged. No text here says the Python job waits for the shards.

## Pass 30 — findings: 0

A check of this design against the 4.1.0 release's Pass 19 change (`.agent-rfc/reviews/release-4-1-0.md`), which edits
`scripts/test/test_lock_install.py`, in this design's scope (`scripts/test/**`). The change replaces a hand-rolled
`spec_from_file_location` loader with patches of `_shared.__file__` and `sys.executable`; it adds no gate, oracle or
graph rule, so nothing this design specifies changes. It is, though, an instance of the class this design's Problem names
"a local green that CI does not reproduce": the release's local suite ran while the new test was untracked, and
`test_scripts_has_exactly_one_script_loader`, which lists `git ls-files`, failed only in CI. That is what rule 11 ("Do
not run tests before `git add`") and `ci_tree.py`'s `untracked_tests` step are for; neither is built yet, so the release
record says how it ran this time (every change staged first). Nothing in the design needs a change; the case strengthens
the reason to build `ci_tree.py`. The `KG query:` line below now names this commit's scope (`agentsmith gate kg impact
--staged`), as the commit gate requires of each record a commit cites; the design's own commit's query was
`kg:4bdac5512815`.

## Pass 31 — findings: 0

A check of this design against `.agent-rfc/designs/dep-1-orjson.md`, which adds
`scripts/test/test_pipeline_runs_on_its_lock.py` in this design's scope (`scripts/test/**`). The first version asserted
the reported package ("the lock pins no orjson"), against rule 4. That review's Pass 7 replaced it with the invariant:
every distribution the locked pipeline loads is pinned by one of the two locks. A hand mutant that drops one pinned
distribution fails it. Its expected values come from the lock files, not from the code under test (rule 5). It was
staged before the suite ran (rule 11). Nothing in this design needs a change. If PR #142 is rebased onto this, its
Pass 31 becomes Pass 32. The `KG query:` line below names that change's scope, as the commit gate requires; it was `kg:00ead35a0264`.

## Pass 32 — findings: 0

A check of this design against `.agent-rfc/designs/agentic-tags-reach-every-report.md`, which adds
`scripts/test/test_security_port_agentic.py` and two tests to `scripts/test/test_security_evidence_pack.py`, in this
design's scope (`scripts/test/**`). The tests assert the invariant, not the reported instance: every tag the registry
declares reaches the port's answer (checked on `SEC-PROMPT-001` and on a tenant control the test writes), and an
entry reads "not covered by any control" only when no registry control carries its tag, on a full pack, a smoke pack
and the harness's own smoke run. Each of the six changes was removed by hand and a named test failed. The new test
file was staged before any suite ran, per rule 11. Nothing in this design needs a change. The `KG query:` line below
names that change's scope, as the commit gate requires; Pass 31's was `kg:4074d38eb7b3`. This was Pass 31 before
PR #142 was rebased onto `ecc2ad4` (DEP-1), which took that number.


## Pass 33 — findings: 0

A check of this design against `.agent-rfc/designs/fresh-install-says-what-it-needs.md`, whose tests are in this
design's scope (`scripts/test/**`, `agentsmith/test/**`). Rule 4: the new checks are stated over classes, not the
reported strings: no tracked file a user reads or runs gives `ollama pull` more than one model (every `.md`, `.sh`,
`.py`, `.yml`, `.yaml`, but not the CHANGELOG or `.agent-rfc/` records, which quote it as history; the `.yaml` case
found `agentsmith/models.yaml`, that review's Pass 4); every image in the stack is pinned by digest unless it is in a `FLOATING` set that may only
shrink; every line that fails `agentsmith check` says ❌, in each mode; every package doctor requires is one a lock
pins, with no exemption. One test checks the installer's own next-steps line by its text: it is the fix's presence,
and the class is the documents test above. Rule 5: expected values come from the Compose file, the locks and lists
written in the tests, never from the code under test. Rule 11: every new test was staged before the suite ran. Each
new or changed test failed on `main`'s code first (18 failed). Nothing in this design needs a change. The `KG query:` line below names this change's scope, as the commit gate requires; it was `kg:eea5b5a0ef34`.

## Pass 34 — findings: 0

A2b (`documented-minimums-and-temporalio-pin`): scripts/test/test_requirement_ranges.py — added NODE-1 documented-minimums and PIN-1 shrinking-baseline tests for A2b. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 35 — findings: 0

Re-reviewed for Phase A slice A3 (`production-signal`, 2026-12-13) over agentsmith/test/* (A3 unit/contract tests for S2-1/S2-11/S2-21/S2-22); invariant checks unchanged.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one transition function for hook, CI and sweep; one approval matcher (`_bound`, `_cited`); one test-id resolver (`test_id_resolves`, B2); one pytest-command predicate.
Group 2 · Quality / safety — [x] checked — every rule fails closed where it cannot read its input (shallow base, unknown `knowledge_graph` value, unreadable stores re-initialise as today).
Group 3 · Architecture / hygiene — [x] checked — changes stay in the existing gate modules; test selection at push dropped rather than built unused.
Group 4 · Process — [x] checked — design only; every owner decision recorded in B7 with where it is written; row 17 left open for the owner.
Group 5 · Intuitive UI — [x] n/a — no screen; the portal lockout (A8) is timing only.
Group 6 · Signal integrity — [x] checked — a stamp names its tree's digest; collection is proved; "could not run" is a note, never a pass.
Group 7 · Auth & session integrity — [x] checked — approvals are fresh and bound to what they unlock (decisions 5, 8); the lockout audit no longer leaks which names exist (A8).
Group 8 · Security engineering — [x] checked — SEC-CIAGENT-001's evaluator answers only what it models; the caller side reports event text to any reusable workflow (6b).
Group 9 · Regulation & compliance — [x] checked — the compliance declaration's weakenings each need a bound approval; the change log keeps recording them.
Group 10 · Code optimisation — [x] checked — the stamp runs the full suite in parallel (owner, 2026-11-26), measured at 211–220 s here; graphs rebuild in 1–3 s.

Defect kind and siblings checked: the four classes in the design's Problem table; siblings listed per invariant (hook, CI, sweep; Python and portal tests).
Tests added: none in this commit (design only); each build commit names its tests and mutants.
Reproduced before fixing: n/a (design only).
Mutation-checked: no — design only; each build commit lists its hand mutants and runs `mutation_check.py --changed-since`.
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` (the new design and this review are nodes), rebuilt on `main` at `a528bcd` (Pass 28).
Performance measured: n/a (design only); the research report's figures are quoted where used.
Security gates: n/a in this commit.
Compliance evidence: n/a.
Manual-only levers: `independent-oracle` and `generated-not-reported`, checked by reading each invariant's oracle and case families.
Gates run: the gate's design check (`active_designs`: no errors); `verify_system.py --check-kg`; `trace_graph.py --check`; `scripts/test/test_private_names.py`; the commit hook when committed; `process_gate.py ci --base origin/main --head HEAD` after it.

Levers reviewed: `fix-the-class-not-the-case`, `independent-oracle`, `generated-not-reported`, `judge-the-ends`, `rebuild-dont-add`, `each-entry-mutated`, `collected-and-counted`, `claim-names-its-test`, `grep-for-siblings`, `gate-integrity`, `identity-not-label`, `outage-is-not-a-finding`

The scope hash this sign-off carried was `kg:07cf56db021e`; the gate reads the record's first `KG query:` line, so the current one is in the last sign-off below.

## Pass 36 — findings: 0

A4 (`eval-verdicts`): `S2-3` no_verdict validation in `scripts/run-evals.py` and `scripts/verify_judge_route.py`, judge calibration mismatch visibility (`calibrated_for`, `judge_calibration_warning`, launcher warning in `.githooks/process-gate`), and `S2-18` empty-input calibration cases in `fixtures/judge_calibration_base.json`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 37 — findings: 0

A5 (`safety-switches`): off-profile kill switch (`AGENTSMITH_STOP` + `compliance_stop` when `DATABASE_URL` declared, warn-and-allow on DB unreachable; `complete_stream` parity), MCP drift check (`mcp_pin.static_problems`) in `process_gate.py` for every tenant, and https-or-loopback enforcement on model egress (`llm_gateway.py`, `provider_dispatch.py`, `cost_router.py`). Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 38 — findings: 0

A5 follow-up (`safety-switches`): extracted `load_module_from_path` in `scripts/_shared.py` so `scripts/process_gate.py::_mcp_problems` keeps `spec_from_file_location` single-sourced in `_shared.py`. Checked against `docs/review-levers.md`; no regressions. Nothing new.

## Pass 39 — findings: 0

A6 (`code-health-v1`): warning-only code-health size/complexity budgets in `workflow-templates/ci-python-fastapi.yml` and `workflow-templates/ci-ts-react.yml` (D5), plus `portal/` ESLint (`eslint-config-next`, `npm run lint`, code-health rules at `warn`) wired into `.github/workflows/self-test.yml` and `THIRD_PARTY_LICENSES.md`. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 40 — findings: 0

A7 (`article50-marking`): `compliance.marking_headers()` wired into `agentsmith/runtime_server.py` (`POST /v1/complete`), `examples/oil-price-agent/` (plus migration to `agentsmith.*` package imports), and `.github/scratch-tenants/apps/python-dubai-gov/app/workflows.py`; `scripts/trace_graph.py` surfaces `marking_callers` and `marks_output` derived edges. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 41 — findings: 0

A9 (`release-4-1-1`): `.agent-rfc/fixtures/trace_graph.json` rebuilt for release 4.1.1 (overlapping this design's scope). Checked against `docs/review-levers.md`; `scripts/trace_graph.py --check` passes; no regressions to this design's scope. Nothing new.

## Pass 42 — findings: 0

P1 (`install-conformance-and-trace-flush`): pinned `contract/gate/v1/cases.json` and `agentsmith conformance --port gate` in release build/install checks, added `agentsmith.tracing.flush_tracing()`, prevented open-pipe stdin hangs in `agentsmith/cli.py::_cmd_security()` and `scripts/security_port.py`, and refreshed KG/trace graphs. Checked against `docs/review-levers.md`; targeted and full pytest, `ruff check .`, and `mypy` pass; no regressions. Nothing new.

## Pass 43 — findings: 0

Re-reviewed `scripts/test/test_compliance_port.py` against `docs/review-levers.md` for P2 (`portal-audit-coverage-evidence`, `.agent-rfc/designs/portal-audit-coverage-evidence.md`): `portal/test/auditCoverage.test.ts` (0 ESLint errors/warnings, wired into `portal/package.json` `npm test`) closes `OB-AUDIT-COVERAGE` and `KNOWN_PROVIDER_GAPS` in `scripts/compliance_port.py` with updated regression tests in `scripts/test/test_compliance_port.py` (42 passed). No regressions to this design's invariants.

## Pass 44 — findings: 0

Phase B Slice 2 (`python-dry-shared-helpers`): agentsmith/adopt.py, agentsmith/cli.py, scripts/process_gate.py, scripts/mutation_check.py, and agentsmith/test/test_stdlib_helpers.py updated for DRY shared helpers with hook_payload and security_contract mutation suites re-targeted and 21/21 caught. Checked against `docs/review-levers.md`; no regressions to this design's scope. Nothing new.

## Pass 45 — findings: 0

Re-checked for Slice 3a (`split-process-gate`): `scripts/process_gate.py` decomposed into `scripts/gate_{config,artifacts,records,change,sweep,ci}.py` with all public/tested-private symbols re-exported, monkeypatch targets preserved, `GATE_FILES` extended, `mutation_check.py` re-targeted (76/76 caught across 9 suites), `ruff check .` 0 errors, `mypy` 0 issues, and full `pytest` green (3,658 passed, 23 skipped; `test_context_budget.py` cleared once committed). Nothing new in this review's scope.

## Pass 46 — findings: 0

Re-checked for Slice 3b (`split-mutation-check`): `Mutation`, `Suite`, and `CATALOGUE` extracted verbatim into `scripts/mutation_catalogue.py` and re-exported from `scripts/mutation_check.py` (2,731 → 638 LOC, 0 Ruff `C901`/`PLR091x` findings down from 5). `--list` parity matches all 37 suites identically; 144/144 targeted tests, `ruff check .`, and `mypy --python-version 3.12` pass. Nothing new in this review's scope.

## Pass 47 — findings: 0

Re-reviewed scripts/test/test_telemetry_contract.py after Slice 3c (`split-llm-gateway`): module decomposition preserves all public symbols, re-exports, telemetry/span attributes, kill-switch and egress invariants, `REVIEWED_DYNAMIC` inventory, and `mutation_catalogue.py` targets (`degraded_defaults` 12/12 + `ops_contract` 7/7 caught). See `.agent-rfc/reviews/split-llm-gateway.md`.

## Pass 48 — findings: 1

Commit B1 of this design (`docs(rules): four pillars and a lever group carry the invariants`, Phase B burn-down
`s44`), built on `main` `55c0bbd` on 2026-12-21. The owner re-sequenced the build on 2026-12-21: PR-1's B1 and B2 had
not been built (#121 carried the design only), and A2 and A1 need B2's `test_id_resolves` and `Ran on:` parse, so B1
is built first and B2, A6, A7, A1 and A2 follow, one session each. Reviewed against `docs/review-levers.md` over the
staged diff: `templates/agent-rules.yaml` (1.1.0; P4, P13, P14, P15 design questions and appended rule sentences,
word for word from "B1 — The text"; the `design_start` line), `templates/governance.json` (regenerated with
`generate-ide-config.py --registry`; `--check-only` passes), Group 11 in `docs/review-levers.md`,
`docs/review-lever-notes.md` and `docs/design-review-checklist.md`, `docs/validation-checklist.md`, the two render
tests, `docs/DESIGN.md` and `CHANGELOG.md`.

Three places where the design's text had gone stale since c7da273, each resolved so that every statement is true at
this commit (the owner set these defaults through the session that started this one and can override them):
1. **Step 2 numbering.** The design says Step 2 "gains items 5–8"; `143ac82` since filled 5–10. The four items are
   10–13, and "Manual-only levers" moves to 14.
2. **`agentsmith gate tree` does not exist yet** (B3's verb; `scripts/ci_tree.py` is A1). Item 12 prints the
   hand-typed export from "Order of work" instead (`runnable-docs`); switching it to `agentsmith gate tree` is B3's.
3. **"Groups 8–11 are checked by the gate where `invariants` is on" is false until B2** builds that check
   (`docs-match-behaviour`). It is left out of B1 and goes in with B2. With it, the Step 4 `Oracle:` and `Ran on:`
   lines go to B2 too, which parses them. Step 4 gains only the Group 11 line here, and the existing "not
   gate-checked" paragraph now says Groups 8–11 and names B2.
A fourth of the same kind: item 13 says each changelog bullet "names the test that proves it" rather than "has its
`## Claims` line", since the `## Claims` section is A2's and does not exist yet.

Finding 1 (`runnable-docs`, `environment-parity`): `docs/validation-checklist.md` is vendored into tenants
(`scripts/test/test_design_and_validation_docs.py::test_installer_vendors_the_two_docs`), and item 12's export ends in
AgentSmith's `python3 -m pytest -q` without saying so; a tenant on another stack would run the wrong command. Fixed:
the item names it as AgentSmith's command and tells a tenant to run its own there.

Checked and clean:
- `prove-it-fails-first`, `each-entry-mutated`: both new tests fail on `origin/main`'s `agent-rules.yaml` (10 of 10
  failed). Each mutant the design names was applied by hand to the yaml and killed: the `design_start` line removed
  (6 failed: the five rule files and the `efficiency_stack` skill); each of the four appended sentences removed in turn
  (1 failed each).
- `independent-oracle`: the expected sentences are written in the test, never read back from the yaml; the registry
  and three rendered rule files are each checked.
- `grep-for-siblings`: no other tracked file holds the old P4, P14 or P15 questions (`git grep`); `governance.json` is
  the only compiled copy, and `generate-ide-config.py --registry --check-only` pins it. `docs/DESIGN.md`'s
  "(6 groups)" was stale since Groups 7–10 and now says 11.
- `minimal-host-dependency`, budget: the largest rendered rule file is `GEMINI.md` at 2,831 of 3,000 estimated tokens
  (2,607 before; +224, as the design estimated); `scripts/test/test_context_budget.py` passes and its limits are
  unchanged.
- `declared-vs-enforced`: nothing reads the `## Invariants` section yet; the CHANGELOG bullet says so and names B2.
- The lever slugs are 8 new and none collides with the 105 existing (`test_lever_notes.py`,
  `test_lever_references.py`, `test_design_and_validation_docs.py` pass).

## Pass 49 — findings: 0

Re-read the fixed item 12 and the whole staged diff after Pass 48's fix. Nothing new.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one source (`templates/agent-rules.yaml`) renders every rule file and `governance.json`; the export command is the design's own, not a second variant.
Group 2 · Quality / safety — [x] checked — no runtime code changes; the yaml still parses with the generator's loader and `--check-only` passes.
Group 3 · Architecture / hygiene — [x] checked — no pillar added (a new pillar would refuse every tenant's active designs); docs say only what is true at this commit.
Group 4 · Process — [x] checked — built in the owner's re-sequenced order (B1 first); the stale design text resolved by named defaults, recorded in Pass 48.
Group 5 · Intuitive UI — [x] n/a — no screen.
Group 6 · Signal integrity — [x] checked — the render tests fail on `main` and on each mutant; nothing claims enforcement before B2.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] n/a — no input, secret, subprocess or build change.
Group 9 · Regulation & compliance — [x] n/a — no data, evidence or AI judgement change.
Group 10 · Code optimisation — [x] checked — rule-file size measured: 2,831 of 3,000 tokens in the largest file.
Group 11 · Invariants, not instances — [x] checked — `independent-oracle` (expected text in the test), `each-entry-mutated` (one mutant per appended sentence and the design-start line), `claim-names-its-test` (each CHANGELOG claim names its test).

Defect kind and siblings checked: rule text that no rendered file carries; every renderer (five rule files, the `efficiency_stack` skill, the registry) checked; no other copy of the old questions in the tree.
Tests added: `scripts/test/test_generate_ide_config_governance.py::test_every_ide_rule_file_names_the_invariants_section` (6 cases), `::test_the_four_pillars_carry_the_invariants` (4 cases).
Reproduced before fixing: yes — both tests fail on `origin/main`'s yaml (10 failed).
Mutation-checked: yes — five hand mutants on the yaml, each killed (Pass 48); `scripts/mutation_check.py --allow-dirty tenant_adopt` (the one suite whose files this commit touches, `templates/governance.json`): 18 mutations, all caught.
Fixtures re-pinned: `templates/governance.json` (regenerated); `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` rebuilt with unchanged nodes' timestamps kept.
Performance measured: n/a — documentation and rules text; rule-file token size measured above.
Security gates: `ruff check .` and pinned `mypy` on the staged tree.
Compliance evidence: n/a.
Manual-only levers: `runnable-docs` — the item 12 export was run as printed on this commit's staged tree for the full suite.
Gates run: full `pytest` on a one-commit, tagless export of the staged tree (Step 2 item 12's command, as printed); `ruff check .` (0.15.20); `mypy` (1.14.1, `requirements-lint.txt`); `generate-ide-config.py --registry --check-only`; `trace_graph.py --check`; `verify_system.py --check-kg`; the commit hook; `process_gate.py ci --base origin/main --head HEAD` after it
Ran on: n/a — ci_tree.py arrives in A1

This sign-off's scope hash (B1, `aca2a7d`): `kg:aa59a2ed96ba` — prose since B2, so a gate that reads a record's first `KG query:` line reads the newest.

## Pass 50 — findings: 0

Re-reviewed after Phase B Slice 3d (`split-cli`): `agentsmith/cli.py` is a facade over `cli_scaffold.py` ← `cli_tenant.py` ← `cli_conformance.py`/`cli_parser.py`, imports one way (pinned by `agentsmith/test/test_cli_layering.py`). Every subcommand, flag, exit code, signature, re-export and monkeypatch target on `agentsmith.cli` is preserved; the moved `mutation_catalogue.py` entries are re-targeted and caught (116/116 caught across the 10 affected suites). Checked against `docs/review-levers.md`; nothing new in this design's scope. See `.agent-rfc/reviews/split-cli.md`.

## Pass 51 — findings: 4

Commit B2 of this design (`feat(gate): a design states its invariants`, burn-down `s44`), built on `main` `234de7c`
on 2026-12-22, reviewed against `docs/review-levers.md` over the working diff: `scripts/gate_models.py`
(`check_invariants`, `test_id_resolves`, `GATED_SIGNOFF`, `check_gated_signoff`, `_last_signoff_section`),
`scripts/gate_config.py` (the `invariants` key), `scripts/gate_records.py`, `scripts/gate_change.py` and
`scripts/process_gate.py` (every route passes the mode), `agentsmith/machine/governance.py` (the skeleton),
`agentsmith/architectures.py` (the scaffold design), the new `scripts/test/test_invariants_section.py`, and the
B1-deferred Step 4 lines and note in `docs/validation-checklist.md`.

Callers of `check_design(` and `check_review(` (`grep -n "check_design(\|check_review(" scripts/*.py agentsmith/*.py
agentsmith/machine/*.py`), each now passing `config.invariants_mode`: `gate_change._check_design_trailer` (hook, `ci`,
sweep), `gate_records.active_designs` (edit gate, stop, session start), `gate_change._check_review_trailer` (hook,
`ci`, sweep) and `process_gate._review_staleness_problem` (stop, with the working-tree reader). `review_summary` (the
dev record) takes the mode and reader too, so `signed_off` says what the gate says.

1. `failure-is-not-a-result`, pre-existing: **a blank sign-off field read the next line as its value.** The field
   pattern was `:\s*(.*)$`, and `\s*` crosses the newline, so a blank `Mutation-checked:` above
   `Fixtures re-pinned: n/a` passed with the value `Fixtures re-pinned: n/a`. Found writing
   `test_the_last_signoff_is_read_for_the_new_lines`. Fixed in `gate_models._field`.
2. `implemented-not-invoked` on the fix itself: **the first fix (`[ \t]*`) refused a value written as a bullet list
   under its field**, the form `.agent-rfc/reviews/coding-agent-tokens.md` uses for `Gates run:`. The stop hook caught
   it on this tree. `_field` now reads the field's line, or the bullet list directly below it, never the next field;
   `test_a_field_is_its_line_or_the_list_below_it_never_the_next_field` pins all three shapes.
3. `one-verdict`, `untrusted-input-is-hostile`: **an `Oracle:` id outside the repository resolved on one route only.** The stop
   route reads the working tree (`root / path`), so `../x.py::t` or `/abs/x.py::t` could read a file outside the
   repository, where the commit and CI readers (`git show`) answer None. `test_id_resolves` now refuses absolute
   paths and `..` segments; `test_an_oracle_id_outside_the_repository_never_resolves`.
4. `grep-for-siblings`: **the design's scope predated Slice 3a**, which split `process_gate.py` into `gate_config.py`,
   `gate_records.py` and `gate_change.py`; the commit gate would refuse them as uncovered. Added to the scope.

The mode AgentSmith sets is the owner's to confirm (B6 says `enforce`). Measured on this tree: 49 of the 50 active
designs lack the section, and 48 of those already have their commits on `origin/main`. With them listed, session
start is 3,145 (report) or 3,243 (enforce) estimated tokens against the 1,200 that
`test_the_session_start_message_stays_within_its_budget` allows (1,187 with the mode off).

## Pass 52 — findings: 0

Re-read the whole staged diff after Pass 51's fixes, and after the owner chose option 1 on 2026-12-22 ("Build option
1"): `"invariants": "enforce"` in `.agenticframework/process-gates.json`, as the B6 row says, and the 48 active designs
whose commits are on `origin/main` set to `status: done` in this commit. `compliance-readiness` (no commit on main) and
this design stay active. Rebuilt on `66f2ec2` after #171 merged: its design, `stale-cli-comments`, shipped there and is
closed here too (49 in all). Measured before the choice: with the 50 designs listed, session start was 3,243 estimated
tokens under `enforce` against `test_the_session_start_message_stays_within_its_budget`'s 1,200; with two, 686. Closing
them is also what the edit gate already wanted: with the mode off, the same 499 gated files are uncovered once they are
closed, so 327 files were editable only because shipped designs were never closed.

Checked and clean:
- `prove-it-fails-first`: `scripts/test/test_invariants_section.py` cannot import on `origin/main` (no
  `check_invariants`, `test_id_resolves`, `GATED_SIGNOFF`, `invariants_notes`); `test_a_field_is_…` fails on `main`'s
  `_field` (the blank field passes).
- `each-entry-mutated`: 36 hand mutants, one per branch the design names plus this build's own, each applied to the
  staged tree and killed by `test_invariants_section.py` (runner and output in the session scratchpad): each of rules
  1–6 removed; `todo` dropped; the scaffold's `none —` line removed; the mode not passed by each caller
  (`_check_design_trailer`, `active_designs`, `_check_review_trailer`, `_review_staleness_problem`, `describe_records`);
  the default changed from `off`; an unknown mode accepted; the design and sign-off mode checks removed; each of
  Groups 8, 9, 10 and 11 dropped from `GATED_SIGNOFF`; the `Ran on:` parse skipped; resolution by path only; the
  outside-repository guard removed; the first sign-off read for the groups and `Ran on:`, for `Mutation-checked:` and
  for `KG query:`; `kg_problems` reading the whole text; the field reading the next line; the list form dropped; the
  skeleton's section dropped; the session-start sentence and the report marker dropped; report notes dropped. One
  survived its first run (`_check_review_trailer` not passing the mode: the route test used a complete review);
  `test_a_seven_group_signoff_on_the_commit_routes` was added and kills it.
- `independent-oracle`: every expected message and table is written in the test; the route tests run the real hook,
  `ci`, sweep, edit gate, stop and session start in fixture repositories.
- `grep-for-siblings`: every caller of `check_design(` and `check_review(` passes the mode (Pass 51); `review_summary`
  and `kg_problems` read the `KG query:` through one function (`kg_query`).
- `docs-match-behaviour`: Step 4's note and lines, `docs/process-gates.md`'s new section, and the CHANGELOG say what
  the code does; each CHANGELOG claim names its test.
- `declared-vs-enforced`: until A1 ships `scripts/ci_tree.py`, `Ran on:` is parsed but not compared with the tree's
  digest, and `n/a — <why>` is accepted on either line whatever the design's section says (design, B6). This sign-off
  uses that form.
- `minimal-host-dependency`, budget: session start on this tree is 690 estimated tokens of 1,200.
- `consistent-auth-gates`: under `enforce` the edit gate, stop and session start see the same `active_designs`
  verdict; the hook, `ci` and the sweep the same `check_change`.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one resolver (`test_id_resolves`), one sign-off field reader (`_field`), one group-line check (`_group_problem`) for Groups 1–11, one `KG query:` reader for the gate and the dev record, one invariants finding function read as errors or notes.
Group 2 · Quality / safety — [x] checked — an unknown mode is a config problem, never "off"; an `Oracle:` id outside the repository never resolves; no reader, no resolution.
Group 3 · Architecture / hygiene — [x] checked — the section is a config key, not a registry section, so no tenant is refused by an upgrade; the code stays in the existing gate modules.
Group 4 · Process — [x] checked — built in the owner's re-sequenced order; the mode and the closing of shipped designs are the owner's choice of 2026-12-22, recorded in Pass 52.
Group 5 · Intuitive UI — [x] n/a — no screen; every refusal names the section, the item or the line, and what to write.
Group 6 · Signal integrity — [x] checked — a blank field is blank, not its neighbour; report lists exactly what enforce refuses; a design's `none —` is listed in every mode.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] checked — record text is untrusted input: test ids are read only inside the repository, by the route's own reader.
Group 9 · Regulation & compliance — [x] n/a — no data, evidence or AI judgement change.
Group 10 · Code optimisation — [x] checked — session start measured at 690 of 1,200 estimated tokens; each resolution is one read of one file.
Group 11 · Invariants, not instances — [x] checked — `independent-oracle` (expected values in the test), `each-entry-mutated` (36 hand mutants, one per branch and per `GATED_SIGNOFF` entry), `judge-the-ends` (the mode is read at the commit), `claim-names-its-test` (each CHANGELOG claim names its test).
Oracle: `scripts/test/test_invariants_section.py::test_each_fault_is_named`, `scripts/test/test_invariants_section.py::test_each_mode_on_each_route`, `scripts/test/test_invariants_section.py::test_a_seven_group_signoff_on_the_commit_routes`, `scripts/test/test_invariants_section.py::test_an_oracle_id_that_does_not_resolve_is_refused`, `scripts/test/test_invariants_section.py::test_the_last_signoff_is_read_for_the_new_lines`
Ran on: n/a — ci_tree.py arrives in A1

Defect kind and siblings checked: a rule stated in prose that no gate reads; every route (hook, `ci`, sweep, edit gate, stop, session start, dev record) passes the mode; a sign-off field read across lines in `check_signoff` and the new checks alike.
Tests added: `scripts/test/test_invariants_section.py` (70 cases); `scripts/test/test_process_gate.py`'s fixture config turns `invariants` off for the fixtures that predate it.
Reproduced before fixing: yes — the blank-field defect (Pass 51 finding 1) passes on `origin/main`'s `_field`; the new tests cannot import there.
Mutation-checked: yes — 36 hand mutants, all killed (Pass 52); `scripts/mutation_check.py --allow-dirty --changed-since origin/main`: 131 mutations across 16 suites, all caught (21 suites skipped, none of their files changed)
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` rebuilt, unchanged nodes keeping `origin/main`'s timestamps.
Performance measured: session start 690 estimated tokens (1,187 before, with 50 active designs and the mode off).
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, `requirements-lint.txt`, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: `runnable-docs` — Step 4's two lines are the forms the gate accepts (`test_ran_on_is_parsed`, `test_an_oracle_id_that_does_not_resolve_is_refused`).
Gates run: full `pytest` on a one-commit, tagless export of the staged tree (Python 3.11 with `requirements.lock`): 3741 passed, 23 skipped, 0 failed; `ruff check .`; `mypy`; `mutation_check.py --changed-since origin/main` (131 mutations, all caught); `trace_graph.py --check`; `verify_system.py --check-kg`; the commit hook; `process_gate.py ci --base origin/main --head HEAD` after it.

Levers reviewed: `independent-oracle`, `each-entry-mutated`, `claim-names-its-test`, `judge-the-ends`, `grep-for-siblings`, `one-verdict`, `failure-is-not-a-result`, `untrusted-input-is-hostile`, `docs-match-behaviour`, `declared-vs-enforced`, `consistent-auth-gates`

This sign-off's scope hash (B2's first commit): `kg:769761fa4cc9` — prose since its next commit, so a gate that reads a record's first `KG query:` line reads the newest.

## Pass 53 — findings: 4

An independent Opus 5.5 review of PR #172 (`.git/agentsmith/review-pr172.md`; 0 blockers, 2 should-fix, 6 nits,
1 pre-existing by design). Each finding below was reproduced in code before it was fixed; the remaining nits are
backlog `INV-B2`.

1. **S1 — `KG query:` was read only inside the last sign-off section, in every repository.** A commit appending a pass
   below a record's one sign-off writes its `KG query:` there: `mutation-shards-required.md` Pass 8 holds
   `kg:07cf56db021e`, which `origin/main` read and this branch read as nothing, so with `knowledge_graph` on a commit
   citing that review was refused whatever the `invariants` mode. That broke the CHANGELOG's "judged as before", the
   design's "for a record with one sign-off nothing changes", and the 0-finding passes this commit gave the
   overlapping reviews, which said behaviour where the mode is off was unchanged. Fixed: `kg_query` takes the newest
   `KG query:` from the last `## Sign-off` heading to the end (`_from_last_signoff`), and the whole text when there is
   no sign-off. Test: `test_a_kg_query_in_the_pass_after_the_last_signoff_is_read` (only after the sign-off: read;
   after and in it: the newest; before the last heading: never). `Mutation-checked:` stays read from the last sign-off
   as the design chose; for a record with one sign-off that is the reading `origin/main` had, and the CHANGELOG now
   names the exception.
2. **S2 — a placeholder was caught only as the whole answer, and the property was never checked.** The skeleton's own
   `- I1 — TODO: a property a test can check` passed once its three parts were filled in, and parts written `TODO.`,
   `tbd` or `TODO — fill in` passed. Fixed: `_PLACEHOLDER` refuses a property or part that opens with `todo`, `tbd` or
   `n/a`, or is `none` alone or as an escape (`none — …`); "None of the guards…" stays a property. `cases:` compares
   case-insensitively with the reported example. Tests: five new `FAULTS` rows, `test_the_skeleton_is_refused_until_answered`
   (three answered parts under a TODO property still fail), `test_a_property_may_start_with_none_of`.
3. **N3 — a NUL byte in an `Oracle:` id raised `ValueError` from git's reader** on the hook, `ci` and the sweep.
   Fixed: an id holding a control character does not resolve. Test:
   `test_an_oracle_id_with_a_control_character_is_refused_not_raised` (NUL, newline, DEL; git and working-tree readers).
4. **N5 — under `enforce`, a review with no sign-off was told so twice.** Fixed: `check_gated_signoff` returns nothing
   when there is no sign-off; `check_signoff` already says it. Test: `test_a_review_with_no_signoff_is_told_once`.

Checked again after the fixes: every design's `## Invariants` section in `.agent-rfc/designs/` still passes
`check_invariants`.

## Pass 54 — findings: 0

Over the fixes in Pass 53, against `docs/review-levers.md`:
- `each-entry-mutated`: 12 hand mutants over the new lines, all killed — the KG tail read as the last section, the
  first match taken, the whole text read, the first heading taken; the property check removed; the placeholder made
  exact, `tbd` dropped, the `none —` escape dropped, `none` made a word prefix (kills "None of…"); the reported example
  compared case-sensitively; the control-character guard removed; the no-sign-off message restored twice.
- `independent-oracle`: every expected hash, message and table is written in the test.
- `grep-for-siblings`: `kg_query` is the one reader for `kg_problems` and `review_summary`; `_PLACEHOLDER` is the one
  test for properties and parts; `check_gated_signoff`'s only caller is `signoff_additions`.
- `untrusted-input-is-hostile`: an id with a control character never reaches a reader.
- `docs-match-behaviour`: `docs/process-gates.md`, Step 4's note, the design's "Which sign-off is read" and the
  CHANGELOG say what the code now does; each claim names its test.
- `backlog-discipline`: N1, N2, N4, N6 and P1 are backlog `INV-B2`, each with what fixes it.


## Pass 55 — findings: 0

Rebuilt on `66f2ec2` (2026-12-23), after #171 merged on the owner's word, by cherry-pick; the PR's earlier head is
`refs/backup/pr172-pre-rebuild` (`b8bf967`). What changed in the rebuild, and what was checked:
- **Conflicts:** the two graph fixtures (rebuilt from each commit's staged tree, keeping the previous commit's
  timestamps), `CHANGELOG.md` (#171's entry and this PR's both kept) and this record's `KG query:` lines.
- **#171's design, `stale-cli-comments`, is closed** in the first commit with the 48 others (49 in all; Pass 52 and the
  CHANGELOG say so). Under `enforce` its free-form `## Invariants` would otherwise be listed as incomplete.
- **`KG query:` per commit, recomputed:** `kg:769761fa4cc9` for the first, this sign-off's for the second. Each earlier
  `KG query:` line is prose, so a gate that reads a record's first line (main's before this PR) and one that reads the
  newest after the last sign-off (this PR's) read the same hash, at each commit. That makes the old head's repair commit
  (`b8bf967`, Pass 55 there) unnecessary; it is not carried over.
- **Nothing else changed:** the code, tests and docs of both commits are byte-identical to `e783e1e` and `413291b`
  (checked with `git diff` of each pair, outside the fixtures, CHANGELOG, this record and the closed design).
- **Gates re-run on each rebuilt tree:** full `pytest` on the first commit's tree: 3744 passed, 23 skipped, 0 failed; on the second's: 3755 passed, 23 skipped, 0 failed.
  `mutation_check.py --changed-since refs/backup/pr172-pre-rebuild` (the suites whose files differ from the tested head,
  i.e. #171's): 112 mutations across 10 suites, all caught. `trace_graph.py --check`, `verify_system.py --check-kg` and `process_gate.py ci --base
  origin/main --head HEAD` on the rebuilt branch.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one `KG query:` reader (`kg_query`) for the gate and the dev record; one placeholder test (`_PLACEHOLDER`) for properties and parts; one resolver for `Oracle:` ids.
Group 2 · Quality / safety — [x] checked — a TODO property or a placeholder opening a part is refused by name; a review with no sign-off is told once.
Group 3 · Architecture / hygiene — [x] checked — the fixes stay in `gate_models.py` and `gate_records.py`; no new module or dependency.
Group 4 · Process — [x] checked — the owner asked for the fix commit on 2026-12-22 after the Opus review; Pass 53 records each finding, `INV-B2` the rest.
Group 5 · Intuitive UI — [x] n/a — no screen; the refusals name the item and what to write.
Group 6 · Signal integrity — [x] checked — the newest `KG query:` after the last sign-off heading is the one read; an earlier sign-off's never is; `off` judges a record with one sign-off as `origin/main` did.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] checked — record text is untrusted: an `Oracle:` id holding a control character never reaches git's argv.
Group 9 · Regulation & compliance — [x] n/a — no data, evidence or AI judgement change.
Group 10 · Code optimisation — [x] checked — `kg_query` scans the record once from the last heading; nothing added to session start.
Group 11 · Invariants, not instances — [x] checked — `each-entry-mutated` (12 hand mutants over the new lines, all killed), `independent-oracle` (hashes and messages written in the tests), `claim-names-its-test` (each changed CHANGELOG claim names its test).
Oracle: `scripts/test/test_invariants_section.py::test_a_kg_query_in_the_pass_after_the_last_signoff_is_read`, `scripts/test/test_invariants_section.py::test_each_fault_is_named`, `scripts/test/test_invariants_section.py::test_the_skeleton_is_refused_until_answered`, `scripts/test/test_invariants_section.py::test_an_oracle_id_with_a_control_character_is_refused_not_raised`, `scripts/test/test_invariants_section.py::test_a_review_with_no_signoff_is_told_once`
Ran on: n/a — ci_tree.py arrives in A1

Defect kind and siblings checked: a reading narrowed for every repository by a rule meant for one mode (`kg_query`; `Mutation-checked:` checked: one sign-off reads as before); a deny-list matched whole (`_PLACEHOLDER` now opens the text, for the property too); untrusted text reaching argv (`test_id_resolves`, the one path from a record to a git read).
Tests added: `scripts/test/test_invariants_section.py`, 11 more cases (81 in all): five `FAULTS` rows, `test_a_property_may_start_with_none_of`, `test_an_oracle_id_with_a_control_character_is_refused_not_raised` (3), `test_a_kg_query_in_the_pass_after_the_last_signoff_is_read`, `test_a_review_with_no_signoff_is_told_once`; `test_the_skeleton_is_refused_until_answered` extended.
Reproduced before fixing: yes — `mutation-shards-required.md` read as `None` by this branch's `kg_query` and `kg:07cf56db021e` by `origin/main`'s; `TODO.`, `tbd`, `TODO — fill in` and the skeleton's TODO property passed `check_invariants`; a NUL id raised from `_reader_at`.
Mutation-checked: yes — 12 hand mutants, all killed (Pass 54); `scripts/mutation_check.py --allow-dirty --changed-since HEAD`: 114 mutations across 11 suites, all caught (26 suites skipped, none of their files changed)
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` rebuilt from the staged tree; nodes unchanged since e783e1e keep its timestamps (on the rebuild: timestamps kept from the first commit).
Performance measured: n/a — no route gains work; session start unchanged at 690 estimated tokens.
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, `requirements-lint.txt`, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: full `pytest` on a one-commit, tagless export of the staged tree (Python 3.11 with `requirements.lock`): 3755 passed, 23 skipped, 0 failed on the rebuild on `66f2ec2` (3752 before it, Pass 55); `ruff check .`; `mypy`; `mutation_check.py --changed-since HEAD` (114 mutations, all caught); `trace_graph.py --check`; `verify_system.py --check-kg`; the commit hook; `process_gate.py ci --base origin/main --head HEAD` after it.

Levers reviewed: `independent-oracle`, `each-entry-mutated`, `claim-names-its-test`, `grep-for-siblings`, `untrusted-input-is-hostile`, `docs-match-behaviour`, `backlog-discipline`, `one-verdict`

This sign-off's scope hash (B2's second commit): `kg:74b481a84daa` — prose since A6's commit, whose sign-off follows.

## Pass 56 — findings: 5

A6 (invariant 3, "Rebuild, don't add"), built on `85b8037` after #172 merged. Levers: `rebuild-dont-add`,
`independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `grep-for-siblings`, `docs-match-behaviour`,
`gate-integrity`, `test-that-cannot-fail`, `untrusted-input-is-hostile`.

What was built: `map_codebase.build_graph` (reads no graph), `serialise` (one order, sorted keys, final newline),
`_parse` with a sha256-keyed parse cache in `<git dir>/agentsmith/kg-parse-cache.json`, `run_map` = build, carry
over another tool's nodes, write, save the cache; `local_knowledge_graph` writes no `last_modified`/`created_at` and
saves through `serialise`; `verify_system.tracked_only`, `_kg_compare` and `_graph_differences` replace `_kg_shape`,
and `check_kg_fresh`/`check_kg` compare the committed graph with a cache-less build and write only when it is stale.
`RUNS` edges, E10 and `test_a_script_named_by_path_is_a_dependent` are A7's (the design's commit table puts P4-R9 in
row 7); the "What the graph does not see" paragraph goes with them.

1. **The failure message lost the word "stale"** (`docs-match-behaviour`, `grep-for-siblings`): the provider's `kg
   check` is read by `test_kg_check_fails_a_stale_graph_and_passes_once_regenerated`, which looks for it. Now
   "knowledge_graph.json is stale — not what this tree builds:". Fixed; the vendoring mutant's anchor follows it.
2. **An import that reaches a file git ignores made an edge to a node no fresh runner has** (`rebuild-dont-add`): a hand
   mutant that kept such edges survived every test. `_build` now keeps an edge only when its target is a node of the
   build. Test: `test_an_import_of_a_file_git_ignores_makes_no_edge`; mutant added to the `kg_rebuild` suite.
3. **An import edge an older writer keyed `type` was carried over forever** (`rebuild-dont-add`): `run_map` judged
   ownership by `edge_type` alone, and `_kg_shape` had read `edge_type or type`. Both keys are read now. Test: the
   carry-over test's `{"type": "IMPORTS"}` edge; its mutant (`edge_type` only) fails it.
4. **A node with no `node_type` or no `id` was carried over as another tool's** (`untrusted-input-is-hostile`): an
   untyped leftover would have stayed in every build. Only a string id and a string type not the walk's are kept. Test:
   the same carry-over test's `{"id": "untyped"}`.
5. **`run_map`'s docstring said `verify_system.py` passes `force`** (`docs-match-behaviour`): it no longer does; only
   `agentsmith gate kg build` (`cli_conformance.py`) passes `--force`. Fixed.

Decisions made here, inside the design's room:
- **`purged` counts** the nodes the last graph held that the build does not make (the design wrote `purged` = 0); the
  three purge tests in `test_knowledge_graph.py` read it, and nothing is removed by it.
- **`_parse` returns the cache entry and whether the cache answered**, not a 3-tuple: the third element (script names)
  is A7's. The parsers take the bytes `_parse` hashed, so a parse is never paired with other bytes.
- **When git cannot list tracked files the check compares nothing and says so** (`_kg_compare` → "unknown"), as
  `_kg_shape` returning `None` did; an unreadable committed graph is now stale (regenerated), not "no graph yet".
- **Tests removed with what they described** (the design names the first two): `test_shape_ignores_mtime`,
  `test_shape_ignores_guardrail_created_at`; and `test_shape_ignores_symbol_order` (symbols keep source order, so a
  reorder is a real change), `test_shape_is_none_when_git_cannot_answer`, `test_missing_or_unreadable_graph_is_none`,
  `test_an_empty_graph_has_a_shape_and_is_not_none` and `test_the_gate_forces_a_full_rebuild`, each replaced by a test
  of `_kg_compare`'s answer or of the build the check uses (`test_nothing_is_compared_when_git_cannot_answer`,
  `test_an_unreadable_graph_is_stale_not_absent`, `test_a_missing_graph_passes_with_a_warning`,
  `test_the_check_builds_from_nothing_with_no_cache`). In `test_knowledge_graph.py`:
  `test_a_graph_built_by_another_parser_is_parsed_again_whole` (the design names it), and the P4-R8
  `test_any_edit_sequence_builds_what_a_fresh_tree_builds` and `test_the_check_fails_on_a_committed_edge_no_file_makes`,
  replaced by the generated test and by `test_the_check_fails_on_an_edge_no_file_has`.
  `test_walker_rebuilds_every_run_and_purges` stays: it asserts no removed mechanism.
- **Scope:** `scripts/mutation_catalogue.py` added to the design's scope; its `_kg_shape` mutants had to move.

Hand mutants, each applied alone and its test run (`scratchpad/mut/run3.py`), all killed: a file node's mtime (the
check on a current graph dirties the tree); a guardrail's `created_at` = now; `upsert_file` and `upsert_guardrail`
writing their times again; a `ProductionIncident` dropped by the walk; a carried-over edge to a gone file kept; an
unreadable graph read as absent; git that cannot answer read as nothing tracked; an import of an ignored file kept;
the `type`-keyed edge carried over. With the catalogue's `kg_drift_gate` (8) and `kg_rebuild` (9) suites, each design
mutant is in one of the two: `run_map` starting from the existing edges, the cache keyed by mtime (E12), only re-parsed
files resolved (E5), a clock value written, the `scripts/` root dropped, either TypeScript form no longer read, a step
removed from the generator, and the check building through `run_map` on the existing file.

## Pass 57 — findings: 0

A second pass over the whole diff, the same levers. Read again: every reader of `knowledge_graph.json` (`gate_kg`,
`trace_graph`, `gate_models`, `gate_config`, `adopt`, `sync`, `cli_scaffold`, `architectures`) — none reads
`last_modified`, `created_at` or the order of nodes; the published schema (`contract/gate/v3/knowledge_graph.schema.json`)
pins neither time; `kg check`'s contract (exit 1 when stale, regenerating in place) holds. The generated test's two
oracles share no code with `map_codebase` (the edge reader is `ast` and a regex in the test file; the other is a
fresh copy with new file times, built with no cache). Done means 1 and 2: `grep -n "add_import\|last_modified\|created_at\|has_node" scripts/map_codebase.py` prints nothing; the committed graph has no
`last_modified` or `created_at` and no edge from `portal/proxy.ts` to `portal/lib/constantTime.ts`. Done means 3 and
4: in the one-commit export, `verify_system.py --check-kg && git status --short` passes and lists no file, and the
CHANGELOG's counts are the ones it prints. Nothing found. After this pass, `ruff check .` on the export flagged one line of `scripts/mutation_catalogue.py` over 120 characters (the `type`-keyed anchor); it is split into two literals with the same value, every catalogue anchor still matches exactly once, and no other file changed.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one writer's format (`serialise`) for `map_codebase` and `AgentKnowledgeGraph`; one tracked filter (`tracked_only`) for both checks; one comparison (`_kg_compare`).
Group 2 · Quality / safety — [x] checked — an unreadable graph or cache fails open where it only saves work (the cache) and fails closed where it is the evidence (the committed graph is stale).
Group 3 · Architecture / hygiene — [x] checked — `build_graph` needs no networkx; no new module or dependency; the cache lives in the git dir, never tracked.
Group 4 · Process — [x] checked — the owner's build order (A6 after B2); RUNS edges left to A7 as the design's commit table says; `INV-A6` holds what is left.
Group 5 · Intuitive UI — [x] n/a — no screen; the check names the first five differences and says the graph was regenerated.
Group 6 · Signal integrity — [x] checked — the check compares bytes with a cache-less build from nothing; a current graph is never rewritten; "unknown" is said when git cannot list the tracked files.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] checked — the parse cache is local and keyed by each file's sha256; the check never reads it, so a planted entry cannot make a stale graph pass.
Group 9 · Regulation & compliance — [x] n/a — no data, evidence or AI judgement change.
Group 10 · Code optimisation — [x] checked — a full build here is 2.1 s from nothing and 0.7 s from the cache (measured 2026-12-24 on this checkout, 524 source files).
Group 11 · Invariants, not instances — [x] checked — `rebuild-dont-add` (the invariant itself), `generated-not-reported` (ten seeds of twelve steps from E1–E9, E11, E12), `independent-oracle` (a fresh copy, and an import reader in the test), `each-entry-mutated` (27 mutants), `claim-names-its-test` (the CHANGELOG names both tests).
Oracle: `scripts/test/test_kg_rebuild.py::test_any_edit_sequence_builds_what_a_fresh_tree_builds`, `scripts/test/test_kg_rebuild.py::test_the_generator_makes_every_step`, `scripts/test/test_kg_rebuild.py::test_the_graph_holds_no_clock_value`, `scripts/test/test_kg_rebuild.py::test_a_scripts_import_from_outside_scripts_resolves`, `scripts/test/test_kg_rebuild.py::test_export_from_and_dynamic_import_each_make_an_edge`, `scripts/test/test_kg_drift_gate.py::test_the_check_fails_on_an_edge_no_file_has`, `scripts/test/test_kg_drift_gate.py::test_a_check_on_a_current_graph_changes_no_file`
Ran on: n/a — ci_tree.py arrives in A1

Defect kind and siblings checked: a derived file built by adding to its last version (the walk's edges and nodes; siblings: the trace graph is already built whole by `trace_graph.py`, and its `--check` compares a fresh build); a value that depends on a clock (`last_modified`, `created_at`; `resolved_at` on a `ProductionIncident` is the incident's, set once by its tool, and carried over unchanged); a check that rewrites what it checks (`check_kg_fresh`, `check_kg`).
Tests added: `scripts/test/test_kg_rebuild.py` (10), `scripts/test/test_kg_drift_gate.py` rewritten (16), two catalogue suites (`kg_drift_gate` 8, `kg_rebuild` 9).
Reproduced before fixing: yes — on `85b8037`, `gate kg build` in a fresh one-commit export rewrote all 524 file nodes of the committed graph (`last_modified` is the checkout's mtime), and `touch scripts/gate_kg.py` then changed its bytes again; `check_kg_fresh` called `run_map` on every run, so it rewrote even a current graph.
Mutation-checked: yes — 10 hand mutants, all killed (Pass 56); `scripts/mutation_check.py --allow-dirty --changed-since origin/main`: 47 mutations across 6 suites, all caught (`vendoring_retired`'s 13 run again with `AGENTSMITH_DIR` the checkout, after its baseline failed against a machine install older than A6 — `INV-A6`)
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` rebuilt from nothing from the staged tree (no timestamps to keep); `.agent-rfc/fixtures/trace_graph.json` rebuilt from the same tree.
Performance measured: a full build 2.1 s, 0.7 s with the cache (2026-12-24, this checkout); the generated test about 14 s (`INV-A6`).
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, `requirements-lint.txt`, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: full `pytest` on a one-commit, tagless export of the staged tree (Python 3.11 with `requirements.lock`, `AGENTSMITH_DIR` the export): 3762 passed, 23 skipped, 1 failed — `test_the_committed_graph_is_what_the_tree_builds`, because the wrapped catalogue line (Pass 57) was copied into that export after its graphs were built; both graphs were then rebuilt from the final index and, on a fresh export, the 64 tests of `test_trace_graph.py`, `test_kg_rebuild.py`, `test_kg_drift_gate.py` and `test_knowledge_graph.py` pass; `ruff check .`; `mypy`; `mutation_check.py --changed-since origin/main`; `trace_graph.py --check`; `verify_system.py --check-kg` then `git status --short` (empty); the commit hook; `process_gate.py ci --base origin/main --head HEAD` after it.

Levers reviewed: `rebuild-dont-add`, `independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `claim-names-its-test`, `grep-for-siblings`, `docs-match-behaviour`, `gate-integrity`, `test-that-cannot-fail`, `untrusted-input-is-hostile`

This sign-off's scope hash (A6): `kg:0069155e651d` — prose since A7's commit, whose sign-off follows.

## Pass 58 — findings: 6

A7 (P4-R9, the design's commit 7), built on `7c89d95` after #173 merged. Levers: `rebuild-dont-add`,
`independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `grep-for-siblings`, `docs-match-behaviour`,
`ambiguous-signals`, `test-that-cannot-fail`.

What was built: `map_codebase._named_scripts` (every Python string constant ending in `.py`, cached with the parse;
`PARSER_VERSION` 4), `_script_edges` (the design's rule: the name if it is a mapped path, else `scripts/<name>` for a
bare name, never the file itself), `RUNS` in `_OWNED_EDGES`, `gate_kg._dependents` counting `RUNS`; step E10 in the
generator and a `RUNS` reader in the test file; `test_a_script_named_by_path_is_a_dependent`; the "What the graph does
not see" paragraph and a "Limits, stated" line in `docs/process-gates.md`.

1. **The trace graph would have called every `RUNS` edge an import** (`grep-for-siblings`, `ambiguous-signals`):
   `trace_graph.Builder.code` took every edge of the knowledge graph as `imports`. A `RUNS` edge is now a `runs` edge
   there, and the `imports` it hands on (which tests exercise which file) stay imports only.
   `test_imports_come_from_the_knowledge_graph_not_a_second_resolver` compares each type with the knowledge graph's
   and fails if the committed graph has no `RUNS` edge; a new `trace_graph` catalogue suite mutates the branch.
2. **`AgentKnowledgeGraph.impacted_files` counted importers only** (`grep-for-siblings`): the API's one-hop lookup and
   `kg impact` would have disagreed. Both types now; `test_impacted_files_counts_a_script_run_by_name`; mutant in the
   `knowledge_graph` suite.
3. **Two edges between one pair would collapse** (`rebuild-dont-add`): `AgentKnowledgeGraph` loads a simple digraph, so
   a file that both imports a script and names it would keep one of its two edges after any save. A pair joined by an
   import has its `IMPORTS` edge only; `test_a_file_that_imports_and_names_a_script_has_one_edge`; the oracle in the
   generated test applies the same rule.
4. **`local_knowledge_graph.py`'s module docstring said `IMPORTS` is the only edge a committed graph holds**
   (`docs-match-behaviour`). Corrected, and `docs/DESIGN.md`'s ontology, which said the same.
5. **Two catalogue anchors moved with this change** (`each-entry-mutated`): `files.append(...)` gained the script names
   and `STEPS` gained E10, so A6's mutants no longer matched. Re-anchored; every anchor matches exactly once.
6. **The generated comparison could pass with no `RUNS` edge seen** (`test-that-cannot-fail`): the test now counts the
   `IMPORTS` and `RUNS` edges it compared across the seeds and fails if either is zero.

Decisions made here: `scripts/trace_graph.py` is added to the design's scope (finding 1). The pass-4 report's counts
for the limits were measured at `4120dee`; the paragraph gives counts measured on this tree for the two kinds a grep
can count (45 references to `scripts/*.py` in 14 hook, workflow, YAML and shell files; 15 dynamic-import call sites
outside the tests) and the pass-4 counts, so dated, for the other two. On this tree 275 `RUNS` edges are made: 117 from
`scripts/mutation_catalogue.py` (its mutants anchor on those files' text, so it is a dependent of each), 43 from other
non-test files (pass 4 counted about 35 at `4120dee`), the rest from tests.

Mutants: the catalogue's `kg_rebuild` (14), `knowledge_graph` (5), `trace_graph` (1) and `kg_drift_gate` (8) suites,
28 mutations, all caught — `RUNS` left out of `_dependents`, no `RUNS` edge made, a bare name no longer reaching
`scripts/`, an imported pair also given a `RUNS` edge, a file naming itself, `impacted_files` importers only, a `RUNS`
edge read as an import in the trace graph, and A6's, re-anchored.

## Pass 59 — findings: 0

A second pass over the diff with the same levers. Read again: every reader of the graph's edges (`gate_kg`,
`trace_graph`, `local_knowledge_graph`, `verify_system`, `map_codebase`'s carry-over) — each either counts `RUNS` as a
dependency or compares edges whole; `contract/gate/v3/protocol.md` and its schemas define no edge type; the `RUNS`
reader in the test file shares no code with `map_codebase` (`ast` over the file, the rule written again from the
design). The cache's format changed (a `scripts` list), so `PARSER_VERSION` is 4 and an entry without the list is not
used. Nothing found.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one rule for a named script (`_script_edges`); `_dependents` and `impacted_files` name the same two edge types.
Group 2 · Quality / safety — [x] checked — an unparsable file names nothing, as it imports nothing; a name that is not a file of the tree makes no edge.
Group 3 · Architecture / hygiene — [x] checked — no new module or dependency; the trace graph gains an edge type, not a resolver.
Group 4 · Process — [x] checked — the owner's build order (A7 after A6); the limits written where `kg impact` is documented, as the design asks.
Group 5 · Intuitive UI — [x] n/a — no screen.
Group 6 · Signal integrity — [x] checked — a run is never reported as an import (trace graph); the generated test fails if it compared no `RUNS` edge.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] n/a — string constants are read, never run; nothing new crosses a trust boundary.
Group 9 · Regulation & compliance — [x] n/a — no data, evidence or AI judgement change.
Group 10 · Code optimisation — [x] checked — the names are read once per file and cached with its parse; the review scope grows by the files that run a changed script, and by `scripts/mutation_catalogue.py` for the 117 files it names.
Group 11 · Invariants, not instances — [x] checked — `generated-not-reported` (E10 in the generator), `independent-oracle` (a `RUNS` reader in the test), `each-entry-mutated` (28 mutants), `claim-names-its-test` (the CHANGELOG names both tests).
Oracle: `scripts/test/test_kg_rebuild.py::test_a_script_named_by_path_is_a_dependent`, `scripts/test/test_kg_rebuild.py::test_any_edit_sequence_builds_what_a_fresh_tree_builds`, `scripts/test/test_kg_rebuild.py::test_the_generator_makes_every_step`, `scripts/test/test_kg_rebuild.py::test_a_file_that_imports_and_names_a_script_has_one_edge`, `scripts/test/test_trace_graph.py::test_imports_come_from_the_knowledge_graph_not_a_second_resolver`, `scripts/test/test_knowledge_graph.py::test_impacted_files_counts_a_script_run_by_name`
Ran on: n/a — ci_tree.py arrives in A1

Defect kind and siblings checked: a dependency the graph did not see (scripts run by path; siblings: hooks, workflows, YAML, dynamic imports, parent packages, data files — documented as limits, not built); one edge type read as another (the trace graph); a one-hop lookup that disagreed with `kg impact` (`impacted_files`).
Tests added: `scripts/test/test_kg_rebuild.py` (3 more, 13 in all; E10 in the generator), `scripts/test/test_knowledge_graph.py` (1), `scripts/test/test_trace_graph.py` (the imports test also compares `runs`).
Reproduced before fixing: yes — on `7c89d95`, `gate_kg.impact` over the committed graph for `scripts/process_gate.py` lists 12 files, none that runs it by path; on this tree it lists 32, `agentsmith/cli_conformance.py`, `agentsmith/cli_scaffold.py` and `agentsmith/machine/governance.py` among the 20 added
Mutation-checked: yes — 28 mutations in the four KG suites, all caught (Pass 58); `scripts/mutation_check.py --allow-dirty --changed-since origin/main` (with `AGENTSMITH_DIR` the checkout, `INV-A6`): 53 mutations across 6 suites, all caught (33 suites skipped, none of their files changed)
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` rebuilt from nothing from the staged tree.
Performance measured: n/a — one more `ast` walk per Python file on a cache miss; the cache answers otherwise.
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, `requirements-lint.txt`, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: full `pytest` on a one-commit, tagless export of the staged tree (Python 3.11 with `requirements.lock`, `AGENTSMITH_DIR` the export): 3767 passed, 23 skipped, 0 failed; `ruff check .`; `mypy`; `mutation_check.py --changed-since origin/main`; `trace_graph.py --check`; `verify_system.py --check-kg` then `git status --short` (empty); the commit hook; `process_gate.py ci --base origin/main --head HEAD` after it.

Levers reviewed: `rebuild-dont-add`, `independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `grep-for-siblings`, `docs-match-behaviour`, `ambiguous-signals`, `test-that-cannot-fail`

This sign-off's scope hash (A7): `kg:a5e7078af871` — prose since A1's commit, whose sign-off follows.

## Pass 60 — findings: 0

A repair, for the gate the main checkout still runs (2026-12-25), as Pass 55 was for B2. That checkout's gate code is
from before B2 (`cdf04e1`), and its `kg impact` counts `IMPORTS` edges only, so for `91e71b2` it computes the scope
`kg:9c8321b9aa45`; the sign-off above carries `kg:a5e7078af871`, the scope A7's own code computes once `RUNS` edges are
dependents. Under the rules `91e71b2` ships it passes: the commit hook and `process_gate.py ci --base origin/main --head
HEAD` from the branch. No one `KG query:` line can satisfy both, since the two gates count different edges.

This commit carries `Repairs: 91e71b2cbe`, touches only this record (no gated path; the trace graph is unchanged),
and changes no code, test, fixture or verdict. The main checkout's sweep stops refusing
once it reads this repair; bringing that checkout up to date with `main` ends the disagreement for good.

## Pass 61 — findings: 7

A1 (invariant 4, the design's commit 1), built on `8aec649` after #174 merged. Levers: `independent-oracle`,
`generated-not-reported`, `each-entry-mutated`, `collected-and-counted`, `judge-the-ends`, `gate-integrity`,
`test-that-cannot-fail`, `ambiguous-signals`, `grep-for-siblings`, `docs-match-behaviour`, `untrusted-input-is-hostile`.

What was built: `scripts/ci_tree.py` (`export`, `gated_digest`, `untracked_tests`, `is_pytest_command`, the `-n` check,
`run_kind` and the last line, the stamp, `--print-selection` with `select_tests`, `readers`, `FULL_SUITE_TRIGGERS`,
`graphs_current`); `scripts/collection_check.py` (Python and TypeScript); `gate_history.record_ci_tree`/`last_ci_tree`;
`gate_config`'s `verified_tree` key and a config problem for an unknown `knowledge_graph`; `gate_sweep`'s
`graphs_current_problem`, `tree_verified_problem` and `push_verdict` on `cmd_sweep` (not `--report`) and
`gate_ci.cmd_push_decision`; the `Ran on:` digest comparison and the `n/a` rule (`gm.check_gated_signoff`, with
`digest` from `commit_verdict` and `check_commits`); AgentSmith's `verified_tree` in `enforce` with
`python3 -m pytest -q -n auto`; `-n auto` in CI's `python-behaviour` job; the portal's exit rule; three packages in the
lock. The design places `tree_verified_problem` in `process_gate.py`; since the split the push routes live in
`gate_sweep.py` and `gate_ci.py`, which are added to the design's scope with the two requirements files.

1. **A file pytest skips whole was reported as not collected** (`ambiguous-signals`): the first run on this tree named
   `agentsmith/test/test_pg_budget_live.py`'s two tests, which `pytest.skip(..., allow_module_level=True)` hides
   when there is no database. Such a file is read from pytest's `-rs` summary and named in a note; CI's job, which
   has the database, runs it. Same reading in `test_collection.py`.
2. **A test in a file pytest does not match was invisible to both readers** (`collected-and-counted`): both scanned
   only files named `test_*.py`, so renaming one hid its tests from the check too. Both now read every module under
   `testpaths` (conftest aside). Hand mutant: `git mv` of a test file to `kg_drift_gate_checks.py`, caught.
3. **`ci_tree.py`'s notes printed after the command's output** (`ambiguous-signals`): stdout was not flushed before
   the command ran. Flushed.
4. **`ci_tree.py` raised a traceback outside a git repository** (`untrusted-input-is-hostile`): now "not inside a
   git repository", exit 2.
5. **The gate fixture took AgentSmith's new `verified_tree`** (`test-that-cannot-fail`, reversed: every fixture push
   would have needed a full-suite stamp): `FIXTURE_CONFIG` drops it, as it turns off the other modes, and
   `GATE_FILES` gains the four modules the push rules import.
6. **A catalogue anchor moved with this change** (`each-entry-mutated`): `cmd_push_decision`'s `decision=` line now
   reads the push rules too; the `gate_contract_v3` mutant is re-anchored to remove the sweep's half of it.
7. **The design's Dependencies said "No Python package is added"** (`docs-match-behaviour`): the owner's decision 4
   (2026-11-26) adds `pytest-xdist` and `pytest-timeout`. Dependencies now lists them and `execnet` (all MIT), and
   `THIRD_PARTY_LICENSES.md` is regenerated (three lines).

Decisions made here, inside the design's room:
- **A1's `Ran on:` rules apply where the commit's config has `verified_tree` on.** The design introduces the digest
  comparison and "n/a only where the section is none" in A1, and says B2 to A7 accept `n/a`, but not how history is
  judged; a fresh clone's sweep re-checks local history with today's code, so B2, A6 and A7 would otherwise fail.
  Gate configs are read at each commit, so tying the rules to the key A1 adds judges each commit by the rule of its
  day. A tenant without `verified_tree` is unaffected.
- **The copy is committed with no hook** (`-c core.hooksPath=/dev/null`) and both dates at the epoch: a machine-wide
  hook that tags or pushes would otherwise give the one-commit tree history.
- **`agentsmith gates repair` shows the push rules**: it runs the same sweep as `.githooks/pre-push` ("the list a
  person reads is the list that is refusing their commit").
- **A runner that cannot list its files is a note**, like a package with no runner (`outage-is-not-a-finding`).
- `select_tests` diffs the index with `--cached` for `treeish` None (the design's command line compares the working
  tree); the stamp's `ran` is the command as received.

Incident: while wiring `digest` into `check_change`, a stray `"""` left `gate_change.py` unparsable; the pre-tool hook
then refused every command and edit, including the fix. The owner approved one command in the Terminal panel that
removed it (2026-12-27); nothing else was done outside the gate.

Hand mutants, each killed: a `test(...)` appended below `apps.test.ts`'s `process.exit` (the portal's new test); a
duplicated test name in `test_kg_drift_gate.py` and the file renamed (`test_every_test_function_is_collected`).

## Pass 62 — findings: 3

A second pass over A1, the same levers, with the catalogue's two new suites run (`ci_tree` 25, `ran_on` 6).

1. **`--print-selection`'s full case listed the files changed since `HEAD`, not since the base `select_tests`
   measured from** (`one-verdict`): the two halves of one answer read two different change sets. Both now use the
   base (`HEAD` only when there is none).
2. **The mutant "a changed test file is left out of the selection" survived** (`each-entry-mutated`): every test's
   changed test file was already a node, so it was in the closure anyway. The case that needs the rule — a test file
   added since the graph was built, named by a reader — is now `test_a_changed_test_file_the_graph_does_not_know_is_selected`.
3. **The mutant "the rules apply to a commit from before verified_tree" survived** (`judge-the-ends`): no route test
   had `invariants` on and `verified_tree` off. `test_a_commit_without_verified_tree_keeps_the_rule_of_its_day`
   commits B2–A7's `Ran on: n/a` under a design that states invariants, through the hook.

The other 29 catalogue mutants were caught.

## Pass 63 — findings: 0

Pass 62's three fixes checked: `print_selection` reads the change set from the base `select_tests` used; the two new
tests pass, and the catalogue's `ci_tree` (25) and `ran_on` (6) suites, run again, catch all 31 mutations, both former
survivors included. A last read of the push routes and the `Ran on:` wiring (`grep -n "check_review(\|check_change("
scripts/*.py agentsmith/*.py`: `gate_change._check_review_trailer` passes `digest`, `strict` and `no_invariants`;
`commit_verdict` and `check_commits` pass `digest`; `process_gate._review_staleness_problem`, the stop route, passes
none, so it parses `Ran on:` and compares nothing) found nothing. After it, `ruff check .` asked for line wraps and for each `subprocess` call's `noqa` to carry its reason; only those lines changed.

## Pass 64 — findings: 4

The first full run in the one-commit tree (`ci_tree.py -- python3 -m pytest -q -n auto -p no:cacheprovider`:
3802 passed, 23 skipped, 4 failed in 307 s, the last line `ci-tree 6efd15d57eb2 run all exit 1`) found what the
targeted runs had not:

1. **`run_kind` read the interpreter's `-m` as pytest's marker option** (`ambiguous-signals`): every
   `python3 -m pytest` command, AgentSmith's configured one included, was labelled `run all`, not `full all`. pytest's
   arguments are now read after `python -m pytest`; `test_the_last_line_names_the_run` covers both `-m`s.
2. **The generated gates table in `docs/validation-checklist.md` still showed CI's pytest steps without `-n auto`**
   (`docs-match-behaviour`, `test_the_checklist_holds_the_generated_table`): regenerated with
   `generate-ide-config.py --gates`.
3. **`docs/DESIGN.md`'s tree and script table did not name `ci_tree.py` or `collection_check.py`**
   (`test_every_tracked_second_level_entry_is_in_the_tree`): both added.
4. **`test_the_count_is_of_exemptions_taken_not_markers_written` asserted a repository-wide count of 1**
   (`test-that-pins-a-defect`): the gate fixture now ships `verify_system.py`, whose two `not-a-secret:` lines are real
   exemptions. The test measures what its own commit adds, which is what it is about.

Not a finding: `test_kg_check_fails_a_stale_graph_and_passes_once_regenerated` failed because the run had no
`AGENTSMITH_DIR`, so `tenant init` mapped the scaffold with the machine install, which predates A6 (`INV-A6`). The
stamp is run again with `AGENTSMITH_DIR` naming the checkout.

## Pass 65 — findings: 0

Pass 64's four fixes checked, and the push stamp run as the design writes it, in AgentSmith's configured command
(`AGENTSMITH_DIR=<checkout> python3 scripts/ci_tree.py -- python3 -m pytest -q -n auto`, Python 3.11 from
`requirements.lock`): 3806 passed, 23 skipped, 0 failed in 294 s, last line `ci-tree 0566a67d3e4c full all exit 0`;
the stamp in `<git dir>/agentsmith/ci-tree.json` names that digest, that command, kind `full`, exit 0 (done means 1).
The collection check ran first: no test missing; notes for `test_pg_budget_live.py` (skipped whole without a
database), the two scratch TypeScript apps (vitest cannot list without `node_modules`) and the portal (no runner it
can ask). Done means 2, a push refused without the stamp, is `test_a_push_requires_a_passing_stamp_for_this_tree`
against a bare remote with the real `.githooks/pre-push`; the refusal reads "❌ the test command has not passed on the
tree being pushed — run `python3 scripts/ci_tree.py -- sh -c 'test -n "$PASS"'`". Nothing found.

## Sign-off

Group 1 · DRY & shared code — [x] checked — one export (`ci_tree.export`) for the stamp and the graphs check; one digest (`gated_digest`) for the stamp, the push rule and `Ran on:`; one predicate for a pytest command.
Group 2 · Quality / safety — [x] checked — a check that cannot answer says so (a runner that cannot list, a module skipped whole, git with no repository) and never reads as a pass.
Group 3 · Architecture / hygiene — [x] checked — `ci_tree.py` is standard library at module level and imports the gate only inside `main`; the graphs check needs no networkx; three test-only packages, all MIT, hash-pinned.
Group 4 · Process — [x] checked — the owner's decision 4 (2026-11-26): the full suite at push, in parallel; selection for per-commit feedback only; `verified_tree` in `enforce` for AgentSmith; B6's open question decided in Pass 61.
Group 5 · Intuitive UI — [x] n/a — no screen; each refusal names the command to run.
Group 6 · Signal integrity — [x] checked — the stamp is refused for another tree, another command, a failure or a collection-only run; `Ran on:` must name the commit's own tree where `verified_tree` is on.
Group 7 · Auth & session integrity — [x] n/a — no session or credential.
Group 8 · Security engineering — [x] checked — the copy is committed with no hook, so no machine-wide hook tags or pushes it; `npx --no-install`, never a registry fetch; the command runs as the caller gave it.
Group 9 · Regulation & compliance — [x] n/a — no data, evidence or AI judgement change.
Group 10 · Code optimisation — [x] checked — the full suite at push in parallel, 294 s here (measured 2026-12-27); the per-commit run is the selection or `--co`; the graphs check builds once per push.
Group 11 · Invariants, not instances — [x] checked — `generated-not-reported` (five generated chains for the selection), `independent-oracle` (git's export; `ast` against pytest's collector; a breadth-first walk written in the test), `each-entry-mutated` (31 catalogue mutants), `collected-and-counted` (the rule itself), `claim-names-its-test`.
Oracle: `scripts/test/test_ci_tree.py::test_a_push_requires_a_passing_stamp_for_this_tree`, `scripts/test/test_ci_tree.py::test_the_export_is_the_index_not_the_working_tree`, `scripts/test/test_ci_tree.py::test_the_export_has_one_commit_and_no_tags`, `scripts/test/test_ci_tree.py::test_the_selection_follows_dependents_to_any_depth`, `scripts/test/test_ci_tree.py::test_a_stale_graph_refuses_the_push`, `scripts/test/test_collection.py::test_every_test_function_is_collected`, `scripts/test/test_invariants_section.py::test_each_commit_route_compares_ran_on_with_its_own_tree`
Ran on: ci-tree 7540aaf87092 full all exit 0

Defect kind and siblings checked: a test that passes only where it was written (history, tags, an untracked file, a test pytest never collects; siblings: TypeScript files, a module skipped whole, a file renamed out of pytest's pattern); a claim of where a run happened that nothing checked (`Ran on:`; sibling: the push stamp); a derived file current only when someone remembers (the graphs at push; sibling: the trace graph).
Tests added: `scripts/test/test_ci_tree.py` (27, 31 cases), `scripts/test/test_collection.py` (3), `scripts/test/test_invariants_section.py` (5 more, 6 cases), `portal/test/scripts.test.ts` (1); `test_gate_pillars.py` measures its commit's delta.
Reproduced before fixing: yes — on `8aec649`, `test_pg_budget_live.py`'s tests are defined and never collected without a database, unreported; nothing read `Ran on:`'s digest; a push needed no run of any test.
Mutation-checked: yes — the catalogue's `ci_tree` (25) and `ran_on` (6) suites, all caught (Pass 63); hand mutants in Pass 61; `scripts/mutation_check.py --allow-dirty --changed-since origin/main` (with `AGENTSMITH_DIR` the checkout): 320 mutations across all 41 suites, all caught — 303 in the run, and the 17 of `security_contract` and `trace_graph` once more after their baselines failed there (a test of `security_contract` while the machine slept; the trace graph before this record's last pass was rebuilt into it), both suites green on their own first
Fixtures re-pinned: `.agent-rfc/fixtures/knowledge_graph.json` and `.agent-rfc/fixtures/trace_graph.json` rebuilt from nothing from the staged tree.
Performance measured: the push stamp 294 s for the full suite with `-n auto` (2026-12-27, this machine); a graphs check per push of one export and one build.
Security gates: `ruff check .` (0.15.20) and `mypy` (1.14.1, `requirements-lint.txt`, Python 3.11 with `requirements.lock`) on the staged tree.
Compliance evidence: n/a.
Manual-only levers: none.
Gates run: the push stamp above (the full suite in the one-commit tree); `ruff check .`; `mypy`; `mutation_check.py --changed-since origin/main`; `trace_graph.py --check`; `verify_system.py --check-kg`; the commit hook; `process_gate.py ci --base origin/main --head HEAD` after it.

Levers reviewed: `independent-oracle`, `generated-not-reported`, `each-entry-mutated`, `collected-and-counted`, `judge-the-ends`, `gate-integrity`, `test-that-cannot-fail`, `ambiguous-signals`, `grep-for-siblings`, `docs-match-behaviour`, `untrusted-input-is-hostile`, `one-verdict`, `test-that-pins-a-defect`

KG query: kg:0cad542b8e63

## Pass 66 — findings: 1

The commit hook's cross-reference rule refused the first attempt to commit: the comment added to `requirements.txt`
pointed at "A1" in the design, a row of its commit table, not a name the document defines. It now names the heading,
"Invariant 4 — Verify where it will run". `requirements.txt` is gated, so the push stamp and `Ran on:` are run again on
the new tree (Pass 67); `uv pip compile` gives the same lock.

## Pass 67 — findings: 0

Pass 66's fix checked: no new line points at a name the design does not define. The push stamp run again on the tree
being committed, as configured (`python3 -m pytest -q -n auto`, `AGENTSMITH_DIR` the checkout), after both graphs were
rebuilt from the index: 3806 passed, 23 skipped, 0 failed in 665 s, last line `ci-tree 7540aaf87092 full all exit 0`,
which the sign-off's `Ran on:` now quotes (an earlier run on this same tree, before the graphs were rebuilt, failed only
`test_the_committed_graph_is_what_the_tree_builds`). Nothing found.

## Pass 68 — findings: 0

A repair, as Pass 60 was for A7: the main checkout's gate code predates B2 (`cdf04e1`) and counts `IMPORTS` edges only,
so for `83d8a2d` it computes the scope `kg:14d4b2b7acb5`, where the sign-off carries `kg:0cad542b8e63`, the scope A1's
own code computes with `RUNS` edges. `83d8a2d` passes under the rules it ships (the commit hook, `process_gate.py ci
--base origin/main --head HEAD`, and the push rules: the stamp `ci-tree 7540aaf87092 full all exit 0` matches `HEAD`).
It also names `90d6590b68`, A7's commit as it landed on `main` by rebase: A7's repair (`f5f5d9e`, Pass 60) names the pre-rebase `91e71b2cbe`, so the same old sweep refuses the rebased commit once a local branch holds it. This commit carries `Repairs: 83d8a2d155` and `Repairs: 90d6590b68`, touches only this record and the trace graph that holds it (no gated file,
so the stamp still matches), and changes no code, test or verdict.

## Pass 69 — findings: 0

Release `4.1.3` (`release-4-1-3`, `.agent-rfc/designs/release-4-1-3.md`): moved B1, B2, A6, A7 and A1's `## [Unreleased]` entries into `## [4.1.3]`, bumped `docs/UserManual.md`'s `pip install …@v4.1.3`, recorded the cut in `docs/PRODUCT_BACKLOG.md`, and rebuilt both graph fixtures (overlapping this design's scope). Checked against `docs/review-levers.md`; `scripts/test/test_version_consistency.py`, `scripts/test/test_requirement_ranges.py` and the full suite through `scripts/ci_tree.py` pass on the staged tree; no change to this design's code, tests or invariants. Nothing new.

## Pass 70 — findings: 0

A repair, released with 4.1.3 (`release-4-1-3`): the main checkout's gate code (`cdf04e1`) and the machine install both predate B2 and count `IMPORTS` edges only, so their sweep computes for `ed27321` the scope `kg:14d4b2b7acb5`, where the sign-off carries `kg:0cad542b8e63`, the scope the commit's own code computes with `RUNS` edges. `ed27321` passes under the rules it ships (this checkout's `check_commits` over `v4.1.2..origin/main`: 29 commits, 0 failing). A1 landed on `main` by rebase, and its repair (`3fbe42a`, Pass 68) names the pre-rebase `83d8a2d155`; the local repair `cfed708` (branch `repair/a1-rebased`) was never pushed, and this one replaces it. This commit carries `Repairs: ed27321193`, touches only review records and the trace graph that holds them (no gated file, so the release's stamp still matches), and changes no code, test or verdict.

## Pass 71 — findings: 0

Release `4.1.4` (`.agent-rfc/designs/release-4-1-4.md`): version strings, release notes and rebuilt graph fixtures only (overlapping this design's scope). Checked against `docs/review-levers.md`; the full suite through `scripts/ci_tree.py` passes on the staged tree; no change to this design's code, tests or invariants. Nothing new.

## Pass 72 — findings: 0

`sync-keeps-tenant-record` (`.agent-rfc/designs/sync-keeps-tenant-record.md`) changes files this design's scope overlaps: `scripts/gate_change.py`, `scripts/gate_records.py`, the mutation catalogue, tests and both graph fixtures. Checked against `docs/review-levers.md`: the `Invariants`, `Oracle:` and `Ran on:` rules are untouched; the gate reads another design only for a sync commit that names `adoption.md`, and checks that design by the same rules; both graphs are rebuilt by their command. Its own review is `.agent-rfc/reviews/sync-keeps-tenant-record.md`. Nothing new.

## Pass 73 — findings: 0

`provider-outside-workspace` (`.agent-rfc/designs/provider-outside-workspace.md`) changes files this design's scope overlaps: the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: no gate rule changes, `Oracle:` and `Ran on:` among them; the change states its own invariant (what the workspace holds after setup) and tests it from the test's own file map. Its own review is `.agent-rfc/reviews/provider-outside-workspace.md`. Nothing new.

## Pass 74 — findings: 0

`split-heavy-suites` (`.agent-rfc/designs/split-heavy-suites.md`) changes files this design's scope overlaps: `scripts/mutation_check.py`, the mutation catalogue and both graph fixtures. Checked against `docs/review-levers.md`: no rule, gate or closed list changes, and every mutation still runs exactly once over the shards (its own I1). Its own review is `.agent-rfc/reviews/split-heavy-suites.md`. Nothing new.

## Pass 75 — findings: 0

`scratch-app-format` (`.agent-rfc/designs/scratch-app-format.md`) changes files this design's scope overlaps: `.github/workflows/self-test.yml`, a sample app under `.github/scratch-tenants/`, `CHANGELOG.md` and both graph fixtures. Checked against `docs/review-levers.md`: no gate rule or closed list changes; the ruff step keeps its tag and only gets stricter. Its own review is `.agent-rfc/reviews/scratch-app-format.md`. Nothing new.

## Pass 76 — findings: 0

`build-loop-cost` C5 (`.agent-rfc/designs/build-loop-cost.md`) changes files this design's scope overlaps: `.github/workflows/self-test.yml`, the mutation catalogue, two workflow tests and both graph fixtures. Checked against `docs/review-levers.md`: no gate rule, required job, check name or closed list changes; the process gate still runs over every push to `main`, now from `post-merge.yml`; the "no `if:`, no `needs:`" assertion moved between test files with its text unchanged. Its own review is `.agent-rfc/reviews/build-loop-cost.md`, Pass 11 on. Nothing new.
