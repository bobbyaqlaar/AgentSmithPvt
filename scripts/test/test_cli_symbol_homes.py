"""A file that names `agentsmith/cli.py` as a symbol's home names the file that defines it.

The split of `agentsmith/cli.py` (design split-cli) moved definitions into
`agentsmith/cli_*.py` siblings and left `cli.py` re-exporting them. Code that
imports `agentsmith.cli` still works; anything that reads the source, or tells a
reader where to look, does not: `portal/test/catalogs.test.ts` parsed `STACKS`
out of `cli.py` and failed CI on #169, and comments in a contract and the gate
hook kept sending readers to the old file.

The oracle is the modules' own syntax trees: a name counts as defined in a file
only when the file binds it at top level (`def`, `class`, assignment), never by
import. Every mention of `agentsmith/cli.py` followed by an identifier that a
sibling defines and `cli.py` does not is a stale pointer.
"""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MENTION = re.compile(r"agentsmith/cli\.py(?:'s)?[\s\"',`]+([A-Za-z_]\w*)")


def _defined(path: Path) -> set[str]:
    """Names a module binds at top level itself; imported names are not its own."""
    names: set[str] = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names |= {t.id for t in targets if isinstance(t, ast.Name)}
    return names


def _homes() -> dict[str, str]:
    """Each name a sibling defines and cli.py does not, with the sibling that defines it."""
    own = _defined(REPO / "agentsmith/cli.py")
    homes: dict[str, str] = {}
    for sibling in sorted((REPO / "agentsmith").glob("cli_*.py")):
        for name in _defined(sibling) - own:
            homes.setdefault(name, f"agentsmith/{sibling.name}")
    return homes


def _tracked_text() -> list[str]:
    files = subprocess.run(
        ["git", "-C", str(REPO), "ls-files"], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    # Markdown and .agent-rfc/ are history: a design or review records where a name was.
    return [
        f
        for f in files
        if not f.endswith(".md") and not f.startswith(".agent-rfc/")
    ]


def stale_pointers() -> list[str]:
    homes = _homes()
    found = []
    for rel in _tracked_text():
        try:
            text = (REPO / rel).read_text(encoding="utf-8")
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for match in MENTION.finditer(line):
                name = match.group(1)
                if name in homes:
                    found.append(f"{rel}:{lineno}: {name} lives in {homes[name]}, not agentsmith/cli.py")
    return found


def test_the_oracle_sees_the_split():
    # The split moved these; if the oracle stopped seeing them, the check below would pass on nothing.
    homes = _homes()
    assert homes.get("STACKS") == "agentsmith/cli_tenant.py"
    assert homes.get("looks_like_framework") == "agentsmith/cli_tenant.py"
    assert "main" not in homes  # defined in cli.py itself


def test_the_mention_reader_finds_each_form():
    # The path is assembled, not written out, so this file is scanned like any other.
    cli = "agentsmith/" + "cli.py"
    for line, name in [
        (f"narrower than {cli} TENANT_ID_PATTERN, so", "TENANT_ID_PATTERN"),
        (f"# as {cli} looks_like_framework asks.", "looks_like_framework"),
        (f"{cli}'s WORKFLOWS list", "WORKFLOWS"),
        (f'pythonTuple("{cli}", "STACKS")', "STACKS"),
        (f"(`{cli}` WORKFLOWS)", "WORKFLOWS"),
    ]:
        assert [m.group(1) for m in MENTION.finditer(line)] == [name], line


def test_no_file_names_cli_py_as_home_of_a_moved_symbol():
    stale = stale_pointers()
    assert not stale, "\n".join(stale)
