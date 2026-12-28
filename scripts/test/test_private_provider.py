"""
scripts/test/test_private_provider.py — every workflow AgentSmith writes resolves
against the private provider, for a public tenant and a private one alike
(.agent-rfc/designs/private-provider.md).

The public bobbyaqlaar/AgentSmith holds no code from 2026-12-28; the harness is the
private bobbyaqlaar/AgentSmithPvt. A public repository cannot `uses:` a private
one's action, so the scratch tenants' gates failed to resolve the setup step. The
oracle here is a resolver written from GitHub's rules over the parsed YAML — it
shares nothing with the renderer's line scan.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest
import yaml

from test_framework_sync import _adopted, _as_an_older_framework_left_it, _sync
from test_process_gate import REPO, needs_git

sys.path.insert(0, str(REPO))

TEMPLATES = REPO / "workflow-templates"
PRIVATE = "bobbyaqlaar/agentsmithpvt"
PUBLIC_SNAPSHOT = "bobbyaqlaar/agentsmith"
TOKEN = "${{ secrets.AGENTSMITH_READ_TOKEN || github.token }}"
CHECKOUT_PATH = ".agentsmith-provider"
# AgentSmithPvt's Settings → Actions → Access, measured 2026-12-28. The renderer
# must not rely on it; the resolver honours it, so a remote reference fails.
ACCESS_GRANTED_TO_PRIVATE_TENANTS = False
SHA = "0123456789abcdef0123456789abcdef01234567"


def _owner_repo(uses: str) -> str:
    return "/".join(uses.split("@", 1)[0].split("/")[:2]).lower()


def _unresolved(doc: dict, visibility: str, expected_ref: str | None = None) -> list[str]:
    """Every `uses:` GitHub would fail to resolve for a tenant of `visibility`,
    or that runs the provider from a checkout that is missing, misplaced, at
    another ref, or left in the tenant's tree."""
    problems: list[str] = []
    for name, job in (doc.get("jobs") or {}).items():
        own_checkout, provider_ref = False, None
        steps = job.get("steps") or []
        for i, step in enumerate(steps):
            uses = step.get("uses")
            if not uses:
                continue
            where = f"{name}[{i}] {uses}"
            if uses.startswith("actions/checkout@"):
                repo = (step.get("with") or {}).get("repository")
                if repo is None:
                    own_checkout = True
                elif repo.lower() == PRIVATE:
                    w = step["with"]
                    if not own_checkout:
                        problems.append(f"{where}: the provider is checked out before the job's own checkout, "
                                        "which cleans it away")
                    if w.get("token") != TOKEN:
                        problems.append(f"{where}: token {w.get('token')!r}, not {TOKEN}")
                    if w.get("persist-credentials") is not False:
                        problems.append(f"{where}: the token is left in the provider's .git/config")
                    following = steps[i + 1] if i + 1 < len(steps) else {}
                    if "info/exclude" not in following.get("run", "") or w.get("path", "") not in following["run"]:
                        problems.append(f"{where}: the checkout is left in the tenant's tree")
                    provider_ref = str(w.get("ref"))
                continue
            if uses.startswith(f"./{CHECKOUT_PATH}/"):
                if provider_ref is None:
                    problems.append(f"{where}: no checkout of the provider earlier in the job")
                elif expected_ref is not None and provider_ref != expected_ref:
                    problems.append(f"{where}: provider at {provider_ref}, declared {expected_ref}")
                continue
            if uses.startswith("./"):
                continue  # the tenant's own
            repo = _owner_repo(uses)
            if repo == PUBLIC_SNAPSHOT:
                problems.append(f"{where}: the public repository holds no code")
            elif repo == PRIVATE and not (visibility == "private" and ACCESS_GRANTED_TO_PRIVATE_TENANTS):
                problems.append(f"{where}: a {visibility} tenant cannot use a private repository's action")
    return problems


def _setups() -> list[tuple[str, str | None]]:
    """(declared setup, the ref the provider must be checked out at)."""
    rng = random.Random(20261228)  # noqa: S311 -- generated test cases, not a secret
    legacy = ["".join(c.upper() if rng.random() < 0.5 else c.lower() for c in "bobbyaqlaar/AgentSmith")
              for _ in range(3)]
    return [
        ("bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith@v4.1.2", "v4.1.2"),
        (f"bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith@{SHA}", SHA),
        *[(f"{name}/.github/actions/setup-agentsmith@v4.0.1", "v4.0.1") for name in legacy],
        ("example/othergov/setup@v7", None),
    ]


