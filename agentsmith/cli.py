"""
agentsmith/cli.py — `agentsmith`, the framework's entry point.

WHY THIS EXISTS

Everything a user does with AgentSmith went through fifteen zsh functions and
~61 lines that `install-ai-stack.sh` appended to `~/.zshrc`. That has four
defects for something meant to be a product:

  drift        the tenant scaffold lived in the installer AND in every user's
               shell profile. Editing the repo left the machine writing the old
               one, which happened twice in a single day.
  OS lock-in   zsh functions exist only in an interactive macOS/Linux shell.
               Windows has none, a Dockerfile `RUN` has none, CI has none.
  untestable   not one of the fifteen was covered by a test, because they only
               exist after an interactive install.
  invasive     appending to a login shell is the most intrusive thing the
               installer does, and why re-running it feels risky.

A console script has none of those. `pip install agentsmith-runtime` and
`agentsmith tenant init` works in PowerShell, in a container, in a CI step —
with no profile to source and nothing to un-edit on uninstall.

MIGRATION, finished. Every function is now a subcommand here; the logic lives
in agentsmith/machine/ (.agent-rfc/designs/agentsmith-cli.md). The installer no
longer writes a profile block, and removes the old one.

WHAT A CHILD PROCESS CANNOT DO is export into its parent shell, which is how
the functions "set" a mode. Nothing needs to any more: `agentsmith mode` writes
~/.agent-framework/state/mode, which the gateway and the git hooks read — so
the mode reaches IDEs, git GUIs and hooks, which an export never did.

Sibling modules (Phase B, Slice 3d — `.agent-rfc/designs/split-cli.md`):
  agentsmith/cli_scaffold.py     framework install lookup, scaffold records, governance provisioning
  agentsmith/cli_tenant.py       tenant config, framework-root detection, `init_tenant`
  agentsmith/cli_conformance.py  contract-port adapters and conformance runners
  agentsmith/cli_parser.py       `build_parser` and subparser registration
Imports run one way: cli_scaffold ← cli_tenant ← cli_conformance / cli_parser ← cli.
The siblings reach this facade only at call time — `_cli_attr` for the hooks
tests monkeypatch here, and `build_parser` for the `_cmd_*` handlers — so a
patch on `agentsmith.cli` still takes effect after the split.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Optional, Sequence

from agentsmith.cli_conformance import (
    _cmd_conformance as _cmd_conformance,
    _cmd_evals_run,
    _cmd_gate as _cmd_gate,
    _cmd_rules as _cmd_rules,
    _cmd_runtime as _cmd_runtime,
    _cmd_security as _cmd_security,
    _compliance_conformance as _compliance_conformance,
    _evals_conformance as _evals_conformance,
    _gate_kg as _gate_kg,
    _ops_conformance as _ops_conformance,
    _provider_scripts,
    _record_conformance as _record_conformance,
    _rules_conformance as _rules_conformance,
    _runtime_conformance as _runtime_conformance,
    _security_conformance as _security_conformance,
    _stdin_request as _stdin_request,
    _telemetry_conformance as _telemetry_conformance,
)
from agentsmith.cli_parser import build_parser
from agentsmith.cli_scaffold import (
    ALWAYS_GATED,
    GATE_HOOKS,
    GATED_BY_STACK,
    SCAFFOLD_DESIGN,
    SCAFFOLD_MANIFEST,
    SCAFFOLD_RFC,
    _default_framework_version as _default_framework_version,
    _extended_pillars as _extended_pillars,
    _framework_dir as _framework_dir,
    _process_gates_config as _process_gates_config,
    _provision_governance as _provision_governance,
    _run_tool as _run_tool,
    _scaffold_files as _scaffold_files,
    framework_scripts_on_path,
    gate_ides_module,
    install_gate_hooks,
    missing_gate_hooks,
    write_scaffold_records,
)
from agentsmith.cli_tenant import (
    FRAMEWORK_MARKERS,
    ISOLATIONS,
    SECURITY_TEMPLATES,
    STACKS,
    TENANT_ID_PATTERN,
    WORKFLOWS,
    FrameworkRootError,
    _templates_dir as _templates_dir,
    first_push_note,
    init_tenant,
    looks_like_framework,
    render_workflow,
    seed_tenant_data,
    tenant_yaml,
    validate_tenant_id,
)

__all__ = [
    "ALWAYS_GATED",
    "FRAMEWORK_MARKERS",
    "GATED_BY_STACK",
    "GATE_HOOKS",
    "ISOLATIONS",
    "SCAFFOLD_DESIGN",
    "SCAFFOLD_MANIFEST",
    "SCAFFOLD_RFC",
    "SECURITY_TEMPLATES",
    "STACKS",
    "TENANT_ID_PATTERN",
    "WORKFLOWS",
    "FrameworkRootError",
    "build_parser",
    "first_push_note",
    "framework_scripts_on_path",
    "gate_ides_module",
    "governance_designs_dir",
    "init_tenant",
    "install_gate_hooks",
    "looks_like_framework",
    "main",
    "missing_gate_hooks",
    "render_workflow",
    "seed_tenant_data",
    "tenant_yaml",
    "validate_tenant_id",
    "write_scaffold_records",
]


# ── commands ─────────────────────────────────────────────────────────────────


def _rfc_reference(root: Path) -> Optional[str]:
    """`RFC-001` for the first RFC at `.agent-rfc/` depth 1, or None.

    hooks/commit-msg requires an RFC-NNN somewhere in the message under an
    enterprise org policy, and it greps the WHOLE message — so the reference goes
    in a trailer, clear of the 72-character subject rule. Read off disk rather
    than assumed to be 001: a tenant that already had RFCs keeps them, and the
    scaffold writes none (.agent-rfc/designs/scaffold-rfc-and-vouched-skip.md).
    """
    rfc_dir = root / ".agent-rfc"
    if not rfc_dir.is_dir():
        return None
    for path in sorted(rfc_dir.glob("*.md")):
        number = path.name.split("-", 1)[0]
        if number.isdigit():
            return f"RFC-{number}"
    return None


# What a portal intake decides, so --from refuses each of them rather than
# letting one silently win over the other.
_INTAKE_FLAGS = (("--stack", "stack"), ("--isolation", "isolation"), ("--architecture", "architecture"),
                 ("--agentic", "agentic"), ("--ide", "ide"))


def _cmd_tenant_init(args: argparse.Namespace) -> int:
    """`agentsmith tenant init` — from arguments, or from a portal intake
    (`--from`; agentsmith/intake.py), which is fetched and validated first and
    consumed only once the scaffold, its RFC included, has landed."""
    intake = None
    if args.from_intake is not None:
        given = [flag for flag, attr in _INTAKE_FLAGS if getattr(args, attr)]
        if args.tenant_id is not None or given:
            print(f"agentsmith: --from takes the tenant id and its options from the intake; drop "
                  f"{', '.join(([args.tenant_id] if args.tenant_id else []) + given)}", file=sys.stderr)
            return 2
        from agentsmith import intake as intakes

        try:
            intake = intakes.fetch(args.from_intake)
        except intakes.IntakeError as exc:
            print(f"agentsmith: {exc}", file=sys.stderr)
            return exc.exit_code
        record = intake.record
        args.tenant_id, args.stack, args.isolation = record["tenant_id"], record["stack"], record["isolation"]
        args.architecture, args.agentic, args.ide = record["architecture"], record["agentic"], record["ides"] or None
        print(f"Intake {record['intake_id']}: tenant '{args.tenant_id}' — scaffolding it here.")
    elif args.tenant_id is None:
        print("agentsmith: give the tenant's id, or --from <intake> to take it from a portal intake", file=sys.stderr)
        return 2
    args.stack = args.stack or "python-fastapi"
    args.isolation = args.isolation or "shared"

    root = Path(args.root).resolve() if args.root else Path.cwd()
    code = _scaffold_tenant(args, root, intake.record["rfc"] if intake else None)
    if code != 0 or intake is None:
        return code
    # Consume only once the intake has fully landed. The scaffold never
    # overwrites an RFC, so in a repository that already had one the author's
    # text was not written — and consuming would burn the only copy of it.
    from agentsmith import architectures

    expected = architectures.render_scaffold_rfc(args.tenant_id, args.stack, intake.record["rfc"])
    landed = root / SCAFFOLD_RFC
    if not (landed.is_file() and landed.read_text(encoding="utf-8") == expected):
        # --force does not help: write_scaffold_records never writes an RFC
        # beside an existing one, forced or not.
        blocking = ", ".join(p.relative_to(root).as_posix() for p in sorted(root.glob(".agent-rfc/*.md"))) or "an RFC"
        print(f"\n  ⚠️  The intake's RFC was not written: {blocking} was already here, and the scaffold never "
              f"writes an RFC beside another. Intake {intake.record['intake_id']} is left unused so its text is "
              f"not lost — move {blocking} out of .agent-rfc/, run the same command again, then merge the two.")
        return 0
    print(intake.consume())
    return 0


def _scaffold_tenant(args: argparse.Namespace, root: Path, intake_rfc: Optional[dict]) -> int:
    try:
        written = init_tenant(
            args.tenant_id,
            root,
            stack=args.stack,
            isolation=args.isolation,
            force=args.force,
            allow_framework_root=args.allow_framework_root,
            architecture=args.architecture,
            agentic=args.agentic,
            ides=args.ide,
            rfc=intake_rfc,
            framework_ref=args.framework_ref,
            profile=getattr(args, "profile", None),
        )
    except FrameworkRootError as exc:
        print(f"agentsmith: refusing to scaffold here.\n{exc}", file=sys.stderr)
        return 3
    except (ValueError, FileNotFoundError) as exc:
        # FileNotFoundError: a machine install missing a template the catalogue
        # needs. It names the file and the fix; a traceback would not.
        print(f"agentsmith: {exc}", file=sys.stderr)
        return 2
    for path in written:
        print(f"  + {path}")
    print(f"\nTenant '{args.tenant_id}' scaffolded ({args.stack}, {args.isolation}"
          f"{', ' + args.architecture if args.architecture else ''}{', agentic' if args.agentic else ''}).")
    if SCAFFOLD_MANIFEST in written:
        # The RFC reference is unconditional, not enterprise-only: it is true
        # everywhere (the RFC exists), it keeps this output the same on every
        # machine, and without it an enterprise tenant's first commit is refused
        # by hooks/commit-msg even once Guardrail 4 is satisfied.
        rfc = _rfc_reference(root)
        refs = f' -m "Refs: {rfc}"' if rfc else ""
        print(
            "\nThe gates are armed, and this scaffold is their first commit. Commit it exactly as written:\n"
            f'  git add -A && git commit -m "chore: scaffold {args.tenant_id}" '
            f'-m "Design: {SCAFFOLD_DESIGN}" -m "Review: n/a: generated scaffold"{refs}\n'
            "The gate accepts that review only while every scaffolded file is unchanged; add code in the "
            "next commit, under a design of its own."
        )
    if ".agenticframework/tenant.yaml" in written:
        # Declared in docs/UserManual.md, the portal's audit route and its event
        # types since the shell-function days, and written by nothing once the
        # scaffold moved here.
        from agentsmith.machine.policy import audit_log_event

        audit_log_event(
            "tenant_created",
            os.environ.get("AGENT_OWNER_ID") or "unknown",
            args.tenant_id,
            {"stack": args.stack, "isolation": args.isolation},
        )
    if args.isolation == "dedicated":
        print("Apply agentsmith/k8s/dedicated-tenant/ to provision its own worker pool.")
    note = first_push_note(written)
    if note:
        print(note)
    return 0


def _cmd_tenant_adopt(args: argparse.Namespace) -> int:
    """`agentsmith tenant adopt` — agentsmith/adopt.py. The plan is printed first,
    and nothing is written without a yes: at a terminal, asked; elsewhere, --yes."""
    from agentsmith.adopt import AdoptError, adopt, commit_command, describe, plan_adoption

    root = Path(args.root).resolve() if args.root else Path.cwd()
    try:
        plan = plan_adoption(args.tenant_id, root, stack=args.stack, architecture=args.architecture,
                             agentic=args.agentic, gate=args.gate, framework_ref=args.framework_ref)
    except (ValueError, FileNotFoundError) as exc:
        # AdoptError, an unknown style, a bad tenant id, or a machine install
        # missing a template — each says what to do; none is a traceback.
        print(f"agentsmith: {exc}", file=sys.stderr)
        return 2
    print(describe(plan))
    if not args.yes:
        if not sys.stdin.isatty():
            print("\nagentsmith: not a terminal, so nothing was written — re-run with --yes to adopt",
                  file=sys.stderr)
            return 2
        if input("\nAdopt this repository? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Nothing written.")
            return 1
    try:
        written = adopt(plan)
    except AdoptError as exc:
        print(f"agentsmith: {exc}", file=sys.stderr)
        return 1
    print()
    for path in written:
        print(f"  + {path}")
    from agentsmith.machine.policy import audit_log_event

    audit_log_event("tenant_created", os.environ.get("AGENT_OWNER_ID") or "unknown", args.tenant_id,
                    {"stack": plan.stack, "adopted": True})
    print(
        f"\nTenant '{args.tenant_id}' adopted. The gates are armed; commit what adopt wrote, exactly as written:\n"
        f"  {commit_command(written, _rfc_reference(plan.root))}\n"
        "The gate accepts that review only on this commit and only while every file still matches. From the next "
        "commit on, a change to gated code — existing code included — needs a design and a review.\n"
        "The gates and sync workflows check AgentSmith out from bobbyaqlaar/AgentSmithPvt: set the "
        "AGENTSMITH_READ_TOKEN repository secret (Contents: read on it)."
    )
    return 0


def _confirm_at_terminal(verb: str, question: str, expected: str) -> "bool | int":
    """True when a person at a terminal typed `expected`; otherwise the exit code."""
    try:
        reader, writer = open("/dev/tty", "r"), open("/dev/tty", "w")
    except OSError:
        print(f"agentsmith ops {verb}: a person confirms this at a terminal; this process has none", file=sys.stderr)
        return 2
    with reader, writer:
        writer.write(f"{question} Type the app id to confirm: ")
        writer.flush()
        if reader.readline().strip() != expected:
            writer.write("not done.\n")
            return 1
    return True


def _ops_stop(compliance, tenant: str, actor: str, args: argparse.Namespace) -> int:
    if not args.reason:
        print("agentsmith ops stop: --reason is required", file=sys.stderr)
        return 2
    compliance.set_stop(tenant, args.scope, args.reason, actor)
    print(f"Stopped {tenant} ({args.scope}).")
    return 0


def _ops_resume(compliance, tenant: str, actor: str, args: argparse.Namespace) -> int:
    confirmed = _confirm_at_terminal("resume", f"Resume {tenant} ({args.scope})?", tenant)
    if confirmed is not True:
        return confirmed
    compliance.clear_stop(tenant, args.scope, actor)
    print(f"Resumed {tenant} ({args.scope}).")
    return 0


def _ops_purge(compliance, tenant: str, args: argparse.Namespace) -> int:
    if args.apply:
        # Deleting history cannot be undone, so a person confirms it (R13).
        would = compliance.purge_runs(tenant, apply=False)
        confirmed = _confirm_at_terminal(
            "purge", f"Delete {would} run(s) of {tenant} past the declared retention? This cannot be undone.",
            tenant)
        if confirmed is not True:
            return confirmed
    count = compliance.purge_runs(tenant, apply=args.apply)
    print(f"{'Deleted' if args.apply else 'Would delete'} {count} run(s) past the declared retention.")
    return 0


def _ops_vector_claim(tenant: str, args: argparse.Namespace) -> int:
    # Documents written before the profile join this app's id space (P2-R17).
    # It changes who owns data, so a person confirms it, as a purge.
    from agentsmith import vector_store

    found = vector_store.claim_legacy(tenant, apply=False)
    if args.apply:
        confirmed = _confirm_at_terminal(
            "vector-claim", f"Move {found['claimable']} document(s) with no owner, or {tenant}'s without its "
            f"id space, into {tenant}'s?", tenant)
        if confirmed is not True:
            return confirmed
        found = vector_store.claim_legacy(tenant, apply=True)
    print(f"{'Moved' if args.apply else 'Would move'} {found['claimable']} document(s) into {tenant}'s id "
          f"space; {found['already_held']} skipped, because {tenant} already holds that id.")
    return 0


def _ops_restore_drill(compliance, tenant: str, args: argparse.Namespace) -> int:
    if not args.restored_url:
        print("agentsmith ops restore-drill: --restored-url is required", file=sys.stderr)
        return 2
    problems = compliance.restore_drill(tenant, args.restored_url, Path.cwd())
    print("\n".join(problems) or "Restore drill passed; recorded under .agenticframework/drills/.")
    return 1 if problems else 0


def _cmd_ops_compliance(args: argparse.Namespace) -> int:
    """`agentsmith ops stop|resume|forward|verify` — the compliance outbox and the
    stop flag, without the portal. Stopping is open to anyone at the keyboard:
    it is the safe direction. Resuming asks at a terminal."""
    import getpass

    import yaml

    from agentsmith import compliance

    tenant = args.tenant
    if tenant is None and Path(".agenticframework/tenant.yaml").is_file():
        declared = yaml.safe_load(Path(".agenticframework/tenant.yaml").read_text(encoding="utf-8")) or {}
        tenant = declared.get("tenant", {}).get("id")
    if not tenant:
        print("agentsmith ops: give --tenant, or run from a repository with tenant.yaml", file=sys.stderr)
        return 2
    actor = os.environ.get("AGENT_OWNER_ID") or getpass.getuser()
    try:
        dispatch = {
            "stop": lambda: _ops_stop(compliance, tenant, actor, args),
            "resume": lambda: _ops_resume(compliance, tenant, actor, args),
            "purge": lambda: _ops_purge(compliance, tenant, args),
            "vector-claim": lambda: _ops_vector_claim(tenant, args),
            "restore-drill": lambda: _ops_restore_drill(compliance, tenant, args),
        }
        handler = dispatch.get(args.verb)
        if handler is not None:
            return handler()
        if args.verb == "forward":
            sent, why = compliance.forward(tenant)
            print(f"Forwarded {sent} record(s).{' Stopped: ' + why if why else ''}")
            return 1 if why else 0
        problems = compliance.verify_chain(tenant)
        print("\n".join(problems) if problems else "The record is intact.")
        return 1 if problems else 0
    except compliance.ComplianceRefused as exc:
        print(f"agentsmith ops: {exc}", file=sys.stderr)
        return 1


def _cmd_ops_settings(args: argparse.Namespace) -> int:
    """`agentsmith ops settings` — send what this repository's tenant.yaml
    declares the portal should know (contract/ops/v1, `settings`), for a tenant
    without AgentSmith's worker, which reports them itself at start-up. Fails
    on a refusal (400, 401, a redirect): that is configuration. Warns when the
    receiver is unwell, and says so when none is configured."""
    import subprocess as sp

    from agentsmith import ops_contract

    top = sp.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False)  # noqa: S607 -- git on PATH; fixed argv
    root = Path(top.stdout.strip()) if top.returncode == 0 and top.stdout.strip() else Path.cwd()
    message, notes = ops_contract.settings_from_tenant_yaml(root)
    for note in notes:
        print(f"Ops: {note}", file=sys.stderr)
    if not ops_contract.configured():
        print(f"Ops: {ops_contract.URL_ENV} and {ops_contract.TOKEN_ENV} are not both set — nothing sent.")
        return 0
    status = ops_contract.send(message)
    if status == 200:
        print("Ops: settings stored by the portal.")
        return 0
    if status is not None and status < 500:
        print(f"Ops: the portal refused the settings ({status}) — that is configuration, not an outage.",
              file=sys.stderr)
        return 1
    print(f"Ops: the portal did not store the settings ({status or 'no answer'}) — the next run sends again.",
          file=sys.stderr)
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    """`agentsmith sync` — agentsmith/sync.py. Brings this repository's copies of
    the framework up to date; the commit it prints passes the repository's own
    gates, because every file in it is one the framework wrote."""
    from agentsmith.sync import SyncError, commit_command, describe, plan_sync, sync

    root = Path(args.root).resolve() if args.root else Path.cwd()
    try:
        plan = plan_sync(root)
    except (SyncError, FileNotFoundError) as exc:
        print(f"agentsmith: {exc}", file=sys.stderr)
        return 2
    print(describe(plan))
    if not plan.stale and not plan.added:
        print("\nNothing to do.")
        return 0
    if not args.yes:
        if not sys.stdin.isatty():
            print("\nagentsmith: not a terminal, so nothing was written — re-run with --yes to sync",
                  file=sys.stderr)
            return 2
        if input("\nSync this repository? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Nothing written.")
            return 1
    written = sync(plan)
    if not written:
        print("\nNothing to do.")
        return 0
    print()
    for path in written:
        print(f"  ~ {path}")
    print(f"\nSynced with AgentSmith {plan.version}. Commit it as written:\n"
          f"  {commit_command(written, plan.version, plan.design)}\n"
          "The gate accepts that review while every file in the commit is one the framework wrote.")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    """Delegates to verify_system, which already owns every check.

    It used to look beside this file (`<package>/../scripts/`), which exists in a
    checkout and never in an installed package — so `agentsmith doctor` could
    only ever run from a clone.
    """
    import subprocess

    from agentsmith.machine.state import find_script

    script = find_script("verify_system.py")
    if script is None:
        print("agentsmith: verify_system.py not found in ./scripts/ or ~/.agent-framework/scripts/", file=sys.stderr)
        return 1
    return subprocess.run([sys.executable, str(script), *args.checks], check=False).returncode  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the check names are the operator's own arguments


# `shellenv` was removed: it printed `export AI_STACK_MODE=…` for a profile to
# eval, and an exported mode outranks the machine's mode file for every process
# that shell starts — the opposite of what `agentsmith mode` is for.


def _cmd_mode(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.mode(args.mode)


def _cmd_check(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.check()


def _cmd_status(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.status()


def _cmd_models(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.models("judge" if args.judge else "ollama")


def _cmd_dashboard(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.dashboard_start() if args.action == "start" else ops.dashboard_stop()


def _cmd_evals(args: argparse.Namespace) -> int:
    """`agentsmith evals` — sync HITL feedback from Phoenix, then run the
    scorecard; `agentsmith evals run` — the evals contract's verb."""
    if getattr(args, "verb", None) == "run":
        return _cmd_evals_run(args)
    if getattr(args, "suite", None):
        print("agentsmith evals: --suite goes with run", file=sys.stderr)
        return 2
    from agentsmith.machine import ops

    return ops.evals()


