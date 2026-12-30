"""
scripts/gate_change.py — policy/declaration transitions, per-change and
per-commit checking, guardrails, and MCP pin checks (split from
scripts/process_gate.py).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import gate_artifacts as ga
import gate_config as gc
import gate_history as gh
import gate_models as gm
import gate_pillars as gp
import gate_records as gr

Failures = List[Tuple[str, str, List[str]]]


def _declaration_change(
    files: List[str], message: str, read: gc.Reader, previous: Optional[gc.Reader]
) -> Tuple[List[str], Optional[Dict[str, Any]]]:
    """The verdict on this commit's change to the compliance declaration, and its summary
    for the audit log; ([], None) when the commit does not touch it."""
    if gp.DECLARATION_FILE not in files:
        return [], None
    approvals, _errors = gr.load_approvals(read)
    old = previous(gp.DECLARATION_FILE) if previous is not None else None
    return gp.declaration_transition(old, read(gp.DECLARATION_FILE), approvals, message)


def policy_transitions(old: Optional[gc.Config], new: gc.Config, approvals: List["gm.Approval"]) -> List[str]:
    """What going from one config to another does to the pillar policy and the compliance
    profile. One implementation for a commit (`check_change`) and for a range's two ends
    (`range_transitions`)."""
    inherited = old.pillar_policy if old is not None and old.pillars_declared else None
    return [
        *gp.transition_problems(inherited, new.pillar_policy, approvals),
        *gp.compliance_transition_problems(
            old.compliance if old is not None else None, new.compliance, approvals
        ),
    ]


def range_transitions(before: gc.Reader, after: gc.Reader, messages: str) -> List[str]:
    """The before-and-after rules on a range's two ends, whatever commits lie between.

    CI judged a range one commit at a time and skipped merges, so a weakening made in a merge
    commit or a conflict's resolution passed it while the hook refused it (the 4.1.0 review's
    fourth pass, P4-R4). The two ends cannot be shaped around. The approval route is the hook's:
    an approval recorded at the end, cited by a message in the range (`messages`, merges
    included) or by the config entry."""
    approvals = gr.load_approvals(after)[0]
    errors: List[str] = []
    old_declaration, new_declaration = before(gp.DECLARATION_FILE), after(gp.DECLARATION_FILE)
    if old_declaration != new_declaration:
        errors.extend(gp.declaration_transition(old_declaration, new_declaration, approvals, messages)[0])
    new_config = gc.parse_config(after(gc.CONFIG))[0]
    if new_config is not None:
        errors.extend(policy_transitions(gc.parse_config(before(gc.CONFIG))[0], new_config, approvals))
    return errors


def _match_na(name: str, value: str, gated_lines: int, errors: List[str], notes: List[str]) -> bool:
    match = re.match(r"^n/?a\s*[:—-]\s*(\S.*)$", value, re.I)
    if not match:
        return False
    if gated_lines <= gc.SMALL_CHANGE_LINES:
        notes.append(f"{name}: n/a ({match.group(1)}) — {gated_lines} gated line(s)")
    else:
        errors.append(
            f"{name}: n/a is allowed only for changes of at most {gc.SMALL_CHANGE_LINES} gated lines; "
            f"this one changes {gated_lines}"
        )
    return True


def _check_design_trailer(
    message: str,
    gated: List[str],
    gated_lines: int,
    read: gc.Reader,
    config: gc.Config,
    registry: "gm.Registry",
    approvals: List["gm.Approval"],
    known_slugs: set,
    evidence: Optional["gp.Resolver"],
    errors: List[str],
    notes: List[str],
) -> str:
    single = config.records_mode == "single"
    design_wanted = f"{gc.DESIGN_ARTIFACT}#<slug>" if single else f"{gc.DESIGNS_DIR}/<slug>.md"
    design_value = gr.design_trailer(message, read)
    if design_value is None:
        errors.append(
            f"missing 'Design: {design_wanted}' trailer (gated paths: {', '.join(gated[:5])}"
            f"{' …' if len(gated) > 5 else ''})"
        )
        return ""
    if design_value != gr.trailer(message, "Design"):
        notes.append(f"Design: read as {design_value}, the design {gc.SCAFFOLD_MANIFEST} names for a sync here")
    if _match_na("Design", design_value, gated_lines, errors, notes):
        return ""
    path, _file, text, problem = gr.record_text("Design", design_value, read, single)
    if problem:
        errors.append(f"Design: {problem}")
        return ""
    policy = config.pillar_policy
    levers_shown = config.display(config.levers_doc)
    design_errors = gr.check_design(
        text,
        known_slugs,
        levers_shown,
        registry,
        approvals,
        path,
        config.registry_declared,
        evidence if policy.mode == "enforce" else None,
        invariants=config.invariants_mode,
    )
    errors.extend(f"Design: {path} {e}" for e in design_errors)
    design_body = gr.front_matter(text)[1]
    notes.extend(f"Design: {path} {n}" for n in gr.invariants_notes(design_body, config.invariants_mode))
    if policy.mode == "report" and evidence is not None:
        notes.extend(
            f"pillars (report): Design: {path} {e}" for e in gr.evidence_problems(design_body, evidence)
        )
    scope = gr.design_scope(text)
    uncovered = [f for f in gated if not gc._any(f, scope)]
    if scope and uncovered:
        errors.append(f"Design: {path} scope does not cover {', '.join(uncovered)}")
    return design_body


def _check_review_trailer(
    message: str,
    files: List[str],
    gated: List[str],
    gated_lines: int,
    read: gc.Reader,
    config: gc.Config,
    registry: "gm.Registry",
    arming: bool,
    errors: List[str],
    notes: List[str],
    digest: Optional[str] = None,
    design_body: Optional[str] = None,
) -> None:
    single = config.records_mode == "single"
    # A1's `Ran on:` rules, where this commit's config has `verified_tree` on (gm.check_gated_signoff).
    strict = config.verified_tree_mode != "off"
    no_invariants = gm.states_no_invariant(gr._section(design_body, "Invariants")) if design_body else None
    review_wanted = f"{gc.REVIEW_ARTIFACT}#<slug>" if single else f"{gc.REVIEWS_DIR}/<slug>.md"
    review_value = gr.trailer(message, "Review")
    if review_value is None:
        errors.append(f"missing 'Review: {review_wanted}' trailer")
    elif gr._SCAFFOLD_REVIEW.match(review_value):
        problems = gr.scaffold_problems(gated, read, arming)
        if problems:
            errors.extend(f"Review: n/a: generated scaffold — {p}" for p in problems)
        else:
            notes.append(gr.vouched_note("generated scaffold", gated, read))
    elif gr._SYNC_REVIEW.match(review_value):
        problems = gr.manifest_problems(gated, read)
        if problems:
            errors.extend(f"Review: n/a: framework sync — {p}" for p in problems)
        else:
            notes.append(gr.vouched_note("framework sync", gated, read))
    elif not _match_na("Review", review_value, gated_lines, errors, notes):
        path, file_path, text, problem = gr.record_text("Review", review_value, read, single)
        if problem:
            errors.append(f"Review: {problem}")
            return
        errors.extend(
            f"Review: {path} {e}"
            for e in gr.check_review(
                text, registry, config.registry_declared, read=read, invariants=config.invariants_mode,
                digest=digest, strict=strict, no_invariants=no_invariants,
            )
        )
        if config.registry_declared:
            notes.extend(
                f"Review: {path} {n}"
                for n in gr.signoff_notes(text, registry, read, config.invariants_mode, digest, strict, no_invariants)
            )
        if config.kg_mode in ("report", "enforce"):
            scope = [f"Review: {path} {e}" for e in gr.kg_problems(files, text, read)]
            target = errors if config.kg_mode == "enforce" else notes
            target.extend(
                scope if config.kg_mode == "enforce" else [f"knowledge graph (report): {s}" for s in scope]
            )
        if file_path not in files:
            errors.append(
                f"Review: {file_path} is not changed in this commit — a review older than the change "
                "cannot vouch for it; record the pass that covers this change"
            )


def check_change(
    files: List[str],
    gated_lines: int,
    message: str,
    read: gc.Reader,
    config: gc.Config,
    added: Optional[List[Tuple[str, str]]] = None,
    previous: Optional[gc.Reader] = None,
    evidence: Optional["gp.Resolver"] = None,
    arming: bool = False,
    digest: Optional[str] = None,
) -> Tuple[List[str], List[str]]:
    """One commit's worth of files against its message. -> (errors, notes).

    `digest` — the commit's `ci_tree.gated_digest`, which its review's `Ran on:` must name
    where its config has `verified_tree` on; None skips that comparison (the stop route).

    `arming` — this commit's parent carries no gate config: a root commit or an
    adoption, the only commit that may claim to be the untouched scaffold
    `tenant init` or `tenant adopt` wrote (`scaffold_problems`)."""
    # The cross-reference rule is about documents, which are mostly ungated, so
    # it runs before the gated-paths shortcut below.
    xref: List[str] = []
    if config.artifacts_mode in ("report", "enforce") and added:
        registry, _ = config.load_registry(read)
        xref = ga.cross_reference_problems(added, read, registry.artifacts if registry else None)
    # The compliance declaration only strengthens unless the owner approved, whether or
    # not a config gates it, in every mode (P2-R12).
    declaration = _declaration_change(files, message, read, previous)
    gated = sorted(f for f in files if config.is_gated(f))
    if not gated:
        if config.artifacts_mode == "enforce":
            return [*declaration[0], *xref], []
        return declaration[0], [f"artifacts (report): {problem}" for problem in xref]
    errors: List[str] = [*declaration[0], *(xref if config.artifacts_mode == "enforce" else [])]
    notes: List[str] = (
        [] if config.artifacts_mode == "enforce" else [f"artifacts (report): {problem}" for problem in xref]
    )
    known_slugs = gc.lever_slugs(config.doc_text(config.levers_doc, read) or "")
    registry, registry_errors = config.load_registry(read)
    if registry is None:
        return registry_errors, []
    approvals, approval_errors = gr.load_approvals(read)
    errors.extend(approval_errors)

    # What this commit does to the policy it inherited. The ratchet runs in
    # every mode: it guards the policy itself, which `report` does not exempt
    # anyone from.
    policy = config.pillar_policy
    previous_config = gc.parse_config(previous(gc.CONFIG))[0] if previous is not None else None
    errors.extend(policy_transitions(previous_config, config, approvals))

    design_body = _check_design_trailer(
        message, gated, gated_lines, read, config, registry, approvals, known_slugs, evidence, errors, notes
    )
    # The pillars this repo is held to in the code. After the design, because
    # `P2-dependencies` reads the '## Dependencies' section that design carries.
    if policy.mode in ("report", "enforce"):
        mechanical = gp.mechanical_problems(
            gated, read, registry, policy, previous, gr._section(design_body, "Dependencies") or ""
        )
        if policy.mode == "enforce":
            errors.extend(mechanical)
        else:
            notes.extend(f"pillars (report): {problem}" for problem in mechanical)

    _check_review_trailer(message, files, gated, gated_lines, read, config, registry, arming, errors, notes,
                          digest, design_body)
    return errors, notes


def _mcp_problems(root: Path, read: gc.Reader) -> List[str]:
    """MCP server pin/drift check for every tenant (Gap 3, Phase A A5).

    Loads the co-located `agentsmith/mcp_pin.py` through `_shared.load_module_from_path`
    so a live checkout is never shadowed by an older `agentsmith` wheel in the hook venv."""
    local = Path(__file__).resolve().parent.parent / "agentsmith" / "mcp_pin.py"
    if local.is_file():
        from _shared import load_module_from_path

        mod = load_module_from_path("_agentsmith_mcp_pin_local", local)
        return list(mod.static_problems(root, read=read))
    from agentsmith import mcp_pin

    return mcp_pin.static_problems(root, read=read)


def _guardrail_errors(root: Path, files: List[str], read: gc.Reader, message: str) -> List[str]:
    """What the machine-wide pre-commit and commit-msg hooks guarded, over the
    staged files the tenant wrote (.agent-rfc/designs/vendoring-retired.md)."""
    import gate_guardrails as gg
    from vouched_files import vouched

    rfcs = [
        f
        for f in gc.git("ls-files", "--", ".agent-rfc/*.md", cwd=root, check=False).splitlines()
        if f.count("/") == 1
    ]
    return gg.check(files, read, message, vouched(root, files), gg.org_policy_present(), rfcs)


def _log_declaration_change(root: Path, problems: List[str], summary: Optional[Dict[str, Any]]) -> None:
    """Every commit that changes the compliance declaration is an entry in the audit log
    (`.agent-history.log`): the owner's decision of 2026-11-13 on P2-R12. A refused
    weakening stays unresolved, so the next session start surfaces it."""
    if summary is None:
        return
    fields = ", ".join(summary["changed"]) or "nothing"
    if problems:
        gh.record_event(
            root,
            "compliance_declaration_weakening_refused",
            f"{gp.DECLARATION_FILE}: {'; '.join(summary['weakened']) or problems[0]} "
            "(no recorded approval cited)",
            level="MAJOR",
            resolved=False,
        )
    elif summary["weakened"]:
        gh.record_event(
            root,
            "compliance_declaration_weakened",
            f"{gp.DECLARATION_FILE}: {'; '.join(summary['weakened'])}; approved by {summary['approval']}",
            level="MAJOR",
            resolved=True,
        )
    else:
        gh.record_event(root, "compliance_declaration_changed", f"{gp.DECLARATION_FILE}: {fields}")


# ── Checking commits ─────────────────────────────────────────────────────────


def _digest(root: Path, config: gc.Config, treeish: Optional[str]) -> Optional[str]:
    """The gated files' digest a review's `Ran on:` names (`ci_tree.gated_digest`) — computed only
    where the commit's config asks for it (`verified_tree` on), since it costs a listing of the tree."""
    if config.verified_tree_mode == "off" or config.invariants_mode == "off":
        return None
    import ci_tree

    return ci_tree.gated_digest(root, config.is_gated, treeish)



