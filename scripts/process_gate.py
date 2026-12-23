#!/usr/bin/env python3
"""
scripts/process_gate.py — design before code, review before merge, enforced.

docs/design-review-checklist.md and docs/review-levers.md were written down and
skipped: nothing put them in an agent's context, and nothing checked. This is
the one implementation every enforcement layer calls, in AgentSmith and in any
tenant that adopts it (docs/process-gates.md; designs:
.agent-rfc/designs/process-gates.md, process-gates-tenants.md):

    session-start   Claude Code SessionStart hook — states the rules and gates
    pre-edit        Claude Code PreToolUse hook — denies an edit to a gated
                    path that no active design note covers
    stop            Claude Code Stop hook — blocks ending a turn with gated
                    changes that have no clean review newer than them
    commit-msg F    .githooks/commit-msg — the staged commit needs Design: and
                    Review: trailers that resolve
    ci              CI — the same per-commit checks over a pushed range, plus a
                    CHANGELOG rule where the repo declares one

What a repo gates is declared in its own `.agenticframework/process-gates.json`
(CONFIG below). A repo without one has not adopted the gates: the local hooks
do nothing there, and `ci` fails, because CI running the gate means the repo
had adopted it.

Runs in the framework environment — Python 3.11+ with pydantic and
opentelemetry — which .githooks/process-gate resolves ($AGENTSMITH_PYTHON,
$AGENTSMITH_DIR/.venv, ~/.agent-framework/.venv, a vendored repo's .venv). The
records it reads are Pydantic models (scripts/gate_models.py) and every decision
is a spooled span (scripts/gate_tracing.py): the framework follows its own
pillars 3 and 7 with no exception (.agent-rfc/designs/governance-enforcement.md).
This file alone stays parseable by an older interpreter so that, run by one, it
can say why it cannot gate (exit 3) instead of dying on a syntax error.

The implementation lives in six cohesive sibling modules re-exported here:
    gate_config.py     constants, globs, Config, git helpers
    gate_artifacts.py  single-record normalization, artifact & xref checks, artifacts/pillars commands
    gate_records.py    design/review checks, trailers, KG scope, manifests, dev-record summaries
    gate_change.py     transitions, check_change, check_commits, guardrails, MCP pin check
    gate_sweep.py      local bypass sweep and verified-commit store
    gate_ci.py         commit/push/CI verdicts and contract decision commands

What no gate here can do is judge whether a design is GOOD. They prove a design
and a clean review exist, are scoped to the change, cite real levers, and are
as fresh as the change — quality still needs a reviewer who is not the builder.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import IO, Callable, Dict, List, Optional

# The gate must not change the tree it checks: importing its own modules would
# otherwise drop scripts/__pycache__/ into the repo, which the stop and commit
# gates then see as gated changes nobody made.
sys.dont_write_bytecode = True
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

EXIT_UNUSABLE = 3  # the interpreter cannot run the gate; the launcher tries the next one
UNUSABLE: Optional[str] = None
if sys.version_info < (3, 11):
    UNUSABLE = f"Python {sys.version.split()[0]} at {sys.executable} is older than 3.11"
else:
    try:
        import gate_history as gh
        import gate_ides as gi
        import gate_models as gm
        import gate_kg as lkg
        import gate_shell as gsh
        import gate_pillars as gp  # noqa: F401 -- public facade re-export
        import gate_tracing as gt
        from gate_config import (  # noqa: F401 -- public facade re-exports
            ACTIVE_CHANGE,
            ALWAYS_GOVERNED,
            ARTIFACT_MODES,
            COMMIT_SUBJECT,
            CONFIG,
            DESIGN_ARTIFACT,
            DESIGNS_DIR,
            FRAMEWORK_PREFIX,
            FRAMEWORK_ROOT,
            KG_FIXTURE,
            PRE_REGISTRY_SECTIONS,
            PROVIDER_DOCUMENTS,
            PROVIDER_VALUE,
            PROVIDERS_FILE,
            REVIEW_ARTIFACT,
            REVIEWS_DIR,
            SCAFFOLD_MANIFEST,
            SMALL_CHANGE_LINES,
            Config,
            Reader,
            _added_lines,
            _any,
            _document,
            _EMPTY_TREE,
            _gated_lines,
            _git_dir,
            _GLOB_CACHE,
            _KG_QUERY,
            _now,
            _REPAIRS,
            _reader_at,
            _worktree_config,
            _worktree_reader,
            framework_file as _gc_framework_file,
            git,
            glob_match,
            lever_slugs,
            parse_config,
            repo_root,
        )
        from gate_artifacts import (  # noqa: F401 -- public facade re-exports
            _append_only,
            _BARE_NUMBER,
            _defined_names,
            _FENCE,
            _glob_match,
            _HEADING,
            _LIST_LEAD,
            _resolve_target,
            _slug_sections,
            _TABLE_LEAD,
            _XREF,
            _XREF_EXEMPT,
            _XREF_HINT,
            artifact_problems,
            artifacts_report,
            cmd_artifacts,
            cmd_pillars,
            cross_reference_problems,
            design_section,
            review_entries,
            split_record_ref,
        )
        from gate_records import (  # noqa: F401 -- public facade re-exports
            DEV_RECORD_SCHEMA,
            _commit_record,
            _manifest_author,
            _PASS,
            _PASS_LOOSE,
            _record_commit,
            _SCAFFOLD_REVIEW,
            _section,
            _SYNC_REVIEW,
            _verdict,
            active_designs,
            check_design,
            check_review,
            describe_records,
            design_scope,
            design_summary,
            designs_at,
            evidence_problems,
            front_matter,
            invariants_findings,
            invariants_notes,
            kg_problems,
            kg_query,
            load_approvals,
            manifest_problems,
            record_problem,
            record_text,
            repairs_claimed,
            resolve_record,
            review_summary,
            scaffold_problems,
            signoff_additions,
            signoff_notes,
            trailer,
            vouched_note,
        )
        from gate_change import (  # noqa: F401 -- public facade re-exports
            Failures,
            _declaration_change,
            _guardrail_errors,
            _log_declaration_change,
            _mcp_problems,
            check_change,
            check_commits,
            policy_transitions,
            range_transitions,
        )
        from gate_sweep import (  # noqa: F401 -- public facade re-exports
            SWEEP_BATCH,
            VERIFIED_CAP,
            VERIFIED_REL,
            cmd_sweep,
            load_verified,
            local_commits,
            rearm_hooks,
            save_verified,
            sweep,
        )
        from gate_ci import (  # noqa: F401 -- public facade re-exports
            _range_commits,
            _range_problems,
            _range_starts,
            _report,
            _without_comments,
            ci_verdict,
            cmd_ci,
            cmd_ci_decision,
            cmd_commit_decision,
            cmd_commit_msg,
            cmd_push_decision,
            commit_verdict,
        )
    except Exception as _exc:  # named below, not swallowed: the launcher prints it
        UNUSABLE = f"{sys.executable} cannot import the gate's models or tracing ({type(_exc).__name__}: {_exc})"

DEV_VERDICTS = gm.RECORD_VERDICTS if UNUSABLE is None else ()


def framework_file(rel: str) -> Optional[Path]:
    """Resolve `@framework/<rel>` against this facade's `FRAMEWORK_ROOT`
    (kept here so tests can monkeypatch `pg.FRAMEWORK_ROOT`)."""
    return _gc_framework_file(rel, FRAMEWORK_ROOT)


# ── Hook state & helpers ─────────────────────────────────────────────────────

# What the last decision was, for the span. Read from the decision itself, not
# inferred from the text a hook printed: a formatting change to that JSON would
# quietly relabel every deny as an allow (`ambiguous-signals`).
_DECISION: Dict[str, Optional[str]] = {"value": None, "rule": None}
# Which IDE asked, and so which dialect the answer is written in. Set once in
# main() from --ide / $AGENTSMITH_IDE; the rules below never look at it.
_IDE: Dict[str, str] = {"value": gi.DEFAULT_IDE if not UNUSABLE else "claude"}


def _record(decision: str, rule: Optional[str] = None) -> None:
    _DECISION["value"] = decision
    if rule:
        _DECISION["rule"] = rule


def _deny(reason: str) -> None:
    _record("deny")
    print(gi.render(_IDE["value"], "deny", reason))


def _check_shell_edit(event: "gi.Event") -> int:
    # The same agent that cannot edit a gated file can type `git commit
    # --no-verify`. This refuses the obvious ways round; the sweep is what
    # catches the rest (gate_shell.py states that limit).
    hooks_path = git("config", "--get", "core.hooksPath", cwd=repo_root(event.cwd), check=False).strip() or ".githooks"
    refusal = gsh.refusal(event.command, hooks_path=hooks_path)
    if refusal:
        _record("deny", "shell-bypass")
        _deny(refusal)
    return 0


def _protected_file_refusal(rel: str) -> Optional[str]:
    if rel == gm.ATTESTATIONS_FILE:
        return (
            f"{rel} holds people's signatures and is never edited directly — "
            "ask the person who owns the obligation to run `agentsmith attest` in a terminal, "
            "or to sign in the portal."
        )
    if rel == gm.APPROVALS_FILE:
        # No design scope can unlock this one: the record of the owner's
        # permission is written by `agentsmith approve` at a terminal. An agent
        # that could edit the file could approve its own deviation.
        return (
            f"{rel} records the owner's approvals and is never edited directly — "
            "ask the owner to run `agentsmith approve <design> <deviation>` in a terminal."
        )
    return None


def _design_refusal(root: Path, rel: str, config: "Config") -> Optional[str]:
    designs = active_designs(root, config)
    covering = [(p, errs) for p, text, errs in designs if _any(rel, design_scope(text))]
    if [p for p, errs in covering if not errs]:
        return None
    if covering:
        detail = "; ".join(f"{p}: {'; '.join(errs)}" for p, errs in covering)
        return f"{rel} is covered by a design note that is not complete — {detail}."
    return (
        f"{rel} is a gated path and no active design note covers it. Design before code: "
        f"work {config.display(config.design_checklist)}, write {DESIGNS_DIR}/<slug>.md "
        "(front matter status: active, scope: globs covering this file; sections ## Problem, ## Approach, "
        + ("## Invariants (each with its oracle, generated cases and enforcement, or `none — <why>`), "
           if config.invariants_mode != "off" else "")
        + "## Pillars (one answer per pillar), ## Deviations (none, or each with the owner's "
        "approval), "
        f"## Dependencies, ## Levers citing levers from {config.display(config.levers_doc)}) — "
        "`agentsmith design new <slug>` writes the skeleton — then retry. Ask the owner before any deviation. "
        "See AgentSmith's docs/process-gates.md."
    )


def _edit_refusal(root: Path, rel: str) -> Optional[str]:
    config, problems = _worktree_config(root)
    if problems:
        # A broken config is not an absent one: the repo adopted the gates.
        return (
            f"the process-gate config is broken — {'; '.join(problems)}. Fix {CONFIG} first."
            if rel != CONFIG
            else None
        )
    protected = _protected_file_refusal(rel)
    if protected:
        return protected
    if config is None or not config.is_gated(rel):
        return None
    return _design_refusal(root, rel, config)


def cmd_pre_edit(payload: dict) -> int:
    try:
        event = gi.parse(_IDE["value"], "pre-edit", payload)
    except gi.Unreadable as unreadable:
        # Fail closed: a write this cannot read is refused, naming what it saw.
        _deny(str(unreadable))
        return 0
    if event.kind == "shell" and event.command:
        return _check_shell_edit(event)
    if event.kind != "edit" or not event.paths:
        return 0  # a read, or a tool that changes nothing
    root = repo_root(event.cwd)
    try:
        rel = Path(event.paths[0]).resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return 0  # outside this repository
    refusal = _edit_refusal(root, rel)
    if refusal:
        _deny(refusal)
    return 0


def _uncommitted_gated(root: Path, config: "Config") -> List[str]:
    out = git("status", "--porcelain", "-uall", cwd=root, check=False)
    paths = []
    for line in out.splitlines():
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        path = path.strip('"')
        if config.is_gated(path):
            paths.append(path)
    return sorted(set(paths))


def _review_staleness_problem(root: Path, config: "Config", design: str, paths: List[str]) -> Optional[str]:
    review = f"{REVIEWS_DIR}/{Path(design).name}"
    review_path = root / review
    if not review_path.is_file():
        return f"{design}: no review record at {review} for {', '.join(paths)}"
    registry, registry_errors = config.load_registry(_worktree_reader(root))
    errs = (
        registry_errors
        if registry is None
        else check_review(
            review_path.read_text(encoding="utf-8"),
            registry,
            config.registry_declared,
            read=_worktree_reader(root),
            invariants=config.invariants_mode,
        )
    )
    if errs:
        return f"{review}: {'; '.join(errs)}"
    newest = max(((root / p).stat().st_mtime for p in paths if (root / p).exists()), default=0.0)
    if review_path.stat().st_mtime < newest:
        return (
            f"{review}: last updated before the newest change it covers — run a review pass "
            f"against {config.display(config.levers_doc)} over {', '.join(paths)} and record it"
        )
    return None


def stop_problems(root: Path) -> List[str]:
    config, problems = _worktree_config(root)
    if problems or config is None:
        return problems
    changed = _uncommitted_gated(root, config)
    if not changed:
        return []
    designs = active_designs(root, config)
    by_design: Dict[str, List[str]] = {}
    for path in changed:
        covering = [p for p, text, errs in designs if not errs and _any(path, design_scope(text))]
        if not covering:
            problems.append(f"{path}: no complete active design note covers it")
        for design in covering:
            by_design.setdefault(design, []).append(path)
    for design, paths in sorted(by_design.items()):
        problem = _review_staleness_problem(root, config, design, paths)
        if problem:
            problems.append(problem)
    return problems


def _remember_session(root: Path, payload: dict) -> None:
    """Which coding-agent session this is, for the commit's token trailer
    (.agent-rfc/designs/coding-agent-tokens.md). Bookkeeping never fails a hook."""
    try:
        import agent_tokens as at

        at.remember(root, _IDE["value"], payload)
    except Exception:  # noqa: S110 -- fail-open: token bookkeeping must never block a hook
        pass


def _context_note(root: Path, payload: dict) -> None:
    """A word to the person, never a block, when this session's context has grown."""
    if _IDE["value"] != "claude":
        return
    try:
        import agent_tokens as at

        transcript = payload.get("transcript_path")
        note = at.context_note(root, transcript=transcript if isinstance(transcript, str) and transcript else None)
    except Exception:  # fail-open: a missing note must never block a hook
        return
    if note:
        print(json.dumps({"systemMessage": note}))


