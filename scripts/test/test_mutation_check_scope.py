"""
scripts/test/test_mutation_check_scope.py — on a pull request a mutation suite
runs when what it protects changes, and the suites that run are dealt across
parallel shards (.agent-rfc/designs/mutation-ci-fast.md, superseding
mutation-ci-scope.md).

A suite's triggers are the files its mutations edit, its tests, the repository
modules those tests import, a shared set, and any `watch` globs it adds. A base
the clone cannot use runs everything. The selection is read from real git
history, and the workflow wiring from the file CI runs.
"""

from __future__ import annotations

import dataclasses
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import mutation_check as mc

ZEROS = "0" * 40
SELF_TEST = REPO / ".github" / "workflows" / "self-test.yml"


def _suite(name: str, path: str = "scripts/target.py", tests: tuple[str, ...] = ("scripts/test/test_t.py",),
           watch: tuple[str, ...] = ()) -> "mc.Suite":
    return mc.Suite(name=name, tests=tests, mutations=(mc.Mutation("m", path, "a", "b"),), watch=watch)


def _names(suites) -> list[str]:
    return [s.name for s in suites]


# ── What runs on a pull request ─────────────────────────────────────────────


def test_a_suite_is_skipped_when_none_of_its_files_changed():
    run, skipped = mc.select_suites((_suite("s"),), changed={"docs/UserManual.md"})
    assert run == [] and _names(s for s, _ in skipped) == ["s"]
    assert "none of its files changed" in skipped[0][1]


@pytest.mark.parametrize("changed", ["scripts/target.py", "scripts/test/test_t.py"])
def test_a_suite_runs_when_a_file_it_mutates_or_a_test_changed(changed):
    run, _ = mc.select_suites((_suite("s"),), changed={"README.md", changed})
    assert _names(run) == ["s"]


@pytest.mark.parametrize("shared", ["scripts/mutation_check.py", "scripts/test/conftest.py", "requirements.lock",
                                    "pytest.ini", ".github/workflows/self-test.yml"])
def test_a_shared_file_runs_every_suite(shared):
    run, skipped = mc.select_suites((_suite("a"), _suite("b", path="agentsmith/x.py")), changed={shared})
    assert _names(run) == ["a", "b"] and skipped == []


def test_a_watch_glob_still_runs_its_suite():
    run, _ = mc.select_suites((_suite("s", watch=(".github/scratch-tenants/*",)),),
                              changed={".github/scratch-tenants/apps/go/main.go"})
    assert _names(run) == ["s"]


def test_unknown_changes_run_everything():
    run, skipped = mc.select_suites((_suite("a"), _suite("b")), changed=None)
    assert _names(run) == ["a", "b"] and skipped == []


def test_a_module_a_test_imports_is_a_trigger():
    """Read from the test's syntax tree: a sibling helper, a script, a package
    module, and a hyphenated script loaded by name."""
    imported = mc.imported_by("scripts/test/test_scaffold_review.py")
    assert {"scripts/test/test_process_gate.py", "agentsmith/cli.py"} <= imported
    assert "scripts/generate-ide-config.py" in mc.imported_by("scripts/test/test_ci_package_managers.py")
    assert "scripts/security/runners/delegating.py" in mc.imported_by("scripts/test/test_security_vendored_install.py")


def test_every_suite_is_triggered_by_its_own_mutations_and_tests():
    """The guarantee the narrowing rests on, over the real catalogue."""
    import fnmatch

    for suite in mc.CATALOGUE:
        globs = mc.triggers(suite)
        for path in {m.path for m in suite.mutations} | set(suite.tests):
            assert any(fnmatch.fnmatchcase(path, glob) for glob in globs), f"{suite.name}: {path}"


# ── Shards ──────────────────────────────────────────────────────────────────


def _pairs(suites) -> list[tuple[str, str]]:
    return [(s.name, m.name) for s in suites for m in s.mutations]


def _selections() -> "list[tuple[mc.Suite, ...]]":
    """What a push or a pull request can select: everything, one suite, or any few."""
    draw = random.Random(20261230)  # noqa: S311 -- repeatable test data, not a secret
    few = [tuple(sorted(draw.sample(mc.CATALOGUE, draw.randint(2, 12)), key=mc.CATALOGUE.index)) for _ in range(40)]
    return [mc.CATALOGUE, *((suite,) for suite in mc.CATALOGUE), *few]


