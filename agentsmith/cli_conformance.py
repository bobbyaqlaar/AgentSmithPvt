"""
agentsmith/cli_conformance.py — Contract-port adapter commands (`gate`, `rules`,
`evals run`, `security`, `runtime`) and `conformance` runners extracted from
`agentsmith/cli.py`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

from agentsmith.cli_scaffold import _cli_attr, _framework_dir
from agentsmith.cli_tenant import looks_like_framework


def _stdin_request(wait_seconds: float = 1.0) -> str:
    """A request piped to this command, or "" when there is none. A parent that
    leaves a pipe open and writes nothing must not hang it: stop at end of input,
    or when nothing has arrived within `wait_seconds`."""
    from agentsmith._stdlib import read_bounded_stdin

    return read_bounded_stdin(sys.stdin, deadline=wait_seconds, skip_tty=True)


def _provider_scripts() -> Optional[Path]:
    """The scripts this provider answers with: its own installation's. The
    repository being asked about is used only when it IS the framework checkout
    — a tenant's vendored copy is the tenant's, possibly stale, and a provider
    answering with it would judge the tenant by code the tenant holds
    (.agent-rfc/designs/gate-local-events.md)."""
    here = Path.cwd()
    if looks_like_framework(here) and (here / "scripts" / "process_gate.py").is_file():
        return here / "scripts"
    framework_fn = _cli_attr("_framework_dir", _framework_dir)
    framework = framework_fn()
    if framework is not None and (framework / "scripts" / "process_gate.py").is_file():
        return framework / "scripts"
    return None


def _cmd_gate(args: argparse.Namespace) -> int:
    """`agentsmith gate <event>` — AgentSmith as a gate provider
    (contract/gate/v3/protocol.md). The neutral profile over the same decision
    path every IDE dialect goes through: one implementation of what a rule means.

    Exit 3 — the contract's "this provider cannot run here" — when the gate
    itself is not on this machine, so a caller can try the next provider."""
    import subprocess as sp

    scripts = _provider_scripts()
    if scripts is None:
        print("agentsmith gate: no process_gate.py in $AGENTSMITH_DIR or ~/.agent-framework — "
              "run install-ai-stack.sh", file=sys.stderr)
        return 3
    gate = scripts / "process_gate.py"
    if args.event == "kg":
        return _gate_kg(scripts, args.verb, args.base)
    # The dialect the caller asked for, or the contract's neutral profile. A
    # provider that serves IDE hooks accepts --ide and translates; conformance
    # pins the neutral profile (contract/gate/v1/protocol.md). `ci` is contract
    # 2's; `commit` and `push` are contract 3's — each answered by the same run
    # the hook or CI made by path (contract/gate/v3/protocol.md).
    command = {
        "ci": ["ci", "--decision"],
        "commit": ["commit-msg", "--decision"],
        "push": ["sweep", "--decision"],
    }.get(args.event, [args.event, "--ide", args.ide or "neutral"])
    done = sp.run([sys.executable, str(gate), *command],  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the event picks from a fixed table
                  input=_stdin_request() or "{}",
                  capture_output=True, text=True, check=False)
    sys.stderr.write(done.stderr)
    if done.returncode == 3:
        return 3
    # The hooks say "allow" by staying silent, which a caller cannot tell from a
    # crash that printed nothing. The contract's profile is explicit, so the
    # adapter says it (contract/gate/v1/protocol.md).
    if done.returncode == 0 and not done.stdout.strip():
        print(json.dumps({"decision": "allow", "text": ""}))
        return 0
    sys.stdout.write(done.stdout)
    return done.returncode


def _gate_kg(scripts: Path, verb: Optional[str], base: Optional[str]) -> int:
    """`agentsmith gate kg build|impact|check` — contract 3's knowledge-graph
    verbs: build the repository's graph, name a change's review scope as JSON,
    or fail when the committed graph is stale (contract/gate/v3/protocol.md).
    `impact` is the commit being made unless `--base` names a ref — the scope
    the commit gate checks a review against."""
    import subprocess as sp

    if verb == "build":
        # Whole, never incremental: a person asking for the graph wants it right, and the
        # incremental path keeps a file's old edges until the file changes (P3-R17).
        code = sp.run([sys.executable, str(scripts / "map_codebase.py"), "--quiet", "--force"], check=False).returncode  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell
        # The trace graph reads the knowledge graph's edges, so it is rebuilt with it, in a repository that tracks
        # one (AgentSmith's own: it reads this repository's backlog and catalogue; a tenant has neither).
        tracked = sp.run(["git", "ls-files", "--error-unmatch", ".agent-rfc/fixtures/trace_graph.json"],  # noqa: S607 -- git on PATH; fixed argv
                         capture_output=True, check=False).returncode == 0
        if code == 0 and tracked:
            code = sp.run([sys.executable, str(scripts / "trace_graph.py")], check=False).returncode  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell
        return code
    if verb == "impact":
        scope = ["--base", base] if base else ["--staged"]
        return sp.run([sys.executable, str(scripts / "local_knowledge_graph.py"), "--impact", "--json", *scope],  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the scope ref is passed as an argument value, not an option
                      check=False).returncode
    if verb == "check":
        return sp.run([sys.executable, str(scripts / "verify_system.py"), "--check-kg-fresh"], check=False).returncode  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell
    print("agentsmith gate kg: build | impact [--staged | --base REF] | check", file=sys.stderr)
    return 2


def _cmd_rules(args: argparse.Namespace) -> int:
    """`agentsmith rules render [--write] | check` — AgentSmith as a rules
    provider (contract/rules/v1/protocol.md), answered by this installation's
    own scripts, never a tenant's vendored copy — as `gate` is."""
    import subprocess as sp

    scripts = _provider_scripts()
    if scripts is None or not (scripts / "rules_port.py").is_file():
        print("agentsmith rules: no rules_port.py in $AGENTSMITH_DIR or ~/.agent-framework — "
              "run install-ai-stack.sh", file=sys.stderr)
        return 3
    if args.write and args.verb != "render":
        print("agentsmith rules: --write goes with render", file=sys.stderr)
        return 2
    done = sp.run([sys.executable, str(scripts / "rules_port.py"), args.verb, *(["--write"] if args.write else [])],  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the verb is an argparse choice
                  input=_stdin_request() or "{}", capture_output=True, text=True,
                  check=False)
    sys.stderr.write(done.stderr)
    sys.stdout.write(done.stdout)
    return done.returncode


