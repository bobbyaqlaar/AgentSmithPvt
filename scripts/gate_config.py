"""
scripts/gate_config.py — configuration, constants, globs, and git helpers for
the process gate (split from scripts/process_gate.py).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import gate_models as gm
import gate_pillars as gp

CONFIG = ".agenticframework/process-gates.json"
PROVIDERS_FILE = ".agenticframework/providers.json"
# Governed whatever a config lists: together they decide whether anything is
# governed at all — the config what, the declaration who, and under gate
# contract 2 whether CI checks anything. An unreviewed `"gate": "none"` must not
# be possible (.agent-rfc/designs/gate-contract-ci.md).
ALWAYS_GOVERNED = (CONFIG, PROVIDERS_FILE)
DESIGNS_DIR = ".agent-rfc/designs"
REVIEWS_DIR = ".agent-rfc/reviews"
FRAMEWORK_PREFIX = "@framework/"
# `"provider"` as a document's value: the gate provider's own copy of it, named
# without naming where the provider is installed — what a tenant declares, now
# that a provider's layout has no place in its config. `@framework/<path>` is
# the older spelling of the same thing (.agent-rfc/designs/rules-contract.md).
PROVIDER_VALUE = "provider"
PROVIDER_DOCUMENTS = {
    "registry": "templates/governance.json",
    "levers_doc": "docs/review-levers.md",
    "design_checklist": "docs/design-review-checklist.md",
}
# The directory this script was installed from: an AgentSmith checkout, or
# ~/.agent-framework. `@framework/<path>` in a config resolves against it first
# (`framework_file`).
FRAMEWORK_ROOT = Path(__file__).resolve().parents[1]

SMALL_CHANGE_LINES = 20
# Where the graph lives, read at the commit being checked like every record.
KG_FIXTURE = ".agent-rfc/fixtures/knowledge_graph.json"
_KG_QUERY = re.compile(r"^\s*KG query[^:\n]*:\s*(\S+)\s*$", re.M)
# What a design had to carry before the registry existed (pre-G1 commits).
PRE_REGISTRY_SECTIONS = ["Problem", "Approach", "Levers"]
SCAFFOLD_MANIFEST = ".agenticframework/scaffold.json"
DESIGN_ARTIFACT = "docs/DESIGN.md"
REVIEW_ARTIFACT = "docs/REVIEW_LOG.md"
ACTIVE_CHANGE = "Active change: "
ARTIFACT_MODES = ("off", "report", "enforce")
_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
# The commit-subject rule: this provider's policy, applied in its contract-3
# `commit` answer. Below contract 3 `.githooks/commit-msg` applies the same rule
# in bash, and a test pins the two equal (.agent-rfc/designs/gate-local-events.md).
COMMIT_SUBJECT = r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-z0-9_/-]+\))?!?: .{1,72}$"
_REPAIRS = re.compile(r"^Repairs:[ \t]*(.+?)[ \t]*$", re.M | re.I)

Reader = Callable[[str], Optional[str]]


def framework_file(rel: str, framework_root: Optional[Path] = None) -> Optional[Path]:
    """`@framework/<rel>`: beside this script, then $AGENTSMITH_DIR, then
    ~/.agent-framework. An install from the release tarballs has no docs/
    beside it, and the installer tells its user to set $AGENTSMITH_DIR to a
    checkout (.agent-rfc/designs/tenant-adopt.md)."""
    roots = [FRAMEWORK_ROOT if framework_root is None else framework_root]
    if os.environ.get("AGENTSMITH_DIR"):
        roots.append(Path(os.environ["AGENTSMITH_DIR"]))
    roots.append(Path.home() / ".agent-framework")
    return next((root / rel for root in roots if (root / rel).is_file()), None)


# ── Globs ────────────────────────────────────────────────────────────────────

_GLOB_CACHE: Dict[str, "re.Pattern[str]"] = {}


def glob_match(path: str, pattern: str) -> bool:
    """GitHub-style glob: `**` crosses directories, `*` and `?` do not."""
    rx = _GLOB_CACHE.get(pattern)
    if rx is None:
        out, i = [], 0
        while i < len(pattern):
            if pattern.startswith("**", i):
                out.append(".*")
                i += 2
            elif pattern[i] == "*":
                out.append("[^/]*")
                i += 1
            elif pattern[i] == "?":
                out.append("[^/]")
                i += 1
            else:
                out.append(re.escape(pattern[i]))
                i += 1
        rx = _GLOB_CACHE[pattern] = re.compile("".join(out) + r"\Z")
    return bool(rx.match(path))


def _any(path: str, patterns) -> bool:
    return any(glob_match(path, p) for p in patterns)


# ── Configuration ────────────────────────────────────────────────────────────


def _document(data: dict, key: str, default: str) -> str:
    """A document the config names: a repository path, `@framework/<path>`, or
    `"provider"` — read as the `@framework/` path it stands for."""
    value = data.get(key) or default
    return f"{FRAMEWORK_PREFIX}{PROVIDER_DOCUMENTS[key]}" if value == PROVIDER_VALUE else value


MODES = ("off", "report", "enforce")


class Config:
    """A repo's declaration of what the gates cover (`CONFIG`)."""

    def __init__(self, data: dict) -> None:
        self.gated: List[str] = list(data.get("gated") or [])
        self.not_gated: List[str] = list(data.get("not_gated") or [])
        self.extends_data = data.get("extends")
        self.levers_doc: str = _document(data, "levers_doc", "docs/review-levers.md")
        self.design_checklist: str = _document(data, "design_checklist", "docs/design-review-checklist.md")
        changelog = data.get("changelog") or {}
        self.changelog_file: Optional[str] = changelog.get("file")
        self.changelog_paths: List[str] = list(changelog.get("paths") or [])
        self.changelog_except: List[str] = list(changelog.get("except") or [])
        # The rules registry: the framework's by default — beside the running
        # script, which in a vendored tenant is the tenant's own synced copy.
        self.registry: str = _document(data, "registry", f"{FRAMEWORK_PREFIX}templates/governance.json")
        # Declaring `registry` is how a repo ADOPTS the registry's design-time
        # requirements — pillars, deviations, dependencies, the sign-off block.
        # A commit whose own config does not declare one predates them, and no
        # design written then could satisfy them, so `ci` judges it by the rules
        # it was made under. Same rule as a repo that had not adopted the gates
        # at all: every commit is judged by the config it carries.
        self.registry_declared: bool = "registry" in data
        # One artifact per type, and the cross-reference rule that travels with
        # it: "off" (default), "report" or "enforce". The check ships in G5a and
        # the documents move in G5b, so a repo that has not migrated says
        # "report" — it is told what to fix without being stopped from fixing it.
        self.artifacts_mode: str = str(data.get("artifacts") or "off")
        # Where the records live: "legacy" is a file per change under
        # .agent-rfc/, "single" is a section in the design artifact and entries
        # in the review log. A repo keeps exactly one convention, so a change
        # can never be recorded in a place the gate does not read.
        self.records_mode: str = str(data.get("records") or "legacy")
        # Whether a review must name the scope it covered, as the knowledge
        # graph computes it. Same three modes and the same reason as the two
        # above: this file is read at the commit being checked.
        self.kg_mode: str = str(data.get("knowledge_graph") or "off")
        # Whether a design states its invariants and a review's last sign-off
        # carries Groups 8–11 with `Oracle:` and `Ran on:` (gate_models,
        # .agent-rfc/designs/invariants-not-instances.md B2). Read at the
        # commit, so history is judged by the rule of its day; absent is "off".
        self.invariants_mode: str = str(data.get("invariants") or "off")
        # Whether a push needs a passing `ci_tree.py` run of the configured command on the gated
        # files it pushes (invariant 4, A1): {"mode": off|report|enforce, "command": "<text>"}.
        # Absent is "off". The command defaults to `extends.test_command`; the one after that
        # default is the effective command, which a stamp must have run.
        verified = data.get("verified_tree")
        self.verified_tree_raw = verified
        verified = verified if isinstance(verified, dict) else {}
        self.verified_tree_mode: str = str(verified.get("mode") or "off")
        extends = self.extends_data if isinstance(self.extends_data, dict) else {}
        command = verified.get("command") or extends.get("test_command")
        self.verified_tree_command: Optional[str] = str(command) if command else None
        # The commit checks the machine-wide hooks made (gate_guardrails.py):
        # "on" unless a repo says otherwise, as the hooks were wherever they ran.
        self.guardrails_mode: str = str(data.get("commit_guardrails") or "on")
        self.pillars_declared: bool = "pillars" in data
        self.pillar_policy, self.pillar_problems = gp.parse_policy(data.get("pillars"))
        self.compliance = data.get("compliance")

    def problems(self) -> List[str]:
        errors = []
        if not self.gated:
            errors.append(f"{CONFIG} declares no gated paths")
        elif not self.lists(CONFIG):
            # Asked of the config's own lists, not of `is_gated`: this gate governs the
            # config whatever it says, but an older copy of the gate does not, and a
            # config should say what the gate does. The declaration is not asked for
            # here — every config adopted before it was always governed would fail.
            errors.append(f"{CONFIG} must gate itself, or the gates can be switched off unreviewed")
        if self.guardrails_mode not in ("on", "off"):
            errors.append(f"{CONFIG} 'commit_guardrails' is {self.guardrails_mode!r}, not \"on\" or \"off\"")
        if self.invariants_mode not in MODES:
            # Fail closed: a mistyped mode would otherwise read as "off".
            errors.append(f"{CONFIG} 'invariants' is {self.invariants_mode!r}, not one of {', '.join(MODES)}")
        if self.kg_mode not in MODES:
            # Same reason: `"on"` read as a mode nothing names, which checked nothing.
            errors.append(f"{CONFIG} 'knowledge_graph' is {self.kg_mode!r}, not one of {', '.join(MODES)}")
        errors.extend(f"{CONFIG} {problem}" for problem in self._verified_tree_problems())
        if self.changelog_file and not self.changelog_paths:
            errors.append(f"{CONFIG} names a changelog file but no paths that require it")
        errors.extend(f"{CONFIG} {problem}" for problem in self.pillar_problems)
        errors.extend(f"{CONFIG} {problem}" for problem in gp.compliance_problems(self.compliance))
        if self.extends_data is not None:
            try:
                gm.Extends.model_validate(self.extends_data)
            except gm.ValidationError as exc:
                errors.append(f"{CONFIG} 'extends' is invalid: {exc.errors()[0]['loc']} {exc.errors()[0]['msg']}")
        return errors

    def _verified_tree_problems(self) -> List[str]:
        raw = self.verified_tree_raw
        if raw is None:
            return []
        if not isinstance(raw, dict):
            return [f"'verified_tree' must be an object with 'mode' and 'command', not {type(raw).__name__}"]
        problems = [f"'{key}' is not a 'verified_tree' key" for key in sorted(raw) if key not in ("mode", "command")]
        if self.verified_tree_mode not in MODES:
            problems.append(f"'verified_tree' mode is {self.verified_tree_mode!r}, not one of {', '.join(MODES)}")
        if "command" in raw and not (isinstance(raw["command"], str) and raw["command"].strip()):
            problems.append("'verified_tree' command must be the command text")
        if self.verified_tree_mode != "off" and not self.verified_tree_command:
            problems.append("'verified_tree' is on but names no command, and 'extends' gives no test_command")
        return problems

    def load_registry(self, read: Reader) -> Tuple[Optional["gm.Registry"], List[str]]:
        """-> (registry merged with `extends`, problems). A missing or invalid
        registry is a problem, never a reason to check less."""
        text = self.doc_text(self.registry, read)
        if text is None:
            return None, [
                f"the rules registry {self.display(self.registry)} does not exist — "
                "reinstall the gate provider (for AgentSmith: install-ai-stack.sh), or re-sync"
            ]
        try:
            registry = gm.Registry.model_validate_json(text)
            extends = gm.Extends.model_validate(self.extends_data) if self.extends_data is not None else None
            return registry.merged(extends), []
        except (gm.ValidationError, ValueError) as exc:
            return None, [f"the rules registry {self.display(self.registry)} is invalid: {exc}"]

    def is_gated(self, path: str) -> bool:
        return path in ALWAYS_GOVERNED or self.lists(path)

    def lists(self, path: str) -> bool:
        """What this config itself says is gated — before `ALWAYS_GOVERNED`."""
        return _any(path, self.gated) and not _any(path, self.not_gated)

    def needs_changelog(self, path: str) -> bool:
        return (
            bool(self.changelog_file)
            and _any(path, self.changelog_paths)
            and not _any(path, self.changelog_except)
            and not path.endswith(".md")
        )

    def doc_text(self, value: str, read: Reader) -> Optional[str]:
        """A repo path is read at the commit being checked; `@framework/…`
        from the framework (`framework_file`), because a tenant carries no copy."""
        if value.startswith(FRAMEWORK_PREFIX):
            path = framework_file(value[len(FRAMEWORK_PREFIX):])
            return path.read_text(encoding="utf-8") if path is not None else None
        return read(value)

    def display(self, value: str) -> str:
        if value.startswith(FRAMEWORK_PREFIX):
            return f"the gate provider's {value[len(FRAMEWORK_PREFIX):]} (an AgentSmith checkout or ~/.agent-framework)"
        return value