@pytest.mark.parametrize("count", range(1, 8))
def test_the_shards_run_every_mutation_exactly_once(count, monkeypatch):
    """Whatever is selected and whatever the weights say: a suite may be split,
    a mutation is never dropped or run twice (.agent-rfc/designs/split-heavy-suites.md)."""
    draw = random.Random(count)  # noqa: S311 -- repeatable test data, not a secret
    for selected in _selections():
        for weights in (mc.MINUTES, {s.name: draw.choice([0.0, 0.1, 1.0, 9.0, 60.0]) for s in mc.CATALOGUE}):
            monkeypatch.setattr(mc, "MINUTES", weights)
            shards = [mc.shard(selected, i, count) for i in range(1, count + 1)]
            assert Counter(p for s in shards for p in _pairs(s)) == Counter(_pairs(selected))
            for dealt in shards:
                assert len(set(_names(dealt))) == len(dealt), "one shard runs one suite's baseline twice"
                assert all(suite.mutations for suite in dealt), "a baseline with nothing to test"


def test_a_piece_is_its_suite_with_fewer_mutations():
    whole = {s.name: s for s in mc.CATALOGUE}
    for i in range(1, 5):
        for piece in mc.shard((whole["framework_sync"],), i, 4):
            assert dataclasses.replace(piece, mutations=whole[piece.name].mutations) == whole[piece.name]


def _numbered(name: str, mutations: int) -> "mc.Suite":
    return mc.Suite(name=name, tests=("t.py",),
                    mutations=tuple(mc.Mutation(f"m{i}", "x.py", "a", "b") for i in range(mutations)))


def test_a_suite_heavier_than_a_shards_share_is_split_and_a_lighter_one_is_not(monkeypatch):
    monkeypatch.setattr(mc, "MINUTES", {"heavy": 60.0, "light": 10.0, "small": 10.0})
    heavy, light, small = _numbered("heavy", 30), _numbered("light", 5), _numbered("small", 5)

    shards = [mc.shard((heavy, light, small), i, 4) for i in range(1, 5)]

    held = {name: sum(name in _names(s) for s in shards) for name in ("heavy", "light", "small")}
    assert held == {"heavy": 3, "light": 1, "small": 1}, "60 of 80 minutes over four shards of 20 is three pieces"
    # 30 mutations and a baseline are 31 runs in 60 minutes; a third is 10 and a baseline of its own.
    weights = [minutes for dealt in mc.plan((heavy, light, small), 4) for s, _, minutes in dealt if s.name == "heavy"]
    assert weights == pytest.approx([60 * 11 / 31] * 3)


def test_a_suite_alone_uses_every_shard(monkeypatch):
    """The case this exists for: a pull request that changes only `sync`."""
    monkeypatch.setattr(mc, "MINUTES", {"alone": 60.0})
    assert [len(mc.shard((_numbered("alone", 35),), i, 4)[0].mutations) for i in range(1, 5)] == [9, 9, 9, 8]


def test_the_plan_is_the_same_on_every_shard_and_balanced():
    plans = [[_pairs(mc.shard(mc.CATALOGUE, i, 4)) for i in range(1, 5)] for _ in range(2)]
    assert plans[0] == plans[1]
    loads = [sum(minutes for _, _, minutes in dealt) for dealt in mc.plan(mc.CATALOGUE, 4)]
    heaviest = max(minutes for dealt in mc.plan(mc.CATALOGUE, 4) for _, _, minutes in dealt)
    assert max(loads) - min(loads) <= heaviest, loads
    # A piece costs its suite's baseline again, so one may sit a little above the share.
    assert heaviest <= 1.5 * sum(loads) / 4, "no suite, or piece of one, sets the time on its own"


def test_a_shard_says_how_much_of_a_suite_it_was_dealt():
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "mutation_check.py"), "--shard", "1/4", "--list",
                           "framework_sync"], capture_output=True, text=True, check=False, timeout=60)
    assert done.returncode == 0, done.stderr
    [whole] = [s for s in mc.CATALOGUE if s.name == "framework_sync"]
    held = len(mc.shard((whole,), 1, 4)[0].mutations)
    assert held < len(whole.mutations)
    assert f"shard 1/4: framework_sync ({held} of {len(whole.mutations)} mutations)" in done.stdout


def test_every_measured_minute_names_a_suite():
    assert set(mc.MINUTES) <= set(_names(mc.CATALOGUE)), set(mc.MINUTES) - set(_names(mc.CATALOGUE))


@pytest.mark.parametrize("spec", ["0/4", "5/4", "1/0", "x", "1-4"])
def test_a_bad_shard_is_refused(spec):
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "mutation_check.py"), "--shard", spec, "--list"],
                          capture_output=True, text=True, check=False, timeout=60)
    assert done.returncode == 2 and "--shard" in done.stderr


