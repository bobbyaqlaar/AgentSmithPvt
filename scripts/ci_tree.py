#!/usr/bin/env python3
"""
scripts/ci_tree.py — run a command in the tree being committed or pushed
(.agent-rfc/designs/invariants-not-instances.md, invariant 4, "Verify where it will run").

    python3 scripts/ci_tree.py [--link PATH]... [--no-stamp] -- COMMAND...
    python3 scripts/ci_tree.py --print-selection

The tree is made from the index with `git checkout-index`, not by cloning, so it holds exactly
what the commit will hold; it is a git repository of one commit, authored at the epoch, with
the subject `ci-tree`, no tags and no other history. A test that reads this repository's
subjects, tags or commit count fails there, as it would in CI's depth-1 checkout.

Without `--no-stamp` the run is recorded in `<git dir>/agentsmith/ci-tree.json` (the push stamp:
`.githooks/pre-push` refuses a push whose head has none for its gated files, where
`verified_tree` is on). With or without it, the last line printed is
`ci-tree <12 hex> <kind> <n or all> exit <code>`, the line a review's `Ran on:` quotes.

`--print-selection` prints the pytest files a change reaches (the per-commit feedback run); it
runs nothing and writes nothing. CI's own full run stays the authority.

Standard library only at module level, and so is what `graphs_current` imports (A6's
`build_graph`, `tracked_only` and `serialise` work on plain dicts): the pre-push process has no
networkx.
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
import posixpath
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from pathlib import Path
from typing import Callable, List, NamedTuple, Optional, Sequence

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# A file whose name says it is a test, for the untracked-file check: CI never sees one.
TEST_NAMES = ("test_*.py", "*_test.py", "*.test.ts")
PYTEST_NAMES = ("test_*.py", "*_test.py")
# A change to any of these can change what every test does, so the feedback run is the whole suite.
FULL_SUITE_TRIGGERS = ("conftest.py", "pytest.ini", "pyproject.toml", "setup.cfg", "requirements*.txt",
                       "requirements.lock", "package.json", "package-lock.json", ".github/workflows/*")
SELECTING_OPTIONS = ("-k", "-m", "--lf", "--ff", "--deselect")
KG = ".agent-rfc/fixtures/knowledge_graph.json"
TRACE = ".agent-rfc/fixtures/trace_graph.json"


class Selection(NamedTuple):
    kind: str            # "impacted" | "full"
    tests: List[str]
    reason: str


def _git(root: Path, *args: str, env: Optional[dict] = None, check: bool = True) -> str:
    done = subprocess.run(  # noqa: S603 -- git argv list, no shell
        ["git", *args], cwd=root, capture_output=True, text=True, env=env, check=False,  # noqa: S607 -- git on PATH
    )
    if check and done.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def _named(path: str, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatch(posixpath.basename(path), pattern) for pattern in patterns)


def untracked_tests(root: Path) -> List[str]:
    """Test files git does not track and no ignore rule covers: CI will not see them."""
    listed = _git(root, "ls-files", "-z", "--others", "--exclude-standard")
    return sorted(p for p in listed.split("\0") if p and _named(p, TEST_NAMES))


def gated_digest(root: Path, is_gated: Callable[[str], bool], treeish: Optional[str] = None) -> str:
    """sha256 over the sorted lines "<mode> <blob> <path>" of the gated files in the index
    (`git ls-files -s`) or, with `treeish`, in that commit (`git ls-tree -r`). The two sources give
    the same lines for the same content, so a stamp made before `git commit` matches the commit."""
    lines = []
    if treeish is None:
        for entry in _git(root, "ls-files", "-s", "-z").split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                mode, blob, _stage = meta.split(" ")
                lines.append((path, f"{mode} {blob} {path}"))
    else:
        for entry in _git(root, "ls-tree", "-r", "-z", treeish).split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                mode, _kind, blob = meta.split(" ")
                lines.append((path, f"{mode} {blob} {path}"))
    text = "\n".join(line for path, line in sorted(lines) if is_gated(path))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def export(root: Path, target: Path, links: Sequence[str] = (), treeish: Optional[str] = None) -> None:
    """The index (or `treeish`) as a one-commit repository at `target`, then each existing
    `<root>/<link>` linked into it. Not `git archive`, which honours `export-ignore` and
    `export-subst`; not `git clone`, which brings the history."""
    target.mkdir(parents=True, exist_ok=True)
    prefix = f"{target.resolve()}/"
    if treeish is None:
        _git(root, "checkout-index", "--all", f"--prefix={prefix}")
    else:
        with tempfile.TemporaryDirectory(prefix="ci-tree-index-") as scratch:
            env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
            _git(root, "read-tree", treeish, env=env)
            _git(root, "checkout-index", "--all", f"--prefix={prefix}", env=env)
    epoch = "1970-01-01T00:00:00Z"
    env = {**os.environ, "GIT_AUTHOR_DATE": epoch, "GIT_COMMITTER_DATE": epoch}
    for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):
        env.pop(name, None)
    _git(target, "init", "-q", "-b", "main", env=env)
    _git(target, "add", "-A", "--force", env=env)  # a tracked file matching .gitignore stays
    # No hook runs in the copy: it is not a commit of this repository, and a machine-wide hook that
    # tags or pushes would give it history.
    _git(target, "-c", "user.name=ci-tree", "-c", "user.email=ci-tree@example.invalid",
         "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
         "commit", "-q", "--allow-empty", "-m", "ci-tree", env=env)
    for link in links:
        source = root / link
        if source.exists() and not (target / link).exists():
            (target / link).parent.mkdir(parents=True, exist_ok=True)
            (target / link).symlink_to(source.resolve())


def default_links(root: Path) -> List[str]:
    """`node_modules` beside every tracked `package.json` that has one in the working tree."""
    found = []
    for path in _git(root, "ls-files", "-z", "--", "package.json", "*/package.json").split("\0"):
        if path:
            folder = posixpath.dirname(path)
            link = posixpath.join(folder, "node_modules") if folder else "node_modules"
            if (root / link).is_dir():
                found.append(link)
    return found


# ── What a command is ────────────────────────────────────────────────────────


def _is_python(word: str) -> bool:
    name = posixpath.basename(word)
    return name in ("python", "python3") or (name.startswith("python3.") and name[len("python3."):].isdigit())


def is_pytest_command(argv: Sequence[str]) -> bool:
    if not argv:
        return False
    if posixpath.basename(argv[0]) == "pytest":
        return True
    return _is_python(argv[0]) and list(argv[1:3]) == ["-m", "pytest"]


def pytest_interpreter(argv: Sequence[str]) -> Optional[str]:
    """The Python a pytest command runs under: the command's own first word when it is a Python;
    for a `pytest` script, `python` (else `python3`) beside the script's real path, not its shebang,
    which pip writes as `/bin/sh` for long paths. None when neither exists."""
    first = argv[0]
    located = first if "/" in first else shutil.which(first)
    if located is None:
        return None
    if _is_python(first):
        return located
    folder = Path(os.path.realpath(located)).parent
    for name in ("python", "python3"):
        if (folder / name).exists():
            return str(folder / name)
    return None


def parallel(argv: Sequence[str]) -> bool:
    """Does a pytest command ask for xdist's workers (`-n auto`, `-n4`, `--numprocesses 2`, `=2`)?"""
    return any(word in ("-n", "--numprocesses") or (word.startswith("-n") and not word.startswith("--"))
               or word.startswith("--numprocesses=") for word in argv[1:])