def cmd_stop(payload: dict) -> int:
    event = gi.parse(_IDE["value"], "stop", payload)
    root = repo_root(event.cwd)
    _remember_session(root, payload)
    unreviewed = stop_problems(root)
    # A commit that skipped the gate is as unreviewed as an uncommitted change,
    # and the end of a turn is a touchpoint like any other.
    swept, sweep_report, _failing = sweep(root)
    problems = [*unreviewed, *([line.strip() for line in sweep_report if line.strip()] if swept else [])]
    if not problems:
        _context_note(root, payload)
        return 0
    _record("block", "review-before-done" if not swept else "bypass-sweep")
    # Pillar 5's log, written by the hook rather than by an agent's memory of
    # what happened. Unresolved, so the next session start surfaces it.
    gh.record(root, "bypass_found" if swept and not unreviewed else "stop_gate_blocked", "; ".join(problems)[:400])
    heading = "Commits that never passed the gate" if swept and not unreviewed else "Unreviewed gated changes"
    text = f"{heading}:\n- " + "\n- ".join(problems)
    # Blocking a turn that is already being blocked could loop forever, so a
    # repeat warns instead. The commit and CI gates still hold.
    print(
        gi.render(
            _IDE["value"], "block", text + "\nSee AgentSmith's docs/process-gates.md.", repeat=event.stop_active
        )
    )
    return 0


