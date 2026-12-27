"""
scripts/test/test_invariants_section.py — a design states its invariants, and a
review's last sign-off carries Groups 8–11 with `Oracle:` and `Ran on:`
(.agent-rfc/designs/invariants-not-instances.md, B1 and B2).

Both are asked only where a repository's own `invariants` mode is on, so the
tests set the mode each one needs and judge every route a verdict can take:
the commit hook, `process_gate.py ci`, the bypass sweep and the edit gate.
Expected messages are written here, never read back from gate_models.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from test_process_gate import (
    AGENTSMITH_MARKERS,
    DESIGN,
    FIXTURE_CONFIG,
    GATE_FILES,
    HOOK_FILES,
    MESSAGE,
    REGISTRY,
    REPO,
    SLUGS,
    _ci,
    _commit,
    _decision,
    _edit,
    _git,
    _hook,
    _make_repo,
    _write,
    needs_git,
)

sys.path.insert(0, str(REPO / "scripts"))
import gate_config as gc
import gate_models as gm
import gate_records as gr
import local_knowledge_graph as kg

sys.path.insert(0, str(REPO))
from agentsmith import architectures as arch
from agentsmith.machine import governance

DESIGN_PATH = ".agent-rfc/designs/change.md"

SECTION = """
- I1 — a guard that cannot be read is never a pass
  - oracle: a second evaluator written in the test, sharing no code with the gate
  - cases: generated families F1 to F3 over every completion
  - enforcement: the required check that runs scripts/test/
- I2 — the verdict on a range depends only on its two ends
  - oracle: the commit hook on the squashed change
  - cases: content changes K0 to K4 by commit shapes S1 to S3
  - enforcement: the same required check
