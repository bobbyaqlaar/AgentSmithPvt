"""
scripts/test/test_ci_tree.py — invariant 4, "Verify where it will run"
(.agent-rfc/designs/invariants-not-instances.md, A1).

(a) A branch is pushed only after the test command passed in a copy of the tree being pushed,
made from the index, a repository of one commit with no tags. (b) Every test that exists is
collected by the command CI runs (test_collection.py, and the TypeScript cases here). (c) No test
passes only because of this repository's history.

Each test builds its own repository under `tmp_path`. The push tests use the real
`.githooks/pre-push` through the gate fixture of test_process_gate.py.
"""

from __future__ import annotations

import json
import os
import random
import shlex
import subprocess
import sys
from collections import deque
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # scripts/

import ci_tree
import gate_config as gc
import gate_history
import gate_sweep
import map_codebase
from test_gate_sweep import _sweep
from test_process_gate import DESIGN, FIXTURE_CONFIG, MESSAGE, REVIEW_CLEAN, _commit, _git, _write, needs_git

pytestmark = needs_git


def _repo(tmp_path: Path, files: dict, name: str = "r") -> Path:
    root = tmp_path / name
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", "--template=", str(root)], check=True)
    for rel, text in files.items():
        _write(root, rel, text)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base", "--allow-empty")
    return root


def _run(root: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(Path(ci_tree.__file__)), *args], cwd=root, capture_output=True,
                          text=True, check=False, env={**os.environ, **(env or {})})


# ── (a) the tree is the index, and it has no history ─────────────────────────


def test_the_export_is_the_index_not_the_working_tree(tmp_path):
    root = _repo(tmp_path, {"a.txt": "committed\n"})
    _write(root, "b.txt", "staged\n")
    _git(root, "add", "b.txt")
    _write(root, "a.txt", "edited, not staged\n")
    _write(root, "c.txt", "untracked\n")
    ci_tree.export(root, tmp_path / "out")
    out = tmp_path / "out"
    assert (out / "b.txt").read_text() == "staged\n"
    assert (out / "a.txt").read_text() == "committed\n"
    assert not (out / "c.txt").exists()


def test_the_export_has_one_commit_and_no_tags(tmp_path):
    root = _repo(tmp_path, {"a.txt": "1\n"})
    for n in (2, 3):
        _write(root, "a.txt", f"{n}\n")
        _git(root, "commit", "-qam", f"commit {n}")
    _git(root, "tag", "v1")
    ci_tree.export(root, tmp_path / "out")
    out = tmp_path / "out"
    assert _git(out, "rev-list", "--count", "HEAD").stdout.strip() == "1"
    assert _git(out, "tag").stdout == ""
    assert _git(out, "log", "-1", "--format=%s %at").stdout.strip() == "ci-tree 0"


def test_a_test_that_reads_this_repositorys_history_fails_in_the_tree(tmp_path):
    """(c): a test that needs a tag CI does not have passes here and fails there (P4-R10)."""
    root = _repo(tmp_path, {"a.txt": "1\n"})
    _git(root, "tag", "v1")
    command = ["git", "describe", "--tags"]
    assert subprocess.run(command, cwd=root, capture_output=True, check=False).returncode == 0
    done = _run(root, "--no-stamp", "--", *command)
    assert done.returncode != 0
    assert done.stdout.strip().splitlines()[-1].endswith(f"exit {done.returncode}")


def test_an_untracked_test_file_stops_the_run(tmp_path):
    root = _repo(tmp_path, {"a.txt": "1\n"})
    _write(root, "tests/test_new.py", "def test_x():\n    pass\n")
    marker = tmp_path / "ran"
    done = _run(root, "--no-stamp", "--", "touch", str(marker))
    assert done.returncode == 2
    assert "tests/test_new.py" in done.stdout and "stage them or delete them" in done.stdout
    assert not marker.exists()