def _design_sections(config: "Config") -> str:
    """The sections a design needs here, as the session start and the edit
    refusal name them: `## Invariants` only where the repository's mode is on."""
    sections = ["Problem", "Approach", *(["Invariants"] if config.invariants_mode != "off" else []),
                "Pillars", "Deviations", "Dependencies", "Levers"]
    return " / ".join(f"## {s}" for s in sections)


def _session_start_rules(config: "Config") -> List[str]:
    checklist, levers = config.display(config.design_checklist), config.display(config.levers_doc)
    invariants = (
        " State each invariant with its oracle, generated cases and enforcement."
        if config.invariants_mode != "off"
        else ""
    )
    lines = [
        "This repository enforces its build discipline mechanically (AgentSmith docs/process-gates.md).",
        f"1. Design before code: before editing code, work {checklist} and write "
        f"{DESIGNS_DIR}/<slug>.md (status: active, scope globs, {_design_sections(config)}; "
        "`agentsmith design new <slug>` writes it). "
        f"Answer every pillar.{invariants} "
        "If any rule must be deviated from, STOP and ask the owner first: a deviation "
        "counts only with an approval the owner records in a terminal (`agentsmith approve`). "
        "Edits to gated paths without a complete design are denied.",
        f"2. Review before done: after building, run review passes against {levers}, verify each "
        f"finding in code, fix, and record every pass in {REVIEWS_DIR}/<slug>.md as "
        "'## Pass N — findings: K' until a pass finds 0, then a complete '## Sign-off' block "
        "(docs/validation-checklist.md Step 4). Ending a turn with unreviewed changes is blocked.",
        "3. Every commit touching gated paths carries 'Design: <design path>' and 'Review: <review path>' "
        "trailers, and changes the review record in that same commit. CI checks every pushed commit"
        + (f", and {config.changelog_file} for the paths that need it." if config.changelog_file else "."),
        f"Gated paths are declared in {CONFIG}. Bash-made edits are not caught by the edit gate — "
        "the stop, commit and CI gates still see them.",
    ]
    extends = config.extends_data or {}
    lines.extend(str(line) for line in (extends.get("session_start") or []))
    return lines