"""


def _with_section(section: str | None) -> str:
    """DESIGN with an '## Invariants' section before '## Pillars', or none."""
    if section is None:
        return DESIGN
    return DESIGN.replace("## Pillars", f"## Invariants\n{section}\n## Pillars")


GOOD_DESIGN = _with_section(SECTION)


def _design_errors(text: str, mode: str) -> list[str]:
    return gr.check_design(text, SLUGS, "docs/review-levers.md", REGISTRY, [], DESIGN_PATH, invariants=mode)


# ── The section ──────────────────────────────────────────────────────────────


def test_a_complete_section_passes():
    assert gm.check_invariants(SECTION) == ([], [])
    assert _design_errors(GOOD_DESIGN, "enforce") == []


# One edit per rule (1–6), each with the words its error must carry. A table
# written here: the rules' branches are what these kill, one mutant each.
FAULTS = [
    # 1. the section is missing
    ("missing", None, "has no '## Invariants' section"),
    # 2. neither items nor `none`, or both
    ("empty", "\nsome prose, and nothing else\n", "states no invariant"),
    ("both", SECTION + "none — nothing changes\n", "has both invariants and a `none — <why>` line"),
    # 3. numbered out of order
    ("numbering", SECTION.replace("- I2 —", "- I3 —"), "expected I1..I2 in order"),
    # 4. a part missing, or twice
    ("part missing", SECTION.replace("  - oracle: the commit hook on the squashed change\n", ""),
     "I2 has no 'oracle:' part"),
    ("part twice", SECTION.replace("  - enforcement: the same required check\n",
                                   "  - enforcement: the same required check\n  - enforcement: again\n"),
     "I2 has 'enforcement:' 2 times"),
    ("part before any item", "  - oracle: something\n" + SECTION, "belongs to no item"),
    # 5. the reported example, or a placeholder
    ("cases are the example", SECTION.replace("generated families F1 to F3 over every completion",
                                              "the reported example"), "I1 cases: 'the reported example'"),
    ("cases n/a", SECTION.replace("generated families F1 to F3 over every completion", "N/A"), "I1 cases: 'N/A'"),
    ("oracle todo", SECTION.replace("the commit hook on the squashed change", "TODO"), "I2 oracle: 'TODO'"),
    ("enforcement none", SECTION.replace("the same required check", "none"), "I2 enforcement: 'none'"),
    # ... caught at the start of the text, not only as the whole of it (PR #172 review, S2)
    ("oracle todo with words", SECTION.replace("the commit hook on the squashed change", "TODO: later"),
     "I2 oracle: 'TODO: later'"),
    ("cases tbd", SECTION.replace("generated families F1 to F3 over every completion", "tbd"), "I1 cases: 'tbd'"),
    ("enforcement none with why", SECTION.replace("the same required check", "none — fill in"),
     "I2 enforcement: 'none — fill in'"),
    ("cases the example, capitalised", SECTION.replace("generated families F1 to F3 over every completion",
                                                       "The example."), "I1 cases: 'The example.'"),
    ("property todo", SECTION.replace("the verdict on a range depends only on its two ends", "TODO: a property"),
     "I2: 'TODO: a property' names nothing"),
    # 6. a line meant as an item or a part, mistyped: named, not dropped
    ("mistyped part", SECTION.replace("  - cases: content", "  - case: content"), "did not parse as an invariant"),
    ("mistyped item", SECTION.replace("- I2 — the verdict", "- I2: the verdict"), "did not parse as an invariant"),
]


@pytest.mark.parametrize(("name", "section", "expected"), FAULTS, ids=[f[0] for f in FAULTS])
def test_each_fault_is_named(name, section, expected):
    errors, _notes = gm.check_invariants(section)
    assert any(expected in e for e in errors), errors
    assert any(expected in e for e in _design_errors(_with_section(section), "enforce"))


def test_none_with_a_reason_is_accepted_and_listed():
    errors, notes = gm.check_invariants("\nnone — a documentation change alters no behaviour\n")
    assert errors == []
    assert notes == ["invariants: none — a documentation change alters no behaviour"]
    assert gm.check_invariants("\nnone — \n")[0], "`none` needs its reason"


def test_the_skeleton_is_refused_until_answered(tmp_path):
    assert governance.design_new("a-change", ["scripts/x.py"], root=tmp_path) == 0
    body = gr.front_matter((tmp_path / ".agent-rfc/designs/a-change.md").read_text(encoding="utf-8"))[1]
    section = gr._section(body, "Invariants")
    assert section is not None, "the skeleton writes '## Invariants'"
    assert body.index("## Approach") < body.index("## Invariants") < body.index("## Pillars")

    errors, _ = gm.check_invariants(section)
    assert {"I1 oracle: 'TODO'", "I1 cases: 'TODO'", "I1 enforcement: 'TODO'"} <= {e.split(" names")[0] for e in errors}
    assert any(e.startswith("I1: 'TODO") for e in errors), "the skeleton's property is refused too"

    parts_only = (section.replace("oracle: TODO", "oracle: a copy written in the test")
                  .replace("cases: TODO", "cases: generated families A and B")
                  .replace("enforcement: TODO", "enforcement: the commit hook"))
    left, _ = gm.check_invariants(parts_only)
    assert len(left) == 1 and left[0].startswith("I1: 'TODO"), "three answered parts under a TODO property still fail"

    answered = re.sub(r"^- I1 — .*$", "- I1 — every input gets one verdict", parts_only, flags=re.M)
    assert gm.check_invariants(answered) == ([], [])


def test_a_property_may_start_with_none_of():
    """`none` is refused alone or as an escape, never as a word a property opens with."""
    section = SECTION.replace("a guard that cannot be read is never a pass", "None of the guards passes unread")
    assert gm.check_invariants(section) == ([], [])


@pytest.mark.parametrize("adopted", [False, True], ids=["init", "adopt"])
def test_the_scaffold_design_passes_under_enforce(adopted):
    pillars = [{"id": p.id, "name": p.name, "check": list(p.check)} for p in REGISTRY.pillars]
    text = arch.render_scaffold_design("demo", "python-fastapi", "layered", False, [".githooks/x"], pillars,
                                       adopted=adopted)
    assert "\nnone — " in text
    assert _design_errors(text, "enforce") == []


# ── The mode ─────────────────────────────────────────────────────────────────


def test_the_mode_defaults_to_off_and_an_unknown_mode_is_a_config_problem():
    without = {k: v for k, v in FIXTURE_CONFIG.items() if k != "invariants"}
    assert gc.Config(without).invariants_mode == "off"
    for mode in ("off", "report", "enforce"):
        assert not [p for p in gc.parse_config(json.dumps({**without, "invariants": mode}))[1] if "invariants" in p]
    problems = gc.parse_config(json.dumps({**without, "invariants": "enforced"}))[1]
    assert any("'invariants' is 'enforced'" in p for p in problems), problems


def test_agentsmith_enforces_its_own_invariants():
    """AgentSmith sets the key it ships (design, B6 row B2)."""
    config = json.loads((REPO / gc.CONFIG).read_text(encoding="utf-8"))
    assert config.get("invariants") == "enforce"


def test_a_design_without_the_section_is_refused_only_under_enforce():
    assert not [e for e in _design_errors(DESIGN, "off") if "Invariants" in e]
    assert not [e for e in _design_errors(DESIGN, "report") if "Invariants" in e]
    assert any("has no '## Invariants' section" in e for e in _design_errors(DESIGN, "enforce"))
    notes = gr.invariants_notes(gr.front_matter(DESIGN)[1], "report")
    assert any(n.startswith("invariants (report): has no '## Invariants'") for n in notes)
    assert gr.invariants_notes(gr.front_matter(DESIGN)[1], "off") == []


# ── Sign-off ─────────────────────────────────────────────────────────────────

SEVEN = """Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no session
"""
FIELDS = """
Tests added/updated:      test_tool.py
Mutation-checked:          yes — guard removed, test fails
Fixtures re-pinned:        n/a
Gates run locally:         pytest
"""
ORACLE_ID = "scripts/test/test_tool.py::test_the_tool_runs"
TS_ID = "portal/test/tool.test.ts::the tool runs"
FILES = {
    "scripts/test/test_tool.py": "def test_the_tool_runs():\n    assert True\n",
    "portal/test/tool.test.ts": 'it("the tool runs", () => {});\n',
}
RAN_ON = "ci-tree 0123456789ab collect 0 exit 0"


def _gated_lines(oracle: str = f"`{ORACLE_ID}`", ran_on: str = RAN_ON, drop: str = "") -> str:
    lines = [
        "Group 8 · Security engineering        [x] n/a — no input",
        "Group 9 · Regulation & compliance     [x] n/a — no data",
        "Group 10 · Code optimisation          [x] checked",
        "Group 11 · Invariants, not instances  [x] checked",
        f"Oracle:                    {oracle}",
        f"Ran on:                    {ran_on}",
    ]
    return "\n".join(line for line in lines if not (drop and line.startswith(drop))) + "\n"


def _review(gated: str = "", fields: str = FIELDS) -> str:
    return f"# Review\n\n## Pass 1 — findings: 0\n\n## Sign-off\n\n{SEVEN}{gated}{fields}"


def read(path: str) -> str | None:
    return FILES.get(path)


def _review_errors(text: str, mode: str) -> list[str]:
    return gr.check_review(text, REGISTRY, read=read, invariants=mode)


def test_the_signoff_additions_are_asked_only_where_the_mode_is_on():
    seven = _review()
    assert _review_errors(seven, "off") == []
    assert _review_errors(seven, "report") == [], "report lists, never refuses"
    errors = _review_errors(seven, "enforce")
    for expected in ("Group 8 · Security engineering", "Group 9 · Regulation & compliance",
                     "Group 10 · Code optimisation", "Group 11 · Invariants, not instances",
                     "no 'Oracle:' line", "no 'Ran on:' line"):
        assert any(expected in e for e in errors), (expected, errors)
    assert gr.signoff_notes(seven, REGISTRY, read, "report"), "report says what enforce would refuse"
    assert gr.signoff_notes(seven, REGISTRY, read, "enforce") == []

    assert _review_errors(_review(_gated_lines()), "enforce") == []


GROUP_LINES = {8: "Group 8 · Security engineering", 9: "Group 9 · Regulation & compliance",
               10: "Group 10 · Code optimisation", 11: "Group 11 · Invariants, not instances"}


@pytest.mark.parametrize("group", sorted(GROUP_LINES))
def test_each_gated_group_is_checked_as_groups_1_to_7_are(group):
    errors = _review_errors(_review(_gated_lines(drop=GROUP_LINES[group])), "enforce")
    assert errors == [f"sign-off has no line for Group {group} · {GROUP_LINES[group][len(f'Group {group} · '):]}"]

    lines = _gated_lines().splitlines()
    for marks, expected in (("[x] n/a", "is n/a without saying why"), ("[ ] checked", "must mark exactly one"),
                            ("[x] checked [x] n/a — both", "must mark exactly one")):
        edited = [f"{GROUP_LINES[group]}  {marks}" if line.startswith(GROUP_LINES[group]) else line for line in lines]
        errors = _review_errors(_review("\n".join(edited) + "\n"), "enforce")
        assert any(f"Group {group}" in e and expected in e for e in errors), (marks, errors)


@pytest.mark.parametrize(
    ("ran_on", "ok"),
    [
        ("ci-tree 0123456789ab full all exit 0", True),
        ("ci-tree 0123456789ab run 12 exit 0", True),
        ("ci-tree 0123456789ab collect 0 exit 0", True),
        ("n/a — ci_tree.py arrives in A1", True),
        ("ci-tree 0123456789 full all exit 0", False),       # not 12 hex
        ("ci-tree 0123456789AB full all exit 0", False),     # upper case is not a digest git prints
        ("ci-tree 0123456789ab partial all exit 0", False),  # not a kind
        ("ci-tree 0123456789ab full some exit 0", False),    # not a count
        ("ci-tree 0123456789ab full all exit 1", False),     # a failed run
        ("ran the tests", False),
        ("n/a", False),                                      # no reason
    ],
)
def test_ran_on_is_parsed(ran_on, ok):
    errors = _review_errors(_review(_gated_lines(ran_on=ran_on)), "enforce")
    assert (not [e for e in errors if "Ran on" in e]) is ok, errors


@pytest.mark.parametrize(
    ("oracle", "ok"),
    [
        (f"`{ORACLE_ID}`", True),
        (f"`{ORACLE_ID}[case-1]`", True),                     # a parametrize id names the same test
        (f"`{ORACLE_ID}`, `{TS_ID}`", True),
        ("n/a — a rename alters no behaviour", True),
        ("`scripts/test/test_missing.py::test_the_tool_runs`", False),   # no such file
        ("`scripts/test/test_tool.py::test_another`", False),            # the file, without that test
        ("`portal/test/tool.test.ts::another title`", False),            # a TypeScript file, without that title
        ("`scripts/test/test_tool.py`", False),                          # a path is not a test id
        (f"`{ORACLE_ID}`, `scripts/test/test_tool.py::test_another`", False),
        (f"{ORACLE_ID}", False),                                          # not backticked
        (f"`{ORACLE_ID}` and more prose", False),
        ("n/a", False),
    ],
)
def test_an_oracle_id_that_does_not_resolve_is_refused(oracle, ok):
    errors = _review_errors(_review(_gated_lines(oracle=oracle)), "enforce")
    assert (not [e for e in errors if "Oracle" in e]) is ok, errors


def test_test_id_resolves_reads_the_commit_not_the_path():
    assert gm.test_id_resolves(ORACLE_ID, read)
    assert not gm.test_id_resolves("scripts/test/test_tool.py::test_the_tool", read), "a prefix is not the name"
    assert not gm.test_id_resolves(ORACLE_ID, lambda _p: None)
    assert gm.test_id_resolves(TS_ID, read)


@pytest.mark.parametrize("path", ["/etc/hosts", "../outside/test_x.py", "scripts/../../test_x.py"])
def test_an_oracle_id_outside_the_repository_never_resolves(tmp_path, path):
    """The stop route reads the working tree, the commit and CI routes read git;
    an id outside the repository would resolve in one and not the other."""
    def anything(_path: str) -> str:
        return "def test_x():\n    pass\n"
    assert not gm.test_id_resolves(f"{path}::test_x", anything)
    assert gm.test_id_resolves("scripts/test_x.py::test_x", anything)


@pytest.mark.parametrize("control", ["\x00", "\n", "\x7f"], ids=["nul", "newline", "del"])
def test_an_oracle_id_with_a_control_character_is_refused_not_raised(tmp_path, control):
    """Record text is untrusted; a NUL reaching git's argv used to raise
    ValueError in the hook, CI and the sweep (PR #172 review, N3)."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert not gm.test_id_resolves(f"scripts/test_x{control}.py::test_x", gc._reader_at(tmp_path, "HEAD"))
    assert not gm.test_id_resolves(f"scripts/test_x.py::test_x{control}", gc._worktree_reader(tmp_path))


# ── Which sign-off is read ───────────────────────────────────────────────────


def _two_signoffs(first_gated: str, last_gated: str, first_fields: str = FIELDS, last_fields: str = FIELDS) -> str:
    return (
        f"# Review\n\n## Pass 1 — findings: 0\n\n## Sign-off\n\n{SEVEN}{first_gated}{first_fields}"
        f"\n## Pass 2 — findings: 0\n\n## Sign-off\n\n{SEVEN}{last_gated}{last_fields}"
    )


def test_the_last_signoff_is_read_for_the_new_lines():
    stale, current = _gated_lines(ran_on="ran it"), _gated_lines()
    assert _review_errors(_two_signoffs(stale, current), "enforce") == []
    assert any("Ran on" in e for e in _review_errors(_two_signoffs(current, stale), "enforce"))

    blank = FIELDS.replace("yes — guard removed, test fails", "")
    assert _review_errors(_two_signoffs(current, current, blank, FIELDS), "enforce") == []
    assert any("'Mutation-checked' is blank" in e
               for e in _review_errors(_two_signoffs(current, current, FIELDS, blank), "enforce"))

    graph = {
        "directed": True,
        "nodes": [{"id": "scripts/tool.py", "node_type": "CodebaseFile", "symbols": ["run"]}],
        "links": [],
    }
    right = kg.impact(graph, ["scripts/tool.py"]).query
    files = {gc.KG_FIXTURE: json.dumps(graph), "scripts/tool.py": "run = 1\n"}
    old, new = "KG query: kg:000000000000\n", f"KG query: {right}\n"
    for first, last, ok in ((old, new, True), (new, old, False)):
        text = _two_signoffs(current, current, FIELDS + first, FIELDS + last)
        assert (gr.kg_problems(["scripts/tool.py"], text, files.get) == []) is ok
        assert gr.review_summary(text)["kg_query"] == last.split(": ")[1].strip(), "the dev record reads the same line"


def test_a_kg_query_in_the_pass_after_the_last_signoff_is_read():
    """A commit that appends a pass below a record's one sign-off writes its
    `KG query:` there (mutation-shards-required.md, Pass 8). main read it; the
    gate must still, with `invariants` absent (PR #172 review, S1)."""
    graph = {
        "directed": True,
        "nodes": [{"id": "scripts/tool.py", "node_type": "CodebaseFile", "symbols": ["run"]}],
        "links": [],
    }
    right = kg.impact(graph, ["scripts/tool.py"]).query
    files = {gc.KG_FIXTURE: json.dumps(graph), "scripts/tool.py": "run = 1\n"}
    old, new = "KG query: kg:000000000000\n", f"KG query: {right}\n"
    one = (f"# Review\n\n## Pass 1 — findings: 0\n\n## Sign-off\n\n{SEVEN}{FIELDS}{{signed}}"
           "\n## Pass 2 — findings: 0\n\n{after}")
    cases = (
        (one.format(signed="", after=new), right),         # only after the sign-off: read
        (one.format(signed=old, after=new), right),        # the newest wins over the sign-off's own
        (one.format(signed=new, after=""), right),         # in the sign-off, nothing after: as before
        # before the last sign-off heading: stale, never read
        (_two_signoffs(_gated_lines(), _gated_lines(), FIELDS + new, FIELDS), None),
    )
    for text, expected in cases:
        assert gr.kg_query(text) == expected
        assert gr.review_summary(text)["kg_query"] == expected, "the dev record reads the same line"
        assert (gr.kg_problems(["scripts/tool.py"], text, files.get) == []) is (expected == right)
    assert gr.check_review(cases[0][0], REGISTRY) == [], "invariants absent: judged as main judges it"


def test_a_review_with_no_signoff_is_told_once():
    text = "# Review\n\n## Pass 1 — findings: 0\n"
    errors = _review_errors(text, "enforce")
    assert sum("records no '## Sign-off' block" in e for e in errors) == 1, errors


def test_the_dev_record_says_signed_off_as_the_gate_does():
    seven = _review()
    assert gr.review_summary(seven, REGISTRY, read, "off")["signed_off"] is True
    assert gr.review_summary(seven, REGISTRY, read, "enforce")["signed_off"] is False
    assert gr.review_summary(_review(_gated_lines()), REGISTRY, read, "enforce")["signed_off"] is True


# ── Every route ──────────────────────────────────────────────────────────────

FULL_SIGNOFF_REVIEW = _review(_gated_lines(oracle="`scripts/process_gate.py::main`"))


def _repo(tmp_path, monkeypatch, mode: str | None) -> Path:
    config = dict(FIXTURE_CONFIG)
    config.pop("invariants", None)
    if mode is not None:
        config["invariants"] = mode
    return _make_repo(tmp_path, f"repo-{mode}", {
        **GATE_FILES,
        **AGENTSMITH_MARKERS,
        "docs/review-levers.md": REPO / "docs/review-levers.md",
        gc.CONFIG: json.dumps(config, indent=2) + "\n",
        **HOOK_FILES,
    }, monkeypatch)


def _sweep(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(repo / "scripts/process_gate.py"), "sweep"],
                          cwd=repo, capture_output=True, text=True, check=False)