def _cmd_evals_run(args: argparse.Namespace) -> int:
    """`agentsmith evals run [--suite S]` — AgentSmith as an evals provider
    (contract/evals/v1/protocol.md), answered by this installation's own
    scripts. The request is stdin; `--suite` writes it for a person at a
    terminal. Exit 0 whenever it answers: the verdict is in the scorecard."""
    import subprocess as sp

    scripts = _provider_scripts()
    if scripts is None or not (scripts / "evals_port.py").is_file():
        print("agentsmith evals: no evals_port.py in $AGENTSMITH_DIR or ~/.agent-framework — "
              "run install-ai-stack.sh", file=sys.stderr)
        return 3
    request = _stdin_request()
    if args.suite:
        try:
            body = json.loads(request) if request.strip() else {}
        except ValueError:
            body = None
        if not isinstance(body, dict):
            print("agentsmith evals: stdin is not a JSON request", file=sys.stderr)
            return 2
        request = json.dumps({**body, "suite": args.suite})
    # stderr is the person's report and streams as the suite runs; stdout is the scorecard.
    done = sp.run([sys.executable, str(scripts / "evals_port.py"), args.verb], input=request or "{}",  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the verb is an argparse choice
                  stdout=sp.PIPE, text=True, check=False)
    sys.stdout.write(done.stdout)
    return done.returncode


