"""
scripts/test/test_kg_rebuild.py — invariant 3, "Rebuild, don't add"
(.agent-rfc/designs/invariants-not-instances.md, A6).

For any sequence of edits, `build_graph(root)` after the last edit returns the same graph whether
or not a graph, or a parse cache, existed before; the written graph holds no clock value.

Two oracles, for two halves:

* *Incremental equals from nothing*: after every step the tree is copied to an empty directory (no
  graph, no cache, new file times) and built there; `run_map()` in the original, which has the
  previous graph and the cache, must have written the same bytes.
* *Edges are right*: an import extraction written here, sharing no code with `map_codebase`
  (`_oracle_edges`), must give the same IMPORTS edge set.

The generator makes repositories of six Python files and four TypeScript files and applies
twelve steps drawn from E1-E12 over seeds 0-9. E10 adds or removes a string naming a script by
path, which is a `RUNS` edge (A7, P4-R9); the edge reader here reads those too.
"""

from __future__ import annotations

import ast
import json
import os
import posixpath
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # scripts/

import map_codebase

SEEDS = range(10)
STEPS_PER_SEED = 12
STEPS = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12")
GRAPH = Path(".agent-rfc/fixtures/knowledge_graph.json")


# ── The independent oracle: imports read without map_codebase ───────────────


def _tree_files(root: Path) -> set[str]:
    found = set()
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", ".agent-rfc")]
        for name in files:
            if name.endswith((".py", ".ts")):
                found.add(Path(folder, name).relative_to(root).as_posix())
    return found


def _python_targets(rel: str, source: str, files: set[str]) -> set[str]:
    """Each module name an import offers, tried as `<base>/<a/b/c>.py` then `<base>/<a/b/c>/__init__.py`,
    the bases being the root, the importing file's directory and `scripts/` (for a relative import, its
    package). `from a import b` offers both `a` and `a.b`."""
    here = posixpath.dirname(rel)
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            offered = [(0, alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            offered = [(node.level, module)] if module else []
            offered += [(node.level, f"{module}.{a.name}" if module else a.name) for a in node.names if a.name != "*"]
        else:
            continue
        for level, name in offered:
            path = name.replace(".", "/")
            if level:
                base = here
                for _ in range(level - 1):
                    base = posixpath.dirname(base)
                bases = [base]
            else:
                bases = ["", here, "scripts"]
            for base in bases:
                hit = next((c for c in (posixpath.join(base, path) + ".py", posixpath.join(base, path, "__init__.py"))
                            if c in files), None)
                if hit:
                    if hit != rel:
                        found.add(hit)
                    break
    return found


_TS_SPEC = re.compile(r"""(?:\bfrom\s+|\bimport\(\s*)"(\.{1,2}/[^"]+)\"""")


def _typescript_targets(rel: str, source: str, files: set[str]) -> set[str]:
    """The generator writes only explicit relative specifiers, so path arithmetic resolves them."""
    found = set()
    for spec in _TS_SPEC.findall(source):
        target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), spec)) + ".ts"
        if target in files and target != rel:
            found.add(target)
    return found