@needs_git
@pytest.mark.parametrize("mode", ["off", "report", "enforce"])
def test_each_mode_on_each_route(tmp_path, monkeypatch, mode):
    """A design with no '## Invariants' section, judged by the hook, `ci`, the
    sweep and the edit gate: off is silent, report allows and lists, enforce refuses."""
    repo = _repo(tmp_path, monkeypatch, mode)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _write(repo, DESIGN_PATH, DESIGN)
    _write(repo, ".agent-rfc/reviews/change.md", FULL_SIGNOFF_REVIEW)

    # the edit gate
    decision = _decision(_hook(repo, "pre-edit", _edit(repo, "scripts/lib/a.py")))
    assert decision == ("deny" if mode == "enforce" else "allow")

    # the commit hook
    _write(repo, "scripts/tool.py", "print(1)\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n- the tool\n")
    hooked = _commit(repo, MESSAGE)
    said = hooked.stdout + hooked.stderr
    if mode == "enforce":
        assert hooked.returncode != 0 and "has no '## Invariants' section" in said, said
        _git(repo, "commit", "-qm", MESSAGE, "--no-verify")
    else:
        assert hooked.returncode == 0, said
        assert ("invariants (report)" in said) is (mode == "report"), said

    # ci
    judged = _ci(repo, base)
    assert (judged.returncode != 0) is (mode == "enforce"), judged.stdout
    assert ("has no '## Invariants' section" in judged.stdout) is (mode != "off"), judged.stdout

    # the sweep, over a second commit that skipped the hook
    _sweep(repo)
    _write(repo, "scripts/tool.py", "print(2)\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n- the tool, twice\n")
    _write(repo, ".agent-rfc/reviews/change.md", FULL_SIGNOFF_REVIEW + "\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", MESSAGE, "--no-verify")
    swept = _sweep(repo)
    assert (swept.returncode != 0) is (mode == "enforce"), swept.stdout + swept.stderr