def run_kind(argv: Sequence[str], tracked: set) -> tuple[str, str]:
    """(kind, n or all) of a command: `collect 0` when it only collects; `run <n>` when it names test
    paths or selects with an option; otherwise `full all`."""
    if any(word in ("--co", "--collect-only") for word in argv):
        return "collect", "0"
    # pytest's own arguments: after `python -m pytest`, whose `-m` is the interpreter's, not a marker.
    words = list(argv[3:]) if _is_python(argv[0]) and list(argv[1:3]) == ["-m", "pytest"] else list(argv[1:])
    named = [w for w in words if w.split("::", 1)[0] in tracked]
    if named:
        return "run", str(len(named))
    if any(w in SELECTING_OPTIONS or w.startswith("--deselect=") for w in words):
        return "run", "all"
    return "full", "all"


# ── The per-commit selection (`--print-selection` only, never the stamp) ─────


def _tree_files(root: Path, treeish: Optional[str]) -> set:
    listed = _git(root, "ls-files", "-z") if treeish is None else _git(root, "ls-tree", "-r", "-z", "--name-only",
                                                                       treeish)
    return {p for p in listed.split("\0") if p}


def readers(root: Path, treeish: Optional[str], path: str) -> List[str]:
    """Tracked `.py` files whose text contains `path`, or a parent directory of it written as a string
    ending in "/" or as a quoted directory name (`".agent-rfc/reviews"`), excluding the file itself."""
    patterns = [path]
    folder = posixpath.dirname(path)
    while folder:
        patterns += [f"{folder}/", f'"{folder}"', f"'{folder}'"]
        folder = posixpath.dirname(folder)
    args = ["grep", "-l", "-z", "-F", *[a for p in patterns for a in ("-e", p)]]
    args += ["--cached"] if treeish is None else [treeish]
    out = subprocess.run(["git", *args, "--", "*.py"], cwd=root, capture_output=True, text=True,  # noqa: S603,S607 -- git on PATH, argv list; the patterns are fixed strings after -e
                         check=False).stdout
    prefix = f"{treeish}:" if treeish else ""
    return sorted({p[len(prefix):] if prefix and p.startswith(prefix) else p for p in out.split("\0") if p} - {path})


