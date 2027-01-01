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
import os
import random
import shutil
import subprocess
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
# The one step a workflow asks the provider through (.agent-rfc/designs/tenant-upgrade.md).
LOCAL = "./.github/actions/governance-provider"
LOCAL_STEP = {"name": "The governance provider this repository declares", "uses": LOCAL, "with": {"token": TOKEN}}


def _owner_repo(uses: str) -> str:
    return "/".join(uses.split("@", 1)[0].split("/")[:2]).lower()


def _as_the_runner_sees_it(doc: dict, action: dict, declared: str | None) -> dict:
    """`doc` with each call of the local action replaced by that action's own steps,
    its token input filled in, and the release the declaration names."""
    def steps(job: dict) -> list[dict]:
        out: list[dict] = []
        for step in job.get("steps") or []:
            if step.get("uses") != LOCAL:
                out.append(step)
                continue
            for nested in action["runs"]["steps"]:
                given = dict(nested.get("with") or {})
                if given.get("token") == "${{ inputs.token }}":
                    given["token"] = (step.get("with") or {}).get("token")
                if given.get("ref") == "${{ steps.declared.outputs.ref }}":
                    given["ref"] = declared
                out.append({**nested, **({"with": given} if given else {})})
        return out
    return {"jobs": {name: {**job, "steps": steps(job)} for name, job in (doc.get("jobs") or {}).items()}}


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
            if uses == LOCAL:
                problems.append(f"{where}: the repository holds no such action")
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
    assert setup not in text and (ref is None or ref not in text), "the declaration alone names the release"
    seen = _as_the_runner_sees_it(yaml.safe_load(text), yaml.safe_load(_action(setup)), ref)
    assert _unresolved(seen, visibility, ref) == []
    if "{{PROVIDER_SETUP}}" in raw:
        assert _unresolved(yaml.safe_load(text), visibility, ref), "without the local action nothing resolves"


def _action(setup: str) -> str:
    """The local action as a tenant declaring `setup` holds it."""
    from agentsmith.adopt import PROVIDER_ACTION, provider_file

    text = provider_file(REPO, PROVIDER_ACTION, setup)
    assert text is not None
    return text


def test_another_providers_step_is_written_as_declared_and_given_no_agentsmith_token():
    runs = yaml.safe_load(_action("example/othergov/setup@v7"))["runs"]
    assert runs == {"using": "composite", "steps": [{"uses": "example/othergov/setup@v7"}]}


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
    """Each job is its template's steps, unchanged but for the provider step, which
    becomes the local action, and `uses:` moving to the checkout. Only another
    provider's tenant gets a checkout of AgentSmith, for the helpers it still uses."""
    from agentsmith.adopt import render_provider

    raw = (TEMPLATES / template).read_text(encoding="utf-8")
    version_ref = ref or "v0.0.0-test"
    plain = yaml.safe_load(raw.replace("{{PROVIDER_SETUP}}", setup).replace("{{AGENTSMITH_REF}}", version_ref))
    rendered = yaml.safe_load(render_provider(raw, setup, version_ref))
    theirs = setup.startswith("example/")
    assert rendered.keys() == plain.keys()
    for name, job in (plain.get("jobs") or {}).items():
        steps = list((rendered["jobs"][name].get("steps") or []))
        # The checkout the render adds is the one at CHECKOUT_PATH; the sync
        # workflow's own checkout of the latest release is one of its steps.
        checkouts = [i for i, s in enumerate(steps) if (s.get("with") or {}).get("path") == CHECKOUT_PATH]
        assert len(checkouts) <= (1 if theirs else 0), name
        kept = [s for i, s in enumerate(steps) if not checkouts or i not in (checkouts[0], checkouts[0] + 1)]
        expected = [LOCAL_STEP if s == {"uses": setup} else {**s, "uses": _local(s["uses"])} if "uses" in s else s
                    for s in (job.get("steps") or [])]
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
    declared = json.loads((root / ".agenticframework" / "providers.json").read_text(encoding="utf-8"))
    declared_ref = declared["providers"]["gate"]["setup"].rpartition("@")[2]
    action = yaml.safe_load((root / LOCAL / "action.yml").read_text(encoding="utf-8"))
    for wf in workflows:
        doc = _as_the_runner_sees_it(yaml.safe_load(wf.read_text(encoding="utf-8")), action, declared_ref)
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
def test_adopt_keeps_the_provider_a_repository_already_declared(tmp_path, monkeypatch):
    from agentsmith.adopt import adopt, describe, plan_adoption

    monkeypatch.setenv("AGENTSMITH_DIR", str(REPO))
    (tmp_path / ".agenticframework").mkdir()
    declaration = tmp_path / ".agenticframework" / "providers.json"
    declaration.write_text('{"contract": 3, "providers": {"gate": {"command": "othergov gate", '
                           '"setup": "example/othergov/setup@v7"}}}\n')
    (tmp_path / "app.py").write_text("VALUE = 1\n")
    for command in (["init", "-q", "--template="], ["add", "-A"], ["commit", "-qm", "feat: ours"]):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@x", *command], check=True)
    before = declaration.read_bytes()
    plan = plan_adoption("acme", tmp_path, stack="go", gate=["*.py"])
    assert "CI runs        example/othergov/setup@v7" in describe(plan)
    adopt(plan)
    assert declaration.read_bytes() == before
    action = yaml.safe_load((tmp_path / LOCAL / "action.yml").read_text(encoding="utf-8"))
    assert action["runs"]["steps"] == [{"uses": "example/othergov/setup@v7"}]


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


