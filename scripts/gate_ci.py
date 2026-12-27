"""
scripts/gate_ci.py — commit, push, and CI range verdicts and contract decision
commands (split from scripts/process_gate.py).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import gate_artifacts as ga
import gate_change as gch
import gate_config as gc
import gate_models as gm
import gate_pillars as gp
import gate_records as gr
import gate_sweep as gsw


def _without_comments(message: str) -> str:
    return "\n".join(line for line in message.splitlines() if not line.startswith("#"))


def cmd_commit_msg(
    message_file: str, amend: bool = False, record_fn: Optional[Callable[[str, Optional[str]], None]] = None
) -> int:
    message = _without_comments(Path(message_file).read_text(encoding="utf-8"))
    code, notes, errors = commit_verdict(message, amend)
    for note in notes:
        print(f"ℹ️  process gate: {note}")
    if errors:
        if record_fn is not None:
            record_fn("block", "design-and-review-trailers")
        print("❌ process gate: commit blocked (AgentSmith docs/process-gates.md)", file=sys.stderr)
        for error in errors:
            print(f"   - {error}", file=sys.stderr)
    return code


def commit_verdict(message: str, amend: bool = False) -> Tuple[int, List[str], List[str]]:
    """May this commit be made: exit code, notes, errors. One judgement for the
    hook (`commit-msg`) and for gate contract 3's `commit` answer."""
    root = gc.repo_root()
    read = gc._reader_at(root, "")  # the index: what this commit will contain
    config, problems = gc.parse_config(read(gc.CONFIG))
    if problems:
        return 1, [], [f"commit blocked — {'; '.join(problems)}"]
    if config is None:
        return 0, [], []  # the commit does not carry a config: this repo has not adopted the gates
    # The commit being created replaces HEAD when amending, so its changes are
    # measured from HEAD's parent (or from nothing, for a root commit).
    base = ["HEAD"]
    if amend:
        parent = gc.git("rev-parse", "--verify", "-q", "HEAD^", cwd=root, check=False).strip()
        base = [parent or gc._EMPTY_TREE]
    elif not gc.git("rev-parse", "--verify", "-q", "HEAD", cwd=root, check=False).strip():
        base = [gc._EMPTY_TREE]
    # --no-renames: CI lists files with `git diff-tree`, which does not detect
    # renames, so it sees a rename's OLD path as a deletion. `git diff` detects
    # them and hid it — renaming a gated file away escaped the design's scope
    # here and was caught only after the push. Both gates now see the same list.
    files = [f for f in gc.git("diff", "--cached", "--name-only", "--no-renames", *base, cwd=root).splitlines() if f]
    lines = gc._gated_lines(gc.git("diff", "--cached", "--numstat", "--no-renames", *base, cwd=root), config)

    added = gc._added_lines(gc.git("diff", "--cached", "-U0", *base, cwd=root, check=False))
    # What this commit is measured against: the config it inherits and the lock
    # files as they were. The index, for the commit's own side, because that is
    # what it will contain — a file added by the same change is evidence the
    # moment it is staged.
    previous = gc._reader_at(root, base[0])
    evidence = gp.evidence_resolver(root, "") if config.pillar_policy.mode != "off" else None
    errors, notes = gch.check_change(
        files, lines, message, read, config, added, previous, evidence, arming=previous(gc.CONFIG) is None,
        digest=gch._digest(root, config, None),
    )
    gch._log_declaration_change(root, *gch._declaration_change(files, message, read, previous))
    if config.guardrails_mode == "on":
        errors.extend(gch._guardrail_errors(root, files, read, message))
    errors.extend(gch._mcp_problems(root, read))

    # A commit that skipped the gate blocks the next commit — unless the next
    # commit is the repair. pre-commit cannot decide that (no message yet), so
    # it is decided here, where the message says which commits it repairs.
    _code, sweep_report, failing = gsw.sweep(root)
    if failing:
        claimed = {
            sha
            for line in gc._REPAIRS.findall(message)
            for token in re.split(r"[\s,]+", line)
            if token
            for sha in [
                gc.git("rev-parse", "--verify", "--quiet", f"{token}^{{commit}}", cwd=root, check=False).strip()
            ]
            if sha
        }
        unrepaired = [f for f in failing if f[0] not in claimed]
        if unrepaired:
            errors.extend(
                [
                    *[line.strip() for line in sweep_report if line.strip().startswith("❌")],
                    f"this commit must repair them: add a `Repairs: {unrepaired[0][0][:12]}` trailer "
                    "(one per commit) to the message that brings them under a design and review",
                ]
            )

    return (1 if errors else 0), notes, errors