def _named_targets(rel: str, source: str, files: set[str]) -> set[str]:
    """A string constant ending in `.py` names a script: itself when it is a file of the tree, else
    `scripts/<it>` when it has no `/` and that is one."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
            name = node.value
            target = name if name in files else f"scripts/{name}" if "/" not in name else None
            if target in files and target != rel:
                found.add(target)
    return found


def _oracle_runs(root: Path, imports: set[tuple[str, str]]) -> set[tuple[str, str]]:
    """The `RUNS` edges: a pair already joined by an import has its IMPORTS edge only."""
    files = _tree_files(root)
    runs = set()
    for rel in files:
        if rel.endswith(".py"):
            runs |= {(rel, t) for t in _named_targets(rel, (root / rel).read_text(encoding="utf-8"), files)}
    return runs - imports


def _oracle_edges(root: Path) -> set[tuple[str, str]]:
    files = _tree_files(root)
    edges = set()
    for rel in files:
        source = (root / rel).read_text(encoding="utf-8")
        read = _python_targets if rel.endswith(".py") else _typescript_targets
        targets = read(rel, source, files)
        edges |= {(rel, target) for target in targets}
    return edges


# ── The generator ─────────────────────────────────────────────────────────────


class Tree:
    """A repository the steps edit. Python files: two at the root, two in `lib/`, two in `scripts/`;
    TypeScript files: two in `web/`, two in `web/ui/`. Every stem is unique, so a bare name means
    one file."""

    def __init__(self, root: Path, rng: random.Random) -> None:
        self.root, self.rng, self.counter = root, rng, 0
        py = ["tool.py", "main.py", "lib/util.py", "lib/core.py", "scripts/run.py", "scripts/helper.py"]
        ts = ["web/a.ts", "web/b.ts", "web/ui/c.ts", "web/ui/d.ts"]
        for rel in py:
            lines = [self.py_import(rel, t) for t in rng.sample([p for p in py if p != rel], 2)]
            lines.append(f"import lib.later_{Path(rel).stem}")  # resolves once E5 makes the file
            self.write(rel, lines, [f"f_{Path(rel).stem}"])
        for rel in ts:
            others = [t for t in ts if t != rel]
            first, second = rng.sample(others, 2)
            self.write(rel, [self.ts_export(rel, first), self.ts_dynamic(rel, second)], [f"t_{Path(rel).stem}"])

    # writing

    def write(self, rel: str, imports: list[str], symbols: list[str]) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith(".py"):
            body = "".join(f"def {s}():\n    return 1\n" for s in symbols)
        else:
            body = "".join(f"export function {s}() {{ return 1; }}\n" for s in symbols)
        path.write_text("\n".join(imports) + "\n" + body, encoding="utf-8")

    def lines(self, rel: str) -> list[str]:
        return (self.root / rel).read_text(encoding="utf-8").splitlines()

    def set_lines(self, rel: str, lines: list[str]) -> None:
        (self.root / rel).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def files(self, suffix: str) -> list[str]:
        return sorted(f for f in _tree_files(self.root) if f.endswith(suffix))

    def fresh_stem(self) -> str:
        self.counter += 1
        return f"n{self.counter}"

    # import lines

    @staticmethod
    def py_import(importer: str, target: str) -> str:
        folder, stem = posixpath.dirname(target), Path(target).stem
        if folder in ("", "scripts") or folder == posixpath.dirname(importer):
            return f"import {stem}"          # a bare name: the root, the importer's directory, scripts/
        return f"import {folder.replace('/', '.')}.{stem}"

    @staticmethod
    def _spec(importer: str, target: str) -> str:
        spec = posixpath.relpath(target[: -len(".ts")], posixpath.dirname(importer))
        return spec if spec.startswith("..") else f"./{spec}"

    def ts_export(self, importer: str, target: str) -> str:
        return f'export {{ t_{Path(target).stem} as x{self.fresh_stem()} }} from "{self._spec(importer, target)}";'

    def ts_dynamic(self, importer: str, target: str) -> str:
        return f'export const m{self.fresh_stem()} = await import("{self._spec(importer, target)}");'

    def import_lines(self, rel: str) -> list[int]:
        starts = ("import ", "from ", "export {", "export const")
        return [i for i, line in enumerate(self.lines(rel)) if line.startswith(starts)]


def _e1(t: Tree) -> bool:
    """add an import of an existing file to an existing file"""
    suffix = t.rng.choice([".py", ".ts"])
    importer, target = t.rng.sample(t.files(suffix), 2)
    line = t.py_import(importer, target) if suffix == ".py" else t.ts_export(importer, target)
    t.set_lines(importer, [line, *t.lines(importer)])
    return True


def _e2(t: Tree) -> bool:
    """remove one import line (P4-R8)"""
    candidates = [(rel, i) for rel in t.files("") for i in t.import_lines(rel)]
    if not candidates:
        return False
    rel, i = t.rng.choice(candidates)
    lines = t.lines(rel)
    del lines[i]
    t.set_lines(rel, lines)
    return True


def _e3(t: Tree) -> bool:
    """rename a file, leaving its importers unchanged (their edges must go)"""
    rel = t.rng.choice(t.files(""))
    new = posixpath.join(posixpath.dirname(rel), t.fresh_stem() + Path(rel).suffix)
    (t.root / rel).rename(t.root / new)
    return True


def _e4(t: Tree) -> bool:
    """delete a file"""
    files = t.files("")
    if len(files) <= 4:
        return False
    (t.root / t.rng.choice(files)).unlink()
    return True


_DOTTED = re.compile(r"^import ((?:\w+\.)+)(\w+)$")
_BARE = re.compile(r"^import (\w+)$")


def _wanted(t: Tree) -> list[tuple[str, str]]:
    """(importer, the file its unchanged import would resolve to) for each import nothing answers."""
    files = set(t.files(""))
    wanted = []
    for rel in t.files(".py"):
        for line in t.lines(rel):
            m = _DOTTED.match(line)
            if m:
                target = m.group(1).replace(".", "/") + m.group(2) + ".py"
                if target not in files and not target.startswith("scripts/"):
                    wanted.append((rel, target))
    return wanted


def _e5(t: Tree) -> bool:
    """add a new file that an existing, unchanged file already imports by name (its edge must appear)"""
    wanted = _wanted(t)
    if not wanted:
        return False
    _importer, target = t.rng.choice(wanted)
    if any(Path(f).stem == Path(target).stem for f in t.files("")):
        return False
    t.write(target, [], [f"f_{Path(target).stem}"])
    return True


def _e6(t: Tree) -> bool:
    """replace `import x` with `from pkg import x` reaching the same file, and the reverse"""
    candidates = []
    for rel in t.files(".py"):
        for i, line in enumerate(t.lines(rel)):
            m = _DOTTED.match(line)
            if m:
                candidates.append((rel, i, f"from {m.group(1)[:-1]} import {m.group(2)}"))
            m2 = re.match(r"^from ([\w.]+) import (\w+)$", line)
            if m2:
                candidates.append((rel, i, f"import {m2.group(1)}.{m2.group(2)}"))
    if not candidates:
        return False
    rel, i, replacement = t.rng.choice(candidates)
    lines = t.lines(rel)
    lines[i] = replacement
    t.set_lines(rel, lines)
    return True


def _e7(t: Tree) -> bool:
    """change a file's bytes without changing its imports"""
    rel = t.rng.choice(t.files(""))
    stem = t.fresh_stem()
    extra = f"def g_{stem}():\n    return 2" if rel.endswith(".py") else f"export function g_{stem}() {{ return 2; }}"
    t.set_lines(rel, [*t.lines(rel), extra])
    return True