# ── I1: one file names the release (.agent-rfc/designs/tenant-upgrade.md) ─────

NAMES_THE_RELEASE = {".agenticframework/providers.json", ".agenticframework/scaffold.json"}

# `framework.version` is the library's, and the header of .cursorrules repeats it.
UNTIL_SLICE_3 = {".agenticframework/tenant.yaml", ".cursorrules"}


def _naming(root: Path, release: str) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(root).parts[:1] and release.encode() in p.read_bytes()}


@needs_git
@pytest.mark.parametrize("how", ["python-fastapi", "ts-react", "go", "adopt"])
@pytest.mark.parametrize("ref", ["v97.31.5", SHA, "release/97.31"])
def test_only_the_declaration_and_the_record_name_the_release(tmp_path, monkeypatch, how, ref):
    from agentsmith import cli
    from agentsmith.adopt import adopt, plan_adoption

    monkeypatch.setattr(cli, "_default_framework_version", lambda: "97.31.5")
    monkeypatch.setenv("HOME", str(tmp_path / "empty-home"))
    monkeypatch.setenv("AGENTSMITH_DIR", str(REPO))
    root = tmp_path / "repo"
    root.mkdir()
    (root / "app.py").write_text("VALUE = 1\n")
    for command in (["init", "-q", "--template="], ["add", "-A"], ["commit", "-qm", "feat: ours"]):
        subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@x", *command], check=True)
    if how == "adopt":
        adopt(plan_adoption("acme", root, stack="python-fastapi", framework_ref=ref))
    else:
        cli.init_tenant("acme", root, stack=how, framework_ref=ref)

    assert _naming(root, ref) | _naming(root, "97.31.5") <= NAMES_THE_RELEASE | UNTIL_SLICE_3
    assert ".agenticframework/providers.json" in _naming(root, ref)


def test_a_release_ci_would_refuse_is_refused_before_anything_is_written(tmp_path):
    from agentsmith.cli import init_tenant

    for ref in ("-x", "a b", "v1;id", "v1..v2", "$(id)", "v1\n"):
        with pytest.raises(ValueError, match="not a tag, branch or commit"):
            init_tenant("acme", tmp_path, stack="go", framework_ref=ref)
    assert list(tmp_path.iterdir()) == []


# ── I2: the local action takes exactly the declared release, or stops ─────────

_OURS = "bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith"


def _setup(value: str) -> str:
    return '{"contract": 3, "providers": {"gate": {"command": "agentsmith gate", "setup": "%s"}}}' % value


