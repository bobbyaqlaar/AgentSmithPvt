"""
scripts/gate_artifacts.py — single-artifact record normalization, artifact
layout checks, cross-reference checks, and the `artifacts`/`pillars` commands
(split from scripts/process_gate.py).
"""

from __future__ import annotations

import re
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from posixpath import dirname, join, normpath
from typing import Dict, List, Optional, Tuple

import gate_config as gc
import gate_models as gm
import gate_pillars as gp

# ── records: single — one design artifact, one review log ────────────────────
#
# The rules do not change with the shape, so a section is normalised into what
# the legacy checkers already read: the fenced `governance` block becomes front
# matter and `### X` becomes `## X`. A second set of checkers would be a second
# set of rules (`no-copy-paste`).


def _slug_sections(text: str, prefix: str) -> Dict[str, str]:
    """`## <prefix><slug>` sections, by slug, in document order."""
    found: Dict[str, str] = {}
    for match in re.finditer(rf"^## {re.escape(prefix)}(\S+).*?$(.*?)(?=^## |\Z)", text, re.M | re.S):
        found.setdefault(match.group(1).strip(), match.group(2))
    return found


def design_section(text: str, slug: str) -> Optional[str]:
    """One `## Active change: <slug>` section, as a legacy design note."""
    body = _slug_sections(text, gc.ACTIVE_CHANGE).get(slug)
    if body is None:
        return None
    fence = re.search(r"^```governance\s*$(.*?)^```\s*$", body, re.M | re.S)
    if fence is None:
        # No front matter: check_design says what is missing, in its own words.
        return re.sub(r"^### ", "## ", body, flags=re.M)
    rest = body[: fence.start()] + body[fence.end():]
    return "---\n" + fence.group(1).strip("\n") + "\n---\n" + re.sub(r"^### ", "## ", rest, flags=re.M)


def review_entries(text: str, slug: str) -> Optional[str]:
    """This change's `## <slug> — Pass N` and `## <slug> — Sign-off` entries, as
    a legacy review record. One log holds every change, so the slug is what
    keeps another change's clean pass from vouching for this one."""
    entries = re.findall(rf"^## {re.escape(slug)}\s+[—–-]\s+(.*?)$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not entries:
        return None
    return "\n".join(f"## {heading}\n{body}" for heading, body in entries)


def split_record_ref(value: str) -> Tuple[Optional[str], Optional[str]]:
    path, _, slug = value.strip().partition("#")
    return (path or None), (slug or None)


# ── One artifact per type, and cross-references ──────────────────────────────

# A pointer into another document by something with a digit in it:  <!-- xref: example -->
# `SPECS.md §23`, `DESIGN.md#L120`, `docs/PRODUCT_ARCHIVE.md 4.14`,  <!-- xref: example -->
# `` `CHANGELOG.md` 1.1.0 ``. Whether it is allowed depends on the document it  <!-- xref: example -->
# points into, not on its shape — see cross_reference_problems.
_XREF = re.compile(
    r"(?<![\w/.-])(?P<doc>[\w./-]*\w\.md)\b[`'\"*)\]]*"
    r"(?:\s*(?P<kind>§|#L)\s*|\s+)"
    r"(?P<token>(?:[A-Za-z_]+\.?)?\d[\w.]*)"
)
# A number that labels a heading or a row by where it sits: `5.10`, `2.3b`, and
# the lettered form a part or an appendix numbers its sections with, `E.1`.
_BARE_NUMBER = re.compile(r"(?:[A-Z]\.)?\d+(?:\.\d+)*[a-z]?")
_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*)")
_TABLE_LEAD = re.compile(r"^\s*\|([^|]*)\|")
_LIST_LEAD = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\*\*([^*]+)\*\*")
# What a line that must SHOW a bad pointer carries. Greppable, so the
# exemptions can be counted.
_XREF_EXEMPT = "<!-- xref: example -->"
_XREF_HINT = f"An example that must show one carries {_XREF_EXEMPT}"


def _glob_match(path: str, pattern: str) -> bool:
    """Match a repo path against a registry glob. `PurePosixPath.match` handles
    a bare filename pattern (`*BACKLOG*.md` anywhere); fnmatch handles a rooted
    one (`docs/reference/*.md`, `.agent-rfc/**/*.md`)."""
    try:
        if PurePosixPath(path).match(pattern):
            return True
    except ValueError:  # fail-open: an unparseable pattern is not a match here;
        # fnmatch below is the answer for it.
        pass
    return fnmatch(path, pattern) or fnmatch(path, pattern.replace("**/", "*"))


