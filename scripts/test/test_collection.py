"""
scripts/test/test_collection.py — invariant 4 (b): every test function that exists in a tracked
test file is collected by the command CI runs (.agent-rfc/designs/invariants-not-instances.md, A1).

Two readers of the same files that share nothing: this file's own `ast` scan, and pytest's
collector. A test that pytest does not see (a duplicated name, a file named so pytest does not
match it, a file outside `testpaths`) passes by never running.
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent.parent
TESTPATHS = ("agentsmith/test", "scripts/test")
# Test files outside `testpaths`, each with the reason pytest at the root must not collect it.
OUTSIDE = {
    ".github/scratch-tenants/adopted/tests/test_balance.py":
        "a scratch tenant's own suite, run by that tenant's CI in the Scratch tenants workflow",
    ".github/scratch-tenants/apps/python-dubai-gov/tests/test_healthz.py":
        "a scratch tenant's own suite, run by that tenant's CI in the Scratch tenants workflow",
    ".github/scratch-tenants/apps/python-fastapi/tests/test_healthz.py":
        "a scratch tenant's own suite, run by that tenant's CI in the Scratch tenants workflow",
    ".github/scratch-tenants/apps/python-uv/tests/test_healthz.py":
        "a scratch tenant's own suite, run by that tenant's CI in the Scratch tenants workflow",
}
_TEST_FILE = re.compile(r"(^|/)(test_[^/]*\.py|[^/]*_test\.py)$")
_MODULE_SKIP = re.compile(r"^SKIPPED \[\d+\] (\S+?):\d+: ")


def _tracked_tests() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return sorted(p for p in out.split("\0") if p and _TEST_FILE.search(p))


def _defined(path: Path, rel: str) -> tuple[list[str], list[str]]:
    """(the ids pytest should collect, names defined twice) — module-level `def test*` and the
    `test*` methods of `Test*` classes, read with `ast`."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    ids: list[str] = []
    twice: list[str] = []
    scopes = [(tree.body, rel)] + [(n.body, f"{rel}::{n.name}") for n in tree.body
                                    if isinstance(n, ast.ClassDef) and n.name.startswith("Test")]
    for body, prefix in scopes:
        seen: set = set()
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                (twice if node.name in seen else ids).append(f"{prefix}::{node.name}")
                seen.add(node.name)
    return ids, twice


def test_every_test_function_is_collected():
    done = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-rs", "-p", "no:cacheprovider",
                           *TESTPATHS], cwd=REPO, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    lines = done.stdout.splitlines()
    collected = {line.split("[", 1)[0] for line in lines if "::" in line and not line.startswith("SKIPPED")}
    skipped_whole = {m.group(1) for m in map(_MODULE_SKIP.match, lines) if m}
    missing, twice = [], []
    # Every tracked module under testpaths, not only those named like tests: a test in a file
    # renamed so pytest does not match it is a test that never runs.
    out = subprocess.run(["git", "ls-files", "-z", "--", *[f"{t}/*.py" for t in TESTPATHS]], cwd=REPO,
                         capture_output=True, text=True, check=True).stdout
    for rel in sorted(p for p in out.split("\0") if p and Path(p).name != "conftest.py"):
        ids, again = _defined(REPO / rel, rel)
        twice += [f"{name}: the second definition replaces the first" for name in again]
        if rel not in skipped_whole:  # skipped whole here (no database): CI's job runs it
            missing += [test for test in ids if test not in collected]
    assert twice == []
    assert missing == []
    assert len(collected) > 2000, "the comparison looked at the suite"


def test_no_test_file_lives_where_pytest_does_not_look():
    outside = [p for p in _tracked_tests() if not p.startswith(tuple(f"{t}/" for t in TESTPATHS))]
    assert sorted(outside) == sorted(OUTSIDE)
    ini = (REPO / "pytest.ini").read_text(encoding="utf-8")
    assert re.search(r"^testpaths = " + re.escape(" ".join(TESTPATHS)) + r"$", ini, re.M)


def test_the_behaviour_job_checks_out_as_a_pull_request_does():
    """(c): CI's run is depth 1 with no tags, so a test that needs this repository's history fails
    there; giving the job more history to suit a test hides the defect (P4-R10)."""
    workflow = yaml.safe_load((REPO / ".github/workflows/self-test.yml").read_text(encoding="utf-8"))
    steps = workflow["jobs"]["python-behaviour"]["steps"]
    checkouts = [s for s in steps if str(s.get("uses", "")).startswith("actions/checkout")]
    assert len(checkouts) == 1
    assert "fetch-depth" not in (checkouts[0].get("with") or {})
    assert "fetch-tags" not in (checkouts[0].get("with") or {})