# The declaration as text, and the release CI must run. None: it must stop. Empty:
# the repository declares itself ungoverned, and CI goes on with nothing installed.
DECLARATIONS = {
    "a tag": (_setup(f"{_OURS}@v4.1.4"), "v4.1.4"),
    "a commit": (_setup(f"{_OURS}@{SHA}"), SHA),
    "a branch with a slash": (_setup(f"{_OURS}@claude/one-home"), "claude/one-home"),
    "the old public name, in another case":
        (_setup(f"{_OURS.replace('AgentSmithPvt', 'agentsmith')}@v4.0.1"), "v4.0.1"),
    "spaces and CRLF": ('{\r\n "providers": {"gate": {\r\n  "setup"  :  "%s@v1.0.0"\r\n}}}' % _OURS, "v1.0.0"),
    "the words in a note": ('{"_about": "see \\"setup\\": \\"%s@v9\\"", "providers": {"gate": {"setup": "%s@v1"}}}'
                            % (_OURS, _OURS), "v1"),
    "another provider's beside it": ('{"providers": {"gate": {"setup": "%s@v1"}, "evals": {"setup": "x/y@v2"}}}'
                                     % _OURS, "v1"),
    "no setup": ('{"providers": {"gate": {"command": "agentsmith gate"}}}', None),
    "ungoverned": ('{"providers": {"gate": "none"}}', ""),
    "ungoverned, its CI still using AgentSmith's actions":
        ('{"providers": {"gate": "none", "actions": {"setup": "%s@v1"}}}' % _OURS, "v1"),
    "ungoverned, in AgentSmith's words only":
        ('{"_about": "`\\"gate\\": \\"none\\"` is ungoverned", "providers": {}}', None),
    "a gate called none": ('{"providers": {"gate": {"command": "none"}}}', None),
    "empty": (_setup(""), None),
    "no release": (_setup(f"{_OURS}@"), None),
    "two of them": ('{"providers": {"gate": {"setup": "%s@v1"}, "evals": {"setup": "%s@v2"}}}' % (_OURS, _OURS), None),
    "two, a line each": ('{"gate": {"setup": "%s@v1"},\n"evals": {"setup": "%s@v2"}}' % (_OURS, _OURS), None),
    "another repository": (_setup(f"someone/AgentSmithPvt/{_OURS.split('/', 2)[2]}@v1"), None),
    "a longer repository name": (_setup(f"{_OURS.replace('AgentSmithPvt', 'AgentSmithPvtFork')}@v1"), None),
    "another owner after ours": (_setup(f"{_OURS}@v1@evil/repo"), None),
    "an option": (_setup(f"{_OURS}@--upload-pack=x"), None),
    "a parent path": (_setup(f"{_OURS}@v1/../../x"), None),
    "a substitution": (_setup(f"{_OURS}@$(touch owned)"), None),
    "backquotes": (_setup(f"{_OURS}@`touch owned`"), None),
    "a second output": (_setup(f"{_OURS}@v1\nref=evil"), None),
    "an escaped newline": (_setup(f"{_OURS}@v1\\nref=evil"), None),
    "an accented letter": (_setup(f"{_OURS}@v1é"), None),
    "not JSON": ("gate: agentsmith", None),
}


@pytest.mark.parametrize("case", DECLARATIONS)
def test_ci_runs_exactly_the_declared_release_or_stops(tmp_path, case):
    declaration, expected = DECLARATIONS[case]
    first = yaml.safe_load(_action(f"{_OURS}@v0"))["runs"]["steps"][0]
    assert "uses" not in first, "the release is settled before anything is fetched"
    assert {s.get("if") for s in yaml.safe_load(_action(f"{_OURS}@v0"))["runs"]["steps"][1:]} == \
        {"steps.declared.outputs.ref != ''"}, "and nothing after it runs without one"
    (tmp_path / ".agenticframework").mkdir()
    (tmp_path / ".agenticframework" / "providers.json").write_bytes(declaration.encode("utf-8"))
    output = tmp_path / "output"
    output.write_text("")

    done = subprocess.run(["bash", "-c", first["run"]], cwd=tmp_path, capture_output=True, text=True, check=False,
                          env={"PATH": os.environ["PATH"], "GITHUB_WORKSPACE": str(tmp_path),
                               "GITHUB_OUTPUT": str(output), "LANG": "en_US.UTF-8"})

    assert not (tmp_path / "owned").exists()
    if expected is None:
        assert done.returncode != 0 and output.read_text() == "", done.stdout
        assert "::error::.agenticframework/providers.json" in done.stdout, "it says which file to look at"
    else:
        assert done.returncode == 0, done.stdout + done.stderr
        assert output.read_text() == (f"ref={expected}\n" if expected else "")


def test_a_workflow_that_forgot_its_checkout_is_told_so(tmp_path):
    script = yaml.safe_load(_action(f"{_OURS}@v0"))["runs"]["steps"][0]["run"]
    done = subprocess.run(["bash", "-c", script], cwd=tmp_path, capture_output=True, text=True, check=False,
                          env={"PATH": os.environ["PATH"], "GITHUB_WORKSPACE": str(tmp_path),
                               "GITHUB_OUTPUT": str(tmp_path / "output")})
    assert done.returncode != 0 and "check this repository out" in done.stdout