def _e8(t: Tree) -> bool:
    """TypeScript: swap `export … from "./a"` for `await import("./a")`, and the reverse"""
    candidates = []
    for rel in t.files(".ts"):
        for i, line in enumerate(t.lines(rel)):
            m = re.match(r'^export \{ \w+ as \w+ \} from "([^"]+)";$', line)
            if m:
                candidates.append((rel, i, f'export const m{t.fresh_stem()} = await import("{m.group(1)}");'))
            m2 = re.match(r'^export const \w+ = await import\("([^"]+)"\);$', line)
            if m2:
                candidates.append((rel, i, f'export {{ t_x as x{t.fresh_stem()} }} from "{m2.group(1)}";'))
    if not candidates:
        return False
    rel, i, replacement = t.rng.choice(candidates)
    lines = t.lines(rel)
    lines[i] = replacement
    t.set_lines(rel, lines)
    return True


def _e9(t: Tree) -> bool:
    """move a file from the root into `scripts/` while a file outside `scripts/` imports it by bare name"""
    roots = [f for f in t.files(".py") if "/" not in f]
    outside = [f for f in t.files(".py") if not f.startswith("scripts/")]
    if not roots:
        return False
    rel = t.rng.choice(roots)
    importers = [f for f in outside if f != rel]
    if not importers:
        return False
    stem = Path(rel).stem
    if not any(f"import {stem}" == line for f in importers for line in t.lines(f)):
        importer = t.rng.choice(importers)
        t.set_lines(importer, [f"import {stem}", *t.lines(importer)])
    (t.root / "scripts").mkdir(exist_ok=True)
    (t.root / rel).rename(t.root / "scripts" / rel)
    return True


