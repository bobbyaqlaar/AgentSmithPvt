"""
scripts/test/test_build_loop_playbook.py — invariant I8 of
.agent-rfc/designs/build-loop-cost.md.

`docs/build-loop-playbook.md` is rendered by `generate-ide-config.py --playbook`
from the build-loop group of `docs/review-levers.md` and
`docs/design-review-checklist.md`, for repositories that have no AgentSmith.
It must state every lever of that group, and the two levers its introduction
names from other groups, with the text the lever docs give them; it must name
no AgentSmith command; and the pre-commit hook it publishes must refuse a stale
derived file on every commit route.

The oracle is this file's own parse of the two docs — a line-by-line reader
with its own patterns, sharing nothing with the generator's `_section` /
`_LEVER_LINE` reader — and its own list of AgentSmith verbs. The lever edits
are generated per family and seed; each is checked against the committed copy
(it must drift) and after a re-render (it must match the oracle again).
"""

from __future__ import annotations

import os
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from _shared import load_script

SCRIPT = ROOT / "scripts" / "generate-ide-config.py"
PLAYBOOK = Path("docs") / "build-loop-playbook.md"
LEVERS = Path("docs") / "review-levers.md"
CHECKLIST = Path("docs") / "design-review-checklist.md"

# What a repository without AgentSmith cannot run or open: the CLI, its config
# and record folders, and the scripts behind each gate (case is ignored).
AGENTSMITH_VERBS = (
    "agentsmith", ".agenticframework", ".agent-rfc", "process-gates.json", "process_gate", "gate_sync",
    "ci_tree", "map_codebase", "trace_graph", "mutation_check", "generate-ide-config", "scripts/",
    "gates sync", "gates ready", "gates run", "gate kg",
)

_RULE = re.compile(r"^- `(?P<slug>[^`]+)` — (?P<text>.+)$")
_REFRAME = re.compile(r"^- \*\*`(?P<slug>[^`]+)`\*\* — (?P<text>.+)$")
_WORDS = ("each", "check", "runs", "where", "it", "first", "fails", "and", "a", "file", "is", "built",
          "once", "per", "input", "the", "branch", "commit", "measured", "never", "twice", "plain")


# ── the oracle ───────────────────────────────────────────────────────────────


def _group(text: str, title: str) -> list[str]:
    """The lines of the `## ` section whose heading contains `title`."""
    lines, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = title in line
        elif inside:
            lines.append(line)
    return lines


def _rule_text(text: str) -> str:
    if text.startswith("**(") and ")** " in text:  # a dating mark: `**(2026-12-28)** `
        return text.split(")** ", 1)[1]
    return text


def expected(root: Path) -> dict[str, tuple[str, str]]:
    """{slug: (rule, reframe)} for what the playbook must state, read from the lever docs."""
    levers_text = (root / LEVERS).read_text(encoding="utf-8")
    checklist_text = (root / CHECKLIST).read_text(encoding="utf-8")
    rules = {m["slug"]: _rule_text(m["text"]) for m in map(_RULE.match, levers_text.splitlines()) if m}
    reframes = {m["slug"]: m["text"] for m in map(_REFRAME.match, checklist_text.splitlines()) if m}
    group = _group(levers_text, "The build loop")
    own = [m["slug"] for m in map(_RULE.match, group) if m]
    prose = " ".join(line for line in group if not line.startswith("- "))
    named = [s for s in re.findall(r"`([^`]+)`", prose) if s in rules and s not in own]
    return {slug: (rules[slug].strip(), reframes[slug].strip()) for slug in dict.fromkeys(own + named)}


def mismatches(root: Path) -> list[str]:
    """Every way the playbook at `root` differs from what the lever docs at `root` say it must state."""
    playbook = (root / PLAYBOOK).read_text(encoding="utf-8")
    sections = dict(re.findall(r"^### `([^`]+)`\n(.*?)(?=^##|\Z)", playbook, re.M | re.S))
    want = expected(root)
    problems = [f"{slug}: not in the playbook" for slug in want if slug not in sections]
    problems += [f"{slug}: in the playbook, not in the lever docs" for slug in sections if slug not in want]
    for slug, (rule, reframe) in want.items():
        body = sections.get(slug, "")
        # The whole line after its label: a rule that kept the docs' dating mark is not "the text".
        problems += [f"{slug}: {label} not stated" for label, text in (("Rule.", rule), ("When you build.", reframe))
                     if slug in sections and f"\n**{label}** {text}\n" not in f"\n{body}"]
    return problems


def _generator(root: Path, *flags: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "--playbook", *flags, "--repo-root", str(root)],
                          capture_output=True, text=True, check=False)


def _render(root: Path, *, check_only: bool) -> int:
    """The mode `--playbook` dispatches to, in this process: the edit families call it 45 times."""
    return load_script("generate-ide-config")._build_loop_playbook_mode(root, check_only)


# ── the committed copy ───────────────────────────────────────────────────────


def test_the_oracle_reads_the_whole_group() -> None:
    """Guard the guard: an empty parse would make every comparison below pass."""
    want = expected(ROOT)
    assert len(want) >= 8, want
    assert {"rebuild-dont-add", "dont-redo-finished-work"} <= set(want)
    assert all(rule and reframe for rule, reframe in want.values())


