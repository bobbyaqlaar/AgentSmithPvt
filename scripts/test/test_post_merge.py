"""
scripts/test/test_post_merge.py — a merge skips the full Self-Test only on proof
(.agent-rfc/designs/build-loop-cost.md, C5, invariant I3).

`main` runs scripts/post_merge.py in a real repository, against a stub `gh` that
answers from a table of recorded runs the test writes. The oracle is that table
and git's own `rev-parse <sha>^{tree}`; it never asks the script what it found.
The rest holds the two workflows to what the decision needs from them. The slow test
is last: a mutant is caught by the first test that fails.
"""

from __future__ import annotations

import inspect
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import post_merge as pm

yaml = pytest.importorskip("yaml")

REPO = Path(__file__).resolve().parents[2]
SELF_TEST = yaml.safe_load((REPO / ".github/workflows/self-test.yml").read_text(encoding="utf-8"))
POST_MERGE = yaml.safe_load((REPO / ".github/workflows/post-merge.yml").read_text(encoding="utf-8"))

HERE = "someone/project"
GOOD = {"path": ".github/workflows/self-test.yml", "event": "pull_request", "status": "completed",
        "conclusion": "success", "head_repository": {"full_name": HERE}, "expired": False}

# What can be wrong with a run that recorded the tree: one difference from GOOD each.
FATES: dict[str, dict] = {
    "passed": {},
    "failed": {"conclusion": "failure"},
    "cancelled": {"conclusion": "cancelled"},
    "timed out": {"conclusion": "timed_out"},
    "skipped": {"conclusion": "skipped"},
    "still running": {"status": "in_progress", "conclusion": None},
    "re-running after a pass": {"status": "queued", "conclusion": "success"},
    "another workflow": {"path": ".github/workflows/supply-chain.yml"},
    "a push": {"event": "push"},
    "a manual run": {"event": "workflow_dispatch"},
    "a fork": {"head_repository": {"full_name": "stranger/project"}},
    "a deleted fork": {"head_repository": None},
    "expired": {"expired": True},
}


def _answer(world: dict, path: str) -> str:
    """The API as GitHub documents it: artifacts filtered by exact name, and one run by id."""
    import json
    import re
    from urllib.parse import parse_qs, urlsplit
    url = urlsplit(path)
    one = re.fullmatch(r"repos/someone/project/actions/runs/(\d+)", url.path)
    broken = world["broken"]
    if broken == ("run" if one else "list"):
        raise OSError("gh: Server Error (HTTP 502)")
    if broken in ("not json", "another shape"):
        return "<html>" if broken == "not json" else "[]"
    if one:
        [row] = [r for r in world["rows"] if r["id"] == int(one[1])]
        return json.dumps({k: row[k] for k in ("id", "path", "event", "status", "conclusion", "head_repository")})
    assert url.path == "repos/someone/project/actions/artifacts", url.path
    [name] = parse_qs(url.query)["name"]
    rows = [r for r in world["rows"] if world["unfiltered"] or "tested-tree-" + r["tree"] == name]
    return json.dumps({"total_count": len(rows), "artifacts": [
        {"name": "tested-tree-" + r["tree"], "expired": r["expired"], "workflow_run": {"id": r["id"]}} for r in rows]})


# The same answers from a `gh` on PATH, so the command line is real too.
GH = f"""#!{sys.executable} -S
{inspect.getsource(_answer)}
import json, os, sys
assert sys.argv[1] == "api" and len(sys.argv) == 3, sys.argv
print(_answer(json.load(open(os.environ["GH_WORLD"])), sys.argv[2]))
"""


def _git(root: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=str(root), GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@x",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@x")
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True,
                          env=env).stdout.strip()