@needs_git
def test_a_repository_without_the_key_is_judged_as_before(tmp_path, monkeypatch):
    repo = _repo(tmp_path, monkeypatch, None)
    _write(repo, DESIGN_PATH, DESIGN)
    _write(repo, ".agent-rfc/reviews/change.md", _review())
    _write(repo, "scripts/tool.py", "print(1)\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n- the tool\n")
    result = _commit(repo, MESSAGE)
    assert result.returncode == 0, result.stderr
    assert "invariants" not in (result.stdout + result.stderr).lower()


@needs_git
@pytest.mark.parametrize("mode", ["off", "report", "enforce"])
def test_session_start_names_the_section_where_the_mode_is_on(tmp_path, monkeypatch, mode):
    repo = _repo(tmp_path, monkeypatch, mode)
    _write(repo, DESIGN_PATH, DESIGN)
    context = json.loads(_hook(repo, "session-start", {"cwd": str(repo)}).stdout)
    text = context["hookSpecificOutput"]["additionalContext"]
    assert ("## Invariants" in text) is (mode != "off")
    assert ("State each invariant with its oracle" in text) is (mode != "off")
    listed = {"off": f"Active designs: {DESIGN_PATH}",
              "report": f"{DESIGN_PATH} — invariants (report): has no '## Invariants' section",
              "enforce": f"{DESIGN_PATH} — INCOMPLETE, unlocks nothing: has no '## Invariants' section"}[mode]
    assert listed in text, text