def test_the_committed_playbook_is_a_fresh_render() -> None:
    result = _generator(ROOT, "--check-only")
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_playbook_states_every_build_loop_lever_as_the_docs_give_it() -> None:
    assert mismatches(ROOT) == []


def test_the_playbook_names_no_agentsmith_command() -> None:
    text = (ROOT / PLAYBOOK).read_text(encoding="utf-8").lower()
    assert [verb for verb in AGENTSMITH_VERBS if verb in text] == []


def test_the_cli_check_fails_on_drift_where_no_rules_file_exists(tmp_path: Path) -> None:
    """A repository holding only the lever docs: no `templates/agent-rules.yaml`, whose absence
    makes the other `--check-only` modes skip and pass."""
    root = _copy(tmp_path)
    _reword(root, _own(root)[0], random.Random(0))  # noqa: S311 -- a seeded test edit, not a secret

    result = _generator(root, "--check-only")

    assert result.returncode == 1 and "has drifted" in result.stdout, result.stdout


@pytest.mark.parametrize("verb", AGENTSMITH_VERBS)
def test_a_lever_that_names_an_agentsmith_command_stops_the_render(tmp_path: Path, capsys, verb: str) -> None:
    """Each term once, so a term dropped from the render's own list fails its case."""
    root = _copy(tmp_path)
    text = (root / LEVERS).read_text(encoding="utf-8")
    line = next(line for line in _group(text, "The build loop") if line.startswith("- `"))
    (root / LEVERS).write_text(text.replace(line, f"{line} Run `{verb.upper()}`."), encoding="utf-8")
    before = (root / PLAYBOOK).read_bytes()

    assert _render(root, check_only=False) == 1
    assert "not rendered" in capsys.readouterr().out
    assert (root / PLAYBOOK).read_bytes() == before


# ── generated edits to the lever docs ────────────────────────────────────────


def _copy(tmp_path: Path) -> Path:
    for rel in (LEVERS, CHECKLIST, PLAYBOOK):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, tmp_path / rel)
    return tmp_path


def _sentence(rng: random.Random) -> str:
    return " ".join(rng.choice(_WORDS) for _ in range(rng.randint(6, 14))).capitalize() + f" ({rng.random():.6f})."


def _edit(root: Path, path: Path, old: str, new: str) -> None:
    text = (root / path).read_text(encoding="utf-8")
    assert text.count(old) >= 1, old
    (root / path).write_text(text.replace(old, new), encoding="utf-8")


def _lines(root: Path, slug: str) -> tuple[str, str]:
    """The slug's lever line and reframe line, as they stand."""
    lever = next(line for line in (root / LEVERS).read_text(encoding="utf-8").splitlines()
                 if line.startswith(f"- `{slug}` — "))
    reframe = next(line for line in (root / CHECKLIST).read_text(encoding="utf-8").splitlines()
                   if line.startswith(f"- **`{slug}`** — "))
    return lever, reframe


def _reword(root: Path, slug: str, rng: random.Random) -> None:
    lever, reframe = _lines(root, slug)
    if rng.random() < 0.5:
        mark = re.match(r"- `[^`]+` — (\*\*\([^)]*\)\*\* )?", lever)
        _edit(root, LEVERS, lever, f"{mark.group(0)}{_sentence(rng)}")
    else:
        _edit(root, CHECKLIST, reframe, f"- **`{slug}`** — {_sentence(rng)}")


def _own(root: Path) -> list[str]:
    return [m["slug"] for m in map(_RULE.match, _group((root / LEVERS).read_text(encoding="utf-8"),
                                                       "The build loop")) if m]


def _widened(root: Path) -> list[str]:
    return [s for s in expected(root) if s not in _own(root)]


def add(root: Path, rng: random.Random) -> str:
    slug = f"generated-lever-{rng.randrange(10**6)}"
    last = _own(root)[-1]
    lever, reframe = _lines(root, last)
    _edit(root, LEVERS, lever, f"{lever}\n- `{slug}` — **(2026-12-28)** {_sentence(rng)}")
    _edit(root, CHECKLIST, reframe, f"{reframe}\n- **`{slug}`** — {_sentence(rng)}")
    return slug


def remove(root: Path, rng: random.Random) -> str:
    slug = rng.choice(_own(root))
    lever, reframe = _lines(root, slug)
    _edit(root, LEVERS, lever + "\n", "")
    _edit(root, CHECKLIST, reframe + "\n", "")
    return slug


def reword_in_group(root: Path, rng: random.Random) -> str:
    slug = rng.choice(_own(root))
    _reword(root, slug, rng)
    return slug


def reword_widened(root: Path, rng: random.Random) -> str:
    slug = rng.choice(_widened(root))
    _reword(root, slug, rng)
    return slug


def rename(root: Path, rng: random.Random) -> str:
    old = rng.choice(list(expected(root)))
    new = f"{old}-renamed-{rng.randrange(10**6)}"
    for path in (LEVERS, CHECKLIST):
        _edit(root, path, f"`{old}`", f"`{new}`")
    return old


