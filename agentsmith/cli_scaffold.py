"""
agentsmith/cli_scaffold.py — Framework install lookup, scaffold records and
governance provisioning extracted from `agentsmith/cli.py`.

The bottom of the CLI's sibling modules: it imports none of them, and the
helpers they share (`_cli_attr`, `_framework_dir`, `_default_framework_version`,
`gate_ides_module`, `framework_scripts_on_path`, `_run_tool`) live here so
that every other sibling imports downward only.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator, Optional

SCAFFOLD_DESIGN = ".agent-rfc/designs/scaffold.md"
# The design of a sync's commit where nothing says how the repository came under
# the gates (.agent-rfc/designs/sync-keeps-tenant-record.md).
SYNC_DESIGN = ".agent-rfc/designs/framework-sync.md"
# Depth 1, not under designs/: hooks/pre-commit Guardrail 4 requires at least
# one *.md directly under .agent-rfc/ where an org policy exists, and the
# scaffold design is one level too deep to answer it
# (.agent-rfc/designs/scaffold-rfc-and-vouched-skip.md).
SCAFFOLD_RFC = ".agent-rfc/001-scaffold.md"
SCAFFOLD_MANIFEST = ".agenticframework/scaffold.json"


def _cli_attr(name: str, fallback):
    """Look up a hook on `agentsmith.cli` at call time so existing
    `monkeypatch.setattr(cli, ...)` tests keep working without an import cycle."""
    mod = sys.modules.get("agentsmith.cli")
    return getattr(mod, name, fallback) if mod is not None else fallback


def _scaffold_files(root: Path, written: list[str]) -> list[str]:
    """Every file behind `written` — a composite action is listed as its directory."""
    files: set[str] = set()
    for rel in written:
        path = root / rel
        if path.is_dir():
            files.update(p.relative_to(root).as_posix() for p in path.rglob("*") if p.is_file())
        elif path.is_file():
            files.add(rel)
    return sorted(files)


def _extended_pillars(root: Path) -> list[dict]:
    """Pillars this repository adds in `extends`, such as a compliance profile's."""
    config = root / ".agenticframework" / "process-gates.json"
    if not config.is_file():
        return []
    return json.loads(config.read_text(encoding="utf-8")).get("extends", {}).get("pillars", [])


