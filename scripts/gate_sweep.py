"""
scripts/gate_sweep.py — local bypass sweep and verified-commit store (split
from scripts/process_gate.py).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List, Optional, Tuple

import gate_artifacts as ga
import gate_change as gch
import gate_config as gc
import gate_history as gh
import gate_records as gr

# ── The sweep ────────────────────────────────────────────────────────────────
#
# The commit gate is skippable: `--no-verify`, an unarmed clone, a rebase, a
# cherry-pick, or git run from a shell no IDE gates. Branch protection would
# catch it on the way out, and the owner ruled out depending on a GitHub plan
# (D3, approved 2026-09-15). So the check runs again, locally, at every
# touchpoint: pre-commit, pre-push, session start and stop. A commit that
# slipped past is found at the next thing anyone does in the repo.
#
# `.git/agentsmith/verified` remembers what has already been checked, so a
# sweep costs one pass over what is new. It lives in .git — it is this
# machine's record of what it verified, not shared history.

VERIFIED_CAP = 5000
# How many unverified commits one sweep checks. Overridable so the batching
# itself is testable without making 200 commits.
SWEEP_BATCH = int(os.environ.get("AGENTSMITH_SWEEP_BATCH") or 200)
VERIFIED_REL = "agentsmith/verified"


def load_verified(root: Path) -> dict:
    """What this machine has already checked. A missing or unreadable store
    means "never swept", which initialises rather than re-checking history."""
    try:
        data = json.loads((gc._git_dir(root) / VERIFIED_REL).read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("shas"), list):
            return {"version": 1, "shas": [str(s) for s in data["shas"]], "initialised": True}
    except (OSError, json.JSONDecodeError, ValueError):  # fail-open: a missing or
        # unreadable store means "never swept", as the docstring says — initialise.
        pass
    return {"version": 1, "shas": [], "initialised": False}


def save_verified(root: Path, shas: List[str]) -> int:
    """Keep the newest VERIFIED_CAP; -> how many were dropped, never silently."""
    dropped = max(0, len(shas) - VERIFIED_CAP)
    path = gc._git_dir(root) / VERIFIED_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "shas": shas[-VERIFIED_CAP:], "updated_at": gc._now()}
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return dropped


def local_commits(root: Path, limit: int = 2000) -> List[str]:
    """Every commit reachable from a local branch or HEAD, oldest first. Remote
    refs are not swept: what someone else pushed is their CI's business, and a
    fetch would otherwise make this machine responsible for their history."""
    out = gc.git(
        "rev-list", "--reverse", "--no-merges", f"--max-count={limit}", "--branches", "HEAD", cwd=root, check=False
    )
    return [c for c in out.splitlines() if c]


def rearm_hooks(root: Path, config: Optional[gc.Config]) -> Optional[str]:
    """An unarmed clone is one of the ways a commit skips the gate. Where the
    repo has adopted the gates and carries the launcher, re-arm it — and say so.
    A repo that never adopted them is left alone: git's machine-wide template
    applies these hooks to every `git init` on the machine."""
    if config is None or not (root / ".githooks" / "process-gate").is_file():
        return None
    current = gc.git("config", "core.hooksPath", cwd=root, check=False).strip()
    if current == ".githooks":
        return None
    gc.git("config", "core.hooksPath", ".githooks", cwd=root, check=False)
    return f"re-armed core.hooksPath = .githooks (was {current or 'unset'})"


def _format_sweep_results(
    candidates: List[str],
    gated: int,
    deferred: int,
    dropped: int,
    failures: gch.Failures,
    repaired: set,
    unadopted: List[Tuple[str, str]],
    still_failing: gch.Failures,
) -> List[str]:
    report = [
        f"sweep: checked {len(candidates)} new commit(s), {gated} touching gated paths"
        + (f"; {deferred} more will be swept next time" if deferred else "")
    ]
    if dropped:
        report.append(
            f"  ℹ️ the verified record keeps the newest {VERIFIED_CAP} commits; {dropped} older sha(s) "
            "were dropped and would be re-checked if they are still reachable"
        )
    for commit, subject, _errors in failures:
        if commit in repaired:
            report.append(f"  ✅ {commit[:10]} {subject} — repaired by a later commit")
    for commit, subject in unadopted:
        report.append(f"  ℹ️ {commit[:10]} {subject} — before this repo adopted the gates; not checked")
    for commit, subject, errors in still_failing:
        report.append(f"  ❌ {commit[:10]} {subject} — this commit did not pass the gate:")
        report.extend(f"       {e}" for e in errors)
    if still_failing:
        report.append(
            "  Repair, never rewrite: commit the design and review records that cover those changes, with a "
            "`Repairs: <sha>` trailer naming each commit above (`agentsmith gates repair` lists them). "
            "Until then a commit must repair them, and pushes are refused."
        )
    return report


def sweep(root: Path) -> Tuple[int, List[str], gch.Failures]:
    """Re-check everything local that has not been verified.
    -> (code, report, the commits still failing)."""
    config, problems = gc.parse_config(gc._reader_at(root, "")(gc.CONFIG))
    report: List[str] = []
    if config is None and not problems:
        return 0, ["sweep: this repo has not adopted the process gates — nothing to check"], []
    armed = rearm_hooks(root, config)
    if armed:
        report.append(f"sweep: {armed}")
    if problems:
        return 1, [*report, f"sweep: {gc.CONFIG} is unusable — " + "; ".join(problems)], []

    art_code, art_lines = ga.artifacts_report(root, config)
    report.extend(art_lines)

    store = load_verified(root)
    commits = local_commits(root)
    if not store["initialised"]:
        dropped = save_verified(root, commits)
        report.append(
            f"sweep: initialised — {len(commits)} commit(s) of existing history recorded as the starting point "
            f"and NOT swept; everything from here on is checked"
            + (f" ({dropped} older sha(s) beyond the cap were not recorded)" if dropped else "")
        )
        return art_code, report, []

    known = set(store["shas"])
    candidates = [c for c in commits if c not in known]
    deferred = 0
    if len(candidates) > SWEEP_BATCH:
        # This runs at every commit, push, session start and turn end, and each
        # commit costs several git calls. Fetching a long branch must not turn
        # the next session start into a minute of silence: take the oldest
        # batch, say how many are left, and take the rest next time. Nothing is
        # skipped — an unchecked commit stays unverified.
        deferred = len(candidates) - SWEEP_BATCH
        candidates = candidates[:SWEEP_BATCH]
    if not candidates:
        report.append("sweep: nothing new since the last sweep")
        return art_code, report, []

    failures, _escapes, unadopted, _files, gated = gch.check_commits(root, candidates)
    failed = {commit for commit, _subject, _errors in failures}
    passed = [c for c in candidates if c not in failed]
    repaired = {sha for c in passed for sha in gr.repairs_claimed(root, c)} & failed
    still_failing = [(c, s, e) for c, s, e in failures if c not in repaired]

    verified = store["shas"] + [c for c in candidates if c not in failed or c in repaired]
    dropped = save_verified(root, verified)

    report.extend(
        _format_sweep_results(candidates, gated, deferred, dropped, failures, repaired, unadopted, still_failing)
    )
    return (1, report, still_failing) if still_failing else (art_code, report, [])


def graphs_current_problem(root: Path, config: "gc.Config") -> Optional[str]:
    """Wherever `knowledge_graph` is not `off`, whatever `verified_tree` is: are the committed
    graphs builds from nothing of the tree being pushed (invariant 4, A1)? None, or the sentence."""
    if config.kg_mode == "off":
        return None
    import ci_tree

    problem = ci_tree.graphs_current(root, "HEAD")
    return f"{problem} — run `agentsmith gate kg build` and commit it" if problem else None


def tree_verified_problem(root: Path, config: "gc.Config") -> Optional[str]:
    """None when `verified_tree` is off, or when the last `ci_tree.py` stamp passed, with the
    effective configured command, on the gated files HEAD holds. Otherwise the sentence to print."""
    if config.verified_tree_mode == "off":
        return None
    import shlex

    import ci_tree

    command = config.verified_tree_command or ""
    stamp = gh.last_ci_tree(root) or {}
    digest = ci_tree.gated_digest(root, config.is_gated, "HEAD")
    try:
        same_command = shlex.split(str(stamp.get("command") or "")) == shlex.split(command)
    except ValueError:
        same_command = False
    kind = (stamp.get("selection") or {}).get("kind") if isinstance(stamp.get("selection"), dict) else None
    if (stamp.get("digest") == digest and stamp.get("exit") == 0 and same_command
            and kind in ("full", "run")):
        return None
    return (f"the test command has not passed on the tree being pushed — run `python3 scripts/ci_tree.py -- "
            f"{command}`")


def push_problems(root: Path) -> List[Tuple[str, str]]:
    """(sentence, mode) for each push rule HEAD's config switches on and HEAD fails: the two
    routes a push takes (`cmd_sweep` without `--report`, and contract 3's `push`) ask this, and
    nothing else does. A config that cannot be read is the commit checks' to report."""
    config, problems = gc.parse_config(gc._reader_at(root, "HEAD")(gc.CONFIG))
    if problems or config is None:
        return []
    found = []
    graphs = graphs_current_problem(root, config)
    if graphs:
        found.append((graphs, config.kg_mode))
    tree = tree_verified_problem(root, config)
    if tree:
        found.append((tree, config.verified_tree_mode))
    return found


def push_verdict(root: Path) -> Tuple[int, List[str]]:
    """(1 when a push rule in `enforce` fails, the lines to print)."""
    lines, code = [], 0
    for problem, mode in push_problems(root):
        if mode == "enforce":
            lines.append(f"❌ {problem}")
            code = 1
        else:
            lines.append(f"ℹ️  ({mode}) {problem}")
    return code, lines


def cmd_sweep(report_only: bool = False) -> int:
    """`--report` is what pre-commit runs: the commit being made may be the
    repair, and its message — the only place that says so — does not exist yet.
    commit-msg makes that call; this re-arms the hooks and says what is pending.
    Without it this is the push hook, which also asks the push rules."""
    root = gc.repo_root()
    code, report, _failures = sweep(root)
    if not report_only:
        push_code, push_lines = push_verdict(root)
        report = [*report, *push_lines]
        code = code or push_code
    print("\n".join(report))
    return 0 if report_only else code