_NAMED = re.compile(r'^RUN_\w+ = "([^"]+)"$')


def _e10(t: Tree) -> bool:
    """add and remove a string constant naming a script by path (a `RUNS` edge)"""
    py = t.files(".py")
    named = [(rel, i) for rel in py for i, line in enumerate(t.lines(rel)) if _NAMED.match(line)]
    if named and t.rng.random() < 0.5:
        rel, i = t.rng.choice(named)
        lines = t.lines(rel)
        del lines[i]
        t.set_lines(rel, lines)
        return True
    importer, target = t.rng.sample(py, 2)
    name = Path(target).name if target.startswith("scripts/") and t.rng.random() < 0.5 else target
    t.set_lines(importer, [*t.lines(importer), f'RUN_{t.fresh_stem()} = "{name}"'])
    return True


def _e11(t: Tree) -> bool:
    """corrupt the committed graph by adding an edge no file has, without touching any file"""
    path = t.root / GRAPH
    if not path.is_file():
        return False
    graph = json.loads(path.read_text(encoding="utf-8"))
    files = [n["id"] for n in graph["nodes"] if n.get("node_type") == "CodebaseFile"]
    have = {(e["source"], e["target"]) for e in graph["edges"]}
    missing = [(s, d) for s in files for d in files if s != d and (s, d) not in have]
    if not missing:
        return False
    source, target = t.rng.choice(missing)
    graph["edges"].append({"source": source, "target": target, "edge_type": "IMPORTS"})
    path.write_text(json.dumps(graph), encoding="utf-8")
    return True


def _e12(t: Tree) -> bool:
    """rewrite a file with the same bytes at a different time, and with different bytes at the same time"""
    py = t.files(".py")
    same = t.rng.choice(py)
    path = t.root / same
    data = path.read_bytes()
    st = path.stat()
    path.write_bytes(data)
    os.utime(path, (st.st_atime + 7, st.st_mtime + 7))
    changed = t.rng.choice(py)
    path = t.root / changed
    st = path.stat()
    others = [f for f in py if f != changed]
    lines = [line for line in t.lines(changed) if not line.startswith(("import ", "from "))]
    t.set_lines(changed, [t.py_import(changed, t.rng.choice(others)), *lines])
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))  # the time a cache keyed by mtime would trust
    return True


_STEP = {"E1": _e1, "E2": _e2, "E3": _e3, "E4": _e4, "E5": _e5, "E6": _e6, "E7": _e7, "E8": _e8, "E9": _e9,
         "E10": _e10, "E11": _e11, "E12": _e12}


def _generate(root: Path, seed: int, after_step=None) -> list[str]:
    """Apply STEPS_PER_SEED steps to a new repository at `root`; call `after_step(name)` after each.
    A step whose precondition does not hold is drawn again."""
    rng = random.Random(seed)  # noqa: S311 -- a seeded generator of test edits, not a secret
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    tree = Tree(root, rng)
    if after_step:
        after_step("start")
    ran: list[str] = []
    while len(ran) < STEPS_PER_SEED:
        name = rng.choice(STEPS)
        if not _STEP[name](tree):
            continue
        ran.append(name)
        if after_step:
            after_step(name)
    return ran


# ── The checks ────────────────────────────────────────────────────────────────


