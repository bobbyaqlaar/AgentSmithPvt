"""
agentsmith/cli_parser.py — Argument parser construction extracted from
`agentsmith/cli.py`.
"""

from __future__ import annotations

import argparse

from agentsmith.cli_tenant import ISOLATIONS, STACKS


def _add_tenant_parsers(sub: argparse._SubParsersAction, cli) -> None:
    tenant = sub.add_parser("tenant", help="tenant scaffolding").add_subparsers(
        dest="tenant_command", required=True
    )
    init = tenant.add_parser("init", help="scaffold .agenticframework/ and CI workflows")
    init.add_argument("tenant_id", nargs="?", default=None,
                      help="the tenant's id — or omit it and give --from, whose intake names it")
    init.add_argument(
        "--from",
        dest="from_intake",
        default=None,
        metavar="INTAKE",
        help="scaffold from a portal intake: its stack, options, IDEs and first RFC. Reads "
        "AGENTSMITH_PORTAL_URL, and AGENTSMITH_INTAKE_TOKEN (asked for at a terminal when unset)",
    )
    # Defaults of None, applied in _cmd_tenant_init, so that a flag the author
    # actually typed can be told from one they did not — which --from needs to
    # refuse rather than silently override.
    init.add_argument("--stack", default=None, choices=list(STACKS), help="default: python-fastapi")
    init.add_argument("--isolation", default=None, choices=list(ISOLATIONS), help="default: shared")
    init.add_argument(
        "--architecture",
        default=None,
        metavar="STYLE",
        help="structural style: layered, modular-monolith, hexagonal, microservice, event-driven "
        "(also clean, ports-and-adapters, onion, n-tier)",
    )
    init.add_argument(
        "--agentic",
        action="store_true",
        help="add the agent layer: agents, allowlisted tools, the model gateway, durable workflows, evals",
    )
    init.add_argument("--profile", default=None, metavar="NAME",
                      help="put the new repository on a compliance profile (dubai-gov)")
    init.add_argument("--root", default=None, help="target repo (default: cwd)")
    init.add_argument("--framework-ref", default=None,
                      help="the AgentSmith release or commit CI takes the provider from (default: this install's)")
    init.add_argument(
        "--ide",
        action="append",
        default=None,
        metavar="NAME",
        help="write a hook config for this IDE only (repeatable; default: every IDE "
        "with a verified config schema). Recorded as workspace.ides in tenant.yaml, "
        "so `agentsmith sync` keeps the choice.",
    )
    init.add_argument("--force", action="store_true", help="overwrite existing files")
    init.add_argument(
        "--allow-framework-root",
        action="store_true",
        help="scaffold even where the framework's own checkout is detected",
    )
    init.set_defaults(func=cli._cmd_tenant_init)

    adopt = tenant.add_parser("adopt", help="bring an existing repository under the gates, keeping what it has")
    adopt.add_argument("tenant_id")
    adopt.add_argument("--stack", default=None, choices=list(STACKS), help="default: detected")
    adopt.add_argument("--architecture", default=None, metavar="STYLE",
                       help="the structural style the code moves towards, recorded in docs/DESIGN.md")
    adopt.add_argument("--agentic", action="store_true", help="record the agent layer too")
    adopt.add_argument("--gate", action="append", default=None, metavar="GLOB",
                       help="a path to gate (repeatable); replaces what detection found")
    adopt.add_argument("--framework-ref", default=None,
                       help="the AgentSmith tag the gates workflow runs (default: this install's version)")
    adopt.add_argument("--root", default=None, help="target repo (default: cwd)")
    adopt.add_argument("--yes", action="store_true", help="adopt without asking (required off a terminal)")
    adopt.set_defaults(func=cli._cmd_tenant_adopt)

    promote_tenant = tenant.add_parser("promote", help="gate on staging evals, then open the develop → main PR")
    promote_tenant.add_argument("tenant_id")
    promote_tenant.add_argument("--from", dest="from_env", required=True)
    promote_tenant.add_argument("--to", dest="to_env", required=True)
    promote_tenant.set_defaults(func=cli._cmd_tenant_promote)

    onprem = tenant.add_parser("onprem-scaffold", help="copy the on-prem deployment template into ./deploy/onprem/")
    onprem.set_defaults(func=cli._cmd_tenant_onprem)