def test_a_field_is_its_line_or_the_list_below_it_never_the_next_field():
    """A blank `Mutation-checked:` once read the next line, `Fixtures re-pinned: n/a`,
    as its value; a value written as a bullet list below the field is still read."""
    blank = FIELDS.replace("yes — guard removed, test fails", "")
    assert "sign-off 'Mutation-checked' is blank" in gm.check_signoff(_review(fields=blank), REGISTRY)
    listed = FIELDS.replace("Gates run locally:         pytest", "Gates run:\n- the full suite;\n- `ruff check .`")
    assert gm.check_signoff(_review(fields=listed), REGISTRY) == []
    followed = FIELDS.replace("Gates run locally:         pytest", "Gates run:\n\nLevers reviewed: x")
    assert "sign-off 'Gates run' is blank" in gm.check_signoff(_review(fields=followed), REGISTRY)


@needs_git
@pytest.mark.parametrize("mode", ["off", "report", "enforce"])
def test_the_stop_gate_reads_the_last_signoff_under_the_mode(tmp_path, monkeypatch, mode):
    """The stop route judges an uncommitted change's review with the mode too."""
    repo = _repo(tmp_path, monkeypatch, mode)
    _write(repo, DESIGN_PATH, GOOD_DESIGN)
    _write(repo, "scripts/tool.py", "print(1)\n")
    _write(repo, ".agent-rfc/reviews/change.md", _review())
    said = _hook(repo, "stop", {"cwd": str(repo), "stop_hook_active": False}).stdout
    assert ("no line for Group 11" in said) is (mode == "enforce"), said