def _session_start_kg_line(root: Path, config: "Config") -> Optional[str]:
    if config.kg_mode not in ("report", "enforce"):
        return None
    graph_text = _worktree_reader(root)(KG_FIXTURE)
    uncommitted = _uncommitted_gated(root, config)
    if not graph_text:
        return f"⚠️ {KG_FIXTURE} is missing — build it with `agentsmith gate kg build`, and commit it."
    if not uncommitted:
        return None
    try:
        found = lkg.impact(json.loads(graph_text), uncommitted)
    except json.JSONDecodeError:
        return None
    return (
        f"Knowledge graph — this change touches {len(found.files)} file(s): "
        + ", ".join(found.files[:12])
        + ("…" if len(found.files) > 12 else "")
        + (f". Lever groups: {', '.join(str(g) for g in found.groups)}" if found.groups else "")
        + f". The review's sign-off carries `KG query: {found.query}`."
    )


def _listed_design(path: str, text: str, errors: List[str], config: "Config") -> str:
    if errors:
        return f"{path} — INCOMPLETE, unlocks nothing: {errors[0]}"
    if config.invariants_mode == "report":
        # The repository's list of what to fix before it moves to `enforce`.
        problems = invariants_findings(front_matter(text)[1])[0]
        if problems:
            return f"{path} — invariants (report): {problems[0]}"
    return path