def cmd_commit_decision(
    event: "gm.GateEventV3", record_fn: Optional[Callable[[str, Optional[str]], None]] = None
) -> int:
    """Gate contract 3's `commit` (contract/gate/v3/protocol.md): this
    provider's subject rule — moved here from the tenant's hook — then the same
    judgement the hook makes, answered as one decision on stdout."""
    message = _without_comments(event.message or "")
    subject = next((line for line in message.splitlines() if line.strip()), "")
    if not re.match(gc.COMMIT_SUBJECT, subject):
        print(
            gm.DecisionV2(
                decision="deny",
                text=(
                    f"the subject must be a Conventional Commit, ≤72 characters after the type — got {subject!r}"
                ),
            ).model_dump_json()
        )
        return 0
    _code, notes, errors = commit_verdict(message, event.amend)
    if errors and record_fn is not None:
        record_fn("block", "design-and-review-trailers")
    report = [*(f"- ℹ️ {note}" for note in notes), *(f"- ❌ {error}" for error in errors)]
    print(
        gm.DecisionV2(
            decision="deny" if errors else "allow",
            text=("the commit is blocked (AgentSmith docs/process-gates.md): " + "; ".join(errors))
            if errors
            else "the commit may be made",
            report="\n".join(report),
        ).model_dump_json()
    )
    return 0


def cmd_push_decision() -> int:
    """Gate contract 3's `push`: the bypass sweep and the push rules, as one decision."""
    root = gc.repo_root()
    code, report, _failures = gsw.sweep(root)
    push_code, push_lines = gsw.push_verdict(root)
    text = (
        "commits in this history did not pass the gate — repair them (agentsmith gates repair), then push again"
        if code
        else "this push does not meet the push rules — see the report"
        if push_code
        else "this history may be pushed"
    )
    print(
        gm.DecisionV2(
            decision="deny" if code or push_code else "allow",
            text=text,
            report="\n".join([*report, *push_lines]),
        ).model_dump_json()
    )
    return 0


def _range_commits(root: Path, base: str, head: str) -> Tuple[List[str], Optional[str]]:
    # The head as a commit hash, not as the caller spelled it: a range by ref
    # (`after`, `HEAD`) otherwise put the ref into the record, which no receiver
    # can store — caught by validating the record (contract/record/v1).
    only = gc.git("rev-parse", "--verify", f"{head}^{{commit}}", cwd=root, check=False).strip() or head
    if not base or set(base) == {"0"}:
        return [only], "no base commit (new branch or first push): checked the head commit only"
    known = subprocess.run(  # noqa: S603 -- git argv list, no shell; the ref follows --end-of-options
        ["git", "cat-file", "-e", "--end-of-options", f"{base}^{{commit}}"],  # noqa: S607 -- git on PATH
        cwd=root,
        check=False,
    )
    if known.returncode != 0:
        return [only], f"base {base[:12]} is not in this history (force-push?): checked the head commit only"
    out = gc.git("rev-list", "--reverse", "--no-merges", f"{base}..{head}", cwd=root)
    return [c for c in out.splitlines() if c], None


def _range_starts(root: Path, base: str, head: str) -> List[str]:
    """Where the range's branch left its base: the merge base(s) of base and head. Not the
    base itself: a pull request's base is the tip of its branch, and a strengthening made
    there after the fork would read as this branch weakening it. Empty when the base is
    unknown (a new branch, a first push, a force-push): then only the head commit is judged,
    as the caveat says and gate contracts 2 and 3 publish."""
    if not base or set(base) == {"0"}:
        return []
    known = subprocess.run(  # noqa: S603 -- git argv list, no shell; the ref follows --end-of-options
        ["git", "cat-file", "-e", "--end-of-options", f"{base}^{{commit}}"],  # noqa: S607 -- git on PATH
        cwd=root,
        check=False,
    )
    if known.returncode != 0:
        return []
    out = gc.git("merge-base", "--all", base, head, cwd=root, check=False)
    return [c for c in out.splitlines() if c]


