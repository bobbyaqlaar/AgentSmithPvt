#!/usr/bin/env python3
"""
scripts/collection_check.py — every test that exists is one the command runs
(.agent-rfc/designs/invariants-not-instances.md, invariant 4 (b)).

`ci_tree.py` asks it before running a command, in the exported tree:

* **Python**, when the command is a pytest command: every module-level `def test_*` and every
  `test_*` method of a `Test*` class in a tracked `test_*.py` / `*_test.py` under `pytest.ini`'s
  `testpaths`, found by `ast`, must be among the ids pytest collects. A name defined twice in one
  file is a problem of its own: the second definition replaces the first.
* **TypeScript**, whenever the tree tracks a `package.json`: the unit is the file. For a package
  whose dependencies name `vitest` the collected files are `npx --no-install vitest list
  --filesOnly --json`; for `jest`, `npx --no-install jest --listTests --json` (never a registry
  fetch). Every tracked `*.test.ts(x)` / `*.spec.ts(x)` of that package must be in the list. Any
  other runner, or none, is a note, never a pass.

Two readers of the same files that share nothing: `ast` here, pytest's collector there.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

PY_TESTS = ("test_*.py", "*_test.py")
TS_TESTS = ("*.test.ts", "*.test.tsx", "*.spec.ts", "*.spec.tsx")


def _tracked(tree: Path) -> List[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=tree, capture_output=True, text=True,  # noqa: S607 -- git on PATH, argv list
                         check=False).stdout
    return [p for p in out.split("\0") if p]


def testpaths(tree: Path) -> List[str]:
    ini = tree / "pytest.ini"
    if not ini.is_file():
        return []
    lines = ini.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("testpaths"):
            words = line.split("=", 1)[1].split()
            for more in lines[i + 1:]:
                if not more.startswith((" ", "\t")) or not more.strip():
                    break
                words += more.split()
            return [w.rstrip("/") for w in words]
    return []


def _under(path: str, roots: Sequence[str]) -> bool:
    return not roots or any(path == r or path.startswith(f"{r}/") for r in roots)


def defined_tests(path: Path, rel: str) -> Tuple[List[str], List[str]]:
    """(ids pytest should collect from this file, problems): `rel::test_x` and `rel::TestY::test_z`."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, ValueError, OSError) as exc:
        return [], [f"{rel} cannot be parsed ({exc}), so pytest collects nothing from it"]
    ids: List[str] = []
    problems: List[str] = []

    def take(nodes: list, prefix: str) -> None:
        seen: set = set()
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                if node.name in seen:
                    problems.append(f"{prefix}::{node.name} is defined twice: the second definition replaces the first")
                seen.add(node.name)
                ids.append(f"{prefix}::{node.name}")

    take(tree.body, rel)
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            take(node.body, f"{rel}::{node.name}")
    return ids, problems


_MODULE_SKIP = re.compile(r"^SKIPPED \[\d+\] (\S+?):\d+: ")


def python_problems(tree: Path, interpreter: str) -> Tuple[List[str], List[str]]:
    """(problems, notes). A file pytest skips whole while collecting it (`pytest.skip(...,
    allow_module_level=True)`, `importorskip`) is skipped, not missing: it is named in a note, and
    the command CI runs decides whether it runs there."""
    roots = testpaths(tree)
    # Every tracked module under testpaths that defines a test, not only those named like tests: a
    # test in a file renamed so pytest does not match it never runs.
    files = [p for p in _tracked(tree) if p.endswith(".py") and posixpath.basename(p) != "conftest.py"
             and _under(p, roots) and (roots or any(fnmatch.fnmatch(posixpath.basename(p), n) for n in PY_TESTS))]
    if not files:
        return [], []
    done = subprocess.run([interpreter, "-m", "pytest", "--collect-only", "-q", "-rs", "-p",  # noqa: S603 -- the interpreter the caller's pytest command names
                           "no:cacheprovider", *roots], cwd=tree, capture_output=True, text=True, check=False)
    if done.returncode not in (0, 5):
        tail = (done.stdout + done.stderr).strip().splitlines()[-3:]
        return [f"pytest could not collect the suite (exit {done.returncode}): {' / '.join(tail)}"], []
    lines = done.stdout.splitlines()
    collected = {line.split("[", 1)[0] for line in lines if "::" in line and not line.startswith("SKIPPED")}
    skipped = {m.group(1) for m in map(_MODULE_SKIP.match, lines) if m}
    problems: List[str] = []
    for rel in files:
        ids, found = defined_tests(tree / rel, rel)
        problems += found
        if rel not in skipped:
            problems += [f"{test} is defined but pytest does not collect it" for test in ids if test not in collected]
    notes = [f"Python collection: {rel} is skipped whole here, so its tests were not compared"
             for rel in sorted(skipped) if rel in files]
    return problems, notes