def _fresh_build(root: Path, scratch: Path) -> str:
    """The tree copied to an empty directory, with no graph, no cache and new file times."""
    shutil.rmtree(scratch, ignore_errors=True)
    shutil.copytree(root, scratch, ignore=shutil.ignore_patterns(".git", ".agent-rfc"), copy_function=shutil.copy)
    return map_codebase.serialise(map_codebase.build_graph(scratch))


def _imports(text: str) -> set[tuple[str, str]]:
    return {(e["source"], e["target"]) for e in json.loads(text)["edges"] if e["edge_type"] == "IMPORTS"}


def _runs(text: str) -> set[tuple[str, str]]:
    return {(e["source"], e["target"]) for e in json.loads(text)["edges"] if e["edge_type"] == "RUNS"}


def test_any_edit_sequence_builds_what_a_fresh_tree_builds(tmp_path, monkeypatch):
    seen = {"IMPORTS": 0, "RUNS": 0}
    for seed in SEEDS:
        root = tmp_path / f"seed{seed}"
        root.mkdir()
        monkeypatch.chdir(root)

        def check(name: str, root: Path = root, seed: int = seed) -> None:
            map_codebase.run_map()  # after E11 too: it edited the graph, not the tree, so the edge must go
            written = (root / GRAPH).read_text(encoding="utf-8")
            where = f"seed {seed}, after {name}"
            assert written == _fresh_build(root, tmp_path / "fresh"), f"(a) not what a fresh tree builds, {where}"
            imports = _oracle_edges(root)
            assert _imports(written) == imports, f"(b) not the imports the code has, {where}"
            assert _runs(written) == _oracle_runs(root, imports), f"(b) not the scripts the code names, {where}"
            seen["IMPORTS"] += len(imports)
            seen["RUNS"] += len(_runs(written))
            map_codebase.run_map()
            assert (root / GRAPH).read_text(encoding="utf-8") == written, f"(c) a second run changed the graph, {where}"

        _generate(root, seed, check)
    assert seen["IMPORTS"] and seen["RUNS"], f"the comparison saw no edge of a kind: {seen}"


def test_the_generator_makes_every_step(tmp_path):
    ran: set[str] = set()
    for seed in SEEDS:
        root = tmp_path / f"seed{seed}"
        root.mkdir()
        (root / GRAPH).parent.mkdir(parents=True)
        (root / GRAPH).write_text(json.dumps({"nodes": [{"id": "a.py", "node_type": "CodebaseFile"},
                                                         {"id": "b.py", "node_type": "CodebaseFile"}],
                                              "edges": []}), encoding="utf-8")
        ran |= set(_generate(root, seed))
    assert ran == {"E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12"}


# ── Named cases (P4-R12's two import survivors) ──────────────────────────────


def _edges(root: Path) -> set[tuple[str, str]]:
    return {(e["source"], e["target"]) for e in map_codebase.build_graph(root)["edges"]}


def test_a_scripts_import_from_outside_scripts_resolves(tmp_path):
    """`import tool` in `lib/x.py` reaches `scripts/tool.py`, which the scripts put on `sys.path`."""
    (tmp_path / "lib").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "lib/x.py").write_text("import tool\n")
    (tmp_path / "scripts/tool.py").write_text("X = 1\n")
    assert _edges(tmp_path) == {("lib/x.py", "scripts/tool.py")}


def test_export_from_and_dynamic_import_each_make_an_edge(tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "web/one.ts").write_text('export { a } from "./a";\n')
    (tmp_path / "web/two.ts").write_text('export const m = await import("./b");\n')
    (tmp_path / "web/a.ts").write_text("export const a = 1;\n")
    (tmp_path / "web/b.ts").write_text("export const b = 1;\n")
    assert _edges(tmp_path) == {("web/one.ts", "web/a.ts"), ("web/two.ts", "web/b.ts")}