def test_the_stamp_names_the_gated_files_it_ran_on(tmp_path):
    root = _repo(tmp_path, {"lib.py": "X = 1\n", "notes.md": "a\n"})
    gated = lambda path: path.endswith(".py")  # noqa: E731
    first = ci_tree.gated_digest(root, gated)
    assert first == ci_tree.gated_digest(root, gated, "HEAD"), "the index and the commit give the same lines"
    _write(root, "notes.md", "b\n")
    _git(root, "add", "-A")
    assert ci_tree.gated_digest(root, gated) == first, "a file that is not gated does not change it"
    _write(root, "lib.py", "X = 2\n")
    _git(root, "add", "-A")
    second = ci_tree.gated_digest(root, gated)
    assert second != first
    assert ci_tree.gated_digest(root, lambda _p: False) != second, "it is over the gated files, not none"
    _git(root, "commit", "-qm", "two")
    assert ci_tree.gated_digest(root, gated, "HEAD") == second, "a stamp made before the commit matches it"


def test_the_last_line_names_the_run(tmp_path):
    root = _repo(tmp_path, {"t/test_a.py": "def test_a():\n    pass\n"})
    tracked = {"t/test_a.py"}
    assert ci_tree.run_kind(["pytest", "-q"], tracked) == ("full", "all")
    assert ci_tree.run_kind(["pytest", "-q", "t/test_a.py"], tracked) == ("run", "1")
    assert ci_tree.run_kind(["pytest", "t/test_a.py::test_a", "t/test_a.py"], tracked) == ("run", "2")
    assert ci_tree.run_kind(["pytest", "-k", "a"], tracked) == ("run", "all")
    assert ci_tree.run_kind(["pytest", "--co"], tracked) == ("collect", "0")
    assert ci_tree.run_kind(["python3", "-m", "pytest", "-q", "-n", "auto"], tracked) == ("full", "all")
    assert ci_tree.run_kind(["python3", "-m", "pytest", "-m", "slow"], tracked) == ("run", "all")
    done = _run(root, "--no-stamp", "--", "true")
    digest = ci_tree.gated_digest(root, lambda _p: True)
    assert done.stdout.strip().splitlines()[-1] == f"ci-tree {digest[:12]} full all exit 0"
    assert gate_history.last_ci_tree(root) is None, "--no-stamp writes no stamp"


# ── the push stamp, on both push routes ──────────────────────────────────────

COMMAND = "sh -c 'test -n \"$PASS\"'"


