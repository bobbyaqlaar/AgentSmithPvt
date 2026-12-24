"""
scripts/test/test_kg_drift_gate.py — the Knowledge Graph gate detects drift.

`--check-kg` regenerated the graph and then asserted things about the graph it
had just written, so it only ever proved the mapper runs. A committed graph 703
lines behind the code passed it every time (observed 2026-08-24). It then
compared what the same additive walk made of the committed graph, so 94 edges no
file made passed it (P4-R8).

The gate now compares the committed graph, byte for byte after `serialise`, with
a build of the tree from nothing (invariant 3, "Rebuild, don't add"). It counts
only GIT-TRACKED files because the mapper also maps untracked files no ignore
rule covers, which a fresh runner does not have. The graph holds no clock value,
so nothing else needs leaving out: the "shape" these tests used to pin, which
dropped `last_modified` and `created_at` and sorted symbols, is gone with them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from _shared import load_script

import map_codebase

TRACKED = {"scripts/a.py", "scripts/b.py", ".agent-rfc/designs/d.md", ".agent-rfc/reviews/r.md"}
GRAPH = Path(".agent-rfc/fixtures/knowledge_graph.json")


@pytest.fixture
def vs():
    return load_script("verify_system")


def _graph(symbols: list[str], rails: list[dict] | None = None, extra: list[dict] | None = None) -> dict:
    return {
        "nodes": [
            {"id": "scripts/a.py", "node_type": "CodebaseFile", "language": "python", "symbols": symbols},
            {"id": "scripts/b.py", "node_type": "CodebaseFile", "language": "python", "symbols": []},
            *(rails or []),
            *(extra or []),
        ],
        "edges": [{"source": "scripts/a.py", "target": "scripts/b.py", "edge_type": "IMPORTS"}],
    }


def _seen(vs, graph: dict) -> str:
    """What the check compares of a graph."""
    return map_codebase.serialise(vs.tracked_only(graph, TRACKED))


def _rail(path: str, title: str = "A design", pillar: str | None = None) -> dict:
    """A Guardrail node as the mapper writes one: `source_file` is the document's
    repository-relative path, and the id is that path without `.agent-rfc/`."""
    return {
        "id": "rfc:" + path.split(".agent-rfc/", 1)[-1],
        "node_type": "Guardrail",
        "title": title,
        "source_file": path,
        "pillar": pillar,
    }


# ── What is compared ─────────────────────────────────────────────────────────


def test_a_new_symbol_is_a_difference(vs) -> None:
    """Code gained a function and nobody regenerated — the case the gate is for."""
    assert _seen(vs, _graph(["f"])) != _seen(vs, _graph(["f", "g"]))


def test_node_and_edge_order_is_not_a_difference(vs) -> None:
    """Order is an artifact of a walk, not of content: `serialise` writes one order."""
    graph = _graph(["f"])
    turned = {"nodes": list(reversed(graph["nodes"])), "edges": list(reversed(graph["edges"]))}
    assert _seen(vs, graph) == _seen(vs, turned)


def test_untracked_nodes_are_excluded(vs) -> None:
    """The mapper maps untracked files no ignore rule covers, so a graph built on a
    machine that has run `next build` carries portal/next-env.d.ts, and one that has
    run `delivery evidence` a Guardrail from a generated file — with an ABSOLUTE path
    in it. Comparing those failed on every CI run, which is a worse gate than the weak
    one it replaced, because the fix is to delete it."""
    polluted = _graph(["f"], extra=[
        {"id": "portal/next-env.d.ts", "node_type": "CodebaseFile", "language": "typescript", "symbols": ["G"]},
        {"id": "rfc:fixtures/delivery_evidence.md", "node_type": "Guardrail",
         "source_file": "/Users/someone/checkout/.agent-rfc/fixtures/delivery_evidence.md"},
    ])
    polluted["edges"].append({"source": "scripts/a.py", "target": "portal/next-env.d.ts", "edge_type": "IMPORTS"})
    assert _seen(vs, polluted) == _seen(vs, _graph(["f"]))


# ── Guardrail nodes: tracked ones are compared, generated ones are not ───────
#
# The gate reported "✅ knowledge_graph.json is up to date with the code" over a
# graph missing rfc:reviews/design-tree-drift-is-a-pytest-test.md (beeb838,
# 2026-10-26), and 11 CI checks passed over it, because the shape excluded the
# whole Guardrail node type. The exclusion existed for untracked, GENERATED rfc
# docs; these pin the narrower rule that replaced it.


def test_a_removed_guardrail_is_a_difference(vs) -> None:
    """The exact shape of beeb838: the review file is tracked and its node absent."""
    both = _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md"), _rail(".agent-rfc/reviews/r.md")])
    one = _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md")])
    assert _seen(vs, both) != _seen(vs, one)


def test_a_retitled_guardrail_is_a_difference(vs) -> None:
    before = _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md", title="The old name")])
    after = _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md", title="The new name")])
    assert _seen(vs, before) != _seen(vs, after)


def test_a_changed_pillar_is_a_difference(vs) -> None:
    p2 = _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md", pillar="2")])
    p7 = _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md", pillar="7")])
    assert _seen(vs, p2) != _seen(vs, p7)


def test_untracked_and_absolute_path_guardrails_are_excluded(vs) -> None:
    """`agentsmith delivery evidence` writes .agent-rfc/fixtures/delivery_evidence.md,
    which is gitignored; and _git_tracked_files returns repo-relative paths, so an
    absolute one is never a member."""
    without = _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md")])
    with_generated = _graph(["f"], rails=[
        _rail(".agent-rfc/designs/d.md"),
        _rail(".agent-rfc/fixtures/delivery_evidence.md", title="Delivery evidence"),
        _rail("/Users/someone/repo/.agent-rfc/fixtures/other.md"),
    ])
    assert _seen(vs, without) == _seen(vs, with_generated)


def test_guardrails_are_actually_compared(vs) -> None:
    """Guards the guard: every assertion above compares two results, so all of them
    would pass over a comparison that dropped guardrails entirely. This one looks."""
    seen = _seen(vs, _graph(["f"], rails=[_rail(".agent-rfc/designs/d.md", title="A design")]))
    assert "rfc:designs/d.md" in seen and "A design" in seen


# ── The check, in a repository the test builds ───────────────────────────────


@pytest.fixture
def repo(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "app.py").write_text("import helper\n\ndef main():\n    return 1\n")
    (tmp_path / "helper.py").write_text("def util():\n    return 2\n")
    (tmp_path / ".agent-rfc/designs").mkdir(parents=True)
    (tmp_path / ".agent-rfc/designs/one.md").write_text("# One\n")
    (tmp_path / "scripts").mkdir()
    for name in ("map_codebase", "verify_system", "local_knowledge_graph"):  # the nodes check_kg expects
        (tmp_path / "scripts" / f"{name}.py").write_text("X = 1\n")
    map_codebase.run_map()
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    return tmp_path


def _status(repo: Path) -> str:
    return subprocess.run(["git", "-C", str(repo), "status", "--short"],
                          capture_output=True, text=True, check=True).stdout


def test_a_check_on_a_current_graph_changes_no_file(vs, repo) -> None:
    """A deterministic build regenerates a current graph byte for byte, so the check
    never dirties the tree. New file times are not new content (`actions/checkout`
    stamps every file)."""
    for path in repo.rglob("*.py"):
        os.utime(path, (1, 1))
    assert vs.check_kg_fresh() is True
    assert vs.check_kg() is True
    assert _status(repo) == "".join(f"A  {path}\n" for path in (
        ".agent-rfc/designs/one.md", ".agent-rfc/fixtures/knowledge_graph.json", "app.py", "helper.py",
        "scripts/local_knowledge_graph.py", "scripts/map_codebase.py", "scripts/verify_system.py"))


def test_the_check_fails_on_an_edge_no_file_has(vs, repo, capsys) -> None:
    """No file changed, so a walk that started from the committed graph kept the
    invented edge (E11, P4-R8). The check names it and regenerates the graph."""
    graph = json.loads((repo / GRAPH).read_text())
    graph["edges"].append({"source": "helper.py", "target": "app.py", "edge_type": "IMPORTS"})
    (repo / GRAPH).write_text(json.dumps(graph))
    assert vs.check_kg_fresh() is False
    assert "edge helper.py → app.py (IMPORTS): only in the committed graph" in capsys.readouterr().out
    assert vs.check_kg_fresh() is True, "regenerated in place, so a second run passes"


def test_the_full_check_fails_on_a_stale_graph_and_regenerates_it(vs, repo) -> None:
    (repo / "helper.py").write_text("def util():\n    return 2\n\ndef more():\n    return 3\n")
    assert vs.check_kg() is False
    assert vs.check_kg() is True


def test_a_clock_value_in_the_committed_graph_is_a_difference(vs, repo) -> None:
    """A graph written by the old walk carries `last_modified`; it is not what the tree builds."""
    graph = json.loads((repo / GRAPH).read_text())
    graph["nodes"][0]["last_modified"] = "2026-12-17T23:00:20Z"
    (repo / GRAPH).write_text(json.dumps(graph))
    assert vs.check_kg_fresh() is False


def test_an_unreadable_graph_is_stale_not_absent(vs, repo, capsys) -> None:
    (repo / GRAPH).write_text("{not json")
    assert vs.check_kg_fresh() is False
    assert "cannot be read" in capsys.readouterr().out


def test_a_missing_graph_passes_with_a_warning(vs, repo, capsys) -> None:
    (repo / GRAPH).unlink()
    assert vs.check_kg_fresh() is True
    assert "no .agent-rfc/fixtures/knowledge_graph.json yet" in capsys.readouterr().out
    assert not (repo / GRAPH).exists(), "the staleness check writes nothing when there is nothing to compare"


def test_nothing_is_compared_when_git_cannot_answer(vs, repo, monkeypatch, capsys) -> None:
    """Treating "git unavailable" as "nothing is tracked" would compare two empty
    graphs and call the committed one current having examined no node."""
    monkeypatch.setattr(vs, "_git_tracked_files", lambda: None)
    assert vs._kg_compare(repo / GRAPH)[0] == "unknown"
    assert vs.check_kg_fresh() is True
    assert "was not compared" in capsys.readouterr().out


def test_the_check_builds_from_nothing_with_no_cache(vs, repo, monkeypatch) -> None:
    """The reference side must not inherit anything a previous run left: no graph, no
    parse cache. A cache entry for other bytes would make the build agree with a stale
    graph."""
    seen: list = []
    real = map_codebase.build_graph

    def spy(root, cache=None):
        seen.append(cache)
        return real(root, cache)

    monkeypatch.setattr(map_codebase, "build_graph", spy)
    vs.check_kg_fresh()
    assert seen == [None]
