"""
scripts/gate_records.py — design and review record parsing, validation,
trailers, KG scope checking, scaffold/sync manifests, dev-record summaries,
and active design discovery (split from scripts/process_gate.py).
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import gate_artifacts as ga
import gate_config as gc
import gate_kg as lkg
import gate_models as gm
import gate_pillars as gp

# ── Records ──────────────────────────────────────────────────────────────────


def front_matter(text: str) -> Tuple[Dict[str, object], str]:
    """The small YAML subset the records use: `key: value` and `key:` + `  - item`."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    meta: Dict[str, object] = {}
    key = None
    for line in text[4:end].splitlines():
        item = re.match(r"^\s+-\s+(.+?)\s*$", line)
        if item and key is not None:
            value = meta.setdefault(key, [])
            if isinstance(value, list):
                value.append(item.group(1))
            continue
        pair = re.match(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*$", line)
        if pair:
            key = pair.group(1)
            meta[key] = pair.group(2) if pair.group(2) else []
    return meta, text[end + 4:]


def _section(body: str, heading: str) -> Optional[str]:
    match = re.search(rf"^## {re.escape(heading)}\b.*?$(.*?)(?=^## |\Z)", body, re.M | re.S)
    return match.group(1) if match else None


def evidence_problems(body: str, evidence: "gp.Resolver") -> List[str]:
    """The one place the '## Pillars' section is handed to the evidence rule:
    `enforce` reads it as errors and `report` as notes, and they must be reading
    the same thing (`one-verdict`)."""
    return gm.check_evidence(_section(body, "Pillars") or "", evidence)


def invariants_findings(body: str) -> Tuple[List[str], List[str]]:
    """-> (problems, notes) of a design body's '## Invariants' section. The one
    place it is handed to `check_invariants`: `enforce` reads the problems as
    errors and `report` as notes, and they must be reading the same thing
    (`one-verdict`)."""
    return gm.check_invariants(_section(body, "Invariants"))


def invariants_notes(body: str, mode: str) -> List[str]:
    """What a route lists beside its verdict: in `report` every problem, and in
    either mode a `none — <why>` escape, as CI lists `n/a`."""
    if mode not in ("report", "enforce"):
        return []
    problems, notes = invariants_findings(body)
    return [*(f"invariants (report): {p}" for p in problems if mode == "report"), *notes]


def check_design(
    text: str,
    known_slugs: set,
    levers_doc: str,
    registry: "gm.Registry",
    approvals: List["gm.Approval"],
    design_path: str,
    adopted: bool = True,
    evidence: Optional["gp.Resolver"] = None,
    invariants: str = "off",
) -> List[str]:
    """`invariants` is the repository's mode at the commit: in `enforce` the
    '## Invariants' section's problems are errors; callers list them as notes
    in `report` (`invariants_notes`)."""
    errors = []
    meta, body = front_matter(text)
    if not meta:
        return ["has no front matter (--- status: active|done, scope: [globs] ---)"]
    if meta.get("status") not in ("active", "done"):
        errors.append(f"status is {meta.get('status')!r}, expected active or done")
    scope = meta.get("scope")
    if not isinstance(scope, list) or not scope:
        errors.append("scope lists no paths")
    for heading in (registry.records.design_sections if adopted else gc.PRE_REGISTRY_SECTIONS):
        if _section(body, heading) is None:
            errors.append(f"has no '## {heading}' section")
    deviations, deviation_errors = gm.parse_deviations(_section(body, "Deviations") or "")
    if _section(body, "Deviations") is not None:
        errors.extend(deviation_errors)
        errors.extend(gm.check_approvals(deviations, approvals, design_path))
    if _section(body, "Pillars") is not None:
        errors.extend(gm.check_pillars(_section(body, "Pillars") or "", registry, deviations))
        if evidence is not None:
            errors.extend(evidence_problems(body, evidence))
    if invariants == "enforce":
        errors.extend(invariants_findings(body)[0])
    # Backticked names in the section that are real levers. Other backticked
    # names (a file, a flag) are allowed alongside; what is required is that
    # the checklist was worked and at least one lever named.
    cited = set(re.findall(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`", _section(body, "Levers") or ""))
    if not cited & known_slugs:
        errors.append(f"'## Levers' cites no lever from {levers_doc} — work its checklist and name what applied")
    return errors


def design_scope(text: str) -> List[str]:
    scope = front_matter(text)[0].get("scope")
    return list(scope) if isinstance(scope, list) else []


_PASS = re.compile(r"^##\s+Pass\s+(\d+)\s+[—–-]+\s+findings:\s*(\d+)\s*$", re.M)
# Anything that was MEANT to be a pass heading. `_PASS` is strict and anchored, so
# a heading with a suffix — `## Pass 4 — findings: 1 (CI, 2026-09-24)` — matches
# nothing and simply disappears; the numbering check then reports the hole it left
# as a gap. Three reviews in one session were refused that way, each sending the
# author to the numbers rather than to the syntax. This finds the intent so the
# two can be told apart (`ambiguous-signals`).
_PASS_LOOSE = re.compile(r"^##\s*Pass\b.*$", re.M)


def signoff_additions(text: str, registry: "gm.Registry", read: Optional[gc.Reader],
                      digest: Optional[str] = None, strict: bool = False,
                      no_invariants: Optional[bool] = None) -> List[str]:
    """Groups 8–11, `Oracle:` and `Ran on:` of the last sign-off — the one call
    both `enforce` (errors) and `report` (notes) read. Without a reader no test
    id resolves, so an `Oracle:` id is a problem rather than a pass. `digest`,
    `strict` and `no_invariants`: A1's `Ran on:` rules (gm.check_gated_signoff)."""
    return gm.check_gated_signoff(text, registry, read or (lambda _path: None), digest, strict, no_invariants)


def check_review(
    text: str,
    registry: "gm.Registry",
    adopted: bool = True,
    *,
    read: Optional[gc.Reader] = None,
    invariants: str = "off",
    digest: Optional[str] = None,
    strict: bool = False,
    no_invariants: Optional[bool] = None,
) -> List[str]:
    """`read` reads the commit, for the `Oracle:` ids; `invariants` is the
    repository's mode: in `enforce` the sign-off additions are errors. `digest`
    is the commit's `gated_digest` (None skips the comparison, never the parse),
    `strict` whether its config has `verified_tree` on, `no_invariants` whether
    its design says `none — <why>` (None: not known)."""
    passes = [(int(n), int(k)) for n, k in _PASS.findall(text)]
    unparsed = [line for line in _PASS_LOOSE.findall(text) if not _PASS.match(line)]
    if unparsed:
        # Named before anything else: every check below reads a pass list this
        # heading is missing from, so their answers would describe a document the
        # author did not write.
        return [
            f"this heading did not parse as a pass — it must be exactly "
            f"'## Pass N — findings: K', with nothing after the count: {line.strip()!r}"
            for line in unparsed
        ]
    if not passes:
        return ["records no passes ('## Pass N — findings: K')"]
    errors = []
    numbers = [n for n, _ in passes]
    if numbers != list(range(1, len(numbers) + 1)):
        errors.append(f"passes are numbered {numbers}, expected 1..{len(numbers)} in order")
    if passes[-1][1] != 0:
        errors.append(
            f"last pass (Pass {passes[-1][0]}) reports {passes[-1][1]} finding(s) — fix them and run another pass"
        )
    elif adopted:
        # Clean passes are half of done; the sign-off states per group what was
        # checked, what did not apply and what is a declared gap.
        errors.extend(gm.check_signoff(text, registry))
        if invariants == "enforce":
            errors.extend(signoff_additions(text, registry, read, digest, strict, no_invariants))
    return errors


def signoff_notes(text: str, registry: "gm.Registry", read: Optional[gc.Reader], mode: str,
                  digest: Optional[str] = None, strict: bool = False,
                  no_invariants: Optional[bool] = None) -> List[str]:
    """In `report`, what `enforce` would refuse in the last sign-off, as notes."""
    if mode != "report":
        return []
    return [f"invariants (report): {p}"
            for p in signoff_additions(text, registry, read, digest, strict, no_invariants)]


def kg_query(text: str) -> Optional[str]:
    """The `KG query:` a review states: the newest one at or after its last
    sign-off heading, where each commit writes it (in the sign-off, or in the
    pass it appends below), or anywhere in a record that has no sign-off yet.
    One reading for the gate and the dev record, so the two report the same
    hash."""
    tail = gm._from_last_signoff(text)
    found = gc._KG_QUERY.findall(text if tail is None else tail)
    return found[-1] if found else None


def load_approvals(read: gc.Reader) -> Tuple[List["gm.Approval"], List[str]]:
    return gm.parse_approvals(read(gm.APPROVALS_FILE))


# ── Trailers ─────────────────────────────────────────────────────────────────


def trailer(message: str, name: str) -> Optional[str]:
    found = re.findall(rf"^{name}:[ \t]*(.*?)[ \t]*$", message, re.M | re.I)
    return found[-1] if found else None


# What `agentsmith-sync.yml` up to 4.1.4 wrote into every sync commit, whatever the tenant is.
_ADOPTION_DESIGN = f"{gc.DESIGNS_DIR}/adoption.md"


def design_trailer(message: str, read: gc.Reader) -> Optional[str]:
    """The commit's `Design:` trailer — for a sync commit that names `adoption.md`,
    the design its own manifest names. A tenant's copy of the sync workflow runs a
    newer `sync` once before it is refreshed, and a tenant `tenant init` made has
    no `adoption.md` (.agent-rfc/designs/sync-keeps-tenant-record.md). This chooses
    which design is checked, never whether one is: the caller resolves and checks
    what comes back like any trailer."""
    value = trailer(message, "Design")
    if value != _ADOPTION_DESIGN or not _SYNC_REVIEW.match(trailer(message, "Review") or ""):
        return value
    try:
        named = json.loads(read(SCAFFOLD_MANIFEST) or "{}").get("design")
    except (ValueError, AttributeError):
        return value
    return named if named and isinstance(named, str) else value


def resolve_record(
    value: str, directory: str, single: bool = False, artifact: str = ""
) -> Tuple[Optional[str], Optional[str]]:
    """-> (path, error). The value arrives from a commit message, so it names
    either a Markdown file directly inside `directory` (legacy) or a slug in
    this repo's record artifact (single). A repo keeps one convention; the
    other is refused by name, so nobody records a change where nothing reads."""
    if single:
        path, slug = ga.split_record_ref(value)
        if path != artifact or not slug:
            return None, f"must name {artifact}#<slug> in this repo, got {value!r}"
        return f"{path}#{slug}", None
    if "#" in value:
        return None, (
            f"must name a file directly under {directory}/, got {value!r} — "
            "this repo keeps a record per change, not sections in one artifact"
        )
    path = value.strip()
    if path.startswith("./"):
        path = path[2:]
    parent, _, name = path.rpartition("/")
    if parent != directory or not name.endswith(".md") or "/" in name or name.startswith("."):
        return None, f"must name a file directly under {directory}/, got {value!r}"
    return path, None


def kg_problems(files: List[str], review_text: str, read: gc.Reader) -> List[str]:
    """The review names the scope it covered, and the scope is recomputed here.

    The line is a hash of the impacted FILE SET — the change plus one hop of
    dependents — so it says which scope was reviewed, not which bytes. A
    missing graph is its own answer: "no graph" and "the scope matches" are
    different facts (`ambiguous-signals`).
    """
    graph_text = read(gc.KG_FIXTURE)
    if graph_text is None:
        return [
            f"{gc.KG_FIXTURE} is not in this commit, so the scope of the review cannot be checked — "
            "build it (`agentsmith gate kg build`) and commit it"
        ]
    try:
        graph = json.loads(graph_text)
    except json.JSONDecodeError as exc:
        return [f"{gc.KG_FIXTURE} is not valid JSON ({exc}) — rebuild it with `agentsmith gate kg build`"]
    # The files the change LEAVES. A deleted path is nothing a reviewer can read,
    # and whether it is listed at all depends on who asked git: `git diff` detects
    # renames and names only the new path, `git diff-tree` does not and names
    # both. Found when a commit that renamed four documents passed the commit gate
    # and failed CI with a different hash for the same change.
    expected = lkg.impact(graph, [f for f in files if read(f) is not None])
    found = kg_query(review_text)
    if not found:
        return [
            "records no 'KG query:' line at or after its last sign-off — run `agentsmith gate kg impact --staged`, "
            f"read what it lists, and put its hash in the sign-off ({expected.query})"
        ]
    if found != expected.query:
        return [
            f"'KG query: {found}' is not the scope of this change ({expected.query}) — "
            f"{len(expected.files)} file(s) are in it, including "
            + ", ".join(expected.files[:3])
            + ("…" if len(expected.files) > 3 else "")
        ]
    return []


# ── The commit that arms the gates ───────────────────────────────────────────
#
# `tenant init` and `tenant adopt` arm the gates, so the commit carrying what
# they wrote needs a design (they write one) and a review. A tool-written review
# would claim a person looked; instead its review is `n/a: generated scaffold`,
# accepted only where it is checkable: on the commit that arms the gates (its
# parent carries no gate config — a root commit, or an adoption), every gated
# file byte-for-byte what the manifest says was written
# (.agent-rfc/designs/tenant-architecture.md, .agent-rfc/designs/tenant-adopt.md).
# The manifest is not signed — rewriting a file AND its hash defeats it,
# deliberately and once — so an accepted scaffold is a note, never silence.

SCAFFOLD_MANIFEST = gc.SCAFFOLD_MANIFEST
_SCAFFOLD_REVIEW = re.compile(r"^n/?a\s*:\s*generated scaffold\s*$", re.I)
# The same hash rule, for the commit that brings a tenant's copies of the
# framework up to date (`agentsmith sync`, .agent-rfc/designs/framework-sync.md).
# It happens whenever a tenant upgrades, so it is not tied to the arming commit;
# what it is tied to is every gated file in the commit being what the manifest
# says the framework wrote. A file the tenant edited is not in the manifest, or
# no longer matches it, and gets the normal rule with its name.
_SYNC_REVIEW = re.compile(r"^n/?a\s*:\s*framework sync(\s+\S+)?\s*$", re.I)


def _manifest_author(read: gc.Reader) -> str:
    """The command the manifest says wrote the scaffold, for the gate's words."""
    try:
        return str(json.loads(read(SCAFFOLD_MANIFEST) or "{}").get("generated_by") or "agentsmith tenant init")
    except (ValueError, AttributeError):
        return "agentsmith tenant init"


def manifest_problems(gated: List[str], read: gc.Reader) -> List[str]:
    """Why the manifest does not vouch for every gated file in this commit —
    empty when it does. The one hash check behind both escapes."""
    text = read(SCAFFOLD_MANIFEST)
    if text is None:
        return [
            f"{SCAFFOLD_MANIFEST} is not in this commit, so nothing vouches for it — "
            "record a review in .agent-rfc/reviews/"
        ]
    try:
        files = json.loads(text).get("files") or {}
    except (ValueError, AttributeError):
        return [f"{SCAFFOLD_MANIFEST} is not a manifest — record a review in .agent-rfc/reviews/"]
    by = _manifest_author(read)
    problems = []
    for path in gated:
        if path == SCAFFOLD_MANIFEST:
            # The check's own input: parsed above, its author named in the note. A
            # file cannot carry its own hash, and a tenant init or adopt wrote does
            # not gate it at all (.agent-rfc/designs/sync-adds-missing-hooks.md).
            continue
        body = read(path)
        if path not in files:
            problems.append(f"{path} is not part of what `{by}` wrote — review it")
        elif body is None or hashlib.sha256(body.encode("utf-8")).hexdigest() != files[path]:
            problems.append(f"{path} is not what `{by}` wrote (its hash differs) — review it")
    return problems


def scaffold_problems(gated: List[str], read: gc.Reader, arming: bool) -> List[str]:
    """Why this commit is not the untouched scaffold — empty when it is.
    `arming`: this commit's parent carries no gate config."""
    if not arming:
        return [
            "is accepted only on the commit that arms the gates — a repository's first commit, or the "
            f"one `tenant adopt` prepared — and this commit's parent already carries {gc.CONFIG}; "
            "record a review in .agent-rfc/reviews/"
        ]
    return manifest_problems(gated, read)


def vouched_note(label: str, gated: List[str], read: gc.Reader) -> str:
    """The sentence both hash-verified escapes end on. One place, so the scaffold
    and the sync escape can never describe the same check in two different ways."""
    checked = [path for path in gated if path != SCAFFOLD_MANIFEST]  # the manifest is not checked against itself
    return (
        f"Review: n/a: {label} — {len(checked)} gated file(s) match "
        f"{SCAFFOLD_MANIFEST}, as `{_manifest_author(read)}` wrote them"
    )


def record_text(
    kind: str, value: str, read: gc.Reader, single: bool
) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """The text a `Design:` or `Review:` trailer points at, in this commit.
    -> (record path, file path, text, problem). One resolution for the gate's
    verdict and for the record `ci --json` writes, so the two cannot disagree
    about which document a commit named."""
    design = kind == "Design"
    path, err = resolve_record(
        value,
        gc.DESIGNS_DIR if design else gc.REVIEWS_DIR,
        single,
        gc.DESIGN_ARTIFACT if design else gc.REVIEW_ARTIFACT,
    )
    file_path, slug = ga.split_record_ref(path or "")
    if err:
        return path, file_path, None, err
    document = read(file_path) if file_path else None
    if document is None:
        return path, file_path, None, f"{file_path} does not exist in this commit"
    if not single:
        return path, file_path, document, None
    text = ga.design_section(document, slug or "") if design else ga.review_entries(document, slug or "")
    if text is None:
        return path, file_path, None, (
            f"{file_path} has no '## {gc.ACTIVE_CHANGE}{slug}' section in this commit"
            if design
            else f"{file_path} records no passes for {slug} in this commit"
        )
    return path, file_path, text, None


def active_designs(root: Path, config: gc.Config) -> List[Tuple[str, str, List[str]]]:
    """-> [(relpath, text, errors)] for designs with status: active. A registry
    or approvals file that cannot be read makes every design incomplete."""
    read = gc._worktree_reader(root)
    slugs = gc.lever_slugs(config.doc_text(config.levers_doc, read) or "")
    registry, shared_errors = config.load_registry(read)
    approvals, approval_errors = load_approvals(read)
    shared_errors = shared_errors + approval_errors

    def checked(rel: str, text: str) -> Tuple[str, str, List[str]]:
        errors = list(shared_errors)
        if registry is not None:
            errors += check_design(
                text,
                slugs,
                config.display(config.levers_doc),
                registry,
                approvals,
                rel,
                config.registry_declared,
                invariants=config.invariants_mode,
            )
        return rel, text, errors

    found = []
    if config.records_mode == "single":
        document = read(gc.DESIGN_ARTIFACT) or ""
        for slug in ga._slug_sections(document, gc.ACTIVE_CHANGE):
            text = ga.design_section(document, slug) or ""
            if front_matter(text)[0].get("status") == "active":
                found.append(checked(f"{gc.DESIGN_ARTIFACT}#{slug}", text))
        return found
    for path in sorted((root / gc.DESIGNS_DIR).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if front_matter(text)[0].get("status") == "active":
            found.append(checked(f"{gc.DESIGNS_DIR}/{path.name}", text))
    return found


def repairs_claimed(root: Path, commit: str) -> List[str]:
    """Full shas this commit says it repairs, as resolved by git. A trailer
    naming something git does not have repairs nothing — otherwise any commit
    could clear any finding by claiming it."""
    message = gc.git("log", "-1", "--format=%B", commit, cwd=root, check=False)
    claimed: List[str] = []
    for line in gc._REPAIRS.findall(message):
        for token in re.split(r"[\s,]+", line):
            if not token:
                continue
            resolved = gc.git("rev-parse", "--verify", "--quiet", f"{token}^{{commit}}", cwd=root, check=False).strip()
            if resolved:
                claimed.append(resolved)
    return claimed


# ── The record `ci --json` writes (portal phase 1) ───────────────────────────
#
# What the gate decided about each commit, for the portal's Dev workspace. It is
# written by the run that decided, from the same parse, so the portal is told a
# verdict and never re-derives one (.agent-rfc/designs/portal-phase1.md).

DEV_RECORD_SCHEMA = 1
# Every verdict a record can carry — the record contract's catalogue
# (contract/record/v1/, generated from gate_models). The portal refuses any
# other, and its tests hold it to the published schema.
DEV_VERDICTS = gm.RECORD_VERDICTS


def record_problem(document: Dict[str, object]) -> Optional[str]:
    """Why `document` would not satisfy contract/record/v1, or None. Checked
    part by part, as it is sent: the 500-commit limit is per request
    (.agent-rfc/designs/record-contract.md)."""
    import send_dev_record

    for number, part in enumerate(send_dev_record._parts(document), start=1):
        try:
            gm.DevRecord.model_validate(part)
        except ValueError as exc:  # pydantic's ValidationError is a ValueError
            return f"part {number}: {exc}"
    return None


def design_summary(text: str, registry: Optional["gm.Registry"] = None) -> Dict[str, object]:
    """Title, status, scope, each pillar's kind, and each deviation by id,
    text hash and approval — what the Dev workspace shows of a design."""
    meta, body = front_matter(text)
    title = next((line[2:].strip() for line in body.splitlines() if line.startswith("# ")), None)
    pillars = gm.pillar_kinds(_section(body, "Pillars") or "")
    deviations, _ = gm.parse_deviations(_section(body, "Deviations") or "none")
    scope = meta.get("scope")
    return {
        "title": title,
        "status": meta.get("status"),
        "scope": [str(g) for g in scope] if isinstance(scope, list) else [],
        "pillars": pillars,
        "deviations": [
            {
                "id": d.id,
                "text_sha256": hashlib.sha256(d.text.encode("utf-8")).hexdigest(),
                "approval_id": d.approval_id,
            }
            for d in deviations
        ],
    }


def review_summary(
    text: str,
    registry: Optional["gm.Registry"] = None,
    read: Optional[gc.Reader] = None,
    invariants: str = "off",
) -> Dict[str, object]:
    """Each pass's findings, whether the sign-off is complete, the KG query.
    `signed_off` is None when there is no registry to judge the sign-off by;
    where `invariants` is `enforce` it needs the additions too, as the gate does."""
    signed_off: Optional[bool] = None
    if registry is not None:
        problems = gm.check_signoff(text, registry)
        if invariants == "enforce":
            problems += signoff_additions(text, registry, read)
        signed_off = not problems
    return {
        "passes": [{"n": int(n), "findings": int(k)} for n, k in _PASS.findall(text)],
        "signed_off": signed_off,
        "kg_query": kg_query(text),
    }


def describe_records(
    message: str, read: gc.Reader, config: gc.Config
) -> Tuple[Optional[Dict[str, object]], Optional[Dict[str, object]]]:
    """-> (design, review) as the commit names them. None when it names none;
    `resolved: false` with the reason when the name leads nowhere — a record
    that vanished would read as a commit that never named one."""
    registry, _ = config.load_registry(read)
    single = config.records_mode == "single"
    described: List[Optional[Dict[str, object]]] = []
    for kind in ("Design", "Review"):
        value = design_trailer(message, read) if kind == "Design" else trailer(message, kind)
        if value is None:
            described.append(None)
            continue
        if re.match(r"^n/?a\b", value, re.I):
            described.append({"ref": value, "path": None, "resolved": False, "reason": "n/a"})
            continue
        path, _file, text, problem = record_text(kind, value, read, single)
        if problem or text is None:
            described.append({"ref": value, "path": path, "resolved": False, "reason": problem})
            continue
        summary = (
            review_summary(text, registry, read, config.invariants_mode)
            if kind == "Review"
            else design_summary(text, registry)
        )
        described.append({"ref": value, "path": path, "resolved": True, **summary})
    return described[0], described[1]


def _commit_record(
    root: Path,
    commit: str,
    message: str,
    verdict: str,
    errors: List[str],
    notes: List[str],
    gated: bool,
    adopted: bool,
    config: Optional[gc.Config],
    read: gc.Reader,
) -> Dict[str, object]:
    meta = gc.git("log", "-1", "--format=%P%n%an%n%ae%n%cI", commit, cwd=root).split("\n")
    parents = meta[0].split() if meta and meta[0] else []
    design, review = describe_records(message, read, config) if config is not None else (None, None)
    return {
        "commit": commit,
        "parent": parents[0] if parents else None,
        "subject": message.splitlines()[0] if message else "",
        "author_name": meta[1] if len(meta) > 1 else "",
        "author_email": meta[2] if len(meta) > 2 else "",
        "committed_at": meta[3] if len(meta) > 3 else "",
        "adopted": adopted,
        "gated": gated,
        "verdict": verdict,
        "errors": errors,
        "notes": notes,
        "repairs": repairs_claimed(root, commit),
        "design": design,
        "review": review,
    }


def designs_at(root: Path, rev: str, config: gc.Config) -> List[Dict[str, object]]:
    """Every design document as it stands at `rev`, summarised like a commit's.

    A design is usually closed by a records commit that does not cite it, so
    the last commit that DID cite it still says `active`. Status, and which
    deviations are approved, are read from here — the head — not from the
    history of citations."""
    read = gc._reader_at(root, rev)
    found: List[Dict[str, object]] = []
    if config.records_mode == "single":
        document = read(gc.DESIGN_ARTIFACT) or ""
        for slug in ga._slug_sections(document, gc.ACTIVE_CHANGE):
            text = ga.design_section(document, slug)
            if text is not None:
                found.append({"path": f"{gc.DESIGN_ARTIFACT}#{slug}", **design_summary(text)})
        return found
    listed = gc.git("ls-tree", "-r", "--name-only", rev, "--", f"{gc.DESIGNS_DIR}/", cwd=root, check=False)
    for path in sorted(p for p in listed.splitlines() if p.endswith(".md")):
        text = read(path)
        if text is not None:
            found.append({"path": path, **design_summary(text)})
    return found


def _record_commit(
    records: Optional[List[Dict[str, object]]],
    about: Optional[tuple],
    verdict: str,
    errors: List[str],
    notes: List[str],
    gated: bool,
    adopted: bool = True,
) -> None:
    if records is None or about is None:
        return
    root, commit, message, config, read = about
    if verdict not in DEV_VERDICTS:  # a verdict the portal would refuse is a bug here, not there
        raise ValueError(f"not a record verdict: {verdict}")
    records.append(_commit_record(root, commit, message, verdict, errors, notes, gated, adopted, config, read))


def _verdict(errors: List[str], notes: List[str], checked: bool) -> str:
    """`checked` is whether the commit met the gated-path rules. A commit that
    did not can still carry findings — its pointers are read either way — and
    those are the one thing worth showing about it."""
    if errors:
        return "failed"
    if notes:
        return "passed_with_notes"
    return "passed" if checked else "not_gated"