def _add_contract_parsers(sub: argparse._SubParsersAction, cli) -> None:
    gate = sub.add_parser("gate", help="answer a gate event (contract/gate/v3 — the neutral profile)")
    gate.add_argument("event", choices=("session-start", "pre-edit", "stop", "ci", "commit", "push", "kg"))
    gate.add_argument("verb", nargs="?", choices=("build", "impact", "check"),
                      help="for kg: build, impact, or check (fails on a stale committed graph)")
    gate.add_argument("--staged", action="store_true", help="kg impact: the commit being made (the default)")
    gate.add_argument("--base", default=None, metavar="REF", help="kg impact: diff the working tree against REF")
    gate.add_argument("--ide", default=None,
                      help="the dialect the payload is in (default: the contract's neutral profile)")
    gate.set_defaults(func=cli._cmd_gate)

    rules = sub.add_parser("rules", help="render or check the rule files agents read (contract/rules/v1)")
    rules.add_argument("verb", choices=("render", "check"))
    rules.add_argument("--write", action="store_true",
                       help="render: place the files here instead of printing them (not a contract verb)")
    rules.set_defaults(func=cli._cmd_rules)

    conformance = sub.add_parser("conformance", help="does a command or a portal satisfy a contract?")
    conformance.add_argument("--port",
                             choices=("gate", "record", "rules", "telemetry", "evals", "compliance", "runtime",
                                      "security", "ops"),
                             default="gate",
                             help="the contract: the gate, the rules, the evals or security (a provider command), the "
                                  "record (a sender or a receiver), or telemetry (an emitter or an export)")
    conformance.add_argument("--export", metavar="FILE",
                             help="telemetry: an OTLP/JSON export to judge — one object, or one per line")
    conformance.add_argument("--emitter", metavar="COMMAND",
                             help="telemetry: a command to run with its OTLP export pointed at a loopback receiver")
    conformance.add_argument("--provider", metavar="COMMAND",
                             help='the provider to test, e.g. "agentsmith gate" or "agentsmith rules"')
    conformance.add_argument("--sender", metavar="COMMAND",
                             help="record or ops: a command that sends, run against a loopback receiver")
    conformance.add_argument("--replay", metavar="URL",
                             help="ops: a tenant's replay webhook; the key is read from GOVERNANCE_REPLAY_KEY")
    conformance.add_argument("--receiver", metavar="URL",
                             help="record or ops: a portal's ingest address; the token is read from "
                                  "GOVERNANCE_RECORD_TOKEN (record) or GOVERNANCE_OPS_TOKEN (ops)")
    conformance.add_argument("--url-env", default=None, metavar="NAME",
                             help="record --sender: the variable the provider reads its receiver from")
    conformance.add_argument("--token-env", default=None, metavar="NAME",
                             help="record --sender: the variable the provider reads its token from")
    conformance.add_argument("--contract", type=int, default=1, choices=(1, 2, 3),
                             help="the gate contract version to score against (2 adds ci; 3 commit, push and kg)")
    conformance.set_defaults(func=cli._cmd_conformance)

    evals = sub.add_parser("evals", help="sync HITL feedback from Phoenix, then run the eval scorecard; "
                                         "`evals run` judges one suite (contract/evals/v1)")
    evals.add_argument("verb", nargs="?", choices=("run",))
    evals.add_argument("--suite",
                       choices=("golden", "fairness", "hallucination", "adversarial", "rag_poison", "trajectory"),
                       help="run: the suite to judge, when no request comes on stdin")
    evals.set_defaults(func=cli._cmd_evals)

    security = sub.add_parser("security", help="check this repository's security pack and posture, or what its "
                                               "telemetry carries on the wire (contract/security/v1)")
    security.add_argument("verb", choices=("check", "redaction"))
    security.add_argument("--control", action="append", metavar="ID",
                          help="check: only this control (repeatable)")
    security.add_argument("--evidence-dir", metavar="DIR", help="check: write the evidence pack here")
    security.add_argument("--environment", choices=("staging", "production"),
                          help="redaction: the profile to check (required for redaction)")
    security.add_argument("--emitter", metavar="COMMAND",
                          help="redaction: the emitter to run, instead of the one providers.json declares")
    security.set_defaults(func=cli._cmd_security)