FAMILIES = (add, remove, reword_in_group, reword_widened, rename)


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("family", FAMILIES, ids=lambda f: f.__name__)
def test_a_lever_edit_drifts_until_the_playbook_is_rendered_again(tmp_path: Path, capsys, family,
                                                                   seed: int) -> None:
    root = _copy(tmp_path)
    assert mismatches(root) == []
    before = expected(root)

    rng = random.Random(f"{family.__name__}-{seed}")  # noqa: S311 -- a seeded generator of test edits, not a secret
    slug = family(root, rng)

    after = expected(root)
    assert after != before, f"{family.__name__} changed nothing the playbook states"
    assert (slug in after) == (family not in (remove, rename))
    capsys.readouterr()
    assert _render(root, check_only=True) == 1
    assert "--playbook" in capsys.readouterr().out
    assert mismatches(root), "the oracle did not see the drift either"

    assert _render(root, check_only=False) == 0
    assert _render(root, check_only=True) == 0
    assert mismatches(root) == []


# ── the published pre-commit hook ────────────────────────────────────────────


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=str(repo.parent / "home"), GIT_CONFIG_NOSYSTEM="1")
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          cwd=repo, env=env, capture_output=True, text=True, check=False)


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A repository whose one derived file, out.txt, is in.txt upper-cased, guarded by the published hook."""
    hook = re.search(r"^```python\n(.*?)^```", (ROOT / PLAYBOOK).read_text(encoding="utf-8"), re.M | re.S)
    assert hook, "the playbook carries no python block"
    body, count = re.subn(r"^DERIVED = \{\n.*?^\}\n",
                          f'DERIVED = {{"out.txt": [{sys.executable!r}, "build.py"]}}\n',
                          hook.group(1), flags=re.M | re.S)
    assert count == 1, "the hook has no DERIVED table to fill in"
    root = tmp_path / "repo"
    root.mkdir()
    assert _git(root, "init", "-q").returncode == 0
    _git(root, "config", "core.hooksPath", ".hooks")
    (root / ".hooks").mkdir()
    (root / ".hooks" / "pre-commit").write_text(body, encoding="utf-8")
    (root / ".hooks" / "pre-commit").chmod(0o755)
    (root / "build.py").write_text(
        "from pathlib import Path\nPath('out.txt').write_text(Path('in.txt').read_text().upper())\n")
    (root / "in.txt").write_text("a")
    (root / "out.txt").write_text("A")
    _git(root, "add", "-A")
    first = _git(root, "commit", "-q", "-m", "fresh")
    assert first.returncode == 0, first.stderr
    return root


def _build(repo: Path) -> None:
    subprocess.run([sys.executable, "build.py"], cwd=repo, check=True)


def _refused(result: subprocess.CompletedProcess, why: str) -> bool:
    return result.returncode != 0 and f"refused: out.txt — {why}" in result.stderr \
        and "then: git add out.txt" in result.stderr and "build.py" in result.stderr


def test_the_hook_refuses_a_stale_derived_file_and_says_what_to_run(repo: Path) -> None:
    (repo / "in.txt").write_text("b")
    _git(repo, "add", "in.txt")
    assert _refused(_git(repo, "commit", "-m", "stale"), "it differs from a fresh build")

    _build(repo)
    _git(repo, "add", "out.txt")
    assert _git(repo, "commit", "-m", "rebuilt").returncode == 0


def test_the_hook_reads_the_index_git_commit_a_hands_it(repo: Path) -> None:
    (repo / "in.txt").write_text("c")
    assert _refused(_git(repo, "commit", "-a", "-m", "stale"), "it differs from a fresh build")

    _build(repo)  # not staged: `-a` takes it
    assert _git(repo, "commit", "-a", "-m", "rebuilt").returncode == 0


def test_the_hook_reads_the_index_git_commit_paths_hands_it(repo: Path) -> None:
    (repo / "in.txt").write_text("d")
    _build(repo)  # the working tree is current; the commit of in.txt alone is not
    assert _refused(_git(repo, "commit", "in.txt", "-m", "partial"), "it differs from a fresh build")
    assert _git(repo, "commit", "in.txt", "out.txt", "-m", "both").returncode == 0


def test_a_builder_that_fails_refuses_the_commit(repo: Path) -> None:
    (repo / "build.py").write_text("raise SystemExit(1)\n")
    _git(repo, "add", "build.py")
    assert _refused(_git(repo, "commit", "-m", "broken builder"), "its build failed")


def test_a_builder_that_is_not_installed_refuses_the_commit_and_says_so(repo: Path) -> None:
    hook = repo / ".hooks" / "pre-commit"
    hook.write_text(hook.read_text().replace(repr(sys.executable), repr(str(repo / "no-such-python"))))
    (repo / "in.txt").write_text("e")
    _git(repo, "add", "in.txt")
    result = _git(repo, "commit", "-m", "no builder")
    assert result.returncode != 0 and "refused: out.txt — its build failed" in result.stderr, result.stderr
    assert "Traceback" not in result.stderr