def test_the_dev_record_judges_the_review_by_the_commits_mode():
    files = {DESIGN_PATH: GOOD_DESIGN, ".agent-rfc/reviews/change.md": _review(), **FILES}
    for mode, signed in (("off", True), ("enforce", False)):
        config = gc.Config({**FIXTURE_CONFIG, "invariants": mode})
        _design, review = gr.describe_records(MESSAGE, files.get, config)
        assert review is not None and review["signed_off"] is signed, (mode, review)


@needs_git
@pytest.mark.parametrize("mode", ["off", "report", "enforce"])
def test_a_seven_group_signoff_on_the_commit_routes(tmp_path, monkeypatch, mode):
    """A complete design and a review without Groups 8–11: the hook and `ci`
    refuse it under enforce, list it under report, and say nothing when off."""
    repo = _repo(tmp_path, monkeypatch, mode)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _write(repo, DESIGN_PATH, GOOD_DESIGN)
    _write(repo, ".agent-rfc/reviews/change.md", _review())
    _write(repo, "scripts/tool.py", "print(1)\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n- the tool\n")
    hooked = _commit(repo, MESSAGE)
    said = hooked.stdout + hooked.stderr
    assert (hooked.returncode != 0) is (mode == "enforce"), said
    assert ("no line for Group 11" in said) is (mode != "off"), said
    if mode == "enforce":
        _git(repo, "commit", "-qm", MESSAGE, "--no-verify")
    judged = _ci(repo, base)
    assert (judged.returncode != 0) is (mode == "enforce"), judged.stdout
    assert ("no line for Group 11" in judged.stdout) is (mode != "off"), judged.stdout