def _testpaths(root: Path, treeish: Optional[str]) -> List[str]:
    spec = ":pytest.ini" if treeish is None else f"{treeish}:pytest.ini"
    text = subprocess.run(["git", "show", spec], cwd=root, capture_output=True, text=True,  # noqa: S603,S607 -- git on PATH, argv list
                          check=False).stdout
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("testpaths"):
            words = line.split("=", 1)[1].split()
            for more in lines[i + 1:]:
                if not more.startswith((" ", "\t")) or not more.strip():
                    break
                words += more.split()
            return [w.rstrip("/") for w in words]
    return []


def _is_pytest_file(path: str, testpaths: List[str]) -> bool:
    if not _named(path, PYTEST_NAMES):
        return False
    return not testpaths or any(path == t or path.startswith(f"{t}/") for t in testpaths)


def _trigger(path: str) -> Optional[str]:
    for pattern in FULL_SUITE_TRIGGERS:
        if fnmatch.fnmatch(path, pattern) or ("/" not in pattern and fnmatch.fnmatch(posixpath.basename(path),
                                                                                       pattern)):
            return pattern
    return None


def select_tests(root: Path, graph: dict, base: Optional[str], treeish: Optional[str] = None,
                 graphs_problem: Optional[str] = None) -> Selection:
    """The pytest files a change reaches, for the index (`treeish` None) or a commit: every one in
    the transitive closure of `gate_kg._dependents` (IMPORTS and RUNS) from the changed files the
    graph knows and from the readers of those it does not, plus every changed pytest file. `full`,
    naming the reason, when there is no base, a trigger changed, a file was deleted, the graphs are
    stale, or a changed path is neither a node nor named by any file."""
    from gate_kg import _dependents

    if base is None:
        return Selection("full", [], "no base to measure the change from")
    changed = [p for p in _git(root, "diff", "--name-only", "--no-renames", *(["--cached"] if treeish is None else []),
                               base, *([treeish] if treeish else [])).splitlines() if p]
    present = _tree_files(root, treeish)
    testpaths = _testpaths(root, treeish)
    for path in changed:
        pattern = _trigger(path)
        if pattern:
            return Selection("full", [], f"{path} matches {pattern}")
    for path in changed:
        if path not in present:
            return Selection("full", [], f"{path} is deleted: its importers are not in the new graph")
    if graphs_problem is not None:
        return Selection("full", [], graphs_problem)
    nodes = {n.get("id") for n in graph.get("nodes") or [] if n.get("node_type") == "CodebaseFile"}
    start: List[str] = []
    for path in changed:
        if path in nodes:
            start.append(path)
            continue
        named = readers(root, treeish, path)
        if not named:
            return Selection("full", [], f"no file names {path}")
        start += named
    seen = set(start)
    queue = deque(start)
    while queue:
        for dependent in _dependents(graph, queue.popleft()):
            if dependent not in seen:
                seen.add(dependent)
                queue.append(dependent)
    tests = sorted(p for p in seen | set(changed) if p in present and _is_pytest_file(p, testpaths))
    return Selection("impacted", tests, f"{len(changed)} changed file(s)")