def _cmd_security(args: argparse.Namespace) -> int:
    """`agentsmith security check|redaction` — AgentSmith as a security provider
    (contract/security/v1/protocol.md), answered by this installation's own
    scripts. The request is stdin; the flags write it for a person at a
    terminal. Exit 0 whenever it answers: the verdict is in the result."""
    import subprocess as sp

    scripts = _provider_scripts()
    if scripts is None or not (scripts / "security_port.py").is_file():
        print("agentsmith security: no security_port.py in $AGENTSMITH_DIR or ~/.agent-framework — "
              "run install-ai-stack.sh", file=sys.stderr)
        return 3
    request = _stdin_request()
    flags = {"environment": args.environment, "emitter": args.emitter, "evidence_dir": args.evidence_dir,
             "controls": args.control or None}
    given = {key: value for key, value in flags.items() if value}
    if given:
        try:
            body = json.loads(request) if request.strip() else {}
        except ValueError:
            body = None
        if not isinstance(body, dict):
            print("agentsmith security: stdin is not a JSON request", file=sys.stderr)
            return 2
        request = json.dumps({**body, **given})
    # stderr is the person's report; stdout is the result.
    cmd = [sys.executable, str(scripts / "security_port.py"), args.verb]
    if request.strip():
        done = sp.run(cmd, input=request, stdout=sp.PIPE, text=True, check=False)  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the verb is an argparse choice
    else:
        done = sp.run(cmd, stdin=sp.DEVNULL, stdout=sp.PIPE, text=True, check=False)  # noqa: S603 -- this interpreter on a framework script whose path is resolved here; argv list, no shell; the verb is an argparse choice
    sys.stdout.write(done.stdout)
    return done.returncode