def parse_config(text: Optional[str]) -> Tuple[Optional[Config], List[str]]:
    """-> (config, problems). (None, []) when there is no config: not adopted."""
    if text is None:
        return None, []
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [f"{CONFIG} is not valid JSON: {exc}"]
    if not isinstance(data, dict):
        return None, [f"{CONFIG} must be a JSON object"]
    config = Config(data)
    return config, config.problems()


def lever_slugs(levers_text: str) -> set:
    return set(re.findall(r"^- `([a-z0-9-]+)`", levers_text, re.M))


# ── git ──────────────────────────────────────────────────────────────────────


def git(*args: str, cwd: Optional[Path] = None, check: bool = True) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)  # noqa: S603, S607 -- git wrapper, argv list, no shell; refs come from git output, the hook or CI event, or the operator
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def repo_root(start: Optional[str] = None) -> Path:
    out = git("rev-parse", "--show-toplevel", cwd=Path(start) if start else None, check=False).strip()
    return Path(out) if out else Path(start or os.getcwd())


def _reader_at(root: Path, rev: str) -> Reader:
    """`rev` "" reads the index; otherwise a commit.

    Bytes, decoded with replacement: a commit may carry an image, a font or a PDF,
    and decoding those as strict UTF-8 crashed the gate instead of judging the
    commit. The file still EXISTS to the gate — `kg_problems` keeps it in the
    scope, as the author's `local_knowledge_graph.py --impact` does — and no
    check reads a binary's content: gate_pillars skips `_BINARY` before it
    reads (.agent-rfc/designs/gate-reads-binary-files.md)."""
    def read(path: str) -> Optional[str]:
        result = subprocess.run(["git", "show", "--end-of-options", f"{rev}:{path}"],  # noqa: S603, S607 -- git on PATH, argv list, no shell; the ref follows --end-of-options
                                cwd=root, capture_output=True, check=False)
        return result.stdout.decode("utf-8", errors="replace") if result.returncode == 0 else None
    return read