def write_scaffold_records(root: Path, tenant_id: str, stack: str, style: Optional[str], agentic: Optional[bool],
                           written: list[str], force: bool, design: str = SCAFFOLD_DESIGN,
                           adopted: bool = False, generated_by: Optional[str] = None,
                           rfc: Optional[dict] = None) -> list[str]:
    """The design for the commit that arms the gates, and the manifest that
    lets its review be `n/a: generated scaffold` (scripts/process_gate.py
    scaffold_problems) — for `tenant init`, `tenant adopt` when `adopted`, or a
    sync (`generated_by`), whose `design` is the one it found here.

    The manifest lists only files AgentSmith wrote: a file the tenant already had
    is theirs, and the gate asks for a real review of it. A file adopt merged
    into is listed as merged — its whole new content is what the hash vouches for."""
    import hashlib

    framework_fn = _cli_attr("_framework_dir", _framework_dir)
    version_fn = _cli_attr("_default_framework_version", _default_framework_version)
    framework = framework_fn()
    if framework is None:
        return []
    # The tenant's first RFC. Written before `files` is computed so the manifest
    # records it: not required for the `n/a: generated scaffold` escape —
    # .agent-rfc/** is not a gated path — but `--force` uses the manifest to know
    # what is its own to replace.
    rfc_path = root / SCAFFOLD_RFC
    existing_rfcs = sorted(root.glob(".agent-rfc/*.md")) if (root / ".agent-rfc").is_dir() else []
    if existing_rfcs:
        # Never drop a stub among real ones, and never overwrite an edited
        # template — including on --force.
        print(f"  = {existing_rfcs[0].relative_to(root)} exists — no RFC template written")
    else:
        from agentsmith import architectures

        rfc_path.parent.mkdir(parents=True, exist_ok=True)
        rfc_path.write_text(architectures.render_scaffold_rfc(tenant_id, stack, rfc), encoding="utf-8")
        written = [*written, SCAFFOLD_RFC]

    files = _scaffold_files(root, written)
    # What an earlier run wrote stays recorded, by the hash it had then: a file the
    # tenant has edited since vouches for nothing, and is still known as edited
    # rather than never ours. Only a file that is gone leaves the record
    # (.agent-rfc/designs/sync-keeps-tenant-record.md).
    manifest_path = root / SCAFFOLD_MANIFEST
    earlier: dict = {}
    if manifest_path.is_file():
        try:
            earlier = json.loads(manifest_path.read_text(encoding="utf-8")).get("files") or {}
        except (ValueError, AttributeError):
            earlier = {}
    kept = {f: digest for f, digest in earlier.items() if (root / f).is_file()}
    for f in sorted(set(earlier) - set(kept)):
        print(f"  = {f} is gone — no longer recorded as AgentSmith's")
    recorded = {**kept, **{f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in files}}
    files = sorted(recorded)
    records: list[str] = []
    # Returned as well as recorded: callers stage what this returns, and an RFC
    # that only reached the manifest was left untracked by `tenant adopt`
    # (test_tenant_adopt.py: 'every file adopt wrote was staged by name').
    if SCAFFOLD_RFC in written:
        records.append(SCAFFOLD_RFC)
    registry_path = framework / "templates" / "governance.json"
    design_path = root / design
    if not registry_path.is_file():
        # An install from before the registry existed: the gate it runs cannot
        # read its rules either. Say so rather than write a design that answers
        # pillars nobody can list.
        print(f"  ! {design} not written: {registry_path} is missing — re-run "
              "install-ai-stack.sh from a current AgentSmith checkout", file=sys.stderr)
    elif design_path.exists() and generated_by:
        # A sync keeps the design the arming commit wrote — rewriting it would make
        # every sync look like a new design — but its commit must be covered by it,
        # and a sync can commit what the arming commit never wrote: the hooks a
        # tenant armed before they existed, and the manifest wherever the tenant
        # gates it. Scope lines only; the prose is the arming commit's
        # (.agent-rfc/designs/sync-adds-missing-hooks.md).
        from agentsmith import architectures

        before = design_path.read_text(encoding="utf-8")
        after = architectures.extend_design_scope(before, [*written, SCAFFOLD_MANIFEST])
        if after != before:
            design_path.write_text(after, encoding="utf-8")
            records.append(design)
        else:
            print(f"  = {design} already covers this sync")
    elif design_path.exists() and not force:
        print(f"  = {design} exists — left untouched")
    else:
        from agentsmith import architectures

        design_path.parent.mkdir(parents=True, exist_ok=True)
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        pillars = [*registry.get("pillars", []), *_extended_pillars(root)]
        # The manifest is in the commit this design covers, and a tenant may gate it.
        covered = [*files, SCAFFOLD_MANIFEST]
        design_path.write_text(
            architectures.render_sync_design(tenant_id, covered, pillars) if design == SYNC_DESIGN else
            architectures.render_scaffold_design(tenant_id, stack, style, bool(agentic), covered, pillars,
                                                 adopted=adopted), encoding="utf-8")
        records.append(design)
    command = generated_by or ("agentsmith tenant adopt" if adopted else "agentsmith tenant init")
    manifest = {
        "_about": f"What `{command}` wrote, by SHA-256. The review of the commit that arms the gates may be "
                  "`n/a: generated scaffold` only while every gated file still matches — see AgentSmith "
                  "docs/process-gates.md.",
        "generated_by": command,
        "framework_version": version_fn(),
        "tenant": tenant_id,
        "stack": stack,
        "architecture": style,
        "agentic": agentic,
        # The design a sync's commit is covered by: read by `sync`, by the sync
        # workflow and by the gate (scripts/gate_records.py design_trailer).
        "design": design,
        "files": {f: recorded[f] for f in files},
    }
    (root / SCAFFOLD_MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    records.append(SCAFFOLD_MANIFEST)
    return records


# The design-and-review gates, provisioned rather than left as a page in a
# manual (.agent-rfc/designs/governance-enforcement.md, G7). A control a tenant
# has to install by hand is a control most tenants do not have.
GATED_BY_STACK = {
    "python-fastapi": ["app/**", "agents/**", "workflows/**", "scripts/**", "agentsmith/**", "test/**"],
    "go": ["cmd/**", "internal/**", "pkg/**", "scripts/**"],
    "ts-react": ["src/**", "app/**", "lib/**", "scripts/**"],
}
ALWAYS_GATED = [".github/**", ".githooks/**", ".agenticframework/process-gates.json",
                ".agenticframework/providers.json", ".claude/settings.json", ".cursor/hooks.json"]


def _process_gates_config(stack: str, session_start: Optional[str] = None,
                          gated: Optional[list[str]] = None) -> str:
    """A tenant's gate config.

    The design and review gates are LIVE from the first commit. `artifacts`,
    `pillars` and `knowledge_graph` are `off`: a tenant switched to enforce on
    day one is refused its first commit for documents it has not written and a
    graph it has not built, and the first thing anyone does then is take the
    gates out. Each is turned on deliberately.
    """
    config: dict[str, object] = {
        "_about": "What the process gates cover here — AgentSmith docs/process-gates.md. "
                  "This file is gated itself, so switching a gate off takes a design and a review.",
        "gated": gated or [*GATED_BY_STACK.get(stack, GATED_BY_STACK["python-fastapi"]), *ALWAYS_GATED],
        "not_gated": ["**.md", ".agent-rfc/**", "**/node_modules/**"],
        # The gate provider's own documents, named without naming where it is
        # installed: a provider's layout has no place in a tenant's declaration.
        # Declared, not omitted — an absent `registry` means a config that
        # predates the pillar requirements (.agent-rfc/designs/rules-contract.md).
        "registry": "provider",
        "artifacts": "off",
        "pillars": "off",
        "knowledge_graph": "off",
        "levers_doc": "provider",
        "design_checklist": "provider",
    }
    if session_start:
        # The structural style and its first rule, in every agent session's context.
        config["extends"] = {"session_start": [session_start]}
    return json.dumps(config, indent=2) + "\n"


def _framework_dir() -> Optional[Path]:
    for candidate in (Path(os.environ["AGENTSMITH_DIR"]) if os.environ.get("AGENTSMITH_DIR") else None,
                      Path.home() / ".agent-framework",
                      Path(__file__).resolve().parent.parent):
        if candidate is not None and (candidate / "scripts" / "process_gate.py").is_file():
            return candidate
    return None


def _default_framework_version() -> str:
    """The release to declare, without a source-checkout marker.

    framework_version() reports `1.3.0+src` from a checkout, which is the right
    answer for "what is running" and the wrong one to write into a tenant's
    config: the tenant is declaring which RELEASE it targets. The literal that
    used to be here was a second copy of the version number and would have
    drifted from pyproject.toml at the next bump.
    """
    from agentsmith.version import SOURCE_SUFFIX, framework_version

    version = framework_version()
    return version[: -len(SOURCE_SUFFIX)] if version.endswith(SOURCE_SUFFIX) else version


def gate_ides_module(framework: Optional[Path] = None):
    """`scripts/gate_ides` — the IDE registry — or None where it cannot be
    resolved.

    Resolved through the framework directory rather than imported at module
    scope, because the runtime also installs as a package (`agentsmith-runtime`),
    where `scripts/` is not beside it. None where it is unresolvable, which is how callers tell "nothing
    to check against" from "nothing chosen"; both readers below fail open, since
    a missing registry must not refuse a scaffold.
    """
    framework_fn = _cli_attr("_framework_dir", _framework_dir)
    framework = framework or framework_fn()
    if framework is None:
        return None
    try:
        with framework_scripts_on_path(framework):
            import gate_ides  # type: ignore

        return gate_ides
    except Exception:  # fail-open: an unresolvable registry must not block a scaffold
        return None


@contextmanager
def framework_scripts_on_path(framework: Path) -> Iterator[None]:
    """`<framework>/scripts` importable for the length of the block, and
    `sys.path` holding as many copies of it after as before. Inserted only if
    absent; copies added inside the block (a framework script whose module scope
    inserts its own directory, as `scripts/rules_port.py` does) are removed too.
    Left behind, it made every later `import notifier` or `import _shared` in the
    process resolve to that framework's copy — the machine's stale install, in a
    test run (.agent-rfc/designs/ruff-s-rules.md)."""
    entry = str(framework / "scripts")
    present = sys.path.count(entry)
    if not present:
        sys.path.insert(0, entry)
    try:
        yield
    finally:
        while sys.path.count(entry) > present:
            sys.path.remove(entry)


def _run_tool(script: Path, root: Path, *args: str) -> None:
    """Run one installed tool against `root`, or do nothing if it is not there.

    A failure is reported and not raised: a scaffold is not abandoned because a
    tool that decorates it did not run. One function because the two callers
    reported it identically, and a split copy of an error message is how the two
    stop agreeing.
    """
    import subprocess as sp  # function-local, as every other caller here does it

    if not script.is_file():
        return
    done = sp.run([sys.executable, str(script), *args], cwd=root,  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell
                  capture_output=True, text=True, check=False)
    if done.returncode != 0:
        print(f"  ! {script.name} did not complete: {done.stderr.strip()[:200]}", file=sys.stderr)


GATE_HOOKS = ("process-gate", "commit-msg", "pre-commit", "pre-push", "chain")


def missing_gate_hooks(framework: Path, raising: bool = False) -> list[str]:
    """The gate hooks this framework cannot supply. `raising` turns a non-empty
    answer into the error the caller should not write past
    (.agent-rfc/designs/installed-architectures.md)."""
    missing = [hook for hook in GATE_HOOKS if not (framework / ".githooks" / hook).is_file()]
    if missing and raising:
        raise FileNotFoundError(
            f"{framework}/.githooks/ has no {', '.join(missing)} — the gates cannot be armed from this "
            "install. Re-run install-ai-stack.sh from a current AgentSmith checkout, or point "
            "$AGENTSMITH_DIR at one."
        )
    return missing


def install_gate_hooks(root: Path, framework: Path, prior: Optional[Path] = None, force: bool = False) -> list[str]:
    """The gate's hooks, copied in and armed; `prior`'s hooks chained behind
    them (agentsmith/adopt.py chain_hooks), never an old install's provisioning
    post-checkout or post-commit (.agent-rfc/designs/vendoring-retired.md).
    Returns the paths written."""
    import subprocess as sp

    missing_gate_hooks(framework, raising=True)
    written = []
    for hook in GATE_HOOKS:
        source = framework / ".githooks" / hook
        if source.is_file() and (force or not (root / ".githooks" / hook).exists()):
            (root / ".githooks").mkdir(parents=True, exist_ok=True)
            shutil.copy(source, root / ".githooks" / hook)
            (root / ".githooks" / hook).chmod(0o755)
            written.append(f".githooks/{hook}")
    # Armed, not merely present: a hook family nobody points git at is the
    # `implemented-not-invoked` failure this whole programme is about. Armed only
    # once the hooks are there: a hooks path overrides .git/hooks, so arming an
    # empty directory leaves a repository with no hooks at all — which is what a
    # machine install without .githooks/ used to do, silently.
    sp.run(["git", "-C", str(root), "config", "core.hooksPath", ".githooks"], check=False)  # noqa: S603, S607 -- git on PATH, argv list, no shell; the other parts are paths and flags built here
    if prior is not None:
        from agentsmith.adopt import chain_hooks

        written += chain_hooks(root, prior)
    return written


def _write_ide_hook_configs(root: Path, framework: Path, force: bool, put: Callable[[str, str], None]) -> None:
    """Write IDE hook configs for every chosen verified IDE, failing open with a stderr note."""
    try:
        gate_ides = gate_ides_module(framework)

        from agentsmith.config import chosen_ides

        for ide in chosen_ides(root, gate_ides.GENERATED):
            rel = gate_ides.ADAPTERS[ide].config_path
            existing = json.loads((root / rel).read_text(encoding="utf-8")) \
                if (root / rel).is_file() else None
            body = json.dumps(gate_ides.render_config(ide, existing), indent=2) + "\n"
            if existing is None or force:
                put(rel, body)
    except Exception as exc:  # a scaffold that half-works says which half
        print(f"  ! IDE hook configs not written ({exc})", file=sys.stderr)


def _provision_governance(root: Path, force: bool = False, design_md: Optional[str] = None,
                          session_start: Optional[str] = None, prior: Optional[Path] = None) -> list[str]:
    """The gates, armed, plus what they read: the config, the hooks, the IDE
    hook configs, the generated rule files, a committed graph and the stubs."""
    written: list[str] = []
    framework_fn = _cli_attr("_framework_dir", _framework_dir)
    config_fn = _cli_attr("_process_gates_config", _process_gates_config)
    framework = framework_fn()

    def put(rel: str, body: str) -> None:
        target = root / rel
        if target.exists() and not force:
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
        written.append(rel)

    stack = "python-fastapi"
    for name in GATED_BY_STACK:
        if (root / ".github" / "workflows" / f"ci-{name}.yml").is_file():
            stack = name
            break
    put(".agenticframework/process-gates.json", config_fn(stack, session_start))

    if framework is not None:
        written += install_gate_hooks(root, framework, prior=prior, force=force)
        _write_ide_hook_configs(root, framework, force, put)

        # The mapper is NOT run here. It used to be, and `init_tenant` calls this
        # before write_scaffold_records, so the graph was built before the rfc
        # documents the scaffold goes on to write: 17 guardrails at init against
        # 19 from the same mapper a moment later, and every tenant born with a
        # stale graph (.agent-rfc/designs/scaffold-graph-knows-its-own-records.md).
        # `init_tenant` runs it last instead. What stays here is the placeholder
        # below, which answers a different question — does a graph FILE exist —
        # because a missing one is a gap the governed check reports forever.
        _run_tool(framework / "scripts" / "generate-ide-config.py", root,
                  "--repo-root", str(root),
                  "--rules-file", str(framework / "templates" / "agent-rules.yaml"))
        graph = root / ".agent-rfc" / "fixtures" / "knowledge_graph.json"
        if not graph.is_file():
            # A repo with no code yet still gets a graph: an empty one is a
            # fact ("nothing mapped"), and a missing file is a gap the
            # governed check would report forever.
            put(".agent-rfc/fixtures/knowledge_graph.json", json.dumps(
                {"directed": True, "multigraph": False, "graph": {}, "nodes": [], "links": []},
                indent=2) + "\n")
        else:
            written.append(".agent-rfc/fixtures/knowledge_graph.json")

    put("README.md", f"# {root.name}\n\nWhat this is, and how to run it.\n")
    put("docs/PRODUCT_BACKLOG.md", "# Product backlog\n\nOne row per item: what, why, status.\n")
    if (root / "docs" / "DESIGN.md").exists() and not force and design_md is not None:
        print("  = docs/DESIGN.md exists — left untouched; its architecture section is not written")
    put("docs/DESIGN.md", design_md or "# Design\n\nThe living picture of this system.\n")
    put("docs/REVIEW_LOG.md", "# Review log\n\nAppend-only: one section per change.\n")
    return written