def _runtime_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port runtime --receiver URL` (contract/runtime/v1/protocol.md).
    The token comes from AGENTSMITH_RUNTIME_TOKEN."""
    from agentsmith import conformance as rc

    if not args.receiver:
        print("agentsmith conformance --port runtime: --receiver URL is required", file=sys.stderr)
        return 2
    checks = rc.run_runtime(args.receiver, os.environ.get("AGENTSMITH_RUNTIME_TOKEN", ""))
    for name, ok, detail in checks:
        print(f"{'✅' if ok else '❌'} {name}{'' if ok else ': ' + detail}")
    return 0 if all(ok for _, ok, _ in checks) else 1


def _cmd_runtime(args: argparse.Namespace) -> int:
    """`agentsmith runtime serve` — the guards over localhost, for other stacks."""
    import yaml

    from agentsmith import runtime_server

    tenant = args.tenant
    if tenant is None and Path(".agenticframework/tenant.yaml").is_file():
        declared = yaml.safe_load(Path(".agenticframework/tenant.yaml").read_text(encoding="utf-8")) or {}
        tenant = declared.get("tenant", {}).get("id")
    if not tenant:
        print("agentsmith runtime: give --tenant, or run from a repository with tenant.yaml", file=sys.stderr)
        return 2
    return runtime_server.serve(tenant, args.port)


def _compliance_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port compliance --provider CMD` (contract/compliance/v1/protocol.md)."""
    import tempfile

    from agentsmith import conformance as rc

    if not args.provider:
        print("agentsmith conformance --port compliance: --provider COMMAND is required", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        checks = rc.run_compliance(args.provider, Path(tmp))
    for name, ok, detail in checks:
        print(f"{'✅' if ok else '❌'} {name}{'' if ok else ': ' + detail}")
    return 0 if all(ok for _, ok, _ in checks) else 1


def _security_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port security --provider CMD` (contract/security/v1/protocol.md)."""
    import tempfile

    from agentsmith import conformance as rc

    if not args.provider:
        print("agentsmith conformance --port security: --provider COMMAND is required", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        try:
            report = rc.run_security(args.provider, Path(tmp) / "fixture")
        except FileNotFoundError as exc:
            print(f"agentsmith: {exc}", file=sys.stderr)
            return 2
    print(report.render())
    return 0 if report.passed else 1


def _evals_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port evals --provider CMD` (contract/evals/v1/protocol.md)."""
    import tempfile

    from agentsmith import conformance as rc

    if not args.provider:
        print("agentsmith conformance --port evals: --provider COMMAND is required", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        try:
            report = rc.run_evals(args.provider, Path(tmp) / "fixture")
        except FileNotFoundError as exc:
            print(f"agentsmith: {exc}", file=sys.stderr)
            return 2
    print(report.render())
    return 0 if report.passed else 1


def _rules_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port rules --provider CMD` (contract/rules/v1/protocol.md)."""
    import tempfile

    from agentsmith import conformance as rc

    if not args.provider:
        print("agentsmith conformance --port rules: --provider COMMAND is required", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        try:
            report = rc.run_rules(args.provider, Path(tmp) / "fixture")
        except FileNotFoundError as exc:
            print(f"agentsmith: {exc}", file=sys.stderr)
            return 2
    print(report.render())
    return 0 if report.passed else 1


def _telemetry_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port telemetry --export FILE | --emitter CMD`
    (contract/telemetry/v1/protocol.md)."""
    from agentsmith import conformance as rc

    if bool(args.export) == bool(args.emitter):
        print("agentsmith conformance --port telemetry: give --export FILE or --emitter COMMAND", file=sys.stderr)
        return 2
    try:
        report = rc.run_telemetry_export(Path(args.export)) if args.export else rc.run_telemetry_emitter(args.emitter)
    except (OSError, ValueError) as exc:
        print(f"agentsmith: {exc}", file=sys.stderr)
        return 2
    print(report.render())
    return 0 if report.passed else 1


def _record_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port record --sender CMD | --receiver URL`
    (contract/record/v1/protocol.md)."""
    import tempfile

    from agentsmith import conformance as rc

    if bool(args.sender) == bool(args.receiver):
        print("agentsmith conformance --port record: give --sender COMMAND or --receiver URL", file=sys.stderr)
        return 2
    try:
        if args.receiver:
            token = os.environ.get(rc.RECEIVER_TOKEN_ENV, "").strip()
            if not token:
                print(f"agentsmith conformance: set {rc.RECEIVER_TOKEN_ENV} to a test token the receiver issued",
                      file=sys.stderr)
                return 2
            report = rc.run_record_receiver(args.receiver, token)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                report = rc.run_record_sender(args.sender, Path(tmp) / "fixture",
                                              args.url_env or rc.SENDER_URL_ENV, args.token_env or rc.SENDER_TOKEN_ENV)
    except (FileNotFoundError, rc.ReceiverRefused) as exc:  # a receiver address refused, said by name
        print(f"agentsmith: {exc}", file=sys.stderr)
        return 2
    print(report.render())
    return 0 if report.passed else 1


def _ops_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --port ops --sender CMD | --receiver URL | --replay URL`
    (contract/ops/v1/protocol.md)."""
    import tempfile

    from agentsmith import conformance as rc
    from agentsmith import ops_contract

    given = [x for x in (args.sender, args.receiver, args.replay) if x]
    if len(given) != 1:
        print("agentsmith conformance --port ops: give one of --sender COMMAND, --receiver URL, --replay URL",
              file=sys.stderr)
        return 2
    try:
        if args.receiver or args.replay:
            env = rc.OPS_RECEIVER_TOKEN_ENV if args.receiver else rc.OPS_REPLAY_KEY_ENV
            secret = os.environ.get(env, "").strip()
            if not secret:
                what = "an Ops token the receiver issued" if args.receiver else "the replay key the webhook holds"
                print(f"agentsmith conformance: set {env} to {what} (a test one)", file=sys.stderr)
                return 2
            report = (rc.run_ops_receiver(args.receiver, secret) if args.receiver
                      else rc.run_ops_replay(args.replay, secret))
        else:
            with tempfile.TemporaryDirectory() as tmp:
                report = rc.run_ops_sender(args.sender, Path(tmp) / "fixture", args.url_env or ops_contract.URL_ENV,
                                           args.token_env or ops_contract.TOKEN_ENV)
    except (FileNotFoundError, rc.ReceiverRefused) as exc:  # a receiver address refused, said by name
        print(f"agentsmith: {exc}", file=sys.stderr)
        return 2
    print(report.render())
    return 0 if report.passed else 1


_CONFORMANCE_RUNNERS = {
    "record": _record_conformance,
    "evals": _evals_conformance,
    "compliance": _compliance_conformance,
    "runtime": _runtime_conformance,
    "security": _security_conformance,
    "ops": _ops_conformance,
    "rules": _rules_conformance,
    "telemetry": _telemetry_conformance,
}


def _cmd_conformance(args: argparse.Namespace) -> int:
    """`agentsmith conformance --provider "<command>"` — does that command
    satisfy the gate contract? Run it against another platform's adapter, or
    against this one (scripts/test/test_gate_contract.py does)."""
    import tempfile

    from agentsmith.conformance import run

    runner = _CONFORMANCE_RUNNERS.get(args.port)
    if runner is not None:
        return runner(args)
    if not args.provider:
        print("agentsmith conformance: --provider is required for the gate contract", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        try:
            report = run(args.provider, Path(tmp) / "fixture", args.contract)
        except FileNotFoundError as exc:
            print(f"agentsmith: {exc}", file=sys.stderr)
            return 2
    print(report.render())
    return 0 if report.passed else 1