def _with_rule(repo: Path, **config: object) -> None:
    """Commit a config that switches the rule on, past the gate (as a bootstrap), and let the first
    sweep take the history as its starting point."""
    _write(repo, gc.CONFIG, json.dumps({**FIXTURE_CONFIG, **config}, indent=2) + "\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "chore: the rule", "--no-verify")
    assert "not swept" in _sweep(repo).stdout.lower()
    remote = repo.parent / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    _git(repo, "remote", "add", "origin", str(remote))


def _stamp(repo: Path, command: str, passing: bool = True) -> str:
    done = _run(repo, "--", *shlex.split(command), env={"PASS": "1"} if passing else {"PASS": ""})
    return done.stdout


def _push(repo: Path) -> subprocess.CompletedProcess:
    return _git(repo, "push", "-q", "origin", "HEAD:refs/heads/main", check=False)


def test_a_push_requires_a_passing_stamp_for_this_tree(gated_repo):
    _with_rule(gated_repo, verified_tree={"mode": "enforce", "command": COMMAND})
    refused = _push(gated_repo)
    assert refused.returncode != 0 and "has not passed on the tree being pushed" in refused.stdout + refused.stderr

    _stamp(gated_repo, COMMAND, passing=False)
    assert _push(gated_repo).returncode != 0, "a failing stamp"
    _stamp(gated_repo, "true")
    assert _push(gated_repo).returncode != 0, "another command's stamp"
    _write(gated_repo, "scripts/other.py", "X = 1\n")
    _git(gated_repo, "add", "-A")
    _stamp(gated_repo, COMMAND)
    _git(gated_repo, "reset", "-q")
    (gated_repo / "scripts/other.py").unlink()
    assert _push(gated_repo).returncode != 0, "another tree's stamp"

    _stamp(gated_repo, COMMAND)
    allowed = _push(gated_repo)
    assert allowed.returncode == 0, allowed.stdout + allowed.stderr

    # A stamp made from the index before `git commit` matches the commit it became.
    _write(gated_repo, "scripts/tool.py", "print(1)\n")
    _write(gated_repo, ".agent-rfc/designs/change.md", DESIGN)
    _write(gated_repo, ".agent-rfc/reviews/change.md", REVIEW_CLEAN)
    _git(gated_repo, "add", "-A")
    _stamp(gated_repo, COMMAND)
    made = _commit(gated_repo, MESSAGE.replace("feat: x", "feat: add tool"))
    assert made.returncode == 0, made.stderr
    allowed = _push(gated_repo)
    assert allowed.returncode == 0, allowed.stdout + allowed.stderr


def test_both_push_routes_apply_the_rule(gated_repo):
    _with_rule(gated_repo, verified_tree={"mode": "enforce", "command": COMMAND})
    swept = _sweep(gated_repo)
    assert swept.returncode == 1 and "has not passed on the tree being pushed" in swept.stdout
    decided = json.loads(_sweep(gated_repo, "--decision").stdout)
    assert decided["decision"] == "deny" and "has not passed" in decided["report"]
    assert _sweep(gated_repo, "--report").returncode == 0, "pre-commit's sweep asks no push rule"


def test_report_mode_prints_the_rule_and_allows_the_push(gated_repo):
    _with_rule(gated_repo, verified_tree={"mode": "report", "command": COMMAND})
    pushed = _push(gated_repo)
    assert pushed.returncode == 0, pushed.stdout + pushed.stderr
    assert "has not passed on the tree being pushed" in pushed.stdout + pushed.stderr


def test_only_the_configured_full_run_satisfies_a_push(tmp_path):
    root = _repo(tmp_path, {"lib.py": "X = 1\n"})
    config = gc.Config({"gated": ["*.py", gc.CONFIG], "verified_tree": {"mode": "enforce", "command": "pytest -q"}})
    digest = ci_tree.gated_digest(root, config.is_gated, "HEAD")

    def verdict(command: str, kind: str, code: int = 0, tree: str = digest):
        gate_history.record_ci_tree(root, tree, command, {"kind": kind}, command, code)
        return gate_sweep.tree_verified_problem(root, config)

    assert verdict("pytest -q", "collect") is not None
    assert verdict("pytest -q tests/test_a.py", "run") is not None, "a run of another command"
    assert verdict("pytest  -q", "run") is None, "a run whose command is the configured one, word for word"
    assert verdict("pytest -q", "full") is None
    assert verdict("pytest -q", "full", code=1) is not None
    assert verdict("pytest -q", "full", tree="0" * 64) is not None
    assert gate_sweep.tree_verified_problem(root, gc.Config({"gated": ["*.py"]})) is None, "off asks nothing"


# ── the graphs, current before a push ────────────────────────────────────────


def _mapped_repo(tmp_path: Path, files: dict, monkeypatch) -> Path:
    """A repository whose committed knowledge graph is a build from nothing of it."""
    root = _repo(tmp_path, files)
    monkeypatch.chdir(root)
    map_codebase.run_map()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "graph")
    return root


def test_graphs_are_compared_in_the_export_not_the_working_tree(tmp_path, monkeypatch):
    root = _mapped_repo(tmp_path, {"a.py": "X = 1\n", "b.py": "Y = 1\n"}, monkeypatch)
    _write(root, "a.py", "import b\n")  # an unstaged edit that would change the graph
    before = (_git(root, "status", "--porcelain").stdout, (root / ci_tree.KG).read_bytes())
    assert ci_tree.graphs_current(root, "HEAD") is None
    assert (_git(root, "status", "--porcelain").stdout, (root / ci_tree.KG).read_bytes()) == before
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "an import, graph not rebuilt")
    assert "is not a build from nothing" in (ci_tree.graphs_current(root, "HEAD") or "")


