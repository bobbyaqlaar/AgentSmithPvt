"""The CLI's sibling modules import one way (.agent-rfc/designs/split-cli.md).

`cli_scaffold` ← `cli_tenant` ← `cli_conformance` / `cli_parser` ← `cli`.
Read from the source, function-local imports included: a deferred import is
still a cycle, only one that waits for a caller to find it. The siblings reach
the facade (`agentsmith.cli`) at call time on purpose — that is how a test's
patch on `agentsmith.cli` still lands — so the facade is outside this graph.
"""

from __future__ import annotations

import ast
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent

# Each sibling, and the siblings it may import. Nothing else.
ALLOWED = {
    "cli_scaffold": set(),
    "cli_tenant": {"cli_scaffold"},
    "cli_conformance": {"cli_scaffold", "cli_tenant"},
    "cli_parser": {"cli_scaffold", "cli_tenant"},
}


def _sibling_imports(module: str) -> set[str]:
    tree = ast.parse((PKG / f"{module}.py").read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            name = node.module.removeprefix("agentsmith.")
            if name in ALLOWED:
                found.add(name)
        elif isinstance(node, ast.Import):
            found.update(a.name.removeprefix("agentsmith.") for a in node.names
                         if a.name.removeprefix("agentsmith.") in ALLOWED)
    return found


def test_every_sibling_imports_only_downward():
    wrong = {m: sorted(_sibling_imports(m) - ALLOWED[m]) for m in ALLOWED}
    assert not any(wrong.values()), f"a CLI sibling imports upward or sideways: {wrong}"


def test_the_facade_lookup_has_one_home():
    """`_cli_attr` decides which object a patched test sees; two copies can disagree."""
    homes = [m for m in ALLOWED
             if any(isinstance(n, ast.FunctionDef) and n.name == "_cli_attr"
                    for n in ast.walk(ast.parse((PKG / f"{m}.py").read_text(encoding="utf-8"))))]
    assert homes == ["cli_scaffold"], homes