def _commit(root: Path, name: str, text: str) -> None:
    (root / name).write_text(text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", f"{name}: {text}")


@pytest.fixture()
def world(tmp_path, monkeypatch, capsys):
    """-> (repository, ask). `ask(rows, sha)` is what the workflow reads: the
    `tested` output, for commit `sha`, when GitHub holds `rows`."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _commit(root, "base.txt", "0")
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "gh").write_text(GH)
    (tools / "gh").chmod(0o755)
    table, output = tmp_path / "world.json", tmp_path / "output"
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GH_WORLD", str(table))
    monkeypatch.setenv("GITHUB_REPOSITORY", HERE)
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    for name in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.chdir(root)

    def ask(rows: list[dict], sha: str = "HEAD", broken: str = "", unfiltered: bool = False) -> str:
        table.write_text(json.dumps({"rows": rows, "broken": broken, "unfiltered": unfiltered}))
        output.write_text("")
        assert pm.main(["post_merge.py", sha]) == 0
        [line] = output.read_text().splitlines()
        said = capsys.readouterr().out
        assert said.count("\n") == 1 and said.startswith("Skipping" if line == "tested=true" else "Running"), said
        return line.removeprefix("tested=")

    return root, ask


def _row(tree: str, run_id: int, fate: str) -> dict:
    return {**GOOD, **FATES[fate], "tree": tree, "id": run_id}


def _proved(rows: list[dict], tree: str) -> bool:
    """The oracle: some row holds this tree and differs from GOOD in nothing."""
    return any(r["tree"] == tree and all(r[k] == v for k, v in GOOD.items()) for r in rows)


# ── What the workflows must hold for the decision to mean anything ───────────


def _steps(workflow: dict) -> list[dict]:
    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]


def test_self_test_records_the_tree_it_checked_out(world):
    """The recording step, run as GitHub runs it, names the artifact the lookup asks for."""
    root, _ = world
    steps = SELF_TEST["jobs"]["process-gates"]["steps"]
    [record] = [s for s in steps if s.get("id") == "tree"]
    [upload] = [s for s in steps if "tested-tree" in str((s.get("with") or {}).get("name"))]
    temp = root.parent / "runner"
    temp.mkdir()
    subprocess.run(["bash", "-e", "-c", record["run"]], cwd=root, check=True,
                   env={**os.environ, "RUNNER_TEMP": str(temp), "GITHUB_OUTPUT": str(temp / "output")})
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    assert (temp / "output").read_text() == f"tree={tree}\n"
    assert upload["with"]["name"].replace("${{ steps.tree.outputs.tree }}", tree) == pm.ARTIFACT + tree
    assert (temp / Path(upload["with"]["path"].replace("${{ runner.temp }}", str(temp))).name).is_file()
    for step in (record, upload):
        assert step["if"] == "github.event_name == 'pull_request'"
        assert step["continue-on-error"] is True, "a record that cannot be written must not fail the pull request"


def test_only_the_word_true_skips_the_full_run():
    jobs = POST_MERGE["jobs"]
    full = jobs["self-test"]
    assert full["uses"] == "./" + pm.WORKFLOW and (REPO / pm.WORKFLOW).is_file()
    assert full["needs"] == "tested-tree"
    assert full["if"] == "${{ !cancelled() && needs.tested-tree.outputs.tested != 'true' }}"
    lookup = jobs["tested-tree"]
    assert lookup["outputs"] == {"tested": "${{ steps.lookup.outputs.tested }}"}
    [step] = [s for s in lookup["steps"] if s.get("id") == "lookup"]
    assert step["run"] == "python3 scripts/post_merge.py"
    assert "needs" not in lookup and "if" not in lookup, "a refused commit would leave the tree untested"


def test_every_push_to_main_is_gated_whatever_the_lookup_says():
    on = POST_MERGE[True] if True in POST_MERGE else POST_MERGE["on"]  # YAML 1.1 reads `on:` as true
    assert on == {"push": {"branches": ["main"]}}
    gate = POST_MERGE["jobs"]["process-gates"]
    assert not {"if", "needs", "continue-on-error"} & set(gate)


def test_the_two_process_gate_jobs_are_the_same_steps():
    """GitHub has no way to share them without renaming the required check, so they are held together."""
    mine = POST_MERGE["jobs"]["process-gates"]["steps"]
    theirs = [s for s in SELF_TEST["jobs"]["process-gates"]["steps"] if s.get("continue-on-error") is not True]
    assert mine[2]["env"] == {"BASE": "${{ github.event.before }}", "HEAD_SHA": "${{ github.sha }}"}
    assert theirs[2]["env"] == {"BASE": "${{ github.event.pull_request.base.sha || github.event.before }}",
                                "HEAD_SHA": "${{ github.event.pull_request.head.sha || github.sha }}"}
    strip = [{k: v for k, v in step.items() if k != "env" or n != 2} for n, step in enumerate(mine)]
    assert strip == [{k: v for k, v in step.items() if k != "env" or n != 2} for n, step in enumerate(theirs)]
    assert POST_MERGE["jobs"]["process-gates"]["name"] != SELF_TEST["jobs"]["process-gates"]["name"], \
        "the required check's name is Self-Test's alone"


def test_the_workflow_reads_and_never_writes():
    assert POST_MERGE["permissions"] == {"actions": "read", "contents": "read"}
    assert not any("permissions" in job for job in (*POST_MERGE["jobs"].values(), *SELF_TEST["jobs"].values()))
    assert "secrets" not in POST_MERGE["jobs"]["self-test"], "the full run would send the gate's record twice"


def test_no_expression_is_written_into_a_shell_script():
    scripts = [step["run"] for step in _steps(POST_MERGE) if "run" in step]
    scripts += [step["run"] for step in SELF_TEST["jobs"]["process-gates"]["steps"] if "run" in step]
    assert len(scripts) >= 8
    assert not [script for script in scripts if "${{" in script]


# ── The decision ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("fate", FATES)
def test_only_a_successful_pull_request_run_of_self_test_is_proof(world, fate):
    root, ask = world
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    assert ask([_row(tree, 7, fate)]) == ("true" if fate == "passed" else "false")
    # A second run of the same tree decides it, in either order.
    assert ask([_row(tree, 7, fate), _row(tree, 8, "passed")]) == "true"
    assert ask([_row(tree, 7, "passed"), _row(tree, 8, fate)]) == "true"


@pytest.mark.parametrize("broken", ["list", "run", "not json", "another shape"])
def test_an_api_error_runs_everything_even_beside_a_pass(world, broken):
    root, ask = world
    tree = _git(root, "rev-parse", "HEAD^{tree}")
    rows = [_row(tree, 7, "passed")]
    assert ask(rows) == "true"
    assert ask(rows, broken=broken) == "false"


def test_a_lookup_that_cannot_start_runs_everything(world, monkeypatch, tmp_path):
    root, ask = world
    rows = [_row(_git(root, "rev-parse", "HEAD^{tree}"), 7, "passed")]
    assert ask(rows, "0" * 40) == "false", "a commit this clone does not have"
    monkeypatch.delenv("GITHUB_REPOSITORY")
    assert ask(rows) == "false"
    monkeypatch.setenv("GITHUB_REPOSITORY", HERE)
    git_only = tmp_path / "git-only"
    git_only.mkdir()
    (git_only / "git").symlink_to(str(shutil.which("git")))
    monkeypatch.setenv("PATH", str(git_only))
    assert ask(rows) == "false", "no gh on the machine"


@pytest.mark.parametrize("tree", ["", "a" * 39, "a" * 41, "A" * 40, "a" * 40 + "\n", "$(id)" + "a" * 35,
                                  "a" * 39 + "&"])
def test_a_tree_that_is_not_forty_hex_characters_asks_nobody(monkeypatch, tree):
    monkeypatch.setattr(pm, "_gh", lambda path: pytest.fail(f"asked for {path}"))
    assert pm.find_proof(tree, HERE)[0] is False


@pytest.mark.parametrize("seed", range(8))
def test_a_merge_is_skipped_only_when_its_own_tree_passed(world, monkeypatch, seed):
    """Generated histories. Each pull request is tested on its merge with `main`, as GitHub
    checks it out, then landed by rebase: at once, or after another commit moved `main`."""
    root, ask = world
    # In this process, for the number of questions; the tests around it start the real command.
    monkeypatch.setattr(pm, "_gh", lambda path: json.loads(
        _answer(json.loads(Path(os.environ["GH_WORLD"]).read_text()), path)))
    rng = random.Random(seed)  # noqa: S311 -- a seeded test generator
    rows: list[dict] = []
    seen = set()
    for number in range(6):
        _git(root, "checkout", "-q", "-b", f"pr{number}", "main")
        for step in range(rng.randint(1, 2)):
            _commit(root, f"pr{number}-{step}.txt", str(rng.random()))
        behind = number % 4 == 2  # the branch is behind `main` when it is tested, which GitHub's merge covers
        if behind:
            _git(root, "checkout", "-q", "main")
            _commit(root, f"before{number}.txt", "x")
        _git(root, "checkout", "-q", "--detach", "main")
        _git(root, "merge", "-q", "--no-ff", "-m", "merge ref", f"pr{number}")
        tested = _git(root, "rev-parse", "HEAD^{tree}")
        some = rng.choices([*FATES, "passed", "passed", "no record"], k=rng.randint(1, 3))
        fates = ["passed"] if number < 3 else some
        rows += [_row(tested, 100 * number + n, fate) for n, fate in enumerate(fates) if fate != "no record"]
        moved = number == 1 or (number > 2 and rng.random() < 0.3)
        if moved:
            _git(root, "checkout", "-q", "main")
            _commit(root, f"after{number}.txt", "x")
        _git(root, "rebase", "-q", "main", f"pr{number}")
        _git(root, "checkout", "-q", "main")
        _git(root, "merge", "-q", "--ff-only", f"pr{number}")

        landed = _git(root, "rev-parse", "HEAD")
        tree = _git(root, "rev-parse", f"{landed}^{{tree}}")
        assert (tree == tested) is not moved, "the history is not the one this test means to build"
        rng.shuffle(rows)
        expected = _proved(rows, tree)
        seen.add(expected)
        answer = "true" if expected else "false"
        assert ask(rows, landed) == answer, (number, fates, moved)
        assert ask(rows, landed, unfiltered=True) == answer, "it trusted the API's name filter"
        assert ask(rows, landed, broken=rng.choice(["list", "not json", "another shape"])) == "false"
    assert seen == {True, False}