def test_the_trace_graph_is_checked_where_the_tree_tracks_it(tmp_path, monkeypatch):
    root = _mapped_repo(tmp_path, {"a.py": "X = 1\n"}, monkeypatch)
    _write(root, ci_tree.TRACE, "{}\n")
    _write(root, "scripts/trace_graph.py", "import sys\nsys.exit(1)\n")
    monkeypatch.chdir(root)
    map_codebase.run_map()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "a trace graph its builder says is stale")
    assert "trace_graph.json" in (ci_tree.graphs_current(root, "HEAD") or "")
    _write(root, "scripts/trace_graph.py", "import sys\nsys.exit(0)\n")
    map_codebase.run_map()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "current")
    assert ci_tree.graphs_current(root, "HEAD") is None


def test_graphs_current_runs_without_networkx(tmp_path, monkeypatch):
    root = _mapped_repo(tmp_path, {"a.py": "import b\n", "b.py": "X = 1\n"}, monkeypatch)
    monkeypatch.setitem(sys.modules, "networkx", None)  # `import networkx` now raises ImportError
    assert ci_tree.graphs_current(root, "HEAD") is None


def test_a_stale_graph_refuses_the_push(gated_repo):
    stale = json.dumps({"directed": True, "multigraph": False, "graph": {}, "nodes": [], "edges": []}) + "\n"
    _write(gated_repo, ci_tree.KG, stale)
    _with_rule(gated_repo, knowledge_graph="enforce")
    refused = _push(gated_repo)
    assert refused.returncode != 0 and "knowledge_graph.json at HEAD is not a build from nothing" in refused.stdout


def test_a_stale_graph_refuses_the_push_with_the_stamp_rule_on_too(gated_repo):
    _write(gated_repo, ci_tree.KG, json.dumps({"nodes": [], "edges": []}) + "\n")
    _with_rule(gated_repo, knowledge_graph="enforce", verified_tree={"mode": "enforce", "command": "true"})
    _stamp(gated_repo, "true")
    refused = _push(gated_repo)
    assert refused.returncode != 0 and "knowledge_graph.json" in refused.stdout
    assert "has not passed" not in refused.stdout, "the stamp itself passed"


def test_a_stale_graph_in_report_or_off(gated_repo):
    _write(gated_repo, ci_tree.KG, json.dumps({"nodes": [], "edges": []}) + "\n")
    _with_rule(gated_repo, knowledge_graph="report")
    pushed = _push(gated_repo)
    assert pushed.returncode == 0 and "knowledge_graph.json" in pushed.stdout + pushed.stderr
    config = gc.Config({**FIXTURE_CONFIG, "knowledge_graph": "off"})
    assert gate_sweep.graphs_current_problem(gated_repo, config) is None, "off: not asked"
    problems = gc.Config({**FIXTURE_CONFIG, "knowledge_graph": "on"}).problems()
    assert any("'knowledge_graph' is 'on'" in p for p in problems)


# ── the per-commit selection (`--print-selection`, never the stamp) ──────────


def _chain_repo(tmp_path: Path, seed: int) -> tuple[Path, dict, set]:
    """scripts/m0.py, imported by a chain of 1-4 modules ending in a test; named by path in a runner
    module a test imports (a RUNS edge); and an unrelated test. -> (root, edges the test wrote, expected)."""
    rng = random.Random(seed)  # noqa: S311 -- a seeded generator of test repositories, not a secret
    depth = rng.randint(1, 4)
    files = {"scripts/m0.py": "X = 1\n", "scripts/x.py": "Y = 1\n",
             "scripts/test/test_other.py": "import x\n\ndef test_o():\n    pass\n",
             "scripts/r.py": 'TOOL = "scripts/m0.py"\n',
             "scripts/test/test_runner.py": "import r\n\ndef test_r():\n    pass\n"}
    edges = {"scripts/r.py": {"scripts/m0.py"}, "scripts/test/test_runner.py": {"scripts/r.py"},
             "scripts/test/test_other.py": {"scripts/x.py"}}
    previous = "m0"
    for n in range(1, depth + 1):
        files[f"scripts/c{n}.py"] = f"import {previous}\n"
        edges[f"scripts/c{n}.py"] = {f"scripts/{previous}.py"}
        previous = f"c{n}"
    files["scripts/test/test_chain.py"] = f"import {previous}\n\ndef test_c():\n    pass\n"
    edges["scripts/test/test_chain.py"] = {f"scripts/{previous}.py"}
    root = _repo(tmp_path, files, name=f"seed{seed}")
    # The oracle: a breadth-first walk over the edges written above, not over the graph.
    reached, queue = {"scripts/m0.py"}, deque(["scripts/m0.py"])
    while queue:
        node = queue.popleft()
        for source, targets in edges.items():
            if node in targets and source not in reached:
                reached.add(source)
                queue.append(source)
    expected = {p for p in reached if Path(p).name.startswith("test_")}
    if rng.random() < 0.5:
        _write(root, "scripts/test/test_other.py", "import x\n\ndef test_o():\n    assert True\n")
        expected.add("scripts/test/test_other.py")
    return root, edges, expected