def _add_ops_parsers(sub: argparse._SubParsersAction, cli) -> None:
    sync_cmd = sub.add_parser("sync", help="bring this repository's copies of the framework up to date")
    sync_cmd.add_argument("--root", default=None, help="the repository (default: cwd)")
    sync_cmd.add_argument("--yes", action="store_true", help="sync without asking (required off a terminal)")
    sync_cmd.set_defaults(func=cli._cmd_sync)

    doctor = sub.add_parser("doctor", help="run verify_system checks")
    doctor.add_argument("checks", nargs="*", help="e.g. --check-kg --check-hooks")
    doctor.set_defaults(func=cli._cmd_doctor)

    mode = sub.add_parser("mode", help="set the machine's mode (no argument: print it)")
    mode.add_argument("mode", nargs="?", choices=["local", "hybrid", "off"])
    mode.set_defaults(func=cli._cmd_mode)

    sub.add_parser("check", help="health check: Phoenix, Ollama or API keys, unresolved log entries").set_defaults(
        func=cli._cmd_check
    )
    sub.add_parser("status", help="mode, hooks, Phoenix, judge, owner, network").set_defaults(func=cli._cmd_status)

    models = sub.add_parser("models", help="the models the merged registry routes to")
    which = models.add_mutually_exclusive_group()
    which.add_argument("--ollama", action="store_true", help="Ollama ids, space-separated (default)")
    which.add_argument("--judge", action="store_true",
                       help="the judge models in effect: one, or one per suite that has its own")
    models.set_defaults(func=cli._cmd_models)

    dashboard = sub.add_parser("dashboard", help="start or stop Phoenix (the shared Docker stack when present)")
    dashboard.add_argument("action", choices=["start", "stop"])
    dashboard.set_defaults(func=cli._cmd_dashboard)

    ops = sub.add_parser("ops", help="send this repository's declared settings to its portal (contract/ops/v1)")
    ops.add_argument("verb", choices=("settings", "stop", "resume", "forward", "verify", "purge", "restore-drill",
                                      "vector-claim"))
    ops.add_argument("--apply", action="store_true", help="purge, vector-claim: do it; without it, only count")
    ops.add_argument("--restored-url", default=None, help="restore-drill: the database restored from a backup")
    ops.add_argument("--tenant", default=None, help="stop|resume|forward|verify: the app (default: tenant.yaml)")
    ops.add_argument("--scope", default="*", help="stop|resume: a workflow id, or * for the whole app (default)")
    ops.add_argument("--reason", default=None, help="stop: why (required)")
    ops.set_defaults(func=lambda a: cli._cmd_ops_settings(a) if a.verb == "settings" else cli._cmd_ops_compliance(a))

    promote = sub.add_parser("promote", help="promote a fix to the golden dataset and re-run evals")
    promote.add_argument("case_id")
    promote.add_argument("query")
    promote.add_argument("output")
    promote.add_argument("--source", default=None,
                         help="where the case came from, e.g. 'staging run stage2-shadow-4' (recorded on the case)")
    promote.set_defaults(func=cli._cmd_promote)

    scrub = sub.add_parser("scrub", help="delete generated IDE-rule files under a directory, after listing them")
    scrub.add_argument("directory", nargs="?", default=None)
    scrub.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    scrub.set_defaults(func=cli._cmd_scrub)

    uninstall = sub.add_parser("uninstall", help="restore git config and remove the command from this machine")
    uninstall.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    uninstall.add_argument("--purge", action="store_true", help="also remove ~/.agent-framework and ~/.git_templates")
    uninstall.add_argument(
        "--legacy-profile-only", action="store_true",
        help="only remove the shell-function block older installs appended to a shell profile",
    )
    uninstall.set_defaults(func=cli._cmd_uninstall)

    purge = sub.add_parser(
        "purge-idempotency", help="delete idempotency rows past their TTL"
    )
    purge.set_defaults(func=cli._cmd_purge_idempotency)

    runtime = sub.add_parser("runtime", help="the compliance guards over localhost, for other stacks")
    runtime.add_argument("verb", choices=("serve",))
    runtime.add_argument("--port", type=int, default=8765)
    runtime.add_argument("--tenant", default=None, help="the app (default: tenant.yaml)")
    runtime.set_defaults(func=cli._cmd_runtime)