def check_commits(
    root: Path, commits: List[str], records: Optional[List[Dict[str, object]]] = None
) -> Tuple[Failures, List[Tuple[str, str, str]], List[Tuple[str, str]], set, int]:
    """Every commit against the config and records it carries.

    One implementation for `ci` (a pushed range) and `sweep` (whatever reached
    this machine without passing the commit gate): two would answer the same
    question differently, and the sweep exists precisely to catch what the other
    layers missed.
    -> (failures, escapes, unadopted, files seen, commits touching gated paths)

    `records`, when given, receives one record per commit carrying the verdict
    reached here — the list `ci --json` writes.
    """
    failures: Failures = []
    escapes: List[Tuple[str, str, str]] = []
    unadopted: List[Tuple[str, str]] = []
    range_files: set = set()
    gated_commits = 0
    for commit in commits:
        listed = gc.git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", commit, cwd=root)
        files = [f for f in listed.splitlines() if f]
        range_files.update(files)
        message = gc.git("log", "-1", "--format=%B", commit, cwd=root)
        subject = message.splitlines()[0] if message else ""
        read = gc._reader_at(root, commit)
        # Each commit is judged by the config it carries: a commit from before
        # adoption is listed, not failed.
        config, problems = gc.parse_config(read(gc.CONFIG))
        # What the record needs besides the verdict; None when not collecting.
        about = (root, commit, message, config if not problems else None, read) if records is not None else None

        if problems:
            failures.append((commit, subject, problems))
            gr._record_commit(records, about, "failed", problems, [], gated=False)
            continue
        if config is None:
            unadopted.append((commit, subject))
            gr._record_commit(records, about, "before_adoption", [], [], gated=False, adopted=False)
            continue
        gated = any(config.is_gated(f) for f in files)
        # What the commit gate measures a commit against, for every commit: its parent.
        # CI used to skip some ungated commits and judge the rest without the parent, so
        # a rule the hook applies to every commit (the declaration ratchet) never ran here
        # (the 4.1.0 review's third pass, P3-R3). Every commit now takes the hook's route.
        # Merges are not in this list; `ci_verdict` judges the range's two ends for them (P4-R4).
        parent = gc.git("rev-parse", "--verify", "-q", f"{commit}^", cwd=root, check=False).strip()
        previous = gc._reader_at(root, parent) if parent else None
        added = gc._added_lines(gc.git("show", "--format=", "-U0", "--root", commit, cwd=root, check=False))
        if not gated:
            errors, notes = check_change(files, 0, message, read, config, added, previous)
            if errors:
                failures.append((commit, subject, errors))
            escapes.extend((commit, subject, n) for n in notes)
            gr._record_commit(records, about, gr._verdict(errors, notes, checked=False), errors, notes, gated=False)
            continue
        gated_commits += 1
        lines = gc._gated_lines(
            gc.git("diff-tree", "--no-commit-id", "--numstat", "-r", "--root", commit, cwd=root), config
        )
        evidence = gp.evidence_resolver(root, commit) if config.pillar_policy.mode != "off" else None
        errors, notes = check_change(
            files,
            lines,
            message,
            read,
            config,
            added,
            previous,
            evidence,
            arming=previous is None or previous(gc.CONFIG) is None,
            digest=_digest(root, config, commit),
        )
        if errors:
            failures.append((commit, subject, errors))
        escapes.extend((commit, subject, n) for n in notes)
        gr._record_commit(records, about, gr._verdict(errors, notes, checked=True), errors, notes, gated=True)

    return failures, escapes, unadopted, range_files, gated_commits