def test_the_selection_follows_dependents_to_any_depth(tmp_path):
    for seed in range(5):
        root, _edges, expected = _chain_repo(tmp_path, seed)
        base = _git(root, "rev-parse", "HEAD").stdout.strip()
        _write(root, "scripts/m0.py", "X = 2\n")
        _git(root, "add", "-A")
        chosen = ci_tree.select_tests(root, map_codebase.build_graph(root), base)
        assert chosen.kind == "impacted", chosen.reason
        assert set(chosen.tests) == expected, f"seed {seed}"
        assert "scripts/test/test_runner.py" in chosen.tests, "a RUNS edge is followed"


def test_a_changed_test_file_the_graph_does_not_know_is_selected(tmp_path):
    """A test file added since the graph was built is not a node; a file that names it is its reader,
    and the test file itself is selected as every changed test file is."""
    root = _repo(tmp_path, {"scripts/m.py": "X = 1\n", "scripts/cat.py": 'SUITE = "scripts/test/test_new.py"\n'})
    base = _git(root, "rev-parse", "HEAD").stdout.strip()
    graph = map_codebase.build_graph(root)
    _write(root, "scripts/test/test_new.py", "def test_n():\n    pass\n")
    _git(root, "add", "-A")
    chosen = ci_tree.select_tests(root, graph, base)
    assert chosen.kind == "impacted", chosen.reason
    assert chosen.tests == ["scripts/test/test_new.py"]


TRIGGER_CASES = {  # one changed path per entry of FULL_SUITE_TRIGGERS, written out here
    "conftest.py": "scripts/test/conftest.py",
    "pytest.ini": "pytest.ini",
    "pyproject.toml": "pyproject.toml",
    "setup.cfg": "setup.cfg",
    "requirements*.txt": "requirements-dev.txt",
    "requirements.lock": "requirements.lock",
    "package.json": "portal/package.json",
    "package-lock.json": "portal/package-lock.json",
    ".github/workflows/*": ".github/workflows/ci.yml",
}


def test_each_trigger_selects_the_full_suite(tmp_path):
    assert set(TRIGGER_CASES) == set(ci_tree.FULL_SUITE_TRIGGERS)
    files = {path: "a\n" for path in TRIGGER_CASES.values()}
    root = _repo(tmp_path, {**files, "scripts/m.py": "X = 1\n", "docs/unnamed.md": "a\n"})
    base = _git(root, "rev-parse", "HEAD").stdout.strip()
    graph = map_codebase.build_graph(root)

    def full_for(change) -> str:
        change()
        _git(root, "add", "-A")
        chosen = ci_tree.select_tests(root, graph, base)
        _git(root, "reset", "-q", "--hard")
        assert chosen.kind == "full", chosen
        return chosen.reason

    for pattern, path in TRIGGER_CASES.items():
        assert path in full_for(lambda path=path: _write(root, path, "b\n")), pattern
    assert "no file names docs/unnamed.md" in full_for(lambda: _write(root, "docs/unnamed.md", "b\n"))
    assert "is deleted" in full_for(lambda: (root / "scripts/m.py").unlink())
    _write(root, "scripts/m.py", "X = 2\n")
    _git(root, "add", "-A")
    assert ci_tree.select_tests(root, graph, base, graphs_problem="the graph is stale").reason == "the graph is stale"
    assert ci_tree.select_tests(root, graph, None).kind == "full"