def _session_start_lines(root: Path, config: "Config") -> List[str]:
    designs = active_designs(root, config)
    registry, _ = config.load_registry(_worktree_reader(root))
    lines = _session_start_rules(config)
    swept, sweep_report, _failing = sweep(root)
    if swept:
        lines.append(
            "⚠️ The bypass sweep found commits that never passed the gate — commits and pushes are "
            "refused until they are repaired (`agentsmith gates repair`):"
        )
        lines.extend(line.strip() for line in sweep_report if line.strip().startswith(("❌", "✅", "ℹ️", "Repair")))
    if registry is not None:
        answerable = [p for p in registry.pillars if "design" in p.check]
        lines.append(
            f"Pillars a design must answer ({len(answerable)}): " + ", ".join(f"P{p.id} {p.name}" for p in answerable)
        )
    if designs:
        listed = [_listed_design(path, text, errors, config) for path, text, errors in designs]
        lines.append("Active designs: " + "; ".join(listed))
    kg_line = _session_start_kg_line(root, config)
    if kg_line:
        lines.append(kg_line)
    if not (root / "AGENTS.md").is_file() and (root / "scripts/generate-ide-config.py").is_file():
        lines.append(
            "⚠️ This clone has no generated agent files (AGENTS.md, .cursorrules, …): run "
            "`python3 scripts/generate-ide-config.py --repo-root .` (needs pyyaml; the files are gitignored)."
        )
    return lines


def cmd_session_start(payload: dict) -> int:
    root = repo_root(gi.parse(_IDE["value"], "session-start", payload).cwd)
    _remember_session(root, payload)
    config, problems = _worktree_config(root)
    if config is None and not problems:
        return 0  # this repository has not adopted the gates
    if problems:
        lines = [
            f"⚠️ The process-gate config is broken: {'; '.join(problems)}. "
            f"Every edit except to {CONFIG} is denied until it is fixed — it cannot say what is gated."
        ]
    else:
        lines = _session_start_lines(root, config)
    if git("config", "--get", "core.hooksPath", cwd=root, check=False).strip() != ".githooks":
        lines.append(
            "⚠️ The commit gate is not armed in this clone and cannot be: it has no .githooks/process-gate. "
            "Re-sync AgentSmith into this repo, then run `git config core.hooksPath .githooks`."
        )
    telemetry = gt.status_line(gt.ship())
    if telemetry:
        lines.append(telemetry)
    print(gi.render(_IDE["value"], "context", "\n".join(lines)))
    return 0