@pytest.mark.parametrize("visibility", ["public", "private"])
@pytest.mark.parametrize("setup,ref", _setups())
@pytest.mark.parametrize("template", sorted(p.name for p in TEMPLATES.glob("*.yml")))
def test_every_rendered_template_resolves_for_either_tenant(template, setup, ref, visibility):
    from agentsmith.adopt import render_provider

    raw = (TEMPLATES / template).read_text(encoding="utf-8")
    text = render_provider(raw, setup)
    assert "{{PROVIDER_SETUP}}" not in text and "{{AGENTSMITH_REF}}" not in text
    assert _unresolved(yaml.safe_load(text), visibility, ref) == []
    if setup.startswith("example/") and "{{PROVIDER_SETUP}}" in raw:
        assert f'"{setup}"' in text, "another provider's setup is written as declared"


@pytest.mark.parametrize("visibility", ["public", "private"])
def test_the_remote_form_fails_the_resolver_for_a_public_tenant(visibility):
    """The oracle can fail: the unrendered remote form is what the scratch tenants ran."""
    raw = (TEMPLATES / "agentsmith-gates.yml").read_text(encoding="utf-8").replace(
        "{{PROVIDER_SETUP}}", "bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith@v4.1.2")
    assert _unresolved(yaml.safe_load(raw), visibility), "a remote private action must not resolve without access"
    snapshot = raw.replace("AgentSmithPvt", "AgentSmith")
    assert any("holds no code" in p for p in _unresolved(yaml.safe_load(snapshot), visibility))


def _local(uses: str) -> str:
    """What a remote AgentSmith action becomes: the same action, from the checkout."""
    if _owner_repo(uses) in (PRIVATE, PUBLIC_SNAPSHOT) and "/.github/actions/" in uses:
        return f"./{CHECKOUT_PATH}/.github/actions/" + uses.split("/.github/actions/", 1)[1].split("@", 1)[0]
    return uses


@pytest.mark.parametrize("setup,ref", _setups())
@pytest.mark.parametrize("template", sorted(p.name for p in TEMPLATES.glob("*.yml")))
def test_the_render_adds_one_checkout_per_job_and_keeps_every_step(template, setup, ref):
    """Each job is its template's steps, unchanged but for `uses:` moving to the
    checkout, with at most the checkout and its exclude step added."""
    from agentsmith.adopt import render_provider

    raw = (TEMPLATES / template).read_text(encoding="utf-8")
    version_ref = ref or "v0.0.0-test"
    plain = yaml.safe_load(raw.replace("{{PROVIDER_SETUP}}", setup).replace("{{AGENTSMITH_REF}}", version_ref))
    rendered = yaml.safe_load(render_provider(raw, setup, version_ref))
    assert rendered.keys() == plain.keys()
    for name, job in (plain.get("jobs") or {}).items():
        steps = list((rendered["jobs"][name].get("steps") or []))
        # The checkout the render adds is the one at CHECKOUT_PATH; the sync
        # workflow's own checkout of the latest release is one of its steps.
        checkouts = [i for i, s in enumerate(steps) if (s.get("with") or {}).get("path") == CHECKOUT_PATH]
        assert len(checkouts) <= 1, name
        kept = [s for i, s in enumerate(steps) if not checkouts or i not in (checkouts[0], checkouts[0] + 1)]
        expected = [{**s, "uses": _local(s["uses"])} if "uses" in s else s for s in (job.get("steps") or [])]
        assert kept == expected, name
        assert {k: v for k, v in rendered["jobs"][name].items() if k != "steps"} == \
            {k: v for k, v in job.items() if k != "steps"}, name


def test_two_refs_in_one_job_are_refused():
    from agentsmith.adopt import render_provider

    text = ("jobs:\n  j:\n    steps:\n      - uses: actions/checkout@v4\n"
            "      - uses: bobbyaqlaar/AgentSmithPvt/.github/actions/a@v1\n"
            "      - uses: bobbyaqlaar/AgentSmithPvt/.github/actions/b@v2\n")
    with pytest.raises(ValueError, match="v1 and at v2"):
        render_provider(text, "x/y/setup@v0")


