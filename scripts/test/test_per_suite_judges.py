"""Per-suite judge roles: which role judges a suite, and that everything about the
judge is read from that one role (.agent-rfc/designs/per-suite-judges.md, I1 and I2)."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest
import yaml

import _shared
import cost_router
from _shared import load_script
from agentsmith import gateway_registry as registry

SUITES = ("golden", "fairness", "hallucination")
SUBSETS = [c for n in range(4) for c in itertools.combinations(SUITES, n)]


def _entry(name: str, **extra) -> dict:
    """A role whose every property names the role, so a borrowed one shows."""
    return {"use": f"{name}-model", "fail_below": 0.5 + len(name) / 100, "calibrated_for": f"{name}-measured",
            "api_key_env": f"{name.upper()}_KEY", "timeout_s": 100 + len(name), **extra}


@pytest.fixture
def tenant(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Write a models.yaml binding these roles, and make it the repository in effect."""
    monkeypatch.setattr(_shared, "_REGISTRY_CACHE", {})
    for name in ("AGENT_JUDGE_MODEL", "AGENT_MODEL_PROFILE", "AI_STACK_MODE"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / ".agenticframework").mkdir()
    monkeypatch.chdir(tmp_path)

    def write(roles: dict, provider: str = "groq", **catalog) -> dict:
        doc = {
            "default_profile": "p",
            "catalog": {r["use"]: {"provider": provider, **catalog} for r in roles.values()},
            "profiles": {"p": roles},
        }
        (tmp_path / "models.yaml").write_text(yaml.safe_dump(doc), encoding="utf-8")
        _shared._REGISTRY_CACHE.clear()
        return doc

    return write


def test_the_scripts_role_list_is_the_packages() -> None:
    assert _shared.SUITE_JUDGE_ROLES == registry.SUITE_JUDGE_ROLES
    assert _shared.JUDGE_ROLE == registry.JUDGE_ROLE
    assert set(SUITES) == set(registry.SUITE_JUDGE_ROLES)


@pytest.mark.parametrize("bound", SUBSETS, ids="+".join)
def test_every_property_of_a_suites_judge_comes_from_its_one_role(tenant, monkeypatch, bound) -> None:
    roles = {"judge": _entry("judge"), **{f"judge_{s}": _entry(f"judge_{s}") for s in bound}}
    tenant(roles)
    for role in roles:
        monkeypatch.setenv(f"{role.upper()}_KEY", f"secret-of-{role}")
    revals = load_script("run-evals")

    for suite in (*SUITES, "shadow", None):
        expected = f"judge_{suite}" if suite in bound else "judge"  # the oracle: a lookup, not the resolver
        said = roles[expected]
        assert _shared.judge_role(suite) == expected
        if suite in registry.SUITE_JUDGE_ROLES:
            hint = registry.SUITE_JUDGE_ROLES[suite]
            assert registry.bound_role(registry.load_model_registry(), hint) == expected
        assert _shared.judge_model(suite) == said["use"]
        assert _shared.judge_calibrated_for(suite) == said["calibrated_for"]
        cfg = _shared.judge_config(suite)
        assert registry.timeout_s(cfg) == said["timeout_s"]
        assert cost_router._route_for_model(said["use"], cfg).api_key == f"secret-of-{expected}"
        if suite:
            assert revals._registry_fail_below(suite) == said["fail_below"]
        monkeypatch.delenv(said["api_key_env"])
        assert revals._missing_judge_credential(suite) == said["api_key_env"]
        monkeypatch.setenv(said["api_key_env"], f"secret-of-{expected}")


@pytest.mark.parametrize("suite", SUITES)
def test_a_per_suite_role_borrows_no_bar_from_judge(tenant, suite) -> None:
    tenant({"judge": _entry("judge"), f"judge_{suite}": {"use": "bare"}})
    assert load_script("run-evals")._registry_fail_below(suite) is None
    assert _shared.judge_calibrated_for(suite) is None
    assert registry.timeout_s(_shared.judge_config(suite)) == registry.DEFAULT_TIMEOUT_S


def test_two_roles_on_one_model_keep_their_own_credential_and_timeout(tenant, monkeypatch) -> None:
    """An id is not a role: a lookup by id would give both the first one's."""
    tenant({"judge": _entry("judge", use="same"), "judge_golden": _entry("judge_golden", use="same")})
    monkeypatch.setenv("JUDGE_KEY", "a")
    monkeypatch.setenv("JUDGE_GOLDEN_KEY", "b")
    sent = []

    class Reply:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": "{}"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}

    import httpx

    monkeypatch.setattr(httpx, "post", lambda url, json, headers, timeout: sent.append((headers, timeout)) or Reply())
    for suite in ("golden", "fairness"):
        cost_router.call("p", force_model="same", cfg=_shared.judge_config(suite))
    assert [(h["Authorization"], t) for h, t in sent] == [("Bearer b", 112.0), ("Bearer a", 105.0)]