# ── A1: `Ran on:` names the commit's own tree ────────────────────────────────

DIGEST = "0123456789ab" + "c" * 52
NONE_SECTION = "none — the change states no property a test could check\n"


def _ran_on_errors(ran_on: str = RAN_ON, oracle: str = f"`{ORACLE_ID}`", **kwargs: object) -> list[str]:
    text = _review(_gated_lines(oracle=oracle, ran_on=ran_on))
    return [e for e in gr.check_review(text, REGISTRY, read=read, invariants="enforce", **kwargs)
            if "Ran on" in e or "Oracle" in e]


def test_ran_on_names_the_commits_tree_where_verified_tree_is_on():
    assert _ran_on_errors(digest=DIGEST, strict=True, no_invariants=False) == []
    wrong = _ran_on_errors(digest="f" * 64, strict=True, no_invariants=False)
    assert len(wrong) == 1 and "names tree 0123456789ab, but this commit's gated files are ffffffffffff" in wrong[0]
    assert _ran_on_errors(digest="f" * 64, strict=False) == [], "before A1 a commit is judged by the rule of its day"
    assert _ran_on_errors(digest=None, strict=True, no_invariants=False) == [], "no digest: the parse only"
    assert _ran_on_errors("ci-tree 0123456789ab full all exit 1", digest=DIGEST, strict=True) != []