def _worktree_reader(root: Path) -> Reader:
    def read(path: str) -> Optional[str]:
        target = root / path
        # Replacement, not strict, for the reason _reader_at gives.
        return target.read_bytes().decode("utf-8", errors="replace") if target.is_file() else None
    return read


def _added_lines(diff: str) -> List[Tuple[str, str]]:
    """(file, line) for each line a diff adds, without the `+`. `-U0` keeps
    this to what changed.

    The file comes with each line because a pointer in it is resolved beside
    the file it is written in. Headers are read only before a file's first
    hunk, so an added line that itself begins `++` is content, not a header.
    """
    added: List[Tuple[str, str]] = []
    path, in_hunk = "", False
    for line in diff.splitlines():
        if line.startswith("diff "):  # `diff --git`, or `diff --cc` for a merge
            path, in_hunk = "", False
        elif not in_hunk and line.startswith("+++ "):
            name = line[4:].strip().strip('"')
            path = name[2:] if name.startswith("b/") else ""
        elif line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line.startswith("+"):
            added.append((path, line[1:]))
    return added


def _gated_lines(numstat: str, config: Config) -> int:
    total = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3 and config.is_gated(parts[2]):
            added, removed = parts[0], parts[1]
            # A binary file ("-") counts as more than a small change.
            total += int(added) if added.isdigit() else SMALL_CHANGE_LINES + 1
            total += int(removed) if removed.isdigit() else 0
    return total


def _worktree_config(root: Path) -> Tuple[Optional[Config], List[str]]:
    return parse_config(_worktree_reader(root)(CONFIG))


def _git_dir(root: Path) -> Path:
    out = git("rev-parse", "--git-dir", cwd=root, check=False).strip() or ".git"
    path = Path(out)
    return path if path.is_absolute() else root / path


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