# ── Telemetry & stdin ────────────────────────────────────────────────────────

_SPAN_EVENTS = {
    "session-start": "session_start",
    "pre-edit": "pre_edit",
    "stop": "stop",
    "commit-msg": "commit_msg",
    "ci": "ci",
    "sweep": "sweep",
    "artifacts": "artifacts",
    "pillars": "pillars",
}


def _traced(command: str, root: Path, run: Callable[[], int]) -> int:
    """Run one subcommand inside its span; the exit code and whether it
    denied or blocked are recorded from what it actually printed."""
    import contextlib
    import io

    captured = io.StringIO()
    ide = os.environ.get("AGENTSMITH_IDE") or "unknown"
    with gt.gate_span(_SPAN_EVENTS[command], root=root, ide=ide) as span:
        with contextlib.redirect_stdout(captured):
            code = run()
        out = captured.getvalue()
        decision = _DECISION["value"] or ("block" if code != 0 else "allow")
        span.set_attribute("agent.decision", decision)
        if _DECISION["rule"]:
            span.set_attribute("agent.rule", _DECISION["rule"])
        span.set_attribute("agent.exit_code", code)
    sys.stdout.write(out)
    if command in ("session-start", "stop", "ci"):
        gt.flush()
        if command != "session-start":
            gt.ship()
    else:
        gt.flush()
    return code


# How long a hook or a contract decision waits for the payload it was spawned
# with. A payload is a few hundred bytes written at once, so this is far beyond
# any real write and far below a turn boundary anyone would notice.
_STDIN_DEADLINE = 2.0


def _payload_text(stream: "IO[str]", deadline: float = _STDIN_DEADLINE) -> str:
    """The payload on `stream`, or "" if it does not arrive within `deadline`.

    Delegates to `agentsmith/_stdlib.py::read_bounded_stdin` (via `_shared`) so
    all port and CLI callers share one monotonic-deadline pipe reader while
    preserving the process-gate timeout notice on stderr.
    """
    from _shared import read_bounded_stdin

    def _warn(seconds: float) -> None:
        print(
            f"process gate: no payload within {seconds:g}s — deciding "
            "without it; the caller did not close stdin",
            file=sys.stderr,
        )

    return read_bounded_stdin(stream, deadline=deadline, skip_tty=False, on_timeout=_warn)


# ── CLI dispatch ─────────────────────────────────────────────────────────────


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("artifacts", "pillars"):
        sub.add_parser(name)
    for name in ("session-start", "pre-edit", "stop"):
        hook = sub.add_parser(name)
        hook.add_argument(
            "--ide",
            default=None,
            choices=(*gi.IDES, gi.NEUTRAL),
            help="which IDE is asking (default: $AGENTSMITH_IDE, then claude)",
        )
    sweep_cmd = sub.add_parser("sweep")
    sweep_cmd.add_argument(
        "--report",
        action="store_true",
        help="report and re-arm, but do not refuse (pre-commit; commit-msg decides)",
    )
    sweep_cmd.add_argument(
        "--decision", action="store_true", help="answer gate contract 3's `push`: one decision on stdout"
    )
    trailers_cmd = sub.add_parser(
        "agent-trailers", help="after the gate allowed a commit: add Agent and Agent-Tokens trailers"
    )
    trailers_cmd.add_argument("--amend", action="store_true", help="the commit replaces HEAD (git commit --amend)")
    trailers_cmd.add_argument("message_file")
    msg = sub.add_parser("commit-msg")
    msg.add_argument("--amend", action="store_true", help="the commit replaces HEAD (git commit --amend)")
    msg.add_argument(
        "--decision",
        action="store_true",
        help="answer gate contract 3's `commit`: the event on stdin, one decision on stdout",
    )
    msg.add_argument("message_file", nargs="?")
    ci = sub.add_parser("ci")
    ci.add_argument("--base", default="")
    ci.add_argument("--head", default="HEAD")
    ci.add_argument(
        "--json",
        dest="json_path",
        default=None,
        help="also write what was decided about each commit to this file (the portal's Dev ingest)",
    )
    ci.add_argument(
        "--decision",
        action="store_true",
        help="answer as gate contract 2: one decision on stdout, the record sent from here",
    )
    return parser