def test_the_graph_holds_no_clock_value(tmp_path, monkeypatch):
    """`last_modified` was a file mtime and `created_at` a guardrail's first-seen time: two builds of
    one tree differed, so the check compared a "shape" instead of the bytes committed."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_text("import helper\n")
    (tmp_path / "helper.py").write_text("X = 1\n")
    (tmp_path / ".agent-rfc/designs").mkdir(parents=True)
    (tmp_path / ".agent-rfc/designs/one.md").write_text("# One\n")
    first = map_codebase.serialise(map_codebase.build_graph(tmp_path))
    map_codebase.run_map()
    time.sleep(1.1)
    os.utime(tmp_path / "app.py")
    second = map_codebase.serialise(map_codebase.build_graph(tmp_path))
    map_codebase.run_map()
    assert first == second == (tmp_path / GRAPH).read_text(encoding="utf-8")
    for node in json.loads(first)["nodes"]:
        assert "last_modified" not in node and "created_at" not in node, node

    from local_knowledge_graph import AgentKnowledgeGraph
    kg = AgentKnowledgeGraph()
    kg.upsert_file("other.py", language="python")
    kg.upsert_guardrail("rfc:two.md", "Two", ".agent-rfc/two.md")
    written = json.loads((tmp_path / GRAPH).read_text(encoding="utf-8"))
    for node in written["nodes"]:
        assert "last_modified" not in node and "created_at" not in node, node


def test_the_parse_cache_never_answers_for_other_bytes(tmp_path, monkeypatch):
    """The cache is keyed by each file's sha256 and holds no edge: a file rewritten at its old mtime
    parses again (E12), and a new file an unchanged one imports gets its edge (E5)."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    app = tmp_path / "app.py"
    app.write_text("import one\n")
    (tmp_path / "one.py").write_text("X = 1\n")
    (tmp_path / "two.py").write_text("Y = 1\n")
    assert map_codebase.run_map()["upserted"] == 3
    assert map_codebase.run_map()["unchanged"] == 3
    st = app.stat()
    app.write_text("import two\n")
    os.utime(app, ns=(st.st_atime_ns, st.st_mtime_ns))
    (tmp_path / "three.py").write_text("import gone\n")
    map_codebase.run_map()
    (tmp_path / "gone.py").write_text("Z = 1\n")
    stats = map_codebase.run_map()
    assert _imports((tmp_path / GRAPH).read_text(encoding="utf-8")) == {("app.py", "two.py"), ("three.py", "gone.py")}
    assert stats["unchanged"] == 4 and stats["upserted"] == 1


