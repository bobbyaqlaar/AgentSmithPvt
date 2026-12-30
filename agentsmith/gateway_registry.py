"""
agentsmith/gateway_registry.py — Model registry loading, profile flattening, and degrade chains.

Extracted from agentsmith/llm_gateway.py (Phase B, Slice 3c).
"""

from __future__ import annotations

import logging
import math
import os
from pathlib import Path

from agentsmith.config import repo_root

logger = logging.getLogger("agentsmith.llm_gateway")

_FRAMEWORK_MODELS_YAML = Path(__file__).resolve().parent / "models.yaml"

# The suites a tenant may give a judge of their own, and the role each is bound by
# (.agent-rfc/designs/per-suite-judges.md). scripts/_shared.py mirrors this.
JUDGE_ROLE = "judge"
SUITE_JUDGE_ROLES = {
    "golden": "judge_golden",
    "fairness": "judge_fairness",
    "hallucination": "judge_hallucination",
}

DEFAULT_TIMEOUT_S = 120.0

# What a models.yaml entry says about the MODEL it names, so it must not outlive a
# routing override that puts another model in the role.
_MODEL_FIELDS = ("judge_style", "think", "num_ctx")


def _load_yaml(path: Path) -> dict:
    try:
        import yaml  # type: ignore

        with path.open() as fh:
            return yaml.safe_load(fh) or {}
    except Exception as exc:
        # A malformed registry returned {} and every role fell back to the
        # framework's defaults — a tenant's whole routing table replaced by
        # someone else's, from a YAML typo, with nothing said. The fallback is
        # still right (the gateway must not refuse to start over a comment), but
        # it is a different state from "no registry here".
        logger.error(
            "model registry NOT loaded from %s (%s) — falling back to framework "
            "defaults, so this tenant's routes, costs and degrade ladder are NOT "
            "in effect.",
            path,
            exc,
        )
        return {}


def _active_profile_name(doc: dict) -> str:
    """Which profile a catalog-style registry binds roles from.

    Precedence, highest first:
      AGENT_MODEL_PROFILE   a profile chosen without changing the machine's mode
      AI_STACK_MODE         the environment — a one-off run, or CI
      state/mode            what `agentsmith mode local|hybrid` recorded for the
                            machine (agentsmith/machine/state.py)
      default_profile       the registry's own fallback

    The mode used to be an export from a shell function, so it selected routes
    only for processes started from that one terminal; an IDE or a git hook
    ran the default profile while the terminal said "hybrid". A `disabled` mode
    names no profile and falls through to the default.
    """
    explicit = os.environ.get("AGENT_MODEL_PROFILE", "").strip()
    if explicit:
        return explicit
    mode = os.environ.get("AI_STACK_MODE", "").strip()
    if not mode:
        from agentsmith.machine.state import read_mode

        mode = read_mode() or ""
    profiles = doc.get("profiles") or {}
    if mode and mode in profiles:
        return mode
    return str(doc.get("default_profile") or "local")


def _roles_from_doc(doc: dict) -> dict:
    """Flatten either registry shape into {role: cfg}.

    Two shapes are supported on purpose:

      models:   {role: {id, provider, ...}}        # flat — the original
      catalog:  {alias: {id, provider, ...}}       # model REFERENCES
      profiles: {name: {role: alias | {use: alias, ...}}}

    Both shapes resolve to the SAME flat {role: cfg} dict, so llm_gateway,
    cost_router and scripts/_shared all consume it unchanged.
    """
    flat = {role: dict(cfg) for role, cfg in (doc.get("models") or {}).items()}

    catalog = doc.get("catalog") or {}
    profiles = doc.get("profiles") or {}
    if not catalog and not profiles:
        return flat

    bindings = (profiles.get(_active_profile_name(doc)) or {}) if profiles else {}
    for role, binding in bindings.items():
        extras: dict = {}
        if isinstance(binding, dict):
            alias = binding.get("use") or binding.get("model")
            extras = {k: v for k, v in binding.items() if k not in ("use", "model")}
        else:
            alias = binding
        entry = catalog.get(alias)
        if entry is None:
            raise ValueError(
                f"models.yaml: role {role!r} binds to {alias!r}, which is not in "
                f"`catalog`. Known: {sorted(catalog)}"
            )
        # `id` defaults to the catalog KEY, so an entry only needs an explicit
        # id when the provider's name for it differs from the alias.
        cfg = {"id": alias, **entry, **extras}
        flat[role] = cfg
    return flat


def degrade_chain(models: dict, model_hint: str) -> list[str]:
    """[model_hint, ...downgrade targets...] following models.yaml degrade_to links.

    Module-level rather than a gateway method because the ladder is also what
    residency depends on: SEC-SOV-001 walks the chain with THIS function so it
    cannot disagree with what the gateway will actually do at runtime.

    Cycles terminate: a role already seen ends the walk.
    """
    chain = [model_hint]
    current = model_hint
    seen = {model_hint}
    while True:
        nxt = models.get(current, {}).get("degrade_to")
        if not nxt or nxt in seen:
            break
        chain.append(nxt)
        seen.add(nxt)
        current = nxt
    return chain


def bound_role(models: dict, role: str) -> str:
    """`role`, or `judge` for a per-suite judge role this registry does not bind."""
    if role in SUITE_JUDGE_ROLES.values() and not (models.get(role) or {}).get("id"):
        return JUDGE_ROLE
    return role


def timeout_s(cfg: dict) -> float:
    """Seconds to wait for this role's model: `timeout_s` on the role or its catalog entry."""
    raw = cfg.get("timeout_s")
    if raw is None:
        return DEFAULT_TIMEOUT_S
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw) or raw <= 0:
        raise ValueError(f"timeout_s is {raw!r} for model {cfg.get('id')!r}; it must be a positive number of seconds")
    return float(raw)


def load_model_registry() -> dict:
    """
    Load the model registry: framework defaults from agentsmith/models.yaml,
    overridden by a tenant repo's own models.yaml (if present), overridden
    again by `.agenticframework/tenant.yaml` -> gateway.routing_overrides
    (a per-role model id shorthand, §29).

    Either file may use the flat `models:` shape or `catalog:` + `profiles:`;
    both flatten to {role: cfg} before merging.
    """
    registry: dict = {}
    for role, cfg in _roles_from_doc(_load_yaml(_FRAMEWORK_MODELS_YAML)).items():
        registry[role] = dict(cfg)

    root = repo_root()
    tenant_models_path = root / "models.yaml"
    if tenant_models_path.exists():
        for role, cfg in _roles_from_doc(_load_yaml(tenant_models_path)).items():
            base = registry.get(role, {})
            # Same model id => merge field tweaks. Different id => replace
            # completely so endpoint, cost_per_*_token, and degrade_to never
            # leak from the framework entry onto an unrelated model.
            registry[role] = (
                {**base, **cfg}
                if base.get("id") == cfg.get("id")
                else dict(cfg)
            )

    tenant_yaml_path = root / ".agenticframework" / "tenant.yaml"
    if tenant_yaml_path.exists():
        tenant_cfg = _load_yaml(tenant_yaml_path)
        overrides = (tenant_cfg.get("gateway") or {}).get("routing_overrides") or {}
        for role, model_id in overrides.items():
            entry = registry.setdefault(role, {})
            if entry.get("id") != model_id:
                for name in _MODEL_FIELDS:
                    entry.pop(name, None)
            entry["id"] = model_id

    return registry