def _runner(package: dict) -> Optional[str]:
    names = {**(package.get("dependencies") or {}), **(package.get("devDependencies") or {})}
    return "vitest" if "vitest" in names else "jest" if "jest" in names else None


def typescript_problems(tree: Path) -> Tuple[List[str], List[str]]:
    tracked = _tracked(tree)
    problems: List[str] = []
    notes: List[str] = []
    for manifest in [p for p in tracked if posixpath.basename(p) == "package.json" and "node_modules/" not in p]:
        folder = posixpath.dirname(manifest)
        try:
            package = json.loads((tree / manifest).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            notes.append(f"TypeScript collection not checked in {folder or '.'}: package.json cannot be read")
            continue
        tests = [p for p in tracked
                 if (not folder or p.startswith(f"{folder}/")) and "node_modules/" not in p
                 and any(fnmatch.fnmatch(posixpath.basename(p), n) for n in TS_TESTS)]
        if not tests:
            continue
        runner = _runner(package)
        if runner is None:
            notes.append(f"TypeScript collection not checked in {folder or '.'}: no runner it can ask (vitest or jest)")
            continue
        argv = (["npx", "--no-install", "vitest", "list", "--filesOnly", "--json"] if runner == "vitest"
                else ["npx", "--no-install", "jest", "--listTests", "--json"])
        done = subprocess.run(argv, cwd=tree / folder if folder else tree,  # noqa: S603 -- npx --no-install: never a fetch from the registry
                              capture_output=True, text=True, check=False)
        listed = _listed(done.stdout)
        if done.returncode != 0 or listed is None:
            notes.append(f"TypeScript collection not checked in {folder or '.'}: {runner} could not list its files "
                         f"(exit {done.returncode})")
            continue
        base = (tree / folder).resolve() if folder else tree.resolve()
        seen = set()
        for item in listed:
            name = item.get("file") if isinstance(item, dict) else item
            if isinstance(name, str):
                full = Path(name) if Path(name).is_absolute() else base / name
                seen.add(full.resolve().relative_to(tree.resolve()).as_posix() if full.resolve().is_relative_to(
                    tree.resolve()) else name)
        problems += [f"{test} is a test file {runner} does not run" for test in tests if test not in seen]
    return problems, notes


def _listed(stdout: str) -> Optional[list]:
    try:
        value = json.loads(stdout)
    except ValueError:
        return None
    return value if isinstance(value, list) else None


def problems(tree: Path, command: Sequence[str], interpreter: Optional[str]) -> Tuple[List[str], List[str]]:
    """(problems, notes) for the exported `tree` before `command` runs in it."""
    from ci_tree import is_pytest_command

    found: List[str] = []
    notes: List[str] = []
    if is_pytest_command(command):
        if interpreter is None:
            notes.append("Python collection not checked: cannot tell which Python this pytest runs under")
        else:
            py_found, py_notes = python_problems(tree, interpreter)
            found += py_found
            notes += py_notes
    else:
        notes.append("Python collection not checked: the command is not a pytest command")
    if any(posixpath.basename(p) == "package.json" for p in _tracked(tree)):
        ts_found, ts_notes = typescript_problems(tree)
        found += ts_found
        notes += ts_notes
    return found, notes