def _add_governance_parsers(sub: argparse._SubParsersAction, cli) -> None:
    gates = sub.add_parser("gates", help="the local gates").add_subparsers(dest="gates_command", required=True)
    gates.add_parser(
        "repair", help="list commits that never passed the gate, and how to bring them under one"
    ).set_defaults(func=cli._cmd_gates_repair)
    gates.add_parser(
        "list", help="the gates this repo's CI declares (the `# agentsmith:gate` steps)"
    ).set_defaults(func=cli._cmd_gates_list)
    gates_run = gates.add_parser(
        "run", help="run this repo's CI gates here, and say which ones could not run"
    )
    gates_run.add_argument("--only", default=None, help="only the gates whose name contains this text")
    gates_run.add_argument(
        "--services", action="store_true",
        help="the service containers CI starts (a database, a broker) are running here",
    )
    gates_run.add_argument("--fail-fast", action="store_true", help="stop at the first failure")
    gates_run.add_argument(
        "--allow-install", action="store_true",
        help="also run the dependency-install lines CI needs (they change this environment; "
        "by default they are dropped and named)",
    )
    gates_run.set_defaults(func=cli._cmd_gates_run)

    hooks = sub.add_parser("hooks", help="internal: the org bypass policy's decision").add_subparsers(
        dest="hooks_command", required=True
    )
    hooks.add_parser(
        "bypass-check", help="exit 0 when the org policy allows a bypass (`mode off` asks the same)"
    ).set_defaults(func=cli._cmd_hooks_bypass_check)

    approve = sub.add_parser(
        "approve",
        help="record the owner's approval of one deviation in a design (asks at the terminal)",
    )
    approve.add_argument("design", help=f"e.g. {cli.governance_designs_dir()}/<slug>.md")
    approve.add_argument("deviation", help="the id in the design's '## Deviations' section, e.g. D1")
    approve.add_argument("--statement", default=None, help="one line on why (asked for if omitted)")
    approve.set_defaults(func=cli._cmd_approve)

    attest = sub.add_parser("attest", help="sign one attested obligation (asks at the terminal)")
    attest.add_argument("obligation", help="the id, e.g. OB-RISK")
    attest.add_argument("--evidence", required=True, help="where the proof is: a path or a URL")
    attest.add_argument("--role", required=True, help="the role you sign as, e.g. compliance_officer")
    attest.add_argument("--days", type=int, default=None, help="days until it expires (default: its period)")
    attest.add_argument("--note", default="", help="one line kept with the signature")
    attest.set_defaults(func=cli._cmd_attest)

    compliance = sub.add_parser("compliance", help="this repository's compliance profile (contract/compliance/v1)")
    compliance.add_argument("verb", choices=("enable", "check", "status", "export", "sync", "mcp-pin", "mcp-verify"))
    compliance.add_argument("--profile", default="dubai-gov", help="enable: the profile (default dubai-gov)")
    compliance.add_argument("--stage", choices=("ci", "production"), default=None)
    compliance.add_argument("--out", default=None, help="export: where to write the checklist")
    compliance.add_argument("--evidence-dir", default=None, help="export: also write the report by clause here")
    compliance.set_defaults(func=cli._cmd_compliance)

    design = sub.add_parser("design", help="design records").add_subparsers(dest="design_command", required=True)
    design_new = design.add_parser("new", help="write the design skeleton the process gate asks for")
    design_new.add_argument("slug")
    design_new.add_argument("--scope", action="append", default=[],
                            help="path or glob this change may touch (repeatable)")
    design_new.set_defaults(func=cli._cmd_design_new)

    ver = sub.add_parser("version", help="installed framework version")
    ver.set_defaults(func=cli._cmd_version)


def build_parser() -> argparse.ArgumentParser:
    from agentsmith import cli

    parser = argparse.ArgumentParser(
        prog="agentsmith", description="AgentSmith framework CLI"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    _add_tenant_parsers(sub, cli)
    _add_contract_parsers(sub, cli)
    _add_ops_parsers(sub, cli)
    _add_governance_parsers(sub, cli)
    return parser
