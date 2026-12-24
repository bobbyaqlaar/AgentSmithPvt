"""
map_codebase.py — AST-based codebase walker that populates the Knowledge Graph.

Walks .py, .ts, .tsx, .js, .jsx, and .go files in the repo root.
Extracts top-level symbols (functions, classes, exports, interfaces).
Detects import relationships and writes edges to the graph.
Builds the whole graph from nothing on every run (`build_graph`): no node or
edge survives from an earlier graph, and no value in it depends on a clock.
Wires Guardrail nodes from .cursorrules and .agent-rfc/ markdown files, and
from docs/superpowers/{specs,plans}/ when a repo uses Anthropic's superpowers
skill for its spec-before-code artifacts instead of (or alongside) .agent-rfc/
— see _extract_guardrails_from_superpowers. Both sources are indexed
unconditionally, keyed by a source-tagged rule_id (`rfc:*` vs
`superpowers:*`), rather than the walker picking one convention for a repo:
which one is a given repo's actual spec authority is a fact about that repo
(often "whichever directory has content"), not something this script should
decide on its own.

Called by the post-commit and post-checkout hooks automatically.
Also runnable directly: python3 scripts/map_codebase.py
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Optional

# ── Helpers ───────────────────────────────────────────────────────────────────

from _shared import _repo_root, fixtures_path


IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    "dist",
    "build",
    ".agent-rfc",
    ".agents",
    ".github",
    # Framework/tooling build output. `dist` and `build` were here but not the
    # JS framework equivalents, so the portal's Next.js output put 297 minified
    # bundle files into the graph — two thirds of every node in it — and they
    # rode into the agent context window that fetch_subgraph_context_window
    # builds. Generated artifacts are never the code an agent should reason
    # about.
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".turbo",
    "out",
    "coverage",
    ".ruff_cache",
    ".tox",
    "site-packages",
}

EXTENSION_TO_LANG = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".go": "go",
}


def _nested_checkouts(root: Path) -> set[Path]:
    """Directories below `root` that are their own git checkout.

    A git worktree's `.git` is a file, a clone's is a directory; either says
    the code below it belongs to another tree. This IDE opens worktrees at
    `.claude/worktrees/<name>/`, and before they were skipped one of them put
    196 foreign nodes — another branch's copy of the portal — into the
    committed graph, which then differed by machine.
    """
    found: set[Path] = set()
    for path in root.rglob(".git"):
        try:
            if path.parent != root and path.exists():
                found.add(path.parent)
        except OSError:  # fail-open: an unreadable directory stays part of the repo
            pass
    return found


def _mapped(root: Path) -> Optional[set[str]]:
    """The repository-relative paths git holds under `root`: tracked files,
    plus untracked ones no ignore rule covers, so a design not yet added still
    maps. A generated, ignored file is not the repository's, and became a node
    anyway: the evidence pack's `delivery_evidence.md` read as a rule in force
    (.agent-rfc/designs/kg-maps-what-git-tracks.md).

    None when git cannot say — no checkout, no git, a failed `ls-files` — and
    then every file maps, as before: unknown is not "nothing is tracked", which
    would purge every node."""
    try:
        listed = subprocess.run(  # noqa: S603 -- git on PATH, argv list, no shell; the other parts are paths and flags built here
            ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],  # noqa: S607 -- git on PATH; the only variable is the repository root
            capture_output=True, check=False,
        )
    except OSError:  # fail-open: no git on PATH — map everything, as the walk always did
        return None
    if listed.returncode != 0:
        return None
    return {p for p in listed.stdout.decode("utf-8", "surrogateescape").split("\0") if p}


def _held(path: Path, root: Path, mapped: Optional[set[str]]) -> bool:
    return mapped is None or path.relative_to(root).as_posix() in mapped


def _iter_source_files(root: Path, mapped: Optional[set[str]] = None):
    nested = _nested_checkouts(root)
    for path in root.rglob("*"):
        if any(part in IGNORED_DIRS for part in path.relative_to(root).parts):
            continue
        if any(checkout in path.parents for checkout in nested):
            continue
        if path.suffix in EXTENSION_TO_LANG and path.is_file() and _held(path, root, mapped):
            yield path


# ── Language-specific parsers ─────────────────────────────────────────────────


def _parse_python(path: Path, source: Optional[str] = None) -> tuple[list[str], list[str]]:
    """Return (symbols, imported_modules)."""
    symbols: list[str] = []
    imports: list[str] = []
    try:
        if source is None:
            source = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                # Only top-level (parent == Module)
                if isinstance(getattr(node, "_parent", None), type(None)):
                    symbols.append(node.name)
            elif isinstance(node, ast.Import):
                # The full module path: `agentsmith.compliance`, never just
                # `agentsmith`, or nothing resolves (the 4.1.0 review's third pass, P3-R17).
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                # `from a.b import c` may import the module `a.b.c` or a name in `a.b`:
                # both are offered and the resolver keeps what exists. A relative import
                # keeps its leading dots.
                base = "." * node.level + (node.module or "")
                if node.module:
                    imports.append(base)
                joiner = "" if base.endswith(".") or not base else "."
                imports.extend(base + joiner + alias.name for alias in node.names if alias.name != "*")

        # Fix: mark parent on top-level nodes only
        symbols = [
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        ]
    # fail-open: one unparsable file must not abort the whole codebase scan; it just
    # contributes no symbols/imports
    except SyntaxError:
        pass
    return list(dict.fromkeys(symbols)), list(dict.fromkeys(imports))


def _parse_typescript(path: Path, source: Optional[str] = None) -> tuple[list[str], list[str]]:
    symbols: list[str] = []
    imports: list[str] = []
    try:
        if source is None:
            source = path.read_text(encoding="utf-8", errors="replace")
        # Exported declarations
        for m in re.finditer(
            r"^export\s+(?:default\s+)?(?:async\s+)?(?:function|class|const|let|var|interface|type|enum)\s+(\w+)",
            source,
            re.MULTILINE,
        ):
            symbols.append(m.group(1))
        # Every module specifier: `import … from`, `export … from`, side-effect
        # `import "…"` and `import("…")`. Packages are kept here and dropped by the
        # resolver, which knows the relative and `tsconfig` alias forms (P3-R17).
        for m in re.finditer(r"""(?:\bfrom\s+|\bimport\s+|\bimport\s*\(\s*)['"]([^'"]+)['"]""", source):
            imports.append(m.group(1))
    # fail-open: one unparsable file must not abort the whole codebase scan; it just
    # contributes no symbols/imports
    except Exception:  # noqa: S110 -- expected and deliberately swallowed, per the fail-open note
        pass
    return list(dict.fromkeys(symbols)), list(dict.fromkeys(imports))


def _parse_go(path: Path, source: Optional[str] = None) -> tuple[list[str], list[str]]:
    symbols: list[str] = []
    imports: list[str] = []
    try:
        if source is None:
            source = path.read_text(encoding="utf-8", errors="replace")
        # Exported identifiers (start with uppercase)
        for m in re.finditer(
            r"^func\s+(\([^)]*\)\s+)?([A-Z]\w*)\s*\(", source, re.MULTILINE
        ):
            symbols.append(m.group(2))
        for m in re.finditer(r"^type\s+([A-Z]\w*)\s+", source, re.MULTILINE):
            symbols.append(m.group(1))
        # Import paths
        for m in re.finditer(r'"([^"]+)"', source):
            pkg = m.group(1)
            if "/" in pkg:
                imports.append(pkg.split("/")[-1])
    # fail-open: one unparsable file must not abort the whole codebase scan; it just
    # contributes no symbols/imports
    except Exception:  # noqa: S110 -- expected and deliberately swallowed, per the fail-open note
        pass
    return list(dict.fromkeys(symbols)), list(dict.fromkeys(imports))


_PARSERS = {
    "python": _parse_python,
    "typescript": _parse_typescript,
    "javascript": _parse_typescript,  # same parser works
    "go": _parse_go,
}


# ── Guardrail extraction from .cursorrules ────────────────────────────────────

_PILLAR_RE = re.compile(r"^##\s+(\d+)\.\s+(.+)$", re.MULTILINE)


def _extract_guardrails_from_cursorrules(path: Path, root: Path) -> list[dict]:
    guardrails = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in _PILLAR_RE.finditer(text):
            pillar_num = int(m.group(1))
            title = m.group(2).strip()
            guardrails.append(
                {
                    "rule_id": f"cursorrules:pillar:{pillar_num}",
                    "title": title,
                    "pillar": pillar_num,
                    "source_file": path.relative_to(root).as_posix(),
                }
            )
    # fail-open: one unparsable .cursorrules file must not abort the whole codebase scan;
    # it just contributes no guardrails
    except Exception:  # noqa: S110 -- expected and deliberately swallowed, per the fail-open note
        pass
    return guardrails


def _extract_guardrails_from_rfc(rfc_dir: Path, root: Path, mapped: Optional[set[str]] = None) -> list[dict]:
    guardrails = []
    for md_file in rfc_dir.glob("**/*.md"):
        if not _held(md_file, root, mapped):
            continue
        try:
            text = md_file.read_text(encoding="utf-8", errors="replace")
            # Extract first H1 or H2 as the rule title
            m = re.search(r"^#{1,2}\s+(.+)$", text, re.MULTILINE)
            title = m.group(1).strip() if m else md_file.stem
            guardrails.append(
                {
                    "rule_id": f"rfc:{md_file.relative_to(rfc_dir)}",
                    "title": title,
                    "pillar": None,
                    "source_file": md_file.relative_to(root).as_posix(),
                }
            )
        except Exception:  # noqa: S110 -- fail-open: one unparsable RFC file must not abort scanning the rest of the directory
            pass
    return guardrails


def _extract_guardrails_from_superpowers(superpowers_dir: Path, root: Path,
                                         mapped: Optional[set[str]] = None) -> list[dict]:
    """Mirror of `_extract_guardrails_from_rfc` for the superpowers skill's own
    spec-before-code convention (`docs/superpowers/specs/`,
    `docs/superpowers/plans/`). A repo that adopted superpowers before — or
    instead of — AgentSmith's `.agent-rfc/` still has its design history
    somewhere; this makes it visible in the graph rather than invisible next
    to an empty `.agent-rfc/`."""
    guardrails = []
    for kind in ("specs", "plans"):
        kind_dir = superpowers_dir / kind
        if not kind_dir.exists():
            continue
        for md_file in kind_dir.glob("**/*.md"):
            if not _held(md_file, root, mapped):
                continue
            try:
                text = md_file.read_text(encoding="utf-8", errors="replace")
                m = re.search(r"^#{1,2}\s+(.+)$", text, re.MULTILINE)
                title = m.group(1).strip() if m else md_file.stem
                guardrails.append(
                    {
                        "rule_id": f"superpowers:{kind[:-1]}:{md_file.relative_to(superpowers_dir)}",
                        "title": title,
                        "pillar": None,
                        "source_file": md_file.relative_to(root).as_posix(),
                    }
                )
            except Exception:  # noqa: S110 -- fail-open: one unreadable skill file must not lose the rest of the map
                pass
    return guardrails


# ── Resolve local import to file path ─────────────────────────────────────────


def _tsconfig_aliases(source_file: Path, root: Path) -> list[tuple[str, Path]]:
    """`compilerOptions.paths` of the nearest `tsconfig.json`, as (prefix, directory):
    `"@/*": ["./*"]` in `portal/tsconfig.json` is ("@/", portal/)."""
    folder = source_file.parent
    while True:
        config = folder / "tsconfig.json"
        if config.is_file():
            try:
                options = json.loads(config.read_text(encoding="utf-8")).get("compilerOptions") or {}
            except ValueError:
                return []
            base = folder / (options.get("baseUrl") or ".")
            out = []
            for pattern, targets in (options.get("paths") or {}).items():
                if pattern.endswith("*") and targets and str(targets[0]).endswith("*"):
                    out.append((pattern[:-1], (base / str(targets[0])[:-1]).resolve()))
            return out
        if folder == root or folder.parent == folder:
            return []
        folder = folder.parent


def _inside(path: Path, root: Path) -> Optional[str]:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return None


def _resolve_local_import(
    source_file: Path,
    import_path: str,
    root: Path,
    lang: str,
) -> Optional[str]:
    """
    Resolve one import to a repo-relative path, or None when it is not a file of this
    repository (a package, the standard library, a name rather than a module).

    Python: a relative import from the importing file's package; an absolute one
    against the repository root, the importing file's own directory and `scripts/`,
    which the scripts put on `sys.path`. TypeScript: relative specifiers, and the
    `paths` aliases of the nearest `tsconfig.json` (P3-R17).
    """
    if lang in ("python",):
        dots = len(import_path) - len(import_path.lstrip("."))
        parts = [p for p in import_path[dots:].split(".") if p]
        if dots:
            base = source_file.parent
            for _ in range(dots - 1):
                base = base.parent
            roots = [base]
        else:
            roots = [root, source_file.parent, root / "scripts"]
        for base in roots:
            target = base.joinpath(*parts) if parts else base
            for candidate in (Path(str(target) + ".py"), target / "__init__.py"):
                if candidate.is_file():
                    found = _inside(candidate, root)
                    if found:
                        return found
        return None
    if import_path.startswith("."):
        bases = [(source_file.parent / import_path)]
    else:
        bases = [directory / import_path[len(prefix):] for prefix, directory in _tsconfig_aliases(source_file, root)
                 if import_path.startswith(prefix)]
    for base in bases:
        for ext in ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", "/index.ts", "/index.tsx", "/index.js"):
            candidate = Path(str(base.resolve()) + ext)
            if candidate.is_file():
                found = _inside(candidate, root)
                if found:
                    return found
    return None


# ── Main walker ───────────────────────────────────────────────────────────────


# Raised whenever what the parsers extract changes. It names the parse cache's format, so a
# raise makes every file parse again; the graph itself is built from nothing on every run.
PARSER_VERSION = 4

# The node and edge types a walk makes. Anything else in an existing graph (a
# ProductionIncident and its CAUSED_INCIDENT edge) is another tool's data, carried over.
_OWNED_NODES = frozenset({"CodebaseFile", "Guardrail"})
_OWNED_EDGES = frozenset({"IMPORTS", "RUNS"})


def _cache_path(root: Path) -> Optional[Path]:
    """`<git dir>/agentsmith/kg-parse-cache.json`, never tracked; None outside a git checkout."""
    try:
        found = subprocess.run(  # noqa: S603 -- git on PATH, argv list, no shell; the only variable is the repository root
            ["git", "-C", str(root), "rev-parse", "--absolute-git-dir"],  # noqa: S607 -- git on PATH
            capture_output=True, text=True, check=False,
        )
    except OSError:  # fail-open: no git, no cache — every file parses
        return None
    if found.returncode != 0 or not found.stdout.strip():
        return None
    return Path(found.stdout.strip()) / "agentsmith" / "kg-parse-cache.json"


def load_cache(root: Path) -> dict:
    """The parses a previous run saved, by repository-relative path. A cache that cannot be read,
    or that another parser version wrote, is ignored: it only ever saves work."""
    path = _cache_path(root)
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fail-open: an unreadable cache is no cache
        return {}
    if not isinstance(data, dict) or data.get("parser_version") != PARSER_VERSION:
        return {}
    files = data.get("files")
    return files if isinstance(files, dict) else {}


def save_cache(root: Path, files: dict) -> None:
    path = _cache_path(root)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"parser_version": PARSER_VERSION, "files": files}, sort_keys=True),
                        encoding="utf-8")
    except OSError:  # fail-open: the graph is written; a cache that cannot be saved costs time only
        pass


def _parse(path: Path, lang: str, cached: Optional[dict]) -> tuple[dict, bool]:
    """(symbols and raw import strings, whether the cache answered) for one file.

    The cache holds a file's parse, which depends on its bytes alone, under their sha256: never
    an edge, because an edge depends on the whole tree (adding `b.py` makes `import b` in an
    unchanged `a.py` resolve), and never a time, which says nothing about the bytes."""
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if (isinstance(cached, dict) and cached.get("sha256") == digest and cached.get("language") == lang
            and isinstance(cached.get("symbols"), list) and isinstance(cached.get("imports"), list)
            and isinstance(cached.get("scripts"), list)):
        return cached, True
    parser = _PARSERS.get(lang)
    source = data.decode("utf-8", errors="replace")
    symbols, imports = parser(path, source) if parser else ([], [])
    scripts = _named_scripts(source) if lang == "python" else []
    return {"sha256": digest, "language": lang, "symbols": symbols, "imports": imports, "scripts": scripts}, False


def _named_scripts(source: str) -> list[str]:
    """Every string constant in a Python file that ends in `.py`: the scripts it may run by path
    (`[sys.executable, "scripts/process_gate.py"]`, `scripts_dir / "gate_kg.py"`). `_script_edges`
    keeps those that name a file of this tree."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):  # fail-open: an unparsable file names nothing, as it imports nothing
        return []
    found = [node.value for node in ast.walk(tree)
             if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py")]
    return list(dict.fromkeys(found))


def _script_edges(source_rel: str, names: list[str], tracked_py: set[str]) -> list[str]:
    """`RUNS` targets (P4-R9): for each name, the name itself if it is a mapped path; else
    `scripts/<name>` if the name has no `/` and that is a mapped path; else nothing. Never the file
    itself."""
    targets = []
    for name in names:
        if name in tracked_py:
            target = name
        elif "/" not in name and f"scripts/{name}" in tracked_py:
            target = f"scripts/{name}"
        else:
            continue
        if target != source_rel:
            targets.append(target)
    return list(dict.fromkeys(targets))


def _build(root: Path, cache: Optional[dict], verbose: bool = False) -> tuple[dict, dict, dict]:
    """(graph, the parses to cache, stats). Reads no existing graph."""
    cache = cache or {}
    parses: dict = {}
    nodes: dict[str, dict] = {}
    edges: set[tuple[str, str, str]] = set()
    stats = {"upserted": 0, "unchanged": 0, "edges": 0, "guardrails": 0, "purged": 0}

    # What git holds, decided once for the walk and the three extractions below.
    mapped = _mapped(root)

    files = []
    for abs_path in _iter_source_files(root, mapped):
        lang = EXTENSION_TO_LANG.get(abs_path.suffix, "unknown")
        rel_path = abs_path.relative_to(root).as_posix()
        try:
            parse, hit = _parse(abs_path, lang, cache.get(rel_path))
        except OSError:  # fail-open: a file that vanished or cannot be read since the walk listed it
            continue
        parses[rel_path] = parse
        stats["unchanged" if hit else "upserted"] += 1
        nodes[rel_path] = {"id": rel_path, "node_type": "CodebaseFile", "language": lang,
                           "symbols": list(parse["symbols"])}
        files.append((abs_path, rel_path, lang, parse["imports"], parse["scripts"]))
        if verbose:
            print(f"  [{lang}] {rel_path} — {len(parse['symbols'])} symbols, {len(parse['imports'])} imports")

    # Edges after every node exists: an edge's target must be a file this walk maps, or the graph
    # would hold a node for a file git does not (an ignored build output a relative import reaches).
    for abs_path, rel_path, lang, raw_imports, _names in files:
        for raw_imp in raw_imports:
            resolved = _resolve_local_import(abs_path, raw_imp, root, lang)
            if resolved and resolved != rel_path and resolved in nodes:
                edges.add((rel_path, resolved, "IMPORTS"))
    # A script named by path is a dependent too (P4-R9): `agentsmith/cli.py` runs
    # `scripts/process_gate.py` by path and imports nothing of it. One edge per pair: where a file
    # both imports and names another, the IMPORTS edge already says it depends on it, and a second
    # edge between the same two nodes would be lost by any reader that loads a simple digraph.
    tracked_py = {node for node in nodes if node.endswith(".py")}
    for _abs_path, rel_path, _lang, _raw, names in files:
        for target in _script_edges(rel_path, names, tracked_py):
            if (rel_path, target, "IMPORTS") not in edges:
                edges.add((rel_path, target, "RUNS"))
    stats["edges"] = len(edges)

    rails: list[dict] = []
    cursorrules = root / ".cursorrules"
    if cursorrules.exists() and _held(cursorrules, root, mapped):
        rails += _extract_guardrails_from_cursorrules(cursorrules, root)
    rfc_dir = root / ".agent-rfc"
    if rfc_dir.exists():
        rails += _extract_guardrails_from_rfc(rfc_dir, root, mapped)
    superpowers_dir = root / "docs" / "superpowers"
    if superpowers_dir.exists():
        rails += _extract_guardrails_from_superpowers(superpowers_dir, root, mapped)
    for gr in rails:
        nodes[gr["rule_id"]] = {"id": gr["rule_id"], "node_type": "Guardrail", "title": gr["title"],
                                "source_file": gr["source_file"], "pillar": gr["pillar"]}
        stats["guardrails"] += 1

    graph = {
        "directed": True,
        "multigraph": False,
        "graph": {"parser_version": PARSER_VERSION},
        "nodes": list(nodes.values()),
        "edges": [{"source": s, "target": t, "edge_type": kind} for s, t, kind in edges],
    }
    return _sorted(graph), parses, stats


def build_graph(root: Path, cache: Optional[dict] = None) -> dict:
    """The graph of this tree, from nothing (invariant 3, "Rebuild, don't add"). Reads no
    existing graph. `cache` maps a path to a parse made from the same bytes; a miss parses.
    Returns node-link data, sorted, holding no clock value."""
    return _build(root, cache)[0]


def _sorted(graph: dict) -> dict:
    edges = graph.get("edges", graph.get("links")) or []
    return {
        "directed": graph.get("directed", True),
        "multigraph": graph.get("multigraph", False),
        "graph": graph.get("graph") or {},
        "nodes": sorted(graph.get("nodes") or [], key=lambda n: str(n.get("id"))),
        "edges": sorted(edges, key=lambda e: (str(e.get("source")), str(e.get("target")),
                                              str(e.get("edge_type")))),
    }


def serialise(graph: dict) -> str:
    """The one way a graph is written: nodes by id, edges by (source, target, edge_type), keys
    sorted, two-space indent and a final newline. Each node's `symbols` keep source order."""
    return json.dumps(_sorted(graph), indent=2, sort_keys=True, default=str) + "\n"


def run_map(verbose: bool = False, force: bool = False) -> dict:
    """Build the graph from nothing, carry over the nodes the walk does not own, write the file,
    save the parse cache.

    The walk this replaces added to the graph it found: it skipped files whose mtime matched,
    kept an import removed from the code until its file was deleted (94 stale edges, the 4.1.0
    review's fourth pass, P4-R8), and wrote each file's mtime and each guardrail's first-seen
    time into the graph, so two builds of one tree differed and `--check-kg` had to compare a
    "shape" instead of the bytes it commits.

    `force` is accepted and does nothing: every run is a full rebuild. `agentsmith gate kg build`
    (agentsmith/cli_conformance.py) still passes `--force`.
    """
    del force
    root = _repo_root()
    path = fixtures_path("knowledge_graph.json", mkdir=True)
    graph, parses, stats = _build(root, load_cache(root), verbose)

    try:
        old = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):  # fail-open: an unreadable graph has nothing worth carrying over
        old = {}
    if isinstance(old, dict):
        ids = {n["id"] for n in graph["nodes"]}
        # Reported, not done: a node the last graph held and this build does not make is simply
        # not in it (a file deleted, ignored or inside another checkout; a document removed).
        stats["purged"] = sum(1 for n in old.get("nodes") or []
                              if isinstance(n, dict) and n.get("node_type") in _OWNED_NODES and n.get("id") not in ids)
        # Another tool's node says whose it is: a node with no type, or no id, is nobody's to keep.
        kept = [n for n in old.get("nodes") or []
                if isinstance(n, dict) and isinstance(n.get("id"), str) and isinstance(n.get("node_type"), str)
                and n.get("node_type") not in _OWNED_NODES and n.get("id") not in ids]
        ids |= {n.get("id") for n in kept}
        graph["nodes"] += kept
        graph["edges"] += [e for e in old.get("edges", old.get("links")) or []
                           if isinstance(e, dict) and (e.get("edge_type") or e.get("type")) not in _OWNED_EDGES
                           and e.get("source") in ids and e.get("target") in ids]

    path.write_text(serialise(graph), encoding="utf-8")
    save_cache(root, parses)
    return stats


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Map codebase into Knowledge Graph")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Accepted for old callers; every run is a full rebuild",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress the summary line (CI usage)",
    )
    args = parser.parse_args()

    stats = run_map(verbose=args.verbose, force=args.force)
    if not args.quiet:
        print(json.dumps({"status": "ok", **stats}, indent=2))