@needs_git
@pytest.mark.parametrize("how", ["init", "adopt", "sync"])
def test_a_repositorys_own_action_of_that_name_is_never_taken_for_the_provider(tmp_path, monkeypatch, how):
    """Called as the provider, it would run whatever it does as the gate."""
    from agentsmith.adopt import plan_adoption
    from agentsmith.cli import init_tenant
    from agentsmith.sync import plan_sync

    root = tmp_path / "tenant"
    if how == "sync":
        root = _adopted(tmp_path, monkeypatch)
    action = root / LOCAL / "action.yml"
    action.parent.mkdir(parents=True, exist_ok=True)
    action.write_text("name: ours\nruns: {using: composite, steps: []}\n")
    if how == "adopt":
        (root / "app.py").write_text("VALUE = 1\n")
        for command in (["init", "-q", "--template="], ["add", "-A"], ["commit", "-qm", "feat: ours"]):
            subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@x", *command], check=True)
    before = _files(root)
    with pytest.raises(ValueError, match="is this repository's own, and AgentSmith"):
        {"init": lambda: init_tenant("acme", root, stack="go"),
         "adopt": lambda: plan_adoption("acme", root, stack="go"),
         "sync": lambda: plan_sync(root)}[how]()
    assert _files(root) == before


# ── The provider leaves the workspace (.agent-rfc/designs/provider-outside-workspace.md) ──
#
# The action's own script, run over a checkout of the provider's own files. The oracle is
# the test's walk of the files before and after: a scratch tenant's `vitest run` collected 32
# of AgentSmith's test files because they were there to be found.

ACTIONS = REPO / ".github" / "actions"
DEFINITIONS = f"{CHECKOUT_PATH}/.github/actions/"
TENANT = {
    "package.json": "{}\n",
    ".env.example": "A=1\n",
    "src/App.test.ts": "tenant test\n",
    # Names the provider has too: the tenant's own are not the provider's.
    "portal/test/own.test.ts": "tenant portal\n",
    ".github/actions/mine/action.yml": "name: mine\n",
}


def _files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture(scope="module")
def provider_source(tmp_path_factory) -> Path:
    """The provider as a checkout has it, with a `.git/config`: the parts a setup runs, and
    parts a tenant's tools would collect. Not all of it, which each case would copy."""
    listed = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                             "--", ".github", "agentsmith/*.py", "portal/test", "templates/in-app-widget",
                             "pyproject.toml"], capture_output=True, text=True, check=True).stdout
    root = tmp_path_factory.mktemp("provider") / "src"
    for rel in filter(None, listed.split("\0")):
        if (REPO / rel).is_file():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / rel, root / rel)
    assert list(root.glob("portal/test/*.test.ts")), "what a tenant's vitest collected"
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("[core]\n")
    return root


class _Job:
    """One job on a runner: a workspace holding a tenant, and the setup action run in it."""

    def __init__(self, base: Path, workspace: Path) -> None:
        self.workspace, self.temp, self.env_file = workspace, base / "_temp", base / "_env"
        for directory in (workspace, self.temp, base / "bin"):
            directory.mkdir(parents=True, exist_ok=True)
        for rel, text in TENANT.items():
            (workspace / rel).parent.mkdir(parents=True, exist_ok=True)
            (workspace / rel).write_text(text)
        # Everything but the install from the package index is the real thing.
        python = base / "bin" / "python"
        python.write_text(f'#!/bin/sh\nif [ "$1 $2" = "-m pip" ]; then exit 0; fi\nexec "{sys.executable}" "$@"\n')
        python.chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in ("AGENTSMITH_DIR", "PYTHONPATH")}
        self.env.update(PATH=f"{base / 'bin'}{os.pathsep}{os.environ['PATH']}", RUNNER_TEMP=str(self.temp),
                        GITHUB_ENV=str(self.env_file), GITHUB_PATH=str(base / "_path"),
                        PYTHONDONTWRITEBYTECODE="1")

    def setup(self, action: Path, workspace: Path | None = None) -> dict[str, str]:
        steps = yaml.safe_load((action / "action.yml").read_text(encoding="utf-8"))["runs"]["steps"]
        [script] = [s["run"] for s in steps if "run" in s]
        done = subprocess.run(["bash", "-c", script.replace("${{ github.action_path }}", str(action))],
                              cwd=self.workspace, capture_output=True, text=True, check=False,
                              env={**self.env, "GITHUB_WORKSPACE": str(workspace or self.workspace)})
        assert done.returncode == 0, done.stdout + done.stderr
        return dict(line.split("=", 1) for line in self.env_file.read_text().splitlines())

    def answers_from(self) -> str:
        """The directory the installed `agentsmith` runs from; it must answer in the tenant."""
        shim = self.temp / "agentsmith-provider" / "bin" / "agentsmith"
        done = subprocess.run([str(shim), "version"], cwd=self.workspace, capture_output=True, text=True,
                              check=False, env=self.env)
        assert done.returncode == 0, done.stderr
        return shim.read_text(encoding="utf-8").split('PYTHONPATH="', 1)[1].split("$", 1)[0]


