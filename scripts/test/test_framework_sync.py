"""
scripts/test/test_framework_sync.py — one command keeps a tenant current, and
its own gates accept the result (.agent-rfc/designs/framework-sync.md).

A tenant holds copies of the framework's hooks, IDE configs and rule files, and
nothing refreshed them: the gate hooks changed six times in 90 days and no
tenant saw any of it. `agentsmith sync` refreshes what this framework owns, and
the commit it prints passes the tenant's own gates because every gated file in
it matches the manifest — hash-verified, as the generated scaffold already is.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from test_process_gate import REPO, needs_git

pytestmark = needs_git

sys.path.insert(0, str(REPO))

SYNC_COMMIT = ["-m", "chore(framework): sync AgentSmith", "-m", "Design: .agent-rfc/designs/adoption.md",
               "-m", "Review: n/a: framework sync"]


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@x", *args],
                          capture_output=True, text=True, check=False)


# One of each kind of tenant per test process: building one is most of what these
# tests cost (.agent-rfc/designs/split-heavy-suites.md).
_BUILT: dict[tuple, Path] = {}


@pytest.fixture(scope="session", autouse=True)
def _store(tmp_path_factory):
    """Where the originals are kept: pytest's own directory, which it cleans up."""
    global _ORIGINALS
    _ORIGINALS = tmp_path_factory.mktemp("originals")


def _copied(build, tmp_path, monkeypatch, **kw) -> Path:
    """A test's own copy of the tenant `build` makes, and of its home.

    For a tenant as AgentSmith makes it. A test that patches the scaffolder calls
    the builder itself, or the next test would be handed its patched tenant."""
    key = (build.__name__, tuple(sorted(kw.items())))
    if key not in _BUILT:
        # A fresh name each time: a build that failed must fail the next test the same way.
        original = Path(tempfile.mkdtemp(dir=_ORIGINALS))
        build(original, monkeypatch, **kw)
        _BUILT[key] = original
    shutil.copytree(_BUILT[key], tmp_path, dirs_exist_ok=True, symlinks=True)
    _set_env(tmp_path, monkeypatch)
    # The copies are new files to git: without this, plumbing that trusts the
    # index's file times calls every one of them changed.
    _git(tmp_path / "tenant", "update-index", "-q", "--refresh")
    return tmp_path / "tenant"


def _set_env(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("AGENTSMITH_DIR", str(REPO))
    monkeypatch.setenv("AGENTSMITH_PYTHON", sys.executable)


@pytest.fixture()
def tenant(tmp_path, monkeypatch):
    """An adopted repository, one commit old, as `tenant adopt` leaves it."""
    return _copied(_adopted, tmp_path, monkeypatch)


def _adopted(tmp_path, monkeypatch, architecture="layered", agentic=False):
    _set_env(tmp_path, monkeypatch)
    root = tmp_path / "tenant"
    (root / "mypkg").mkdir(parents=True)
    (root / "mypkg" / "core.py").write_text("VALUE = 1\n")
    (root / "pyproject.toml").write_text('[project]\nname = "t"\nversion = "0.1.0"\n')
    # A repository that already uses Claude Code, with its own permissions: the
    # framework owns the hooks in this file and the tenant owns the rest.
    (root / ".claude").mkdir()
    (root / ".claude" / "settings.json").write_text(
        json.dumps({"permissions": {"allow": ["Bash(make *)"]}}, indent=2) + "\n")
    subprocess.run(["git", "init", "-q", "-b", "main", "--template=", str(root)], check=True)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "feat: the tenant's own code")

    from agentsmith.adopt import adopt, plan_adoption

    written = adopt(plan_adoption("t", root, architecture=architecture, agentic=agentic))
    _git(root, "add", "--", *written)
    assert _git(root, "commit", "-m", "chore: adopt AgentSmith gates",
                "-m", "Design: .agent-rfc/designs/adoption.md",
                "-m", "Review: n/a: generated scaffold").returncode == 0
    return root


@pytest.fixture()
def moved_on(tmp_path):
    """A framework that has moved on since this tenant was adopted: its
    `.githooks/chain` differs. That is what drift is — not an uncommitted edit
    in the tenant, which git would show anyway."""
    import shutil

    fw = tmp_path / "framework"
    shutil.copytree(REPO / ".githooks", fw / ".githooks")
    (fw / "templates").mkdir()
    shutil.copy(REPO / "templates" / "governance.json", fw / "templates" / "governance.json")
    # Big enough that the gate's small-change escape (20 gated lines) cannot
    # explain the commit passing: only the hash-verified sync rule can.
    added = "".join(f"# a line this framework added since, {n}\n" for n in range(30))
    (fw / ".githooks" / "chain").write_text((REPO / ".githooks" / "chain").read_text() + added)
    (fw / ".githooks" / "pre-push").write_text((REPO / ".githooks" / "pre-push").read_text() + added)
    return fw


@pytest.mark.parametrize("make", ["_adopted", "_made_by_init"])
def test_a_copied_tenant_stands_alone(tmp_path, monkeypatch, make):
    """Each test's tenant is a copy of one built once
    (.agent-rfc/designs/split-heavy-suites.md): nothing in it leads back to the
    original, git finds it clean, and what a test does to it no other test sees."""
    build = globals()[make]
    first = _copied(build, tmp_path / "one", monkeypatch)
    [original] = [made for key, made in _BUILT.items() if key == (make, ())]

    files = [f for f in first.parent.rglob("*") if f.is_file() and not f.is_symlink()]
    assert files and not [str(f) for f in files if str(original).encode() in f.read_bytes()]
    assert not [str(f) for f in first.parent.rglob("*") if f.is_symlink()]
    assert os.environ["HOME"] == str(tmp_path / "one" / "home")
    # `diff-index` first: `status` would repair a stale index before it is looked at.
    assert _git(first, "diff-index", "--quiet", "HEAD").returncode == 0, "the index was left stale by the copy"
    assert _git(first, "status", "--porcelain").stdout == ""

    (first / ".agenticframework" / "scaffold.json").write_text("changed")
    (first / ".githooks" / "chain").unlink()
    _git(first, "commit", "-qam", "chore: ours")
    second = _copied(build, tmp_path / "two", monkeypatch)

    assert _record(second)["tenant"] == "t" and (second / ".githooks" / "chain").is_file()
    assert _git(second, "rev-parse", "HEAD").stdout == _git(original / "tenant", "rev-parse", "HEAD").stdout


def test_a_build_that_fails_says_so_to_every_test_that_needs_it(tmp_path, monkeypatch):
    def broken(root, monkeypatch):
        raise RuntimeError("the scaffolder broke")

    for _ in range(2):
        with pytest.raises(RuntimeError, match="the scaffolder broke"):
            _copied(broken, tmp_path, monkeypatch)
    assert ("broken", ()) not in _BUILT


def _sync(root: Path, **kw):
    from agentsmith.sync import plan_sync, sync

    return sync(plan_sync(root, **kw))


