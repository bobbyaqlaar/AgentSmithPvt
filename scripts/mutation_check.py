#!/usr/bin/env python3
"""
scripts/mutation_check.py — curated mutation testing.

A MUTATION is a single deliberate edit that breaks one property the code is
meant to hold. If no test fails, that property is unasserted — the suite is
green for a reason other than the one it claims. A mutation that does not
change the file, or that runs against a failing baseline, proves nothing.

This is the hand-picked half of the framework's mutation testing. Every entry
below was written while fixing the defect it names, and each one FAILED at
least one test at the moment it was added; keeping them means a later edit
cannot quietly remove a guard whose tests would then still pass. The
exhaustive half is mutmut (see pyproject.toml [tool.mutmut] and the
non-blocking CI job), which enumerates mutations nobody thought to write.

Usage:
    python3 scripts/mutation_check.py              # every suite
    python3 scripts/mutation_check.py --list       # names only, run nothing
    python3 scripts/mutation_check.py structured_output prompt_guard

Exit codes: 0 all mutations caught · 1 something survived, a target is stale,
or the baseline was already failing.

WHEN A TARGET GOES STALE. "target absent" means the code was refactored and
the mutation no longer applies. That is not a false alarm — the evidence for
that property has expired. Re-point the entry at the new code and confirm it
still fails a test; do not delete it because it stopped matching.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import hashlib
import importlib
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


# The declarative catalogue lives in scripts/mutation_catalogue.py; re-export
# it here so existing callers (`import mutation_check as mc`) keep working.
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
from mutation_catalogue import CATALOGUE, Mutation, Suite  # noqa: E402, F401 -- re-exported facade


def _backup_dir() -> Path:
    """Somewhere outside the repo to keep pristine copies during a dirty run."""
    backup = Path(tempfile.mkdtemp(prefix="mutation_check_backup_"))
    return backup


JOURNAL_NAME = "agentsmith-mutation-journal.json"
PRISTINE_DIR = "agentsmith-mutation-pristine"


def _git_dir() -> Path:
    """Where to keep state that must not be committed and must not travel.

    `git rev-parse --git-dir` rather than `REPO / ".git"`: in a worktree that
    path is a FILE, and this repository opens worktrees
    (.agent-rfc/designs/kg-skips-nested-checkouts.md).
    """
    try:
        out = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=REPO,  # noqa: S607 -- git on PATH; fixed argv
                             capture_output=True, text=True, check=True).stdout.strip()
        git_dir = Path(out)
        return git_dir if git_dir.is_absolute() else REPO / git_dir
    except Exception:  # fail-open: not a checkout — keep the journal beside the repo root
        return REPO / ".git"


def _journal_path() -> Path:
    return _git_dir() / JOURNAL_NAME


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_journal(rel_path: str, pristine: str, mutant: str, label: str) -> None:
    """Record the mutant about to reach disk, and keep the pristine text.

    Written BEFORE the mutation, atomically, because the whole point is the run
    that dies between the two writes. Recording the mutant's own hash as well as
    the pristine one is what lets recovery tell this tool's residue from a
    human's edit, byte for byte, instead of guessing.
    """
    journal = _journal_path()
    copies = journal.parent / PRISTINE_DIR
    copies.mkdir(parents=True, exist_ok=True)
    copy = copies / rel_path.replace("/", "__")
    copy.write_text(pristine, encoding="utf-8")
    payload = {
        "path": rel_path,
        "pristine_sha256": _sha(pristine),
        "mutant_sha256": _sha(mutant),
        "pristine_copy": str(copy),
        "label": label,
        "pid": os.getpid(),
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    staging = journal.with_suffix(".tmp")
    staging.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(staging, journal)          # atomic: a reader sees one state or the other


def _clear_journal() -> None:
    """Drop the record once the file is back. Called from the `finally` AND the
    signal handler — the handler used to restore the file and leave the record,
    which would make the next run refuse over a file that was already fine."""
    journal = _journal_path()
    try:
        entry = json.loads(journal.read_text(encoding="utf-8"))
    except Exception:  # fail-open: nothing readable to clean up beyond the journal itself
        entry = {}
    copy = entry.get("pristine_copy")
    if copy:
        Path(copy).unlink(missing_ok=True)
    journal.unlink(missing_ok=True)


def _validate_and_restore(entry: dict, refuse) -> int:
    rel_path = str(entry["path"])
    pristine_sha = str(entry["pristine_sha256"])
    mutant_sha = str(entry["mutant_sha256"])
    copy = Path(str(entry["pristine_copy"]))
    label = str(entry.get("label", "an unnamed mutation"))
    target = (REPO / rel_path).resolve()
    if not target.is_relative_to(REPO.resolve()):
        return refuse(f"the journal names a path outside this repository: {rel_path}")
    if not target.exists():
        return refuse(f"the journal names {rel_path}, which is not there now.",
                      f"A pristine copy is at {copy}" if copy.exists() else "No pristine copy was kept.")
    current = _sha(target.read_text(encoding="utf-8"))
    if current == pristine_sha:
        # Killed after the restore, before the cleanup: nothing to repair.
        print(f"ℹ️   a previous run left a record for {rel_path}; the file is already as it was.",
              file=sys.stderr)
        _clear_journal()
        return 0
    if current != mutant_sha:
        return refuse(
            f"{rel_path} holds neither what a killed run wrote nor what it replaced.",
            f"That run was testing: {label}",
            f"The text it replaced is kept at {copy}" if copy.exists() else "No pristine copy was kept.",
            "Someone has edited the file since. Diff it yourself — this will not overwrite your work.",
        )
    if not copy.exists():
        return refuse(
            f"{rel_path} still holds a killed run's mutation, and its pristine copy is gone.",
            f"That run was testing: {label}",
            "Restore the file from git (`git checkout -- <path>`) if you have not edited it.",
        )
    target.write_text(copy.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"♻️   restored {rel_path} — a previous run was killed while testing: {label}",
          file=sys.stderr)
    _clear_journal()
    return 0


def _recover_journal(allow_dirty: bool = False) -> int:
    """Undo a killed run before this one starts. 0 to proceed, 1 to refuse.

    `allow_dirty` is accepted and deliberately unused: it exists so the caller
    cannot pass it and have recovery skipped. The flag permits the AUTHOR's
    uncommitted work; a journal is this harness's own write, and conflating the
    two is how `scripts/rules_port.py` kept a dropped `_ours(...)` through two
    later runs on 2026-10-16.
    """
    journal = _journal_path()
    if not journal.exists():
        return 0

    def refuse(reason: str, *extra: str) -> int:
        print(f"🛑  refusing to run: {reason}", file=sys.stderr)
        for line in extra:
            print(f"      {line}", file=sys.stderr)
        print(f"\n    The record is {journal}. Resolve it, then re-run.", file=sys.stderr)
        return 1

    try:
        entry = json.loads(journal.read_text(encoding="utf-8"))
        for key in ("path", "pristine_sha256", "mutant_sha256", "pristine_copy"):
            _ = entry[key]
    except Exception as exc:
        return refuse(f"the mutation journal cannot be read ({type(exc).__name__}).",
                      "A journal this harness cannot parse is not a reason to mutate more files.")

    return _validate_and_restore(entry, refuse)


def _dirty_catalogue_files(suites: tuple[Suite, ...]) -> list[str]:
    """Catalogue files with uncommitted changes.

    This harness REWRITES the files it mutates. Running it over uncommitted work
    risks losing that work, and a run killed before its restore (a timeout, a
    SIGKILL) leaves the mutation in place — which is how a stray edit reaches a
    commit. Refusing to start on a dirty file covers both: it protects work in
    progress, and it is what surfaces the residue of a previous crashed run.
    """
    paths = sorted({m.path for suite in suites for m in suite.mutations})
    if not paths:
        # `git status -- ` with no paths reports the whole repository, which a
        # run that mutates nothing (every suite skipped) has no reason to refuse.
        return []
    try:
        result = subprocess.run(  # noqa: S603 -- git on PATH, argv list, no shell; the paths follow --
            ["git", "status", "--porcelain", "--", *paths],  # noqa: S607 -- git on PATH; the paths follow --
            cwd=REPO, capture_output=True, text=True, check=True,
        )
    except Exception:
        return []  # not a git checkout, or no git — nothing to assert
    return [line[3:] for line in result.stdout.splitlines() if line.strip()]


def _install_restore_handlers(target: Path, original: str) -> None:
    """Put the file back if this run is interrupted.

    Covers Ctrl-C and SIGTERM. A SIGKILL cannot be caught, which is why the
    dirty-file check above exists as the backstop.
    """

    def _restore(signum, frame):  # pragma: no cover - signal path
        target.write_text(original, encoding="utf-8")
        _clear_journal()
        print(f"\n  interrupted — restored {target.relative_to(REPO)}", file=sys.stderr)
        raise SystemExit(130)

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _restore)
        except (ValueError, OSError):  # fail-open: signal.signal only works on the
            # main thread; without the handler an interrupt just skips the restore.
            pass  # pragma: no cover - non-main thread


def _pytest(tests: tuple[str, ...], *, first_failure: bool = False, workers: int = 0) -> subprocess.CompletedProcess:
    """Run a suite's tests. `first_failure` stops at the first failing test:
    right for a mutation run, where one failure already means "caught" and the
    rest of the run decides nothing — a survivor fails nothing, so it still runs
    every test. Never for a baseline, which must show EVERY test passes
    (.agent-rfc/designs/mutation-first-failure.md)."""
    args = [sys.executable, "-m", "pytest", *tests, "-q", "-p", "no:cacheprovider"]
    if first_failure:
        args.append("-x")
    if workers and _has_plugin("xdist"):
        # One test at a time to each worker: a worker finishes what it was handed
        # even after `-x` stops the run, and by default that is a block of dozens
        # (.agent-rfc/designs/split-heavy-suites.md).
        args += ["-n", str(workers), "--maxschedchunk=1"]
    if _has_plugin("pytest_timeout"):
        # A mutation can turn a loop into an infinite one. Without a per-test
        # timeout that hangs the whole run rather than reporting a survivor.
        args.append("--timeout=120")
    # A fresh bytecode cache per run. Python trusts a cached .pyc whose recorded
    # source mtime (whole seconds) and size match the file; a same-length mutation
    # written within the same second as the last write of that file — the restore
    # of the previous mutation, say — matches, and the test runs the stale
    # original: a false survivor. -x made runs fast enough to hit it
    # (.agent-rfc/designs/mutation-first-failure.md).
    with tempfile.TemporaryDirectory(prefix="mutation-pycache-") as cache:
        env = {**os.environ, "PYTHONPYCACHEPREFIX": cache}
        # check=False deliberately: a NON-ZERO exit is the good outcome here. It
        # means the suite noticed the mutation, which is the entire point.
        return subprocess.run(args, cwd=REPO, capture_output=True, text=True, check=False, env=env)  # noqa: S603 -- the suite's own pytest command, built in this module; no shell


def _has_plugin(module: str) -> bool:
    try:
        importlib.import_module(module)
    except Exception:
        return False
    return True


def _last_line(proc: subprocess.CompletedProcess) -> str:
    lines = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
    return lines[-1] if lines else "(no output)"


def run_suite(suite: Suite) -> list[str]:
    """Run one suite. Returns a list of problems; empty means every mutation died."""
    problems: list[str] = []

    # A dirty baseline makes every result below meaningless — this has happened.
    baseline = _pytest(suite.tests, workers=suite.workers)
    if baseline.returncode != 0:
        return [
            f"{suite.name}: BASELINE ALREADY FAILING — {_last_line(baseline)}. "
            f"Nothing below this line can be trusted; fix the suite first."
        ]

    for mutation in suite.mutations:
        target = REPO / mutation.path
        original = target.read_text(encoding="utf-8")

        occurrences = original.count(mutation.before)
        if occurrences != mutation.expect:
            problems.append(
                f"{suite.name}: STALE TARGET ({occurrences} matches, expected "
                f"{mutation.expect}) — {mutation.name}"
                f"\n      in {mutation.path}; re-point it at the new code, do not delete it."
            )
            continue

        previous_handlers = (
            signal.getsignal(signal.SIGINT),
            signal.getsignal(signal.SIGTERM),
        )
        _install_restore_handlers(target, original)
        try:
            _write_journal(mutation.path, original,
                           original.replace(mutation.before, mutation.after),
                           f"{suite.name}: {mutation.name}")
            target.write_text(original.replace(mutation.before, mutation.after),
                              encoding="utf-8")
            if target.read_text(encoding="utf-8") == original:
                problems.append(f"{suite.name}: MUTATION DID NOT APPLY — {mutation.name}")
                continue
            result = _pytest(suite.tests, first_failure=True, workers=suite.workers)
        finally:
            target.write_text(original, encoding="utf-8")
            _clear_journal()
            for sig, handler in zip(
                (signal.SIGINT, signal.SIGTERM), previous_handlers, strict=True
            ):
                try:
                    signal.signal(sig, handler)
                except (ValueError, OSError):  # fail-open: as above — not the main
                    # thread, so there was no handler of ours to put back.
                    pass  # pragma: no cover

        if result.returncode == 0:
            problems.append(
                f"{suite.name}: SURVIVED — {mutation.name}"
                f"\n      the tests pass with this broken; the property is unasserted."
            )
        else:
            print(f"  caught   {mutation.name[:88]}")

    return problems


_NO_COMMIT = "0" * 40


def changed_files(ref: str, cwd: Path = REPO) -> "set[str] | None":
    """The files changed since `ref` — committed, uncommitted or new — or None when that cannot be
    told: no ref, the all-zeros SHA GitHub sends for a new branch, or a commit
    this clone does not have (a force-push, a shallow checkout). None is
    "unknown", never "nothing changed"."""
    if not ref or ref == _NO_COMMIT:
        return None
    known = subprocess.run(  # noqa: S603 -- git on PATH, argv list, no shell; the ref follows --end-of-options
        ["git", "-C", str(cwd), "rev-parse", "--verify", "-q", "--end-of-options", f"{ref}^{{commit}}"],  # noqa: S607 -- git on PATH
        capture_output=True, text=True, check=False)
    if known.returncode != 0:
        return None
    # `ref` against the working tree, not HEAD, plus untracked files: locally
    # the edit in progress is the change. In CI the tree is clean, so this is
    # ref..HEAD there.
    diff = subprocess.run(["git", "-C", str(cwd), "diff", "--name-only", "--no-renames", "--end-of-options", ref],  # noqa: S603, S607 -- git on PATH, argv list, no shell; the ref follows --end-of-options
                          capture_output=True, text=True, check=False)
    new = subprocess.run(["git", "-C", str(cwd), "ls-files", "--others", "--exclude-standard"],  # noqa: S603, S607 -- git on PATH, argv list, no shell; the other parts are paths and flags built here
                         capture_output=True, text=True, check=False)
    if diff.returncode != 0 or new.returncode != 0:
        return None
    return {line for line in (diff.stdout + new.stdout).splitlines() if line}


# A change to one of these can alter how any suite's tests run, so it runs
# every suite (.agent-rfc/designs/mutation-ci-fast.md). Not pyproject.toml:
# pytest reads pytest.ini here, and the rest of it is packaging and lint.
SHARED_TRIGGERS: tuple[str, ...] = (
    "scripts/mutation_check.py",
    "scripts/test/conftest.py",
    "agentsmith/test/conftest.py",
    "scripts/_shared.py",
    "requirements*.txt",
    "requirements*.lock",
    "pytest.ini",
    ".python-version",
    ".github/workflows/self-test.yml",
)


def _module_file(name: str, beside: Path) -> "str | None":
    """The repository file a module name imports from a test beside `beside`:
    a sibling, a script in scripts/, or a package module from the root."""
    rel = name.replace(".", "/")
    for candidate in (beside / f"{rel}.py", REPO / "scripts" / f"{rel}.py", REPO / f"{rel}.py",
                      REPO / "scripts" / rel / "__init__.py", REPO / rel / "__init__.py"):
        if candidate.is_file():
            return str(candidate.relative_to(REPO))
    return None


def imported_by(test: str) -> set[str]:
    """The repository files a test file imports directly, read from its syntax
    tree: `import x`, `from x import y` (and `x.y` when that is a module), and
    `load_script("name")` for the scripts with hyphens in their names."""
    path = REPO / test
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        # fail-open: a test the suite cannot read fails its own baseline, loudly
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
        elif (isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "load_script"
              and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
            names.add(node.args[0].value)
    return {found for name in names if (found := _module_file(name, path.parent)) is not None}


def triggers(suite: "Suite") -> tuple[str, ...]:
    """Every path or glob whose change could break what `suite` defends."""
    own = set(suite.watch) | {m.path for m in suite.mutations} | set(suite.tests)
    for test in suite.tests:
        own |= imported_by(test)
    return (*sorted(own), *SHARED_TRIGGERS)


def select_suites(suites: "tuple[Suite, ...]", changed: "set[str] | None"
                  ) -> "tuple[list[Suite], list[tuple[Suite, str]]]":
    """-> (suites to run, (suite, why) skipped). Every suite runs when
    `changed` is None (unknown)."""
    run: list[Suite] = []
    skipped: list[tuple[Suite, str]] = []
    for suite in suites:
        if changed is None or any(fnmatch.fnmatchcase(path, glob)
                                  for path in changed for glob in triggers(suite)):
            run.append(suite)
        else:
            skipped.append((suite, "none of its files changed"))
    return run, skipped


# Minutes each suite took in CI, measured on Self-Test run 38470842052
# (2026-10-14). Only the shard plan reads them, and a stale value costs balance,
# never a result. A suite missing here weighs one minute. `framework_sync` is an
# estimate: 63 minutes on run 52783095851 (2026-12-30), before it ran in several
# processes on copied tenants (.agent-rfc/designs/split-heavy-suites.md).
MINUTES: dict[str, float] = {
    "pii": 0.5, "tenant_scaffold": 0.6, "testing_double": 0.1, "idempotency_key": 0.2,
    "replay_webhook": 0.2, "prompt_guard": 0.2, "structured_output": 0.4, "circuit_breaker": 0.3,
    "conversation_memory": 0.2, "gate_binary_files": 0.2, "send_dev_record": 0.3, "intake": 2.1,
    "chosen_ides": 0.2, "config_choices": 0.2, "degraded_defaults": 0.6, "tenant_adopt": 5.5,
    "installed_machine": 0.3, "gate_contract": 1.4, "gate_contract_v2": 1.3, "telemetry_contract": 0.9,
    "rules_contract": 1.4, "launcher_declaration": 1.2, "env_file_credentials": 0.3, "evals_contract": 2.8,
    "security_contract": 4.7, "ops_contract": 0.7, "vendoring_retired": 0.7, "commit_guardrails": 0.3,
    "record_contract": 0.8, "gate_contract_v3": 1.7, "framework_sync": 13.0,
}


def weight(suite: "Suite") -> float:
    return MINUTES.get(suite.name, 1.0)


# (suite, which of its mutations, minutes): a whole suite, or a piece of one.
Piece = tuple[Suite, range, float]


def _pieces(suite: "Suite", share: float, count: int) -> list[Piece]:
    """`suite` whole, or cut into one piece per `share` minutes it fills when it is
    heavier than that. Every piece runs the baseline too, so it weighs one more
    run than it has mutations. Every k-th mutation: neighbours cost alike."""
    whole, minutes = len(suite.mutations), weight(suite)
    cuts = min(count, whole, math.ceil(minutes / share)) if minutes > share > 0 else 1
    taken = [range(k, whole, cuts) for k in range(cuts)]
    return [(suite, some, minutes * (len(some) + 1) / (whole + 1)) for some in taken]


def plan(suites: "list[Suite] | tuple[Suite, ...]", count: int) -> list[list[Piece]]:
    """What each of `count` shards runs: dealt heaviest first to the lightest
    bin, ties to the lower bin and by name, so every shard computes the same plan
    from the same selection. A suite heavier than a shard's fair share is dealt in
    pieces, or it alone would set the time (.agent-rfc/designs/split-heavy-suites.md)."""
    share = sum(map(weight, suites)) / count
    pieces = [piece for suite in suites for piece in _pieces(suite, share, count)]
    bins: list[list[Piece]] = [[] for _ in range(count)]
    load = [0.0] * count
    for piece in sorted(pieces, key=lambda p: (-p[2], p[0].name, p[1].start)):
        target = min(range(count), key=lambda b: (load[b], b))
        bins[target].append(piece)
        load[target] += piece[2]
    return bins


def shard(suites: "list[Suite] | tuple[Suite, ...]", index: int, count: int) -> "list[Suite]":
    """The suites shard `index` of `count` (1-based) runs, each holding only the
    mutations it was dealt. Catalogue order within; two pieces of one suite are
    joined, so its baseline runs once here."""
    mine: dict[str, set[int]] = {}
    for suite, some, _ in plan(suites, count)[index - 1]:
        mine.setdefault(suite.name, set()).update(some)
    return [replace(s, mutations=tuple(m for i, m in enumerate(s.mutations) if i in mine[s.name]))
            for s in suites if s.name in mine]


def _shard_spec(text: str) -> "tuple[int, int]":
    try:
        index, count = (int(part) for part in text.split("/"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"--shard takes K/N, e.g. 2/4, not {text!r}") from None
    if count < 1 or not 1 <= index <= count:
        raise argparse.ArgumentTypeError(f"--shard {text}: need 1 <= K <= N")
    return index, count


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("suites", nargs="*", help="suite names (default: all)")
    parser.add_argument("--list", action="store_true", help="list suites and exit")
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="run over uncommitted changes (the normal case while fixing something); "
        "pristine copies are saved beside the repo first",
    )
    parser.add_argument(
        "--changed-since",
        metavar="REF",
        default=None,
        help="skip a suite none of whose files changed since REF; a REF this clone cannot use runs every suite",
    )
    parser.add_argument(
        "--shard",
        metavar="K/N",
        type=_shard_spec,
        default=None,
        help="run only shard K of N of the selected suites (CI runs four in parallel)",
    )
    return parser


def _select_requested_suites(args: argparse.Namespace) -> "tuple[tuple[Suite, ...], list[tuple[Suite, str]]] | None":
    selected = CATALOGUE
    if args.suites:
        known = {s.name for s in CATALOGUE}
        unknown = set(args.suites) - known
        if unknown:
            print(f"unknown suite(s): {', '.join(sorted(unknown))}", file=sys.stderr)
            print(f"known: {', '.join(sorted(known))}", file=sys.stderr)
            return None
        selected = tuple(s for s in CATALOGUE if s.name in set(args.suites))

    skipped: list[tuple[Suite, str]] = []
    if args.changed_since is not None:
        changed = changed_files(args.changed_since)
        if changed is None:
            print(f"ℹ️  cannot tell what changed since {args.changed_since or '(no base)'!s} — "
                  "running every suite")
        run, skipped = select_suites(selected, changed)
        selected = tuple(run)
        for suite, why in skipped:
            print(f"⏭️  {suite.name} skipped — {why} since {args.changed_since}")

    if args.shard is not None:
        index, count = args.shard
        whole = {s.name: len(s.mutations) for s in selected}
        selected = tuple(shard(selected, index, count))
        names = ", ".join(s.name if len(s.mutations) == whole[s.name] else
                          f"{s.name} ({len(s.mutations)} of {whole[s.name]} mutations)" for s in selected) or "none"
        print(f"🧩  shard {index}/{count}: {names}")
    return selected, skipped


def _check_dirty_files(selected: tuple[Suite, ...], allow_dirty: bool) -> int:
    dirty = _dirty_catalogue_files(selected)
    if not dirty:
        return 0
    if allow_dirty:
        # The author's own case: you cannot mutation-test a fix before you
        # commit it, and requiring a commit first means committing unverified
        # code. The default stays refuse — this is the deliberate exception —
        # and a pristine copy goes to disk so that even a SIGKILL, which no
        # handler can catch, leaves something to restore from.
        backup = _backup_dir()
        for path in dirty:
            destination = backup / path.replace("/", "__")
            destination.write_text((REPO / path).read_text(encoding="utf-8"), encoding="utf-8")
        print(f"⚠️  running over {len(dirty)} uncommitted file(s); "
              f"pristine copies saved to {backup}\n", file=sys.stderr)
        return 0
    print(
        "🛑  refusing to run: these files have uncommitted changes and this "
        "harness rewrites them.\n",
        file=sys.stderr,
    )
    for path in dirty:
        print(f"      {path}", file=sys.stderr)
    print(
        "\n    Commit or stash them first, or pass --allow-dirty (it saves "
        "pristine\n    copies before it starts). If you did not edit these, a "
        "previous run was\n    killed before it could restore one — check the diff "
        "before discarding it.",
        file=sys.stderr,
    )
    return 1


def _run_selected_suites(selected: tuple[Suite, ...], skipped: list[tuple[Suite, str]]) -> int:
    problems: list[str] = []
    total = 0
    for suite in selected:
        print(f"\n── {suite.name} ({len(suite.mutations)} mutations)")
        total += len(suite.mutations)
        problems.extend(run_suite(suite))

    print()
    if problems:
        print(f"🛑  {len(problems)} problem(s) across {total} mutation(s):\n")
        for problem in problems:
            print(f"  {problem}")
        return 1
    note = f"; {len(skipped)} suite(s) skipped, named above" if skipped else ""
    if not selected:
        print(f"ℹ️  no suite ran{note}")
        return 0
    print(f"✅  {total} mutations, all caught{note}")
    return 0


def main() -> int:
    # One line, one write: under CI stdout is a pipe and block-buffered, so whole
    # groups of suites landed at one timestamp and the step's log could not say
    # which suite took the time (.agent-rfc/designs/mutation-first-failure.md).
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    args = _build_parser().parse_args()

    # Before anything else, including --list: a killed run's residue is this
    # harness's own write, and repairing it is the inverse of the damage it did,
    # not a side effect a caller opts into. --allow-dirty permits the AUTHOR's
    # uncommitted work and must not reach this (design: mutation-check-journal).
    # Placed after --list's early return at first, which is how a `--list` run
    # walked straight past a mutation it had left in the tree.
    recovered = _recover_journal(allow_dirty=args.allow_dirty)
    if recovered:
        return recovered

    chosen = _select_requested_suites(args)
    if chosen is None:
        return 1
    selected, skipped = chosen
    if args.list:
        for suite in selected:
            print(f"{suite.name:22} {len(suite.mutations):2} mutations  "
                  f"{len(suite.tests)} test file(s)")
        return 0
    if _check_dirty_files(selected, args.allow_dirty):
        return 1
    return _run_selected_suites(selected, skipped)


if __name__ == "__main__":
    raise SystemExit(main())