def test_a_path_the_graph_has_no_node_for_selects_its_readers(tmp_path):
    root = _repo(tmp_path, {
        "docs/x.md": "a\n", ".agent-rfc/reviews/y.md": "a\n",
        "scripts/test/test_doc.py": 'DOC = "docs/x.md"\n\ndef test_d():\n    pass\n',
        "scripts/rev.py": 'REVIEWS = ".agent-rfc/reviews"\n',
        "scripts/test/test_rev.py": "import rev\n\ndef test_r():\n    pass\n",
        "scripts/test/test_none.py": "def test_n():\n    pass\n",
    })
    base = _git(root, "rev-parse", "HEAD").stdout.strip()
    assert ci_tree.readers(root, None, ".agent-rfc/reviews/y.md") == ["scripts/rev.py"]
    _write(root, "docs/x.md", "b\n")
    _write(root, ".agent-rfc/reviews/y.md", "b\n")
    _git(root, "add", "-A")
    chosen = ci_tree.select_tests(root, map_codebase.build_graph(root), base)
    assert chosen.kind == "impacted", chosen.reason
    assert chosen.tests == ["scripts/test/test_doc.py", "scripts/test/test_rev.py"]


def _with_base(root: Path, monkeypatch) -> None:
    """`--print-selection` reads the index's graph and measures from `origin/main`: both committed."""
    monkeypatch.chdir(root)
    map_codebase.run_map()
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "graph")
    _git(root, "update-ref", "refs/remotes/origin/main", "HEAD")


def test_only_pytest_files_are_printed(tmp_path, monkeypatch, capsys):
    root = _repo(tmp_path, {
        "portal/lib/a.ts": "export const a = 1;\n",
        "portal/test/a.test.ts": 'import { a } from "../lib/a";\n',
        "scripts/m.py": "X = 1\n",
        "scripts/test/test_m.py": "import m\n\ndef test_m():\n    pass\n",
    })
    _with_base(root, monkeypatch)
    _write(root, "portal/lib/a.ts", "export const a = 2;\n")
    _write(root, "scripts/m.py", "X = 2\n")
    _git(root, "add", "-A")
    capsys.readouterr()
    assert ci_tree.main(["--print-selection"]) == 0
    assert capsys.readouterr().out.splitlines() == ["scripts/test/test_m.py"]


def test_print_selection_prints_changed_files_when_full(tmp_path, monkeypatch, capsys):
    root = _repo(tmp_path, {
        "scripts/m.py": "X = 1\n", "scripts/test/test_m.py": "import m\n\ndef test_m():\n    pass\n",
        "scripts/test/test_gone.py": "def test_g():\n    pass\n",
        "scripts/test/test_kept.py": "def test_k():\n    pass\n",
    })
    _with_base(root, monkeypatch)
    capsys.readouterr()
    assert ci_tree.main(["--print-selection"]) == 0
    assert capsys.readouterr().out == "", "an empty selection prints nothing: the per-commit line runs --co"

    (root / "scripts/test/test_gone.py").unlink()
    _write(root, "scripts/test/test_kept.py", "def test_k():\n    assert True\n")
    _write(root, "pytest.ini", "[pytest]\n")
    _git(root, "add", "-A")
    assert ci_tree.main(["--print-selection"]) == 0
    printed = capsys.readouterr()
    assert printed.out.splitlines() == ["scripts/test/test_kept.py"], "the changed pytest files that still exist"
    assert printed.err.startswith("full: ")

    def broken(*_args, **_kwargs):
        raise RuntimeError("no graph")

    monkeypatch.setattr(ci_tree, "select_tests", broken)
    assert ci_tree.main(["--print-selection"]) != 0


# ── the command: `-n` needs xdist where it runs ──────────────────────────────