def test_an_empty_shard_says_so_and_passes():
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "mutation_check.py"), "--shard", "4/4",
                           "testing_double"], capture_output=True, text=True, check=False, timeout=120)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "shard 4/4: none" in done.stdout and "no suite ran" in done.stdout


# ── The workflow CI runs ────────────────────────────────────────────────────


def _self_test() -> dict:
    return yaml.safe_load(SELF_TEST.read_text(encoding="utf-8"))


def test_the_shards_ci_runs_are_the_ones_the_runner_deals():
    job = _self_test()["jobs"]["mutations"]
    shards = job["strategy"]["matrix"]["shard"]
    [step] = [s for s in job["steps"] if "mutation_check.py" in s.get("run", "")]
    assert shards == list(range(1, len(shards) + 1))
    assert f'if [ -n "$SHARD" ]; then args+=(--shard "$SHARD/{len(shards)}"); fi' in step["run"]
    assert job["strategy"]["fail-fast"] is False, "one failing shard must not hide the others"


def test_only_a_pull_request_is_narrowed():
    """`main`, the weekly run and a manual run test every suite."""
    workflow = _self_test()
    on = workflow[True] if True in workflow else workflow["on"]  # YAML 1.1 reads `on:` as true
    assert {"push", "pull_request", "schedule", "workflow_dispatch"} <= set(on)
    [step] = [s for s in workflow["jobs"]["mutations"]["steps"] if "mutation_check.py" in s.get("run", "")]
    assert step["env"]["BASE"] == "${{ github.event.pull_request.base.sha }}"
    assert 'if [ -n "$BASE" ]; then args+=(--changed-since "$BASE"); fi' in step["run"]


def test_each_shard_is_its_own_required_check_and_cannot_be_skipped():
    """`main` requires each "Curated mutations (shard N/4)" by name, beside "Python
    scripts/runtime/examples", which no longer waits for them (owner, 2026-11-27;
    .agent-rfc/designs/mutation-shards-required.md). GitHub counts a skipped job as a
    passing required check, so no job behind a required context carries a condition, waits on
    another job, or has its failure forgiven; every job in this workflow is behind one. The
    shard's step must also end in `mutation_check.py`'s own exit status (PR125-R2, R3)."""
    jobs = _self_test()["jobs"]
    for name, job in jobs.items():
        assert "if" not in job, f"job {name!r}: a skipped job reads as a passed required check"
        assert "needs" not in job, f"job {name!r}: a job that waits on a failed job is skipped, which reads as a pass"
        assert "continue-on-error" not in job, f"job {name!r}: a job whose failure is forgiven reports green"
    shards = jobs["mutations"]
    [step] = [s for s in shards["steps"] if "mutation_check.py" in s.get("run", "")]
    assert "if" not in step and "continue-on-error" not in step and "shell" not in step, \
        "the shard's check would report green without its mutations having run, or having passed"
    assert "defaults" not in shards and "defaults" not in _self_test(), "the step must run under the default `bash -e`"
    run = step["run"].strip()
    assert run.endswith('python3 scripts/mutation_check.py "${args[@]}"'), \
        "the shard's step must end with mutation_check.py, so its exit status is the step's"
    assert "||" not in run and "set +e" not in run, "a forgiven mutation run would report green"
    python = jobs["python"]
    assert python["name"] == "Python scripts/runtime/examples"
    assert not any("needs.mutations" in str(s) for s in python["steps"])
    assert not any("mutation_check.py" in s.get("run", "") for s in python["steps"])