def test_a_tenant_whose_hooks_drifted_is_brought_current(tenant, moved_on):
    """The case this exists for: a hook the framework changed since the tenant
    was adopted, and nothing to notice it."""
    written = _sync(tenant, framework=moved_on)

    assert {".githooks/chain", ".githooks/pre-push"} <= set(written)
    assert (tenant / ".githooks" / "chain").read_text() == (moved_on / ".githooks" / "chain").read_text()


def test_the_sync_commit_passes_the_tenants_own_gates(tenant, moved_on):
    written = _sync(tenant, framework=moved_on)
    _git(tenant, "add", "--", *written)

    result = _git(tenant, "commit", *SYNC_COMMIT)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "framework sync" in result.stdout + result.stderr, "accepted as a visible note"


def test_a_file_the_tenant_edited_is_not_vouched_for(tenant, moved_on):
    """The escape covers what the framework wrote, and nothing else: a tenant's
    own change riding along in a sync commit still needs a review."""
    _sync(tenant, framework=moved_on)
    (tenant / "mypkg" / "core.py").write_text("VALUE = 2\n")
    _git(tenant, "add", "-A")

    result = _git(tenant, "commit", *SYNC_COMMIT)

    assert result.returncode != 0
    # The refusal must be the sync rule's own, naming the file. Asserting only
    # "it was refused" would pass on the design-scope error alone, and a rule
    # that accepted anything would survive — it did, until this line.
    assert "framework sync — mypkg/core.py is not part of what" in result.stderr, result.stderr


def test_a_sync_lists_only_what_moved(tenant, moved_on):
    """`install_gate_hooks` rewrites every hook; a commit listing files whose
    bytes did not change is noise, and a manifest entry nobody needed."""
    written = _sync(tenant, framework=moved_on)

    assert ".githooks/commit-msg" not in written, "this hook did not drift"
    assert {".githooks/chain", ".githooks/pre-push"} <= set(written)


def test_restoring_a_hand_edited_hook_leaves_nothing_to_commit(tenant):
    """Someone edited a gate hook in the working tree. Sync puts the
    framework's copy back — which is what the repository already committed — so
    there is nothing to commit and nothing to list."""
    (tenant / ".githooks" / "chain").write_text("#!/usr/bin/env bash\n# edited by hand\nexit 0\n")

    written = _sync(tenant)

    assert written == []
    assert (tenant / ".githooks" / "chain").read_text() == (REPO / ".githooks" / "chain").read_text()
    assert _git(tenant, "status", "--porcelain").stdout.strip() == ""


def test_a_second_sync_writes_nothing(tenant, moved_on):
    _sync(tenant, framework=moved_on)
    _git(tenant, "add", "-A")
    _git(tenant, "commit", *SYNC_COMMIT)

    assert _sync(tenant, framework=moved_on) == [], "a sync with nothing to do says so"


def test_an_adopted_repository_is_never_vendored_into(tenant):
    _sync(tenant)

    assert not (tenant / "scripts").exists(), "adoption promised no vendored framework code"
    assert not (tenant / "agentsmith").exists()


def test_the_manifest_records_what_this_sync_wrote(tenant, moved_on):
    _sync(tenant, framework=moved_on)

    manifest = json.loads((tenant / ".agenticframework" / "scaffold.json").read_text())
    assert manifest["generated_by"] == "agentsmith sync"
    assert ".githooks/chain" in manifest["files"]
    assert manifest["files"][".githooks/chain"], "the hash of what it wrote"


# ── The framework's own checkout (.agent-rfc/designs/framework-sync-refuses-framework.md) ──


@pytest.fixture()
def framework_like(tmp_path):
    """A repository carrying two of the framework's markers, governed like any
    other — and with a tenant.yaml, the one file that used to be all that kept
    `upgrade` from copying an install over the framework's own code."""
    root = tmp_path / "framework"
    (root / "workflow-templates").mkdir(parents=True)
    (root / "install-ai-stack.sh").write_text("#!/bin/sh\n")
    (root / ".agenticframework").mkdir()
    (root / ".agenticframework" / "process-gates.json").write_text('{"gated": ["agentsmith/**"]}\n')
    (root / ".agenticframework" / "tenant.yaml").write_text("tenant:\n  id: t\n")
    (root / "agentsmith").mkdir()
    (root / "agentsmith" / "llm_gateway.py").write_text("# the framework's own\n")
    (root / "agentsmith" / "test").mkdir()
    (root / "agentsmith" / "test" / "test_own.py").write_text("def test_own(): pass\n")
    subprocess.run(["git", "init", "-q", "-b", "main", "--template=", str(root)], check=True)
    return root


def _tree(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(root).parts}


def _an_install(tmp_path: Path) -> Path:
    """Somewhere `upgrade` could copy FROM, so that without its guard it would."""
    home = tmp_path / "install"
    (home / "scripts").mkdir(parents=True)
    (home / "scripts" / "process_gate.py").write_text("# an install's copy\n")
    (home / "agentsmith").mkdir()
    (home / "agentsmith" / "llm_gateway.py").write_text("# an install's copy\n")
    return home


def test_sync_refuses_the_frameworks_own_checkout(framework_like):
    """On 2026-10-01 a sync here wrote four tenant files into the framework,
    re-moded its hooks and printed a commit marking it a tenant of itself."""
    from agentsmith.sync import SyncError, plan_sync

    before = _tree(framework_like)
    with pytest.raises(SyncError) as refused:
        plan_sync(framework_like)

    assert "AgentSmith's own checkout" in str(refused.value)
    assert "install-ai-stack.sh" in str(refused.value), "it names what it recognised"
    assert _tree(framework_like) == before


def test_the_sync_command_exits_2_and_writes_nothing(framework_like, capsys):
    from agentsmith.cli import main

    before = _tree(framework_like)
    assert main(["sync", "--yes", "--root", str(framework_like)]) == 2
    assert "AgentSmith's own checkout" in capsys.readouterr().err
    assert _tree(framework_like) == before


def test_sync_recognises_this_very_checkout():
    """The markers are read from files that can be renamed; if they drift, this
    fails instead of the guard quietly stopping. plan_sync writes nothing."""
    from agentsmith.sync import SyncError, plan_sync

    with pytest.raises(SyncError, match="AgentSmith's own checkout"):
        plan_sync(REPO)


# ── The files a tenant shares with the framework (.agent-rfc/designs/sync-merged-files.md) ──


def _as_an_older_framework_left_it(tenant: Path, *rels: str) -> None:
    """Commit the files as they are, with the manifest vouching for them — which
    is exactly what an older framework's own sync commit looked like. Staging it
    with `--no-verify` instead would be a bypass, and the sweep rightly refuses
    to let the next commit through until it is repaired."""
    path = tenant / ".agenticframework" / "scaffold.json"
    manifest = json.loads(path.read_text())
    for rel in rels:
        manifest["files"][rel] = hashlib.sha256((tenant / rel).read_bytes()).hexdigest()
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    _git(tenant, "add", "-A")
    assert _git(tenant, "commit", *SYNC_COMMIT).returncode == 0