# ── I2: which declared setups are AgentSmith's ────────────────────────────────


def _setup_cases() -> list[str]:
    rng = random.Random(7)  # noqa: S311 -- generated test cases, not a secret
    cases = []
    for name in ("bobbyaqlaar/AgentSmith", "bobbyaqlaar/AgentSmithPvt", "bobbyaqlaar/AgentSmithX",
                 "bobbyaqlaar/AgentSmithPvtFork", "someone/AgentSmith", "bobbyaqlaar/Agent"):
        for _ in range(3):
            cased = "".join(c.upper() if rng.random() < 0.5 else c.lower() for c in name)
            for action, ref in (("setup-agentsmith", "v4.1.2"), ("setup-agentsmith", "main"),
                                ("setup-agentsmith", SHA), ("gcp-auth", "v4.1.2")):
                cases.append(f"{cased}/.github/actions/{action}@{ref}")
    return cases


@pytest.mark.parametrize("setup", _setup_cases())
def test_agentsmiths_own_setup_is_told_from_another_providers(setup):
    from agentsmith.adopt import is_agentsmith_setup

    repo, _, rest = setup.partition("/.github/")
    expected = repo.lower() in (PUBLIC_SNAPSHOT, PRIVATE) and rest.startswith("actions/setup-agentsmith@")
    assert is_agentsmith_setup(setup) is expected


# ── End to end: adopt, sync and init write workflows that resolve ─────────────


def _every_workflow_resolves(root: Path, ref: str) -> None:
    workflows = sorted((root / ".github" / "workflows").glob("*.yml"))
    assert workflows
    for wf in workflows:
        doc = yaml.safe_load(wf.read_text(encoding="utf-8"))
        for visibility in ("public", "private"):
            assert _unresolved(doc, visibility, ref) == [], (wf.name, visibility)


@needs_git
def test_adopt_writes_workflows_that_resolve(tmp_path, monkeypatch):
    from agentsmith.cli import _default_framework_version

    root = _adopted(tmp_path, monkeypatch)
    _every_workflow_resolves(root, "v" + _default_framework_version())
    sync = (root / ".github" / "workflows" / "agentsmith-sync.yml").read_text(encoding="utf-8")
    assert "repository: bobbyaqlaar/AgentSmithPvt" in sync and "repos/bobbyaqlaar/AgentSmithPvt/releases" in sync


@needs_git
def test_sync_moves_a_tenant_pinned_to_the_public_name_onto_the_private_provider(tmp_path, monkeypatch):
    """The scratch tenants' case: declared, and pinned in CI, under the old name."""
    from agentsmith.cli import _default_framework_version

    root = _adopted(tmp_path, monkeypatch)
    declaration = root / ".agenticframework" / "providers.json"
    declared = json.loads(declaration.read_text())
    declared["providers"]["gate"]["setup"] = "bobbyaqlaar/agentsmith/.github/actions/setup-agentsmith@v4.0.1"
    declaration.write_text(json.dumps(declared, indent=2) + "\n")
    gates = root / ".github" / "workflows" / "agentsmith-gates.yml"
    gates.write_text((TEMPLATES / "agentsmith-gates.yml").read_text(encoding="utf-8").replace(
        "{{PROVIDER_SETUP}}", "bobbyaqlaar/agentsmith/.github/actions/setup-agentsmith@v4.0.1"))
    _as_an_older_framework_left_it(root, ".agenticframework/providers.json", ".github/workflows/agentsmith-gates.yml")
    assert _unresolved(yaml.safe_load(gates.read_text()), "public"), "the old pin is what failed"

    written = _sync(root)

    version = "v" + _default_framework_version()
    assert ".github/workflows/agentsmith-gates.yml" in written
    setup = json.loads(declaration.read_text())["providers"]["gate"]["setup"]
    assert setup == f"bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith@{version}"
    _every_workflow_resolves(root, version)


@pytest.mark.parametrize("stack", ["python-fastapi", "ts-react", "go"])
def test_init_writes_workflows_that_resolve(tmp_path, monkeypatch, stack):
    from agentsmith.cli import init_tenant

    monkeypatch.setenv("HOME", str(tmp_path / "empty-home"))
    repo = tmp_path / "repo"
    repo.mkdir()
    init_tenant("acme", repo, stack=stack, framework_ref="v9.9.9")
    _every_workflow_resolves(repo, "v9.9.9")