@pytest.mark.parametrize("suite", SUITES)
def test_the_registry_wins_over_the_environment_for_every_role(tenant, monkeypatch, caplog, suite) -> None:
    tenant({"judge": _entry("judge"), f"judge_{suite}": _entry(f"judge_{suite}")})
    monkeypatch.setenv("AGENT_JUDGE_MODEL", "from-a-shell-profile")
    assert _shared.judge_model(suite) == f"judge_{suite}-model"
    assert f"`judge_{suite}` role" in caplog.text


def test_the_framework_registry_binds_no_per_suite_role() -> None:
    """A binding there would outrank a tenant's own `judge` without a word."""
    doc = yaml.safe_load(registry._FRAMEWORK_MODELS_YAML.read_text(encoding="utf-8"))
    bound = {role for profile in doc["profiles"].values() for role in profile}
    assert not bound & set(registry.SUITE_JUDGE_ROLES.values())


@pytest.mark.parametrize("hint", sorted(registry.SUITE_JUDGE_ROLES.values()))
def test_the_gateway_falls_back_to_judge(tenant, hint) -> None:
    from agentsmith.llm_gateway import LLMGateway

    tenant({"judge": _entry("judge")})
    assert LLMGateway(tenant_id="t")._select_role(hint)[1] == "judge"
    tenant({"judge": _entry("judge"), hint: _entry(hint)})
    assert LLMGateway(tenant_id="t")._select_role(hint)[1] == hint
    with pytest.raises(ValueError, match="No model registered"):
        LLMGateway(tenant_id="t")._select_role("judge_typo")


def test_a_routing_override_drops_what_described_the_old_model(tenant, tmp_path) -> None:
    tenant({"judge_hallucination": {"use": "g", "timeout_s": 300}}, "ollama",
           judge_style="granite_guardian", think=False, num_ctx=4096)
    override = tmp_path / ".agenticframework" / "tenant.yaml"
    override.write_text("gateway: {routing_overrides: {judge_hallucination: other}}", encoding="utf-8")
    entry = registry.load_model_registry()["judge_hallucination"]
    assert (entry["id"], entry["timeout_s"]) == ("other", 300)
    assert not {"judge_style", "think", "num_ctx"} & set(entry)
    override.write_text("gateway: {routing_overrides: {judge_hallucination: g}}", encoding="utf-8")
    assert registry.load_model_registry()["judge_hallucination"]["judge_style"] == "granite_guardian"


@pytest.mark.parametrize("bad", [0, -1, True, "60", float("nan"), float("inf")])
def test_an_unusable_timeout_is_refused_and_named(bad) -> None:
    with pytest.raises(ValueError, match="timeout_s"):
        registry.timeout_s({"id": "m", "timeout_s": bad})


# ── Calibration measures the judge of the suite it is about ──────────────────


def _calibrate(monkeypatch, tmp_path, *argv: str) -> tuple[int, dict]:
    calibrate = load_script("calibrate_judge")
    monkeypatch.setattr("eval_judge.run_judge", lambda prompt, model, cfg=None: {
        "score": 0.9 if "GOOD" in prompt else 0.1, "judged_by": model})
    cases = [{"id": f"{label}{i}", "input": "q", "reference_output": "r", "label": label,
              "actual_output": "GOOD" if label == "pass" else "BAD"} for label in ("pass", "fail") for i in range(4)]
    (tmp_path / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    out = tmp_path / "report.json"
    code = calibrate.main(["--cases", str(tmp_path / "cases.json"), "--out", str(out), *argv])
    return code, json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}


def test_calibration_measures_each_suites_judge_and_names_its_role(tenant, monkeypatch, tmp_path, capsys) -> None:
    tenant({"judge": _entry("judge"), "judge_golden": _entry("judge_golden")})
    code, report = _calibrate(monkeypatch, tmp_path)
    assert code == 0
    assert {(r["suite"], r["judged_by"]) for r in report["cases"]} == {
        ("shadow", "judge-model"), ("golden", "judge_golden-model")}
    printed = capsys.readouterr().out
    judge_part, golden_part = printed.split("on the judge_golden role")
    assert '"judge-model"' in judge_part and "shadow:" in judge_part and "fail_below: {golden" not in judge_part
    assert '"judge_golden-model"' in golden_part and "fail_below: {golden:" in golden_part
    # Each role got one of the two bars, so neither line may be pasted over what the role holds.
    assert printed.count("keep any other suite's value") == 2


def test_a_candidate_is_measured_for_every_suite(tenant, monkeypatch, tmp_path) -> None:
    tenant({"judge": _entry("judge"), "judge_golden": _entry("judge_golden")})
    _code, report = _calibrate(monkeypatch, tmp_path, "--judge", "candidate")
    assert {r["judged_by"] for r in report["cases"]} == {"candidate"}


def test_a_specialist_is_not_calibrated(tenant, monkeypatch, tmp_path, capsys) -> None:
    tenant({"judge": {"use": "g"}}, "ollama", judge_style="granite_guardian")
    code, _report = _calibrate(monkeypatch, tmp_path)
    assert code == 2
    assert "no score to calibrate" in capsys.readouterr().err