@pytest.mark.parametrize("field", ["Ran on", "Oracle"])
def test_na_is_accepted_only_where_the_design_states_none(field):
    na = "n/a — nothing to run"
    lines = {"ran_on": na} if field == "Ran on" else {"oracle": na}
    refused = _ran_on_errors(**lines, digest=DIGEST, strict=True, no_invariants=False)
    assert len(refused) == 1 and f"'{field}: n/a' is accepted only where" in refused[0]
    assert _ran_on_errors(**lines, digest=DIGEST, strict=True, no_invariants=True) == []
    assert _ran_on_errors(**lines, digest=DIGEST, strict=False, no_invariants=False) == [], "B2 to A7"
    assert _ran_on_errors(**lines, digest=DIGEST, strict=True, no_invariants=None) == [], "design not known"


def test_a_design_states_none_only_with_the_none_line_alone():
    assert gm.states_no_invariant(NONE_SECTION)
    assert not gm.states_no_invariant(SECTION)
    assert not gm.states_no_invariant(SECTION + NONE_SECTION)
    assert not gm.states_no_invariant(None)


@needs_git
def test_each_commit_route_compares_ran_on_with_its_own_tree(tmp_path, monkeypatch):
    """The hook compares with the index, `ci` with each commit: a line quoting another tree is
    refused by both, and the line `ci_tree.py` printed for this one passes both."""
    import ci_tree

    config = {**FIXTURE_CONFIG, "invariants": "enforce", "verified_tree": {"mode": "enforce", "command": "true"}}
    repo = _make_repo(tmp_path, "repo-ran-on", {
        **GATE_FILES, **AGENTSMITH_MARKERS, "docs/review-levers.md": REPO / "docs/review-levers.md",
        gc.CONFIG: json.dumps(config, indent=2) + "\n", **HOOK_FILES,
    }, monkeypatch)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    _write(repo, DESIGN_PATH, GOOD_DESIGN)
    _write(repo, "scripts/tool.py", "print(1)\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n- the tool\n")
    oracle = "`scripts/process_gate.py::main`"
    _write(repo, ".agent-rfc/reviews/change.md", _review(_gated_lines(oracle=oracle)))
    hooked = _commit(repo, MESSAGE)
    assert hooked.returncode != 0 and "names tree 0123456789ab" in hooked.stdout + hooked.stderr
    _git(repo, "commit", "-qm", MESSAGE, "--no-verify")
    bypass = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert "names tree 0123456789ab" in _ci(repo, base).stdout

    _write(repo, "scripts/tool.py", "print(2)\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n- the tool, twice\n")
    _git(repo, "add", "-A")
    digest = ci_tree.gated_digest(repo, gc.Config(config).is_gated)
    _write(repo, ".agent-rfc/reviews/change.md",
           _review(_gated_lines(oracle=oracle, ran_on=f"ci-tree {digest[:12]} collect 0 exit 0")))
    hooked = _commit(repo, f"{MESSAGE.rstrip()}\nRepairs: {bypass[:10]}\n")
    assert hooked.returncode == 0, hooked.stdout + hooked.stderr
    head = _git(repo, "rev-parse", "HEAD^").stdout.strip()
    judged = _ci(repo, head)
    assert judged.returncode == 0, judged.stdout


@needs_git
def test_a_commit_without_verified_tree_keeps_the_rule_of_its_day(tmp_path, monkeypatch):
    """B2 to A7 wrote `Ran on: n/a` under designs that state invariants; their configs carry no
    `verified_tree`, so the hook (and any later sweep) judges them as it did then."""
    config = {**FIXTURE_CONFIG, "invariants": "enforce"}
    repo = _make_repo(tmp_path, "repo-before-a1", {
        **GATE_FILES, **AGENTSMITH_MARKERS, "docs/review-levers.md": REPO / "docs/review-levers.md",
        gc.CONFIG: json.dumps(config, indent=2) + "\n", **HOOK_FILES,
    }, monkeypatch)
    _write(repo, DESIGN_PATH, GOOD_DESIGN)
    _write(repo, "scripts/tool.py", "print(1)\n")
    _write(repo, "CHANGELOG.md", "# Changelog\n\n- the tool\n")
    _write(repo, ".agent-rfc/reviews/change.md",
           _review(_gated_lines(oracle="`scripts/process_gate.py::main`", ran_on="n/a — ci_tree.py arrives in A1")))
    hooked = _commit(repo, MESSAGE)
    assert hooked.returncode == 0, hooked.stdout + hooked.stderr