def _fake_python(tmp_path: Path, has_xdist: bool) -> Path:
    """An interpreter that answers `-c "import xdist"` and records any other run."""
    folder = tmp_path / ("with" if has_xdist else "without")
    folder.mkdir()
    fake = folder / "python3"
    fake.write_text("#!/bin/sh\n"
                    'if [ "$1" = "-c" ]; then exit ' + ("0" if has_xdist else "1") + "; fi\n"
                    f'touch "{tmp_path}/ran"\n')
    fake.chmod(0o755)
    return fake


@pytest.mark.parametrize("spelling", [["-n", "auto"], ["-n4"], ["--numprocesses", "2"], ["--numprocesses=2"]])
def test_a_parallel_command_without_xdist_stops_before_running(tmp_path, spelling):
    root = _repo(tmp_path, {"a.txt": "1\n"})
    fake = _fake_python(tmp_path, has_xdist=False)
    done = _run(root, "--no-stamp", "--", str(fake), "-m", "pytest", *spelling)
    assert done.returncode == 2 and f"needs pytest-xdist in {fake}" in done.stdout
    assert not (tmp_path / "ran").exists()
    fake = _fake_python(tmp_path, has_xdist=True)
    done = _run(root, "--no-stamp", "--", str(fake), "-m", "pytest", *spelling)
    assert done.returncode == 0, done.stdout
    assert (tmp_path / "ran").exists()


def test_a_pytest_command_is_recognised_by_its_first_words():
    assert ci_tree.is_pytest_command(["pytest", "-q"])
    assert ci_tree.is_pytest_command([".venv/bin/pytest"])
    assert ci_tree.is_pytest_command(["python3.11", "-m", "pytest"])
    assert not ci_tree.is_pytest_command(["uv", "run", "pytest"])
    assert not ci_tree.is_pytest_command(["npm", "test"])


# ── (b) TypeScript: every test file is one the runner lists ──────────────────


def _fake_npx(tmp_path: Path, listed: list) -> dict:
    folder = tmp_path / "npxbin"
    folder.mkdir()
    (folder / "npx").write_text(f"#!/bin/sh\necho '{json.dumps(listed)}'\n")
    (folder / "npx").chmod(0o755)
    return {"PATH": f"{folder}:{os.environ['PATH']}"}


def test_a_typescript_test_file_the_runner_skips_stops_the_run(tmp_path):
    root = _repo(tmp_path, {
        "web/package.json": json.dumps({"devDependencies": {"vitest": "^2"}}),
        "web/a.test.ts": "", "web/b.test.ts": "", "web/c.spec.ts": "",
    })
    done = _run(root, "--no-stamp", "--", "true", env=_fake_npx(tmp_path, ["a.test.ts", "b.test.ts"]))
    assert done.returncode == 2
    assert "web/c.spec.ts is a test file vitest does not run" in done.stdout


def test_an_unknown_typescript_runner_is_a_note_not_a_pass(tmp_path):
    root = _repo(tmp_path, {"web/package.json": json.dumps({"scripts": {"test": "node a.test.ts"}}),
                            "web/a.test.ts": ""})
    done = _run(root, "--no-stamp", "--", "true")
    assert done.returncode == 0
    assert "TypeScript collection not checked in web: no runner it can ask (vitest or jest)" in done.stdout


def test_a_test_pytest_does_not_collect_stops_the_run(tmp_path):
    """(b), Python: a name defined twice (the second replaces the first) and a test in a file pytest
    does not match are both found before the command runs."""
    root = _repo(tmp_path, {
        "pytest.ini": "[pytest]\ntestpaths = tests\n",
        "tests/test_a.py": "def test_one():\n    pass\n\n\ndef test_one():\n    pass\n",
        "tests/checks_b.py": "def test_hidden():\n    pass\n",
    })
    done = _run(root, "--no-stamp", "--", sys.executable, "-m", "pytest", "-q")
    assert done.returncode == 2, done.stdout
    assert "tests/test_a.py::test_one is defined twice" in done.stdout
    assert "tests/checks_b.py::test_hidden is defined but pytest does not collect it" in done.stdout