def _range_problems(root: Path, base: str, head: str) -> List[Tuple[str, str]]:
    """-> [(start, problem)]: the before-and-after rules from each start of the range to its head."""
    after = gc._reader_at(root, head)
    found: List[Tuple[str, str]] = []
    for start in _range_starts(root, base, head):
        messages = gc.git("log", "--format=%B", f"{start}..{head}", cwd=root, check=False)
        found.extend(
            (start, problem)
            for problem in gch.range_transitions(gc._reader_at(root, start), after, messages)
            if (start, problem) not in found
        )
    return found


def _report(lines: List[str], annotations: List[str]) -> None:
    text = "\n".join(lines)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    for annotation in annotations:
        print(annotation)


def _build_dev_record(
    root: Path,
    base: str,
    head: str,
    caveat: Optional[str],
    records: List[Dict[str, object]],
    head_config: gc.Config,
    json_path: Optional[str],
) -> Tuple[Optional[Dict[str, object]], Optional[str]]:
    # Built whatever the verdict: a failed range is exactly what the Dev
    # workspace has to show.
    head_sha = gc.git("rev-parse", "--verify", f"{head}^{{commit}}", cwd=root).strip()
    document: Dict[str, object] = {
        "schema": gr.DEV_RECORD_SCHEMA,
        "generated_at": gc._now(),
        "base": base or None,
        "head": head_sha,
        "range_caveat": caveat,
        "commits": records,
        "designs": gr.designs_at(root, head_sha, head_config),
    }
    run = [os.environ.get(k) for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID")]
    if all(run):
        document["ci_run_url"] = f"{run[0]}/{run[1]}/actions/runs/{run[2]}"
    # Checked before it is written or sent: a record the contract would
    # refuse is this gate's defect, and it fails the run here rather than in
    # the portal, sent short or not at all without a word.
    problem = gr.record_problem(document)
    if problem:
        return None, f"the record this gate built does not satisfy contract/record/v1 — a gate defect: {problem}"
    if json_path:
        Path(json_path).write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return document, None


def _changelog_error(head_config: gc.Config, range_files: set) -> Optional[str]:
    needing = sorted(f for f in range_files if head_config.needs_changelog(f))
    if needing and head_config.changelog_file not in range_files:
        return (
            f"changed paths that need a {head_config.changelog_file} entry "
            f"({', '.join(needing[:6])}{' …' if len(needing) > 6 else ''}), and {head_config.changelog_file} "
            "was not updated in this range"
        )
    return None


def _format_ci_report(
    commits: List[str],
    gated_commits: int,
    caveat: Optional[str],
    failures: gch.Failures,
    range_problems: List[Tuple[str, str]],
    changelog_error: Optional[str],
    escapes: List[Tuple[str, str, str]],
    unadopted: List[Tuple[str, str]],
    art_code: int,
    art_lines: List[str],
    mcp_errors: List[str],
) -> Tuple[List[str], List[str]]:
    report = [
        "## Process gates",
        "",
        f"Checked {len(commits)} commit(s), {gated_commits} touching gated paths"
        f"{' — ' + caveat if caveat else ''}.",
    ]
    for commit, subject, errors in failures:
        report.append(f"- ❌ `{commit[:10]}` {subject}")
        report.extend(f"  - {e}" for e in errors)
    for start, problem in range_problems:
        report.append(f"- ❌ range from `{start[:10]}` to the head: {problem}")
    if changelog_error:
        report.append(f"- ❌ {changelog_error}")
    for commit, subject, note in escapes:
        report.append(f"- ⚠️ `{commit[:10]}` {subject} — {note}")
    for commit, subject in unadopted:
        report.append(f"- ℹ️ `{commit[:10]}` {subject} — before this repo adopted the gates; not checked")
    report.extend(f"- {'❌' if art_code else 'ℹ️'} {line}" for line in art_lines)
    for problem in mcp_errors:
        report.append(f"- ❌ {problem}")
    if not failures and not range_problems and not changelog_error and not art_code and not mcp_errors:
        report.append("- ✅ every gated commit carries a resolving Design and a clean, same-commit Review")
    annotations = [f"::error title=Process gate {c[:10]}::{e}" for c, _s, errs in failures for e in errs]
    annotations.extend(f"::error title=Process gate (range)::{problem}" for _start, problem in range_problems)
    if changelog_error:
        annotations.append(f"::error title=Process gate::{changelog_error}")
    annotations.extend(f"::error title=Process gate (MCP)::{problem}" for problem in mcp_errors)
    return report, annotations


def cmd_ci(base: str, head: str, json_path: Optional[str] = None) -> int:
    code, report, annotations, _document = ci_verdict(base, head, record=bool(json_path), json_path=json_path)
    _report(report, annotations)
    return code


def ci_verdict(
    base: str, head: str, record: bool = False, json_path: Optional[str] = None
) -> Tuple[int, List[str], List[str], Optional[Dict[str, object]]]:
    """The range's verdict — exit code, report lines, annotations — and, with
    `record`, the dev record. One run for both callers: `ci` prints it, and the
    contract-2 answer (`ci --decision`) returns it as a decision."""
    root = gc.repo_root()
    head_config, head_problems = gc.parse_config(gc._reader_at(root, head)(gc.CONFIG))
    if head_config is None or head_problems:
        why = "; ".join(head_problems) or (
            f"{gc.CONFIG} is missing at {head[:12]} — this CI runs the process gate, so the repo adopted it, "
            "and a missing config means the gates were removed"
        )
        return 1, ["## Process gates", "", f"- ❌ {why}"], [f"::error title=Process gate::{why}"], None

    commits, caveat = _range_commits(root, base, head)
    records: Optional[List[Dict[str, object]]] = [] if record else None
    failures, escapes, unadopted, range_files, gated_commits = gch.check_commits(root, commits, records)
    # The commits above are judged one at a time, merges skipped; the range's two ends are
    # judged here, so no shape of history (a merge, a conflict's resolution) hides a weakening.
    range_problems = _range_problems(root, base, head)
    document: Optional[Dict[str, object]] = None
    if record:
        document, problem = _build_dev_record(root, base, head, caveat, records or [], head_config, json_path)
        if problem:
            return 1, ["## Process gates", "", f"- ❌ {problem}"], [f"::error title=Process gate::{problem}"], None

    changelog_error = _changelog_error(head_config, range_files)
    art_code, art_lines = ga.artifacts_report(root, head_config)
    mcp_errors = gch._mcp_problems(root, gc._reader_at(root, head))
    report, annotations = _format_ci_report(
        commits,
        gated_commits,
        caveat,
        failures,
        range_problems,
        changelog_error,
        escapes,
        unadopted,
        art_code,
        art_lines,
        mcp_errors,
    )
    failed = failures or range_problems or changelog_error or art_code or mcp_errors
    return (1 if failed else 0), report, annotations, document


def cmd_ci_decision(base: str, head: str) -> int:
    """The `ci` event of gate contract 2 (contract/gate/v2/protocol.md): the
    same verdict as `ci`, answered as one decision on stdout. The record goes
    to the portal from here when it is configured, so a tenant's workflow has
    no record step; a portal that refuses it fails the answer, as the record
    step failed the job, so a wrong token cannot hide behind a green check
    (.agent-rfc/designs/gate-contract-ci.md)."""
    import send_dev_record

    code, report, annotations, document = ci_verdict(base, head, record=True)
    said: List[Tuple[str, str]] = []
    sent = send_dev_record.send(document, lambda level, text: said.append((level, text))) if document else 0
    report = [*report, "", *(f"- record: {text}" for _level, text in said)]
    annotations = [
        *annotations,
        *(f"::{level} title=Gate record::{text}" for level, text in said if level in ("error", "warning")),
    ]
    if code:
        text = "the range does not pass the process gate — see the report"
    elif sent:
        text = "the range passes the process gate, but the portal refused its record — see the report"
    else:
        text = "the range passes the process gate"
    print(
        gm.DecisionV2(
            decision="deny" if code or sent else "allow",
            text=text,
            report="\n".join(report),
            annotations=annotations,
        ).model_dump_json()
    )
    return 0