def _stale_rules(tenant: Path) -> None:
    """The tenant as an older framework left it: an old rules block inside the
    tenant's own CLAUDE.md, and an old hook command in its Claude settings."""
    claude = tenant / "CLAUDE.md"
    claude.write_text("# Our rules\n\nTabs, not spaces.\n\n"
                      "<!-- agentsmith:rules:begin — generated by an older AgentSmith -->\n"
                      "Old rules nobody refreshed.\n<!-- agentsmith:rules:end -->\n")
    settings = json.loads((tenant / ".claude" / "settings.json").read_text())
    settings["hooks"]["SessionStart"] = [{"hooks": [{"type": "command", "command": "old-gate session-start"}]}]
    (tenant / ".claude" / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
    _as_an_older_framework_left_it(tenant, "CLAUDE.md", ".claude/settings.json")


def test_a_stale_rules_block_is_refreshed_and_the_tenants_prose_survives(tenant):
    _stale_rules(tenant)

    written = _sync(tenant)

    claude = (tenant / "CLAUDE.md").read_text()
    assert "CLAUDE.md" in written
    assert claude.startswith("# Our rules\n\nTabs, not spaces.\n"), "the tenant's own text is untouched"
    assert "Old rules nobody refreshed." not in claude
    assert claude.count("agentsmith:rules:begin") == 1
    assert "Compliance" in claude, "the framework's current rules are in the block"


# ── Rule files an older `tenant init` never recorded (.agent-rfc/designs/sync-refreshes-rule-files.md) ──


def _old_generated(tenant: Path, rel: str, *, recorded: bool) -> None:
    """A whole rule file as an older framework left it: its generated header,
    older text, and — as 4.0.1's `tenant init` did — no record in the manifest."""
    import hashlib

    here = tenant / rel
    here.write_text(here.read_text() + "\n- An old rule nobody refreshed.\n")
    path = tenant / ".agenticframework" / "scaffold.json"
    manifest = json.loads(path.read_text())
    manifest["files"].pop(rel, None)
    if recorded:
        manifest["files"][rel] = hashlib.sha256(here.read_bytes()).hexdigest()
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    _git(tenant, "add", "-A")
    assert _git(tenant, "commit", *SYNC_COMMIT).returncode == 0


def test_an_unrecorded_generated_rule_file_is_refreshed_and_recorded(tenant):
    _old_generated(tenant, ".cursorrules", recorded=False)

    written = _sync(tenant)

    assert ".cursorrules" in written
    assert "An old rule nobody refreshed." not in (tenant / ".cursorrules").read_text()
    manifest = json.loads((tenant / ".agenticframework" / "scaffold.json").read_text())
    assert ".cursorrules" in manifest["files"], "recorded now, so the next sync knows whose it is"


def test_a_recorded_rule_file_the_tenant_edited_is_still_left_alone(tenant):
    from agentsmith.sync import plan_sync

    _old_generated(tenant, ".cursorrules", recorded=True)
    (tenant / ".cursorrules").write_text((tenant / ".cursorrules").read_text() + "- Ours.\n")

    plan = plan_sync(tenant)

    assert ".cursorrules" not in plan.stale
    assert any(note.startswith(".cursorrules was edited here") for note in plan.notes)


def test_the_ide_hook_wiring_is_refreshed_and_the_tenants_settings_survive(tenant):
    _stale_rules(tenant)

    _sync(tenant)

    settings = json.loads((tenant / ".claude" / "settings.json").read_text())
    assert "old-gate" not in json.dumps(settings["hooks"]), "the stale hook command is gone"
    assert "process-gate" in json.dumps(settings["hooks"])
    assert settings["permissions"]["allow"] == ["Bash(make *)"], "the tenant's own settings survive"


def test_a_tenants_own_settings_do_not_freeze_their_gate_wiring(tenant):
    """They edited their permissions, so the file no longer matches the
    manifest — but the hooks in it are the framework's, and a stale gate is
    exactly what this command exists to fix. Their keys survive."""
    settings = json.loads((tenant / ".claude" / "settings.json").read_text())
    settings["permissions"]["allow"].append("Bash(npm *)")
    settings["hooks"]["SessionStart"] = [{"hooks": [{"type": "command", "command": "old-gate session-start"}]}]
    (tenant / ".claude" / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
    _git(tenant, "add", "-A")
    assert _git(tenant, "commit", "-m", "chore: our own permissions",
                "-m", "Design: .agent-rfc/designs/adoption.md",
                "-m", "Review: n/a: our own permissions").returncode == 0

    written = _sync(tenant)

    after = json.loads((tenant / ".claude" / "settings.json").read_text())
    assert ".claude/settings.json" in written
    assert "old-gate" not in json.dumps(after["hooks"]), "the gate wiring was refreshed"
    assert after["permissions"]["allow"] == ["Bash(make *)", "Bash(npm *)"], "their permissions survived"


def test_a_file_the_tenant_edited_is_left_alone_and_named(tenant):
    """The manifest vouches for `.cursor/hooks.json`, but the tenant has since
    changed it: a sync that clobbered it would lose their work."""
    from agentsmith.sync import plan_sync

    config = json.loads((tenant / ".cursor" / "hooks.json").read_text())
    config["hooks"]["stop"][0]["timeout"] = 120  # one line: their tuning, their file now
    theirs = json.dumps(config, indent=2) + "\n"
    (tenant / ".cursor" / "hooks.json").write_text(theirs)
    # Committed WITHOUT the manifest being updated: the tenant changed a file
    # the framework wrote, which is not the same as an older framework writing it.
    _git(tenant, "add", "-A")
    assert _git(tenant, "commit", "-m", "chore: our own cursor wiring",
                "-m", "Design: .agent-rfc/designs/adoption.md",
                "-m", "Review: n/a: our own IDE wiring").returncode == 0

    plan = plan_sync(tenant)
    written = _sync(tenant)

    assert ".cursor/hooks.json" not in written
    assert (tenant / ".cursor" / "hooks.json").read_text() == theirs, "their tuning survived"
    assert any(".cursor/hooks.json" in note and "edited" in note for note in plan.notes), plan.notes


def test_the_gates_workflow_follows_the_framework_it_runs(tenant):
    """A tenant that upgrades should run the new provider in CI, not the release
    it was adopted from."""
    from agentsmith.adopt import PROVIDER_ACTION, _provider_checkout

    # As 4.1.4 left it: the release in the workflow, and no local action.
    workflow, action = tenant / ".github" / "workflows" / "agentsmith-gates.yml", tenant / PROVIDER_ACTION
    current = workflow.read_text()
    start = current.index('      - name: "The governance provider this repository declares"')
    end = current.index('      - name: "Every gated commit', start)
    workflow.write_text(current[:start] + "".join(_provider_checkout("      ", "v1.9.0"))
                        + "      - uses: ./.agentsmith-provider/.github/actions/setup-agentsmith\n" + current[end:])
    written_action = action.read_text()
    shutil.rmtree(action.parent)
    _pin(tenant, "v1.9.0")
    manifest_of = tenant / ".agenticframework" / "scaffold.json"
    manifest = json.loads(manifest_of.read_text())
    for rel in (".github/workflows/agentsmith-gates.yml", _PROVIDERS):
        manifest["files"][rel] = hashlib.sha256((tenant / rel).read_bytes()).hexdigest()
    manifest["files"].pop(PROVIDER_ACTION)
    manifest_of.write_text(json.dumps(manifest, indent=2) + "\n")
    _commit_unseen(tenant)

    written = _sync(tenant)

    assert {".github/workflows/agentsmith-gates.yml", PROVIDER_ACTION, _PROVIDERS} <= set(written)
    assert workflow.read_text() == current and action.read_text() == written_action
    assert "v1.9.0" not in (tenant / _PROVIDERS).read_text()
    # That a release's own tenant takes this commit through its gates: check_tenant_upgrade.sh.


def test_everything_a_sync_refreshed_goes_in_one_commit_the_gates_accept(tenant):
    _stale_rules(tenant)

    written = _sync(tenant)
    _git(tenant, "add", "--", *written)
    result = _git(tenant, "commit", *SYNC_COMMIT)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "framework sync" in result.stdout + result.stderr


def test_the_sync_workflow_is_refreshed_like_everything_else_the_framework_owns(tenant):
    """It keeps itself current by the rule it exists to run."""
    from agentsmith.adopt import SYNC_WORKFLOW

    stale = tenant / SYNC_WORKFLOW
    stale.write_text(stale.read_text().replace("agentsmith/sync", "agentsmith/old-branch"))
    _as_an_older_framework_left_it(tenant, SYNC_WORKFLOW)

    written = _sync(tenant)

    assert SYNC_WORKFLOW in written
    assert "agentsmith/old-branch" not in stale.read_text()


def test_a_sync_keeps_the_tenants_declared_ide_choice(tenant, moved_on):
    """The reason `--ide` records the choice in tenant.yaml instead of only
    narrowing what `tenant init` writes. `sync` refreshes the IDE hook configs
    on every run, so a sync that read `GENERATED` directly would hand back the
    `.claude/settings.json` a Cursor-only tenant deliberately does not have —
    silently, and again after every upgrade
    (.agent-rfc/designs/chosen-ide-is-recorded.md).
    """
    cfg = tenant / ".agenticframework" / "tenant.yaml"
    cfg.write_text(cfg.read_text(encoding="utf-8") + "\nworkspace:\n  ides: [cursor]\n",
                   encoding="utf-8")
    (tenant / ".claude" / "settings.json").unlink()

    written = _sync(tenant, framework=moved_on)

    # `written` lists only what MOVED (test_a_sync_lists_only_what_moved), so the
    # property is about the files on disk, not about that list.
    assert ".claude/settings.json" not in written
    assert not (tenant / ".claude" / "settings.json").exists(), (
        "sync restored the config the tenant declared it does not use"
    )
    wired = (tenant / ".cursor" / "hooks.json")
    assert wired.is_file() and "process-gate" in wired.read_text(encoding="utf-8"), (
        "the declared IDE lost its gate wiring — the narrowing went the wrong way"
    )


# ── A tenant armed before the sweep existed (.agent-rfc/designs/sync-adds-missing-hooks.md) ──

_BEFORE_G3 = (".githooks/pre-commit", ".githooks/pre-push", ".githooks/chain")


@pytest.fixture()
def armed_before_g3(tmp_path, monkeypatch):
    return _copied(_armed_before_g3, tmp_path, monkeypatch)


def _armed_before_g3(tmp_path, monkeypatch):
    """Shaped like KYC Sentinel and Tenant B on 2026-10-02: the gates armed with two of
    the five hooks — `pre-commit`, `pre-push` and `chain` did not exist yet — and
    `.agenticframework/**` gated, so the manifest is a gated file."""
    _set_env(tmp_path, monkeypatch)
    root = tmp_path / "tenant"
    (root / "mypkg").mkdir(parents=True)
    (root / "mypkg" / "core.py").write_text("VALUE = 1\n")
    (root / "pyproject.toml").write_text('[project]\nname = "t"\nversion = "0.1.0"\n')
    subprocess.run(["git", "init", "-q", "-b", "main", "--template=", str(root)], check=True)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "feat: the tenant's own code")

    from agentsmith.adopt import adopt, plan_adoption

    written = adopt(plan_adoption("t", root, architecture="layered", gate=["mypkg/**", ".agenticframework/**"]))
    manifest_path = root / ".agenticframework" / "scaffold.json"
    manifest = json.loads(manifest_path.read_text())
    for rel in _BEFORE_G3:
        (root / rel).unlink()
        manifest["files"].pop(rel, None)
        written.remove(rel)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    _git(root, "add", "--", *written)
    armed = _git(root, "commit", "-m", "chore: adopt AgentSmith gates",
                 "-m", "Design: .agent-rfc/designs/adoption.md", "-m", "Review: n/a: generated scaffold")
    assert armed.returncode == 0, armed.stdout + armed.stderr
    # The arming design as a framework of that time wrote it: it never listed the
    # hooks that did not exist, nor the manifest. Without this the design already
    # covers everything and the scope edit goes unasserted — a mutation survived.
    design = root / ".agent-rfc" / "designs" / "adoption.md"
    older = "\n".join(line for line in design.read_text().split("\n")
                      if line not in {f"  - {rel}" for rel in (*_BEFORE_G3, ".agenticframework/scaffold.json")})
    assert older != design.read_text(), "the fixture must actually narrow the scope"
    design.write_text(older)
    _git(root, "add", "--", ".agent-rfc/designs/adoption.md")
    assert _git(root, "commit", "-m", "docs: the arming design as it was").returncode == 0
    return root


def test_a_tenant_armed_before_the_sweep_is_planned_the_hooks_it_lacks(armed_before_g3):
    from agentsmith.sync import describe, plan_sync

    plan = plan_sync(armed_before_g3)

    assert plan.added == list(_BEFORE_G3)
    said = describe(plan)
    assert "  add     .githooks/pre-push" in said
    assert "bypass sweep" in said, "a refused push after this sync must read as the sweep, not a broken hook"


def test_the_hooks_it_adds_go_in_the_manifest_and_a_commit_the_tenants_own_gate_accepts(armed_before_g3):
    """KYC on 2026-10-02: the hooks were armed and never committed, and the commit
    sync printed was refused for `scaffold.json`. Commit exactly what it printed."""
    written = _sync(armed_before_g3)

    assert set(_BEFORE_G3) <= set(written)
    manifest = json.loads((armed_before_g3 / ".agenticframework" / "scaffold.json").read_text())
    assert set(_BEFORE_G3) <= set(manifest["files"])
    _git(armed_before_g3, "add", "--", *written)
    result = _git(armed_before_g3, "commit", *SYNC_COMMIT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(armed_before_g3, "status", "--porcelain").stdout == "", "nothing the sync wrote is left behind"
    assert _sync(armed_before_g3) == [], "a second sync adds nothing"


def test_a_tenant_with_no_arming_design_gets_one_that_covers_the_whole_commit(armed_before_g3):
    """KYC had no `adoption.md`: it armed the gates by hand. The design the sync
    writes must cover the manifest it commits beside it."""
    _git(armed_before_g3, "rm", "-q", ".agent-rfc/designs/adoption.md")
    assert _git(armed_before_g3, "commit", "-m", "docs: drop the arming design").returncode == 0

    written = _sync(armed_before_g3)
    _git(armed_before_g3, "add", "--", *written)
    result = _git(armed_before_g3, "commit", *SYNC_COMMIT)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "  - .agenticframework/scaffold.json" in (armed_before_g3 / ".agent-rfc/designs/adoption.md").read_text()


def test_the_scope_edit_appends_only_what_is_missing_and_keeps_the_prose():
    from agentsmith.architectures import extend_design_scope

    text = "---\nstatus: done\nscope:\n  - a\n---\n# Adopt t\n\n  - not a scope line\n"

    once = extend_design_scope(text, ["a", "b"])
    assert once == "---\nstatus: done\nscope:\n  - a\n  - b\n---\n# Adopt t\n\n  - not a scope line\n"
    assert extend_design_scope(once, ["b", "a"]) == once
    assert extend_design_scope("# no front matter\n", ["b"]) == "# no front matter\n"
    indented = "---\nscope:\n    -   a\n---\n"
    assert extend_design_scope(indented, ["a", "b"]) == "---\nscope:\n    -   a\n    -   b\n---\n", \
        "an item is read as the gate reads it, and a new one written at its indentation"


# ── Gate contract 2 (.agent-rfc/designs/gate-contract-ci.md) ──


def test_an_untouched_contract_1_declaration_moves_to_the_current_contract_with_its_workflow(tenant):
    """One sync pull request moves a tenant's CI onto the declared provider."""
    from agentsmith.adopt import SETUP_ACTION

    declaration = tenant / ".agenticframework" / "providers.json"
    declaration.write_text(json.dumps({"contract": 1, "providers": {"gate": {
        "command": "agentsmith gate", "version": "^2"}}}, indent=2) + "\n")
    _as_an_older_framework_left_it(tenant, ".agenticframework/providers.json")

    written = _sync(tenant)

    assert ".agenticframework/providers.json" in written
    declared = json.loads(declaration.read_text())
    from agentsmith.adopt import GATE_CONTRACT

    assert declared["contract"] == GATE_CONTRACT >= 2
    assert declared["providers"]["gate"]["setup"].startswith(f"{SETUP_ACTION}@v")
    _git(tenant, "add", "--", *written)
    result = _git(tenant, "commit", *SYNC_COMMIT)
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_declaration_naming_another_provider_is_theirs_and_its_setup_is_what_ci_runs(tenant):
    """Another platform's provider and setup step: sync never rewrites either,
    and the gates workflow runs the step the tenant declared."""
    declaration = tenant / ".agenticframework" / "providers.json"
    theirs = json.dumps({"contract": 2, "providers": {"gate": {
        "command": "othergov gate", "setup": "example/othergov/setup@v7"}}}, indent=2) + "\n"
    declaration.write_text(theirs)
    _git(tenant, "add", "-A")
    assert _git(tenant, "commit", "-m", "chore: govern with othergov",
                "-m", "Design: .agent-rfc/designs/adoption.md", "-m", "Review: n/a: framework sync").returncode != 0, \
        "an edited declaration is not something the framework wrote — it needs a real review"
    _git(tenant, "reset", "-q")

    from agentsmith.sync import plan_sync

    plan = plan_sync(tenant)
    assert ".agenticframework/providers.json" not in plan.stale
    assert any("providers.json" in note and "edited" in note for note in plan.notes), plan.notes
    assert ".github/actions/governance-provider/action.yml" in plan.stale, "its CI must move to the declared setup"
    _sync(tenant)
    assert declaration.read_text() == theirs
    action = (tenant / ".github" / "actions" / "governance-provider" / "action.yml").read_text()
    assert 'uses: "example/othergov/setup@v7"' in action
    assert "setup-agentsmith" not in action


def test_an_adopted_config_naming_this_installs_paths_is_moved_to_provider_and_still_passes(tmp_path, monkeypatch):
    """A tenant adopted before the rules contract carries `@framework/…` values —
    the provider's install layout, in its declaration. Sync names them
    `"provider"`, touches nothing else in the file, and the tenant's own gate
    accepts the commit (.agent-rfc/designs/rules-contract.md)."""
    import agentsmith.cli as cli

    original = cli._process_gates_config

    def legacy(*args, **kwargs):
        data = json.loads(original(*args, **kwargs))
        data.update({"registry": "@framework/templates/governance.json",
                     "levers_doc": "@framework/docs/review-levers.md",
                     "design_checklist": "@framework/docs/design-review-checklist.md"})
        return json.dumps(data, indent=2) + "\n"

    monkeypatch.setattr(cli, "_process_gates_config", legacy)
    root = _adopted(tmp_path, monkeypatch)
    config = root / ".agenticframework" / "process-gates.json"
    before = config.read_text()
    assert "@framework/" in before

    written = _sync(root, framework=REPO)

    after = config.read_text()
    assert ".agenticframework/process-gates.json" in written
    assert "@framework/" not in after
    assert after == before.replace('"@framework/templates/governance.json"', '"provider"') \
        .replace('"@framework/docs/review-levers.md"', '"provider"') \
        .replace('"@framework/docs/design-review-checklist.md"', '"provider"')
    _git(root, "add", "--", *written)
    result = _git(root, "commit", *SYNC_COMMIT)
    assert result.returncode == 0, result.stdout + result.stderr


# ── What moving a tenant forward must not do (.agent-rfc/designs/tenant-upgrade-test.md) ──
_PROVIDERS = ".agenticframework/providers.json"
_GRAPH = ".agent-rfc/fixtures/knowledge_graph.json"
_ACTION = "bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith"


def _declare(root: Path, change) -> None:
    path = root / _PROVIDERS
    declared = json.loads(path.read_text(encoding="utf-8"))
    change(declared["providers"])
    path.write_text(json.dumps(declared, indent=2) + "\n", encoding="utf-8")


def _pin(root: Path, ref: str) -> None:
    def change(ports: dict) -> None:
        ports["gate"]["setup"] = f"{_ACTION}@{ref}"
    _declare(root, change)


def test_a_sync_refuses_to_move_a_tenant_to_an_older_release(tenant, monkeypatch):
    from agentsmith import cli
    from agentsmith.sync import SyncError, plan_sync

    monkeypatch.setattr(cli, "_default_framework_version", lambda: "4.0.1")
    _pin(tenant, "v4.1.0")
    with pytest.raises(SyncError, match="backwards"):
        plan_sync(tenant, framework=REPO)


@pytest.mark.parametrize("ref", ["v4.0.1", "v3.9.9", "main", "a1b2c3d"])
def test_a_sync_moves_forward_and_leaves_a_ref_that_is_not_a_release(tenant, monkeypatch, ref):
    from agentsmith import cli
    from agentsmith.sync import plan_sync

    monkeypatch.setattr(cli, "_default_framework_version", lambda: "4.0.1")
    _pin(tenant, ref)
    assert plan_sync(tenant, framework=REPO).version == "4.0.1"


def test_another_providers_setup_is_never_compared(tenant, monkeypatch):
    from agentsmith import cli
    from agentsmith.sync import plan_sync

    monkeypatch.setattr(cli, "_default_framework_version", lambda: "4.0.1")

    def change(ports: dict) -> None:
        ports["gate"]["setup"] = "someone/else/.github/actions/setup@v99.0.0"
    _declare(tenant, change)
    assert plan_sync(tenant, framework=REPO).version == "4.0.1"


def _what_a_new_repository_declared(ports: dict) -> None:
    ports["evals"]["not_gradable"] = {"golden": "warn"}
    ports["evals"]["no_verdict"] = {"golden": "warn"}
    ports["security"]["emitter"] = "none"


def test_a_sync_keeps_what_tenant_init_declared(tenant):
    from agentsmith.sync import _shared_files, plan_sync

    _declare(tenant, _what_a_new_repository_declared)
    ports = json.loads(_shared_files(plan_sync(tenant, framework=REPO))[0][_PROVIDERS])["providers"]
    assert ports["evals"]["not_gradable"] == {"golden": "warn"}
    assert ports["evals"]["no_verdict"] == {"golden": "warn"}
    assert ports["security"]["emitter"] == "none"


def _commit_unseen(root: Path) -> None:
    """Commit as a clone that never armed the gates would: these tests are about
    what a sync does to a file the tenant changed, not about how it was reviewed."""
    _git(root, "add", "-A")
    assert _git(root, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "chore: ours").returncode == 0


# What a tenant may have made of its declaration. Each is text to text, so the
# file need not look as AgentSmith writes it.
_EDITS = {
    "untouched": lambda t: t,
    "a key of its own": lambda t: t.replace('"providers": {', '"team": "payments é",\n  "providers": {', 1),
    "a port of its own on ^4": lambda t: t.replace(
        '"rules": {',
        '"billing": {"command": "theirs run", "version": "^4", "setup": "x/y@v4.0.1"},\n    "rules": {', 1),
    "a port taken out": lambda t: json.dumps({**(d := json.loads(t)), "providers": {
        k: v for k, v in d["providers"].items() if k != "evals"}}, indent=2) + "\n",
    "the pin in a note": lambda t: t.replace('"contract": 3', f'"note": "{_ACTION}@v4.0.1 is ^4",\n  "contract": 3', 1),
    "on one line": lambda t: json.dumps(json.loads(t)),
    "CRLF line ends": lambda t: t.replace("\n", "\r\n"),
    "tabs, and no last newline": lambda t: t.replace("  ", "\t").rstrip("\n"),
}


@pytest.mark.parametrize("edit", _EDITS)
def test_a_sync_moves_the_pin_and_keeps_every_other_byte_of_the_declaration(tenant, monkeypatch, edit):
    """I4. Twice, because the first sync's record vouches for the tenant's edit,
    and its hash must not make the next one take the file for AgentSmith's."""
    from agentsmith import cli

    path = tenant / _PROVIDERS
    _pin(tenant, "v4.0.1")
    for port in ("gate", "rules", "evals", "security"):
        _declare(tenant, lambda ports, port=port: ports[port].update(version="^4"))
    before = _EDITS[edit](path.read_text(encoding="utf-8"))
    path.write_bytes(before.encode("utf-8"))
    _commit_unseen(tenant)

    for release in ("4.9.9", "5.0.0"):
        monkeypatch.setattr(cli, "_default_framework_version", lambda release=release: release)
        written = _sync(tenant)
        after = path.read_bytes().decode("utf-8")
        assert _PROVIDERS in written

        # The test's own diff: cut the file at the values that may move.
        ours = [port for port in ("gate", "rules", "evals", "security") if port in json.loads(before)["providers"]]
        declared = json.loads(after)["providers"]
        assert declared["gate"]["setup"] == f"{_ACTION}@v{release}"
        assert {declared[port]["version"] for port in ours} == {f"^{release[0]}"}
        back = after.replace(f'{_ACTION}@v{release}"', f'{_ACTION}@v4.0.1"')
        for _ in ours if release[0] != "4" else ():
            back = back.replace(f'"^{release[0]}"', '"^4"', 1)
        assert back == before
        _git(tenant, "add", "-A")
        assert _git(tenant, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "chore: synced").returncode == 0
        assert _sync(tenant) == [], "a second sync changes nothing"


def test_a_sync_never_vouches_for_a_declaration_nobody_committed(tenant, monkeypatch):
    """Its commit is accepted by hash, so an edit it swept up would be reviewed by nobody."""
    from agentsmith import cli
    from agentsmith.sync import plan_sync, sync

    monkeypatch.setattr(cli, "_default_framework_version", lambda: "4.9.9")
    _declare(tenant, lambda ports: ports["gate"].update(command="agentsmith gate --quiet"))
    mine = (tenant / _PROVIDERS).read_bytes()

    plan = plan_sync(tenant)

    assert any("not committed" in note for note in plan.notes), plan.notes
    assert _PROVIDERS not in sync(plan) and (tenant / _PROVIDERS).read_bytes() == mine


def test_a_sync_not_committed_yet_does_not_stop_the_next_one(tenant, monkeypatch):
    from agentsmith import cli

    for release in ("4.9.8", "4.9.9"):
        monkeypatch.setattr(cli, "_default_framework_version", lambda release=release: release)
        assert _PROVIDERS in _sync(tenant)
        assert f'@v{release}"' in (tenant / _PROVIDERS).read_text()


@pytest.mark.parametrize("contract", [1, 2, 3])
def test_a_declaration_ci_cannot_read_a_release_from_is_said(tenant, contract):
    from agentsmith.sync import plan_sync

    _declare(tenant, lambda ports: ports["gate"].pop("setup"))
    declaration = tenant / _PROVIDERS
    declaration.write_text(declaration.read_text().replace('"contract": 3', f'"contract": {contract}', 1))
    _commit_unseen(tenant)
    assert any("names no `setup`" in note for note in plan_sync(tenant).notes)


def test_no_workflow_is_pointed_at_an_action_this_install_cannot_write(tenant, monkeypatch):
    import agentsmith.adopt as adopt
    from agentsmith.sync import plan_sync

    real = adopt.provider_file
    monkeypatch.setattr(adopt, "provider_file", lambda framework, rel, *rest:
                        None if rel == adopt.PROVIDER_ACTION else real(framework, rel, *rest) + "# newer\n")
    plan = plan_sync(tenant)
    assert adopt.GATES_WORKFLOW not in plan.stale
    assert any("no template" in note for note in plan.notes)


def test_an_action_the_tenant_changed_is_left_and_said(tenant):
    from agentsmith.adopt import PROVIDER_ACTION
    from agentsmith.sync import plan_sync

    action = tenant / PROVIDER_ACTION
    action.write_text(action.read_text() + "# our mirror\n")
    plan = plan_sync(tenant)
    assert PROVIDER_ACTION not in plan.stale
    assert any(PROVIDER_ACTION in note and "edited" in note for note in plan.notes)


def test_a_profile_still_loses_the_warnings_on_a_sync(tenant):
    from agentsmith.sync import _shared_files, plan_sync

    _declare(tenant, _what_a_new_repository_declared)
    (tenant / ".agenticframework" / "compliance.json").write_text("{}\n", encoding="utf-8")
    _commit_unseen(tenant)
    ports = json.loads(_shared_files(plan_sync(tenant, framework=REPO))[0][_PROVIDERS])["providers"]
    assert "not_gradable" not in ports["evals"] and "no_verdict" not in ports["evals"]


def _graph_nodes(root: Path) -> set[str]:
    return {node["id"] for node in json.loads((root / _GRAPH).read_text(encoding="utf-8"))["nodes"]}


def test_an_adopted_graph_already_holds_the_records_adopt_wrote(tenant):
    assert any("adoption" in node for node in _graph_nodes(tenant))
    assert any("001-scaffold" in node for node in _graph_nodes(tenant))


def test_adopt_leaves_the_manifest_holding_the_graphs_final_hash(tenant):
    from agentsmith.sync import _digest

    manifest = json.loads((tenant / ".agenticframework" / "scaffold.json").read_text(encoding="utf-8"))
    assert manifest["files"][_GRAPH] == _digest(tenant / _GRAPH)


def test_a_sync_redraws_the_graph_when_it_wrote_anything(tenant):
    from agentsmith.sync import plan_sync, sync

    # A hook behind the framework's, so this sync has something to write.
    hook = tenant / ".githooks" / "chain"
    hook.write_text(hook.read_text(encoding="utf-8") + "# an older hook\n", encoding="utf-8")
    graph = json.loads((tenant / _GRAPH).read_text(encoding="utf-8"))
    graph["nodes"] = [node for node in graph["nodes"] if "adoption" not in node["id"]]
    (tenant / _GRAPH).write_text(json.dumps(graph, indent=2) + "\n", encoding="utf-8")
    assert _git(tenant, "commit", "-qam", "chore: an older graph", "--no-verify").returncode == 0
    written = sync(plan_sync(tenant, framework=REPO))
    assert _GRAPH in written
    assert any("adoption" in node for node in _graph_nodes(tenant))


# ── A tenant `tenant init` made (.agent-rfc/designs/sync-keeps-tenant-record.md) ──

RECORD = ".agenticframework/scaffold.json"
ADOPTION = ".agent-rfc/designs/adoption.md"
SCAFFOLD = ".agent-rfc/designs/scaffold.md"
NO_ORIGIN = ".agent-rfc/designs/framework-sync.md"
INIT_WORKFLOWS = [f".github/workflows/{name}.yml" for name in (
    "ci-python-fastapi", "cd-staging", "cd-production", "eval-scorecard", "eval-fairness", "eval-hallucination",
    "eval-security")]


def _made_by_init(tmp_path, monkeypatch, architecture="layered", agentic=True):
    """A repository `tenant init` made, one commit old."""
    _set_env(tmp_path, monkeypatch)
    root = tmp_path / "tenant"
    root.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", "--template=", str(root)], check=True)

    from agentsmith.cli import init_tenant

    init_tenant("t", root, architecture=architecture, agentic=agentic)
    _git(root, "add", "-A")
    first = _git(root, "commit", "-m", "chore: scaffold", "-m", f"Design: {SCAFFOLD}",
                 "-m", "Review: n/a: generated scaffold")
    assert first.returncode == 0, first.stdout + first.stderr
    return root


@pytest.fixture()
def scaffolded(tmp_path, monkeypatch):
    return _copied(_made_by_init, tmp_path, monkeypatch)


def _record(root: Path) -> dict:
    return json.loads((root / RECORD).read_text())


def _rewrite_record(root: Path, **changes) -> None:
    """The record as something else left it; a value of None drops the key."""
    record = {key: value for key, value in {**_record(root), **changes}.items() if key not in changes
              or changes[key] is not None}
    (root / RECORD).write_text(json.dumps(record, indent=2) + "\n")


def _commit_small(root: Path) -> None:
    """The tenant's own commit, through its own gate, as a change of a few lines."""
    _git(root, "add", "-A")
    done = _git(root, "commit", "-m", "chore: our own", "-m", "Design: n/a: a few lines", "-m",
                "Review: n/a: a few lines")
    assert done.returncode == 0, done.stdout + done.stderr


def _commit_as_printed(root: Path, written: list[str], design: str) -> subprocess.CompletedProcess:
    from agentsmith.sync import commit_command

    command = commit_command(written, "9.9.9", design)
    return subprocess.run(["bash", "-c", f"git config user.name t; git config user.email t@x; {command}"],
                          cwd=root, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("agentic", [True, False])
@pytest.mark.parametrize("architecture", ["hexagonal", None])
@pytest.mark.parametrize("make", [_made_by_init, _adopted])
def test_a_sync_keeps_the_facts_the_record_holds(tmp_path, monkeypatch, moved_on, make, architecture, agentic):
    root = _copied(make, tmp_path, monkeypatch, architecture=architecture, agentic=agentic)

    assert ".githooks/chain" in _sync(root, framework=moved_on)

    record = _record(root)
    assert record["generated_by"] == "agentsmith sync", "the sync did rewrite the record"
    assert {key: record[key] for key in ("tenant", "stack", "architecture", "agentic")} == {
        "tenant": "t", "stack": "python-fastapi", "architecture": architecture, "agentic": agentic}


def test_a_record_that_never_said_agentic_is_not_made_to_say_no(scaffolded, moved_on):
    _rewrite_record(scaffolded, agentic=None)

    _sync(scaffolded, framework=moved_on)

    assert _record(scaffolded)["agentic"] is None, "not recorded is not the same answer as not agentic"


def test_an_edited_file_keeps_the_hash_the_framework_wrote(scaffolded, moved_on):
    """The tenant moved the pins in its own workflows, and touched everything else
    it was given. The record still lists each file, by what the framework wrote."""
    import hashlib

    def digest(rel: str) -> str:
        return hashlib.sha256((scaffolded / rel).read_bytes()).hexdigest()

    before = _record(scaffolded)["files"]
    edited = [rel for rel in before if not rel.startswith(".githooks/")]
    assert set(INIT_WORKFLOWS) <= set(edited)
    for rel in edited:
        (scaffolded / rel).write_text((scaffolded / rel).read_text() + "\n")
    _commit_small(scaffolded)

    written = _sync(scaffolded, framework=moved_on)

    after = _record(scaffolded)["files"]
    assert set(before) <= set(after), f"dropped: {sorted(set(before) - set(after))}"
    changed = {rel for rel in before if after[rel] != before[rel]}
    assert ".githooks/chain" in changed
    assert changed <= set(written), "only what this sync wrote gets a new hash"
    assert all(after[rel] != digest(rel) for rel in INIT_WORKFLOWS), "the tenant's bytes are not vouched for"


def test_a_file_that_is_gone_leaves_the_record_and_the_run_says_so(scaffolded, moved_on, capsys):
    gone = ".github/workflows/eval-fairness.yml"
    (scaffolded / gone).unlink()

    _sync(scaffolded, framework=moved_on)

    assert gone not in _record(scaffolded)["files"]
    assert f"{gone} is gone" in capsys.readouterr().out


def test_an_edited_file_is_named_by_every_sync_and_refreshed_once_reverted(tenant, moved_on):
    """One sync said "Revert it and re-run", and forgot the file as it said it."""
    from agentsmith.sync import plan_sync

    rel = ".cursor/hooks.json"
    ours = (tenant / rel).read_text()
    (tenant / rel).write_text(ours + "\n")
    _commit_small(tenant)
    _git(tenant, "add", "--", *_sync(tenant, framework=moved_on))
    assert _git(tenant, "commit", *SYNC_COMMIT).returncode == 0

    assert any(note.startswith(f"{rel} was edited here") for note in plan_sync(tenant).notes)

    # Reverted to what an older framework wrote: ours again, and stale.
    older = ours.replace("process-gate", "older-gate")
    (tenant / rel).write_text(older)
    import hashlib

    _rewrite_record(tenant, files={**_record(tenant)["files"], rel: hashlib.sha256(older.encode()).hexdigest()})
    assert rel in plan_sync(tenant).stale


def test_a_file_already_holding_the_frameworks_version_is_not_called_edited(tenant):
    from agentsmith.sync import plan_sync

    rel = ".cursor/hooks.json"
    _rewrite_record(tenant, files={**_record(tenant)["files"], rel: "0" * 64})

    plan = plan_sync(tenant)

    assert rel not in plan.stale
    assert not any(rel in note for note in plan.notes), plan.notes


def _as_made(root: Path) -> None:
    pass


def _mis_synced(root: Path) -> None:
    """What 4.1.4's sync left in a repository `tenant init` made, committed."""
    _rewrite_record(root, design=None, generated_by="agentsmith sync", agentic=False)
    (root / ADOPTION).write_text("---\nstatus: done\nscope:\n  - .githooks/chain\n---\n# Adopt t\n\n"
                                 "Generated by `agentsmith tenant adopt`.\n")
    _commit_small(root)


def _before_design_was_recorded(root: Path) -> None:
    _rewrite_record(root, design=None)
    _commit_small(root)


def _armed_by_hand(root: Path) -> None:
    for rel in (RECORD, ADOPTION):
        (root / rel).unlink()
    _commit_small(root)


@pytest.mark.parametrize("make, scene, design", [
    (_made_by_init, _as_made, SCAFFOLD),
    (_made_by_init, _before_design_was_recorded, SCAFFOLD),
    (_made_by_init, _mis_synced, SCAFFOLD),
    (_adopted, _as_made, ADOPTION),
    (_adopted, _before_design_was_recorded, ADOPTION),
    (_adopted, _armed_by_hand, NO_ORIGIN),
])
@pytest.mark.parametrize("older_workflow", [False, True])
def test_only_an_adopted_tenant_gets_an_adoption_record(tmp_path, monkeypatch, moved_on, make, scene, design,
                                                        older_workflow):
    """And the tenant's own gate accepts the commit: the one sync prints, and the
    one an `agentsmith-sync.yml` from before this makes, which names `adoption.md`
    whatever the tenant is."""
    from agentsmith.sync import plan_sync, sync

    root = _copied(make, tmp_path, monkeypatch)
    scene(root)
    had = (root / ADOPTION).read_text() if (root / ADOPTION).exists() else None

    plan = plan_sync(root, framework=moved_on)
    written = sync(plan)

    assert plan.design == design == _record(root)["design"]
    assert (root / design).is_file()
    if design != ADOPTION:
        assert ((root / ADOPTION).read_text() if (root / ADOPTION).exists() else None) == had, \
            "no adoption record is written, or added to, where nobody adopted"
    if older_workflow:
        _git(root, "add", "-A")
        result = _git(root, "commit", *SYNC_COMMIT)
    else:
        result = _commit_as_printed(root, written, plan.design)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(root, "status", "--porcelain").stdout == "", "nothing the sync wrote is left behind"
    assert _sync(root, framework=moved_on) == []


@pytest.mark.parametrize("record", [None, "not json", "[]", '"text"'])
def test_the_record_for_a_repository_of_unknown_origin_claims_none(tenant, moved_on, record):
    _armed_by_hand(tenant)
    if record is not None:
        (tenant / RECORD).write_text(record)

    _sync(tenant, framework=moved_on)

    text = (tenant / NO_ORIGIN).read_text()
    assert "agentsmith sync" in text
    for claim in ("tenant adopt", "tenant init", "not an agentic application"):
        assert claim not in text


def test_a_design_the_record_names_is_one_sync_knows(scaffolded, moved_on):
    """The record is repository content: it chooses between known paths, and never
    points a write anywhere else."""
    from agentsmith.sync import plan_sync

    for named in ("../outside.md", "README.md", ".agent-rfc/designs/mine.md", 7, ["x"]):
        _rewrite_record(scaffolded, design=named)
        assert plan_sync(scaffolded, framework=moved_on).design == SCAFFOLD


def test_a_scaffold_design_of_the_tenants_own_does_not_make_it_init_made(tenant, moved_on):
    (tenant / SCAFFOLD).write_text("# Our scaffolding\n")
    _rewrite_record(tenant, design=None, generated_by="agentsmith sync")

    from agentsmith.sync import plan_sync

    assert plan_sync(tenant, framework=moved_on).design == ADOPTION


# What the gate does with an older workflow's trailer.


def test_the_design_the_record_names_is_checked_like_any_other(scaffolded, moved_on):
    _sync(scaffolded, framework=moved_on)
    design = scaffolded / SCAFFOLD
    design.write_text(design.read_text().replace("  - .githooks/chain\n", ""))
    _git(scaffolded, "add", "-A")

    result = _git(scaffolded, "commit", *SYNC_COMMIT)

    assert result.returncode != 0
    assert f"Design: {SCAFFOLD} scope does not cover .githooks/chain" in result.stderr, result.stderr


def test_only_a_sync_commit_may_name_a_design_that_is_not_there(scaffolded, moved_on):
    _sync(scaffolded, framework=moved_on)
    _git(scaffolded, "add", "-A")

    result = _git(scaffolded, "commit", "-m", "chore: not a sync", "-m", f"Design: {ADOPTION}",
                  "-m", "Review: n/a: small")

    assert result.returncode != 0
    assert f"{ADOPTION} does not exist in this commit" in result.stderr, result.stderr


def test_the_gates_verdict_and_its_record_read_the_same_design():
    sys.path.insert(0, str(REPO / "scripts"))
    import gate_config as gc
    import gate_records as gr

    files = {RECORD: json.dumps({"design": SCAFFOLD}), SCAFFOLD: "---\nstatus: done\n---\n# Scaffold t\n"}
    sync = f"chore: sync\n\nDesign: {ADOPTION}\n\nReview: n/a: framework sync v9.9.9\n"

    assert gr.design_trailer(sync, files.get) == SCAFFOLD
    design, _review = gr.describe_records(sync, files.get, gc.Config({"gated": ["x"], "registry": "provider"}))
    assert design is not None and design["path"] == SCAFFOLD and design["title"] == "Scaffold t"

    elsewhere = sync.replace(ADOPTION, ".agent-rfc/designs/mine.md")
    assert gr.design_trailer(elsewhere, files.get) == ".agent-rfc/designs/mine.md"
    for record in (None, "not json", "[]", "{}", '{"design": 7}'):
        assert gr.design_trailer(sync, {RECORD: record}.get) == ADOPTION, record