def _cmd_promote(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.promote(args.case_id, args.query, args.output, source=args.source)


def _cmd_tenant_promote(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.tenant_promote(args.tenant_id, args.from_env, args.to_env)


def _cmd_tenant_onprem(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.onprem_scaffold()


def _cmd_scrub(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    return ops.scrub(args.directory, args.yes)


def _cmd_uninstall(args: argparse.Namespace) -> int:
    from agentsmith.machine import ops

    if args.legacy_profile_only:
        return ops.remove_profile_blocks()
    return ops.uninstall(args.yes, args.purge)


def _cmd_gates_repair(args: argparse.Namespace) -> int:
    from agentsmith.machine import governance

    return governance.gates_repair()


def _cmd_gates_list(args: argparse.Namespace) -> int:
    from agentsmith.machine import governance

    return governance.gates_list()


def _cmd_gates_run(args: argparse.Namespace) -> int:
    from agentsmith.machine import governance

    return governance.gates_run(only=args.only, services=args.services, fail_fast=args.fail_fast,
                                allow_install=args.allow_install)


def _cmd_hooks_bypass_check(args: argparse.Namespace) -> int:
    """Exit 0 when the org policy allows a bypass — the question `mode off` asks.
    The four machine-wide git hooks that called it retired in 3.0.0; see
    agentsmith/machine/policy.py."""
    from agentsmith.machine.policy import bypass_decision

    decision = bypass_decision()
    print(f"AgentSmith: {decision.message}", file=sys.stderr)
    return 0 if decision.allowed else 1


def _cmd_purge_idempotency(args: argparse.Namespace) -> int:
    """Delete idempotency rows past their TTL.

    `idempotency_keys.expires_at` is only read in the lookup's WHERE clause, so
    an expired row stops being returned and never stops existing — the table
    grows by one row per gateway call. `IdempotencyStore.purge_expired` has
    existed the whole time with no caller anywhere; this is the caller, so the
    Day-2 task in docs/UserManual.md › Maintain (Day-2 Operations) can name a command instead of raw SQL.
    """
    try:
        from agentsmith.idempotency import IdempotencyStore

        deleted = IdempotencyStore().purge_expired()
    except Exception as exc:
        print(f"agentsmith: idempotency purge failed: {exc}", file=sys.stderr)
        return 1
    if deleted < 0:
        print("backend expires its own keys — nothing to purge")
    else:
        print(f"purged {deleted} expired idempotency key(s)")
    return 0


def _cmd_version(args: argparse.Namespace) -> int:
    try:
        from importlib.metadata import version

        print(version("agentsmith-runtime"))
    except Exception:
        print("unknown (not installed as a package)")
    return 0


def governance_designs_dir() -> str:
    from agentsmith.machine.governance import DESIGNS_DIR

    return DESIGNS_DIR


def _cmd_approve(args: argparse.Namespace) -> int:
    from agentsmith.machine import governance

    return governance.approve(args.design, args.deviation, args.statement)


def _cmd_attest(args: argparse.Namespace) -> int:
    from agentsmith.machine import governance

    return governance.attest(args.obligation, args.evidence, args.role, args.days, args.note)


def _cmd_compliance(args: argparse.Namespace) -> int:
    """`agentsmith compliance` — AgentSmith as a compliance provider
    (contract/compliance/v1/protocol.md)."""
    import subprocess as sp

    if args.verb == "enable":
        from agentsmith.machine import governance

        return governance.compliance_enable(args.profile)
    if args.verb in ("mcp-pin", "mcp-verify"):
        from agentsmith import mcp_pin

        return mcp_pin.pin(Path.cwd()) if args.verb == "mcp-pin" else mcp_pin.verify(Path.cwd())
    scripts = _provider_scripts()
    if scripts is None or not (scripts / "compliance_port.py").is_file():
        print("agentsmith compliance: no compliance_port.py in $AGENTSMITH_DIR or ~/.agent-framework — "
              "run install-ai-stack.sh", file=sys.stderr)
        return 3
    argv = [sys.executable, str(scripts / "compliance_port.py"), args.verb]
    if args.verb in ("check", "status", "export"):
        argv += ["--stage", args.stage or ("ci" if args.verb == "check" else "production")]
    if args.verb == "export" and args.out:
        argv += ["--out", args.out]
    if args.verb == "export" and args.evidence_dir:
        argv += ["--evidence-dir", args.evidence_dir]
    return sp.run(argv, stdin=sp.DEVNULL, check=False).returncode  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the verb is an argparse choice, paths are the operator's


def _cmd_design_new(args: argparse.Namespace) -> int:
    from agentsmith.machine import governance

    return governance.design_new(args.slug, args.scope)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    # `doctor` forwards verify_system's own flags (`--check-kg`). argparse will
    # not hand an option-looking token to a positional, so `agentsmith doctor
    # --check-kg` failed with "unrecognized arguments" — for as long as the
    # command existed. Everything else still rejects unknown arguments.
    args, extra = parser.parse_known_args(argv)
    if extra:
        if args.command != "doctor":
            parser.error(f"unrecognized arguments: {' '.join(extra)}")
        args.checks = [*args.checks, *extra]
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