def _run_hook(args: argparse.Namespace) -> int:
    try:
        _IDE["value"] = gi.resolve(args.ide, os.environ)
    except ValueError as exc:
        print(f"process gate: {exc}", file=sys.stderr)
        return 1
    raw = "" if sys.stdin.isatty() else _payload_text(sys.stdin)
    handler = {"session-start": cmd_session_start, "pre-edit": cmd_pre_edit, "stop": cmd_stop}[args.command]
    try:
        payload = json.loads(raw) if raw.strip() else {}
        return _traced(args.command, repo_root(payload.get("cwd")), lambda: handler(payload))
    except Exception as exc:  # a hook must answer, whatever broke
        if args.command != "pre-edit":
            print(f"process gate {args.command} could not run: {exc!r}", file=sys.stderr)
            return 0
        # Fail CLOSED. Claude Code treats a crashed PreToolUse hook as a
        # non-blocking error and lets the edit through — so a gate that
        # cannot evaluate would silently stop gating.
        _deny(
            f"process gate could not evaluate this edit ({exc!r}) — "
            "fix process_gate.py or its input before editing gated paths"
        )
        return 0


def _run_commit_msg(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    if args.decision:
        raw = "" if sys.stdin.isatty() else _payload_text(sys.stdin)
        try:
            event = gm.GateEventV3.model_validate_json(raw or "{}")
            if event.kind != "commit":
                raise ValueError(f"kind is {event.kind!r}, and `commit` asks about a commit")
        except ValueError as exc:  # pydantic's ValidationError is a ValueError
            print(
                gm.DecisionV2(
                    decision="deny",
                    text=f"not a commit event (contract/gate/v3/event.schema.json): {exc}",
                ).model_dump_json()
            )
            return 0
        return _traced("commit-msg", repo_root(), lambda: cmd_commit_decision(event, _record))
    if not args.message_file:
        parser.error("commit-msg needs the message file (or --decision with the event on stdin)")
    return _traced(
        "commit-msg", repo_root(), lambda: cmd_commit_msg(args.message_file, amend=args.amend, record_fn=_record)
    )


def _run_ci(args: argparse.Namespace) -> int:
    if args.decision:
        raw = "" if sys.stdin.isatty() else _payload_text(sys.stdin)
        base, head = args.base, args.head
        if raw.strip():
            try:
                event = gm.GateEventV2.model_validate_json(raw)
                if event.kind != "range":
                    raise ValueError(f"kind is {event.kind!r}, and `ci` asks about a range")
            except ValueError as exc:  # pydantic's ValidationError is a ValueError
                print(
                    gm.DecisionV2(
                        decision="deny",
                        text=f"not a range event (contract/gate/v2/event.schema.json): {exc}",
                    ).model_dump_json()
                )
                return 0
            base, head = event.base or "", event.head or "HEAD"
        return _traced("ci", repo_root(), lambda: cmd_ci_decision(base, head))
    return _traced("ci", repo_root(), lambda: cmd_ci(args.base, args.head, args.json_path))


def _dispatch(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    simple = {"artifacts": cmd_artifacts, "pillars": cmd_pillars}
    if args.command in simple:
        return _traced(args.command, repo_root(), simple[args.command])
    if args.command in ("session-start", "pre-edit", "stop"):
        return _run_hook(args)
    if args.command == "sweep":
        run = cmd_push_decision if args.decision else (lambda: cmd_sweep(args.report))
        return _traced("sweep", repo_root(), run)
    if args.command == "agent-trailers":
        import agent_tokens as at

        return at.main(["trailers", *(["--amend"] if args.amend else []), args.message_file])
    return _run_commit_msg(parser, args) if args.command == "commit-msg" else _run_ci(args)


def main(argv: Optional[List[str]] = None) -> int:
    if UNUSABLE:
        print(
            f"process gate cannot run here: {UNUSABLE}. It needs the framework environment "
            "(Python 3.11+ with pydantic and opentelemetry) — run AgentSmith's install-ai-stack.sh, "
            "or point AGENTSMITH_PYTHON at an interpreter that has them.",
            file=sys.stderr,
        )
        return EXIT_UNUSABLE
    parser = _build_parser()
    return _dispatch(parser, parser.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