def test_an_unreadable_cache_is_no_cache(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_text("X = 1\n")
    map_codebase.run_map()
    cache = map_codebase._cache_path(tmp_path)
    assert cache is not None and cache.is_file() and ".git" in cache.parts
    cache.write_text("{not json")
    assert map_codebase.run_map()["upserted"] == 1
    cache.write_text(json.dumps({"parser_version": map_codebase.PARSER_VERSION - 1,
                                 "files": json.loads(cache.read_text())["files"]}))
    assert map_codebase.run_map()["upserted"] == 1


def test_outside_a_git_checkout_there_is_no_cache(tmp_path):
    assert map_codebase._cache_path(tmp_path) is None
    assert map_codebase.load_cache(tmp_path) == {}


@pytest.mark.parametrize("kind", ["ProductionIncident"])
def test_nodes_the_walk_does_not_own_are_carried_over(tmp_path, monkeypatch, kind):
    """A ProductionIncident and its CAUSED_INCIDENT edge are another tool's data; an edge whose file
    end is gone goes with it."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_text("X = 1\n")
    (tmp_path / "old.py").write_text("Y = 1\n")
    map_codebase.run_map()
    graph = json.loads((tmp_path / GRAPH).read_text())
    graph["nodes"] += [{"id": "INC-1", "node_type": kind, "event": "e"}, {"id": "untyped"}]
    graph["edges"] += [{"source": "app.py", "target": "INC-1", "edge_type": "CAUSED_INCIDENT"},
                       {"source": "old.py", "target": "INC-1", "edge_type": "CAUSED_INCIDENT"},
                       {"source": "app.py", "target": "old.py", "type": "IMPORTS"}]  # an older writer's key
    (tmp_path / GRAPH).write_text(json.dumps(graph))
    (tmp_path / "old.py").unlink()
    map_codebase.run_map()
    graph = json.loads((tmp_path / GRAPH).read_text())
    assert {"id": "INC-1", "node_type": kind, "event": "e"} in graph["nodes"]
    assert "untyped" not in {n["id"] for n in graph["nodes"]}, "a node with no type is nobody's to keep"
    assert graph["edges"] == [{"source": "app.py", "target": "INC-1", "edge_type": "CAUSED_INCIDENT"}]
    (tmp_path / "old.py").write_text("Y = 1\n")
    graph["edges"].append({"source": "app.py", "target": "old.py", "type": "IMPORTS"})
    (tmp_path / GRAPH).write_text(json.dumps(graph))
    map_codebase.run_map()
    assert json.loads((tmp_path / GRAPH).read_text())["edges"] == graph["edges"][:1], \
        "an import edge is the walk's, whichever key names its type"


def test_an_import_of_a_file_git_ignores_makes_no_edge(tmp_path):
    """An edge's two ends are nodes. The old walk made a node for any file an import reached, so a
    relative import of an ignored build output put a file git does not hold into the graph, present
    on a machine that had built it and absent on a fresh runner."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text("gen.ts\n")
    (tmp_path / "a.ts").write_text('import { g } from "./gen";\nimport { b } from "./b";\n')
    (tmp_path / "gen.ts").write_text("export const g = 1;\n")
    (tmp_path / "b.ts").write_text("export const b = 1;\n")
    graph = map_codebase.build_graph(tmp_path)
    ids = {n["id"] for n in graph["nodes"]}
    assert ids == {"a.ts", "b.ts"}
    assert graph["edges"] == [{"source": "a.ts", "target": "b.ts", "edge_type": "IMPORTS"}]


# ── P4-R9: a script named by path is a dependent ─────────────────────────────


def test_a_script_named_by_path_is_a_dependent(tmp_path):
    """`agentsmith/cli.py` runs `scripts/process_gate.py` by path and imports nothing of it, so a
    change to the script did not put the CLI in the review's scope."""
    from gate_kg import impact

    (tmp_path / "scripts").mkdir()
    (tmp_path / "app").mkdir()
    (tmp_path / "scripts/tool.py").write_text("X = 1\n")
    (tmp_path / "app/by_path.py").write_text('import sys\nARGV = [sys.executable, "scripts/tool.py"]\n')
    (tmp_path / "app/joined.py").write_text('from pathlib import Path\nTOOL = Path("scripts") / "tool.py"\n')
    (tmp_path / "app/unrelated.py").write_text('NAME = "other.py"\n')
    graph = map_codebase.build_graph(tmp_path)
    assert impact(graph, ["scripts/tool.py"]).files == ["app/by_path.py", "app/joined.py", "scripts/tool.py"]
    assert {(e["source"], e["edge_type"]) for e in graph["edges"]} == {("app/by_path.py", "RUNS"),
                                                                       ("app/joined.py", "RUNS")}


def test_a_file_that_imports_and_names_a_script_has_one_edge(tmp_path):
    """Two edges between one pair would collapse into one in any reader that loads a simple digraph
    (`AgentKnowledgeGraph`), so the import's edge is the one kept."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/tool.py").write_text("X = 1\n")
    (tmp_path / "scripts/caller.py").write_text('import tool\nPATH = "tool.py"\n')
    edges = map_codebase.build_graph(tmp_path)["edges"]
    assert edges == [{"source": "scripts/caller.py", "target": "scripts/tool.py", "edge_type": "IMPORTS"}]


def test_a_name_that_is_not_a_file_of_the_tree_makes_no_edge(tmp_path):
    (tmp_path / "scripts").mkdir()
    names = 'SELF = "scripts/tool.py"\nGONE = "scripts/gone.py"\nDIR = "lib/tool.py"\n'
    (tmp_path / "scripts/tool.py").write_text(names)
    assert map_codebase.build_graph(tmp_path)["edges"] == []