def artifact_problems(root: Path, registry: "gm.Registry") -> List[str]:
    """Where this repo has more than one document of a type, a stray, or a gap.

    Reads what git tracks, not the filesystem: an untracked scratch file is
    nobody's record, and a document that is not committed governs nothing.
    """
    tracked = [f for f in gc.git("ls-files", "*.md", cwd=root, check=False).splitlines() if f]
    artifacts = registry.artifacts
    canonical = {a.path: a for a in artifacts.types if a.path}
    problems: List[str] = []

    for artifact in artifacts.types:
        if artifact.path and artifact.required and artifact.path not in tracked:
            problems.append(f"{artifact.path} is missing — every repo keeps one {artifact.id}")

    for path in tracked:
        if path in canonical or any(_glob_match(path, g) for g in artifacts.reference + artifacts.ignored):
            continue
        matched = [a for a in artifacts.types for pattern in a.patterns if _glob_match(path, pattern)]
        if matched:
            governs = matched[0].path or f"this repo declares no {matched[0].id}"
            problems.append(f"{path} is a second {matched[0].id} — {governs} governs; fold it in and delete it")
        else:
            problems.append(
                f"{path} is neither an artifact nor declared reference documentation — "
                "fold it into the artifact that owns it, or declare it in `extends.artifacts.reference`"
            )
    return problems


def _defined_names(text: str) -> Tuple[set, set]:
    """-> (names, leads). Every token with a digit that a heading contains, and
    the first word of each table row and bold list item. `leads` are the ones
    that open a heading — where a numbered heading keeps its number.

    Fenced code is skipped: `# a comment` inside one is not a heading.
    """
    names: set = set()
    leads: set = set()
    fenced = False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = _HEADING.match(line)
        if heading:
            words = heading.group(1).split()
            for index, word in enumerate(words):
                for token in re.findall(r"[\w.]*\d[\w.]*", word):
                    names.add(token.strip("."))
                    if index == 0:
                        leads.add(token.strip("."))
            continue
        lead = _TABLE_LEAD.match(line) or _LIST_LEAD.match(line)
        if lead:
            words = re.sub(r"[`*~]", "", lead.group(1)).split()
            if words:
                token = words[0].strip(".:")
                names.add(token)
                leads.add(token)
    return names, leads


def _resolve_target(source: str, doc: str, read: gc.Reader) -> Tuple[Optional[str], Optional[str]]:
    """-> (path, text) of the document a pointer names: beside the file it is
    written in, then from the repo root. (None, None) if this repo has neither."""
    for candidate in (normpath(join(dirname(source), doc)), normpath(doc)):
        if candidate.startswith("../"):
            continue
        text = read(candidate)
        if text is not None:
            return candidate, text
    return None, None


def _append_only(path: str, artifacts: Optional["gm.Artifacts"]) -> bool:
    """Whether the registry declares this document a record that only grows.
    No registry means no: every document is living, the stricter reading."""
    if artifacts is None:
        return False
    return any(
        a.append_only and (a.path == path or any(_glob_match(path, p) for p in a.patterns))
        for a in artifacts.types
    )


def cross_reference_problems(
    added: List[Tuple[str, str]], read: gc.Reader, artifacts: Optional["gm.Artifacts"] = None
) -> List[str]:
    """Pointers that name nothing their target defines, among the lines a
    change adds. -> one problem per pointer.

    A pointer passes when the document it points into DEFINES the token — a
    heading containing it, or the first word of a table row or bold list item.
    A line number never does. A bare number (`5.10`) counts only in a document
    the registry declares append-only: elsewhere it labels a numbered heading
    or row, which moves on the next edit — exactly what this rule refuses.

    Added lines only: a repo adopting the rule has pointers already, and failing
    all of them would block the very migrations that remove them (G5b).
    """
    problems: List[str] = []
    targets: Dict[str, Tuple[Optional[str], set, set]] = {}
    for source, line in added:
        if _XREF_EXEMPT in line:
            continue
        for found in _XREF.finditer(line):
            token = found.group("token").rstrip(".")
            if re.match(r"-\d", line[found.end():]):
                continue  # 2026-09-12: a date, or a range — not a pointer
            pointer = found.group(0).strip()
            if found.group("kind") == "#L":
                problems.append(
                    f"a new line points at a line number ({pointer}) — lines move on the next edit; "
                    f"name the document, or a heading inside it. {_XREF_HINT}"
                )
                continue
            doc = found.group("doc")
            key = f"{source}\0{doc}"
            if key not in targets:
                path, text = _resolve_target(source, doc, read)
                targets[key] = (path, *_defined_names(text)) if path else (None, set(), set())
            path, names, leads = targets[key]
            if path is None:
                problems.append(
                    f"a new line points into {doc} ({pointer}), which is not in this repo — a number "
                    f"into a document nobody can open says nothing. Name it by its path from the repo "
                    f"root, or name the section in words. {_XREF_HINT}"
                )
                continue
            bare = bool(_BARE_NUMBER.fullmatch(token))
            positional = bare and (token in leads) and not _append_only(path, artifacts)
            if token not in names or positional:
                problems.append(
                    f"a new line points at {token} in {path} ({pointer}), which is not a name that document "
                    "defines — a heading or an entry ID is; a section or row number moves on the next "
                    f"edit. Name the heading instead. {_XREF_HINT}"
                )
    return problems