def _base(root: Path) -> Optional[str]:
    for ref in ("@{upstream}", None):
        if ref is None:
            head = _git(root, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD", check=False).strip()
            ref = head or "origin/main"
        found = _git(root, "merge-base", ref, "HEAD", check=False).strip()
        if found:
            return found
    return None


def print_selection(root: Path) -> int:
    from gate_kg import staged_graph

    base = _base(root)
    try:
        chosen = select_tests(root, staged_graph(root), base)
    # Any failure to select stops the per-commit line, named: it is feedback, never a gate.
    except Exception as exc:
        print(f"ci-tree: no selection: {exc}", file=sys.stderr)
        return 1
    if chosen.kind == "full":
        print(f"full: {chosen.reason}", file=sys.stderr)
        # The same changed set `select_tests` measured: from the base, or from HEAD when there is none.
        changed = _git(root, "diff", "--cached", "--name-only", "--no-renames", base or "HEAD",
                       check=False).splitlines()
        present, testpaths = _tree_files(root, None), _testpaths(root, None)
        tests = sorted(p for p in changed if p in present and _is_pytest_file(p, testpaths))
    else:
        tests = chosen.tests
    for test in tests:
        print(test)
    return 0


# ── The graphs, current? ─────────────────────────────────────────────────────


def graphs_current(root: Path, treeish: Optional[str]) -> Optional[str]:
    """None, or the sentence naming the stale graph. Exports `treeish` (None: the index), builds the
    knowledge graph there from nothing and compares it with the committed one (A6's comparison,
    without its repair) and, where the tree tracks the trace graph, runs `trace_graph.py --check`
    there. Writes nothing in `root`."""
    import json

    import map_codebase
    from verify_system import tracked_only

    where = treeish or "the index"
    with tempfile.TemporaryDirectory(prefix="ci-tree-graphs-") as scratch:
        tree = Path(scratch) / "tree"
        export(root, tree, (), treeish)
        tracked = _tree_files(tree, "HEAD")
        if KG in tracked:
            try:
                committed = tracked_only(json.loads((tree / KG).read_text(encoding="utf-8")), tracked)
            except (OSError, ValueError, AttributeError) as exc:
                return f"{KG} at {where} cannot be read ({exc})"
            built = tracked_only(map_codebase.build_graph(tree), tracked)
            if map_codebase.serialise(committed) != map_codebase.serialise(built):
                return f"{KG} at {where} is not a build from nothing of that tree"
        if TRACE in tracked and (tree / "scripts" / "trace_graph.py").is_file():
            done = subprocess.run([sys.executable, str(tree / "scripts" / "trace_graph.py"), "--check"],  # noqa: S603 -- this interpreter on the export's own trace_graph.py
                                  cwd=tree, capture_output=True, text=True, check=False)
            if done.returncode != 0:
                return f"{TRACE} at {where} is not what that tree builds"
    return None


# ── main ─────────────────────────────────────────────────────────────────────


def _usage() -> int:
    print("usage: ci_tree.py [--link PATH]... [--no-stamp] -- COMMAND...  |  ci_tree.py --print-selection",
          file=sys.stderr)
    return 2


def main(argv: Optional[Sequence[str]] = None) -> int:
    words = list(sys.argv[1:] if argv is None else argv)
    top = _git(Path.cwd(), "rev-parse", "--show-toplevel", check=False).strip()
    if not top:
        print("ci-tree: not inside a git repository", file=sys.stderr)
        return 2
    root = Path(top)
    if words == ["--print-selection"]:
        return print_selection(root)
    if "--" not in words:
        return _usage()
    split = words.index("--")
    options, command = words[:split], words[split + 1:]
    links: List[str] = []
    stamp = True
    i = 0
    while i < len(options):
        if options[i] == "--link" and i + 1 < len(options):
            links.append(options[i + 1])
            i += 2
        elif options[i] == "--no-stamp":
            stamp = False
            i += 1
        else:
            return _usage()
    if not command:
        return _usage()

    untracked = untracked_tests(root)
    if untracked:
        for path in untracked:
            print(f"untracked test file: {path}")
        print("ci-tree: stage them or delete them: CI will not see them")
        return 2
    interpreter = pytest_interpreter(command) if is_pytest_command(command) else None
    if is_pytest_command(command) and parallel(command):
        if interpreter is None:
            print("ci-tree: cannot tell which Python this pytest runs under, so `-n` was not checked")
        elif subprocess.run([interpreter, "-c", "import xdist"], capture_output=True,  # noqa: S603 -- the interpreter the caller's own command names
                            check=False).returncode != 0:
            print(f"ci-tree: `-n` needs pytest-xdist in {interpreter}; install `requirements.lock` there, or drop `-n`")
            return 2

    import collection_check
    import gate_config as gc

    config, problems = gc.parse_config(gc._reader_at(root, "")(gc.CONFIG))
    is_gated = config.is_gated if config is not None and not problems else (lambda _path: True)
    digest = gated_digest(root, is_gated)
    with tempfile.TemporaryDirectory(prefix="ci-tree-") as scratch:
        tree = Path(scratch) / "tree"
        export(root, tree, [*default_links(root), *links])
        found, notes = collection_check.problems(tree, command, interpreter)
        for note in notes:
            print(f"ci-tree: {note}")
        if found:
            for problem in found:
                print(f"ci-tree: {problem}")
            print(f"ci-tree {digest[:12]} collect 0 exit 2")
            return 2
        sys.stdout.flush()  # the notes above come before the command's own output
        env = {k: v for k, v in os.environ.items() if k != "CI"}
        env["AGENTSMITH_CI_TREE"] = "1"
        code = subprocess.run(command, cwd=tree, env=env, check=False).returncode  # noqa: S603 -- the caller's command, run as given: the point of the tool
        kind, count = run_kind(command, _tree_files(tree, "HEAD"))
    if stamp:
        import gate_history

        gate_history.record_ci_tree(root, digest, shlex.join(command), {"kind": kind}, shlex.join(command), code)
    print(f"ci-tree {digest[:12]} {kind} {count} exit {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