@pytest.fixture()
def history(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@x", *args],
                              capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q", "-b", "main")
    (root / "a.txt").write_text("1")
    git("add", "-A")
    git("commit", "-q", "-m", "one")
    base = git("rev-parse", "HEAD")
    (root / "hooks").mkdir()
    (root / "hooks" / "post-checkout").write_text("x")
    git("add", "-A")
    git("commit", "-q", "-m", "two")
    return root, base


def test_the_changed_files_come_from_git(history):
    root, base = history
    assert mc.changed_files(base, cwd=root) == {"hooks/post-checkout"}
    assert mc.changed_files("HEAD", cwd=root) == set()


def test_uncommitted_and_new_files_count_as_changed(history):
    """Locally, the edit in progress is the change: skipping the suite that
    guards a file being edited because it is not committed yet would skip it
    exactly when it matters. In CI the tree is clean, so this adds nothing."""
    root, _ = history
    (root / "a.txt").write_text("edited")
    (root / "new.py").write_text("x = 1")
    assert mc.changed_files("HEAD", cwd=root) == {"a.txt", "new.py"}


@pytest.mark.parametrize("ref", ["", ZEROS, "1234567890abcdef1234567890abcdef12345678"])
def test_a_base_the_clone_cannot_use_means_unknown(history, ref):
    """A new branch (all zeros), no base at all, or a commit a force-push or a
    shallow checkout left out: the changes are unknown, not empty."""
    root, _ = history
    assert mc.changed_files(ref, cwd=root) is None


def test_the_cli_names_a_skipped_suite_and_does_not_count_it_as_caught(tmp_path):
    """Run from its own committed copy, so the answer does not depend on what
    this checkout has uncommitted — the harness is one of the watched files."""
    root = tmp_path / "harness"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "mutation_check.py").write_text((REPO / "scripts" / "mutation_check.py").read_text())
    (root / "scripts" / "mutation_catalogue.py").write_text((REPO / "scripts" / "mutation_catalogue.py").read_text())
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "harness"]):
        subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@x", *args], check=True)

    result = subprocess.run([sys.executable, str(root / "scripts" / "mutation_check.py"), "--changed-since", "HEAD",
                             "tenant_adopt"], cwd=root, capture_output=True, text=True, check=False, timeout=120)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "tenant_adopt" in result.stdout and "skipped" in result.stdout
    assert "all caught" not in result.stdout, "a suite that did not run is not a suite that caught everything"


def test_the_cli_says_why_it_ran_everything(tmp_path):
    result = subprocess.run([sys.executable, str(REPO / "scripts" / "mutation_check.py"), "--changed-since", ZEROS,
                             "--list"], cwd=REPO, capture_output=True, text=True, check=False, timeout=60)
    assert result.returncode == 0
    assert "cannot tell what changed" in result.stdout


# ── A mutation is caught by its first failing test (mutation-first-failure.md) ──


def _toy_suite(tmp_path: Path, mutation: "mc.Mutation") -> "mc.Suite":
    """A target module and three tests, each of which records that it ran. Only
    the FIRST depends on the target's value, so a mutation of it is caught there."""
    (tmp_path / "target.py").write_text("VALUE = 1  # the value under test\n")
    ran = tmp_path / "ran.log"
    header = ("import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parent))\n"
              f"LOG = pathlib.Path({str(ran)!r})\n")
    (tmp_path / "test_toy.py").write_text(
        header
        + "def test_the_value():\n    LOG.open('a').write('value\\n')\n    import target\n"
          "    assert target.VALUE == 1\n"
        + "".join(f"def test_other_{i}():\n    LOG.open('a').write('other\\n')\n" for i in range(3)))
    return mc.Suite(name="toy", tests=(str(tmp_path / "test_toy.py"),), mutations=(mutation,))


def _ran(tmp_path: Path) -> list[str]:
    log = tmp_path / "ran.log"
    return log.read_text().split() if log.exists() else []


def test_a_caught_mutation_stops_at_its_first_failing_test(tmp_path, monkeypatch):
    monkeypatch.setattr(mc, "REPO", tmp_path)
    suite = _toy_suite(tmp_path, mc.Mutation("the value moves", "target.py", "VALUE = 1", "VALUE = 2"))

    problems = mc.run_suite(suite)

    assert problems == []
    # The baseline ran all four; the mutation run stopped at the first, which failed.
    assert _ran(tmp_path) == ["value", "other", "other", "other", "value"]
    assert (tmp_path / "target.py").read_text() == "VALUE = 1  # the value under test\n", "restored"


def test_a_surviving_mutation_still_runs_every_test(tmp_path, monkeypatch):
    """Stopping early must never hide a survivor: nothing fails, so nothing stops."""
    monkeypatch.setattr(mc, "REPO", tmp_path)
    suite = _toy_suite(tmp_path, mc.Mutation("only the comment moves", "target.py", "# the value", "# a value"))

    problems = mc.run_suite(suite)

    assert len(problems) == 1 and "SURVIVED" in problems[0]
    assert _ran(tmp_path) == ["value", "other", "other", "other"] * 2