def artifacts_report(root: Path, config: gc.Config, read: Optional[gc.Reader] = None) -> Tuple[int, List[str]]:
    """-> (code, lines). `report` never fails; `enforce` fails on any problem."""
    if config.artifacts_mode not in ("report", "enforce"):
        return 0, []
    registry, registry_errors = config.load_registry(read or gc._reader_at(root, ""))
    if registry is None:
        return 1, [f"artifacts: {'; '.join(registry_errors)}"]
    found = artifact_problems(root, registry)
    if not found:
        return 0, []
    lines = [f"artifacts ({config.artifacts_mode}): {len(found)} problem(s)"]
    lines += [f"  - {problem}" for problem in found]
    return (1 if config.artifacts_mode == "enforce" else 0), lines


def cmd_artifacts() -> int:
    """Run by hand and by CI. It reads the WORKING TREE, not the index: someone
    asking "what does this repo look like now?" means the files in front of
    them. The sweep and commit-msg read the index, which is what those commits
    will contain. The verdict itself comes from `artifacts_report`, so this and
    the sweep can never disagree about what `report` means (`one-verdict`)."""
    root = gc.repo_root()
    config, problems = gc._worktree_config(root)
    if config is None:
        print("artifacts: this repo has not adopted the process gates — nothing to check")
        return 0
    if problems:
        print(f"artifacts: {gc.CONFIG} is unusable — " + "; ".join(problems))
        return 1
    if config.artifacts_mode not in gc.ARTIFACT_MODES:
        print(
            f"artifacts: `artifacts` must be one of {', '.join(gc.ARTIFACT_MODES)}, "
            f"not {config.artifacts_mode!r}"
        )
        return 1
    if config.artifacts_mode == "off":
        print(
            "artifacts: off for this repo — it has not declared a document layout yet "
            "(set `artifacts` to report or enforce in " + gc.CONFIG + ")"
        )
        return 0

    code, lines = artifacts_report(root, config, gc._worktree_reader(root))
    if not lines:
        print(f"artifacts: one file per type, no strays ({config.artifacts_mode})")
        return code
    print("\n".join(lines))
    if config.artifacts_mode == "report":
        print("  reported, not blocked: this repo is in `report` until its documents are consolidated")
    return code


def _report_pillars(root: Path, config: gc.Config, registry: "gm.Registry", active: set) -> int:
    policy = config.pillar_policy
    found = gp.repo_problems(root, registry, policy)
    # Both kinds of exemption, counted: an allowlist entry the owner approved,
    # and a line that says it must hold a credential-shaped string. A number
    # that is printed is a number someone can watch grow.
    exempt = f"{len(policy.allow)} allowlisted, {gp.exemption_count(root)} line marker(s)"
    if not found:
        print(f"pillars: every tracked file passes {', '.join(sorted(active))} ({policy.mode}, {exempt})")
        return 0
    print(f"pillars ({policy.mode}): {len(found)} problem(s) across what this repo tracks ({exempt})")
    print("\n".join(f"  - {problem}" for problem in found))
    if policy.mode == "report":
        print("  reported, not blocked: this repo is in `report`")
    else:
        print(
            "  a commit is refused only for the files it touches — fix them, or have the owner "
            "approve an allowlist entry for each"
        )
    return 1 if policy.mode == "enforce" else 0


def cmd_pillars() -> int:
    """What this repo owns today, for the pillars a script can check.

    The commit gate checks the files a change touches; this checks everything
    tracked, which is the question someone asking about the repo is asking —
    and the list to fix or to seed the allowlist from at adoption. Both call the
    same checks, so they cannot disagree about what a rule means.
    """
    root = gc.repo_root()
    config, problems = gc._worktree_config(root)
    if config is None:
        print("pillars: this repo has not adopted the process gates — nothing to check")
        return 0
    if problems:
        print(f"pillars: {gc.CONFIG} is unusable — " + "; ".join(problems))
        return 1
    policy = config.pillar_policy
    if policy.mode == "off":
        print(
            "pillars: off for this repo — it is not held to the mechanical checks yet "
            f"(set `pillars` to report or enforce in {gc.CONFIG})"
        )
        return 0
    registry, registry_errors = config.load_registry(gc._worktree_reader(root))
    if registry is None:
        print("pillars: " + "; ".join(registry_errors))
        return 1
    active = gp.active_checks(registry)
    if not active:
        print(
            f"pillars: {config.display(config.registry)} marks no pillar `mechanical` — "
            "nothing was checked, which is not the same as passing"
        )
        return 0
    return _report_pillars(root, config, registry, active)