@needs_git
@pytest.mark.parametrize(("workspace", "runs"), [("ws", 1), ("a work space", 2), ("linked", 1)])
def test_after_setup_the_workspace_holds_the_tenant_and_the_action_definitions(
        tmp_path, provider_source, workspace, runs):
    path = tmp_path / workspace
    if workspace == "linked":
        (tmp_path / "real").mkdir()
        path.symlink_to(tmp_path / "real")
    job = _Job(tmp_path, path)
    shutil.copytree(provider_source, path / CHECKOUT_PATH)
    published = _files(provider_source)

    for _ in range(runs):
        env = job.setup(path / CHECKOUT_PATH / ".github" / "actions" / "setup-agentsmith")

    after = _files(path)
    definitions = {f"{CHECKOUT_PATH}/{rel}": data for rel, data in published.items()
                   if rel.startswith(".github/actions/")}
    assert definitions, "the provider under test has actions"
    assert after == {**{rel: text.encode() for rel, text in TENANT.items()}, **definitions}
    moved = Path(env["AGENTSMITH_DIR"])
    assert path.resolve() not in moved.resolve().parents
    assert _files(moved) == published, "the provider moved whole"
    assert job.answers_from() == str(moved)


@needs_git
@pytest.mark.parametrize("where", ["fetched by GitHub", "AgentSmith's own repository", "another name"])
def test_a_provider_that_is_not_the_jobs_checkout_is_left_where_it_is(tmp_path, provider_source, where):
    job = _Job(tmp_path, tmp_path / "ws")
    root = {"fetched by GitHub": tmp_path / "_actions" / "AgentSmithPvt" / "v1",
            "AgentSmith's own repository": tmp_path / "own",
            "another name": job.workspace / "agentsmith-src"}[where]
    shutil.copytree(provider_source, root)

    env = job.setup(root / ".github" / "actions" / "setup-agentsmith",
                    workspace=root if where == "AgentSmith's own repository" else None)

    assert _files(root) == _files(provider_source)
    assert Path(env["AGENTSMITH_DIR"]).resolve() == root.resolve()
    assert {rel for rel in _files(job.workspace) if not rel.startswith("agentsmith-src/")} == set(TENANT)


@needs_git
def test_every_action_a_job_names_still_resolves_after_setup(tmp_path, provider_source):
    from agentsmith.adopt import render_provider

    job = _Job(tmp_path, tmp_path / "ws")
    shutil.copytree(provider_source, job.workspace / CHECKOUT_PATH)
    job.setup(job.workspace / CHECKOUT_PATH / ".github" / "actions" / "setup-agentsmith")
    named = set()
    for template in sorted(TEMPLATES.glob("*.yml")):
        text = render_provider(template.read_text(encoding="utf-8"),
                               "bobbyaqlaar/AgentSmithPvt/.github/actions/setup-agentsmith@v1.0.0")
        for spec in (yaml.safe_load(text).get("jobs") or {}).values():
            uses = [s.get("uses", "") for s in spec.get("steps") or []]
            named |= {u[2:] for u in uses if u.startswith(f"./{DEFINITIONS}")}
    assert len(named) > 1, "more than the setup action itself"
    assert [n for n in sorted(named) if not (job.workspace / n / "action.yml").is_file()] == []
    # A definition is all that stays, so no other action may read a file beside its own.
    readers = [p.parent.name for p in ACTIONS.glob("*/action.yml") if "action_path" in p.read_text(encoding="utf-8")]
    assert readers == ["setup-agentsmith"]