def test_a_baseline_runs_every_test_even_after_a_failure(tmp_path, monkeypatch):
    """A baseline that stopped at its first failure would hide the second."""
    calls = []
    monkeypatch.setattr(mc.subprocess, "run", lambda args, **kw: calls.append(args) or
                        subprocess.CompletedProcess(args, 1, "", "1 failed"))
    suite = mc.Suite(name="toy", tests=("t.py",),
                     mutations=(mc.Mutation("m", "scripts/mutation_check.py", "def main", "def main"),))

    problems = mc.run_suite(suite)

    assert "BASELINE ALREADY FAILING" in problems[0]
    assert "-x" not in calls[0]


# ── Several processes for a suite that declares them (split-heavy-suites.md) ──


@pytest.mark.parametrize("workers", [0, 2])
@pytest.mark.parametrize(("before", "after", "verdict"), [
    ("VALUE = 1", "VALUE = 2", None),
    ("# the value", "# a value", "SURVIVED"),
])
def test_workers_do_not_change_a_verdict(tmp_path, monkeypatch, workers, before, after, verdict):
    monkeypatch.setattr(mc, "REPO", tmp_path)
    suite = dataclasses.replace(_toy_suite(tmp_path, mc.Mutation("m", "target.py", before, after)), workers=workers)

    problems = mc.run_suite(suite)

    assert problems == [] if verdict is None else (len(problems) == 1 and verdict in problems[0])
    assert (tmp_path / "target.py").read_text() == "VALUE = 1  # the value under test\n", "restored"
    if verdict:
        assert Counter(_ran(tmp_path)) == {"value": 2, "other": 6}, "the baseline and a survivor run every test"


@pytest.mark.parametrize("workers", [0, 2])
def test_a_failing_baseline_is_reported_with_workers_too(tmp_path, monkeypatch, workers):
    monkeypatch.setattr(mc, "REPO", tmp_path)
    suite = dataclasses.replace(_toy_suite(tmp_path, mc.Mutation("m", "target.py", "VALUE = 7", "VALUE = 8")),
                                workers=workers)
    (tmp_path / "target.py").write_text("VALUE = 7\n")

    [problem] = mc.run_suite(suite)

    assert "BASELINE ALREADY FAILING" in problem


def test_with_workers_too_a_caught_mutation_stops_the_run(tmp_path, monkeypatch):
    """xdist hands each worker a block of tests at the start (50 of these 400), and a
    worker finishes its block after `-x` has stopped the run: a mutation the third
    test caught took as long as one the last test caught."""
    monkeypatch.setattr(mc, "REPO", tmp_path)
    log = tmp_path / "ran.log"
    (tmp_path / "test_many.py").write_text(
        "import pathlib, time\nimport pytest\n\n\n@pytest.mark.parametrize('n', range(400))\ndef test_one(n):\n"
        f"    pathlib.Path({str(log)!r}).open('a').write(f'{{n}}\\n')\n    time.sleep(0.05)\n    assert n\n")

    result = mc._pytest((str(tmp_path / "test_many.py"),), first_failure=True, workers=2)

    assert result.returncode != 0
    assert len(log.read_text().split()) < 50, "each worker ran its whole block after the failure"


def _pytest_args(monkeypatch, workers: int) -> list[str]:
    seen = []
    monkeypatch.setattr(mc.subprocess, "run", lambda args, **kw: seen.append(args) or
                        subprocess.CompletedProcess(args, 0, "", ""))
    mc._pytest(("t.py",), workers=workers)
    return seen[0]


def test_the_baseline_and_every_mutation_get_the_suites_workers(tmp_path, monkeypatch):
    monkeypatch.setattr(mc, "REPO", tmp_path)
    suite = dataclasses.replace(_toy_suite(tmp_path, mc.Mutation("m", "target.py", "= 1", "= 2")), workers=3)
    seen = []

    def run(tests, *, first_failure=False, workers=0):
        seen.append((first_failure, workers))
        return subprocess.CompletedProcess([], int(first_failure), "", "")

    monkeypatch.setattr(mc, "_pytest", run)
    assert mc.run_suite(suite) == []
    assert seen == [(False, 3), (True, 3)]


def test_only_a_suite_that_asks_for_workers_gets_them(monkeypatch):
    assert "-n" not in _pytest_args(monkeypatch, 0)
    args = _pytest_args(monkeypatch, 4)
    assert args[args.index("-n") + 1] == "4"
    [heavy] = [s for s in mc.CATALOGUE if s.name == "framework_sync"]
    assert heavy.workers == 4


def test_without_the_plugin_a_suite_runs_in_one_process(monkeypatch):
    monkeypatch.setitem(sys.modules, "xdist", None)  # what an import of a missing module meets
    assert "-n" not in _pytest_args(monkeypatch, 4)
