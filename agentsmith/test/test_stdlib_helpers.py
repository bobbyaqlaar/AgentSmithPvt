"""Unit and single-source-of-truth tests for `agentsmith/_stdlib.py` and
`scripts/security/runners/_shared.py::declared_mode_check`."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from agentsmith import _stdlib, adopt, compliance, config

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"


def test_compliance_and_config_reexport_single_stdlib_implementations() -> None:
    assert compliance.is_web_url is _stdlib.is_web_url
    assert compliance.web_url_refusal is _stdlib.web_url_refusal
    assert compliance.display_url is _stdlib.display_url
    assert compliance.unopenable is _stdlib.unopenable
    assert compliance.NoRedirect is _stdlib.NoRedirect
    assert compliance.LOOPBACK_HOSTS == _stdlib.LOOPBACK_HOSTS
    assert config._dotenv_value is _stdlib.dotenv_value


def test_stdlib_module_imports_zero_third_party_or_runtime_packages() -> None:
    probe = (
        "import importlib.util, sys; "
        "spec = importlib.util.spec_from_file_location('_probe_stdlib', sys.argv[1]); "
        "mod = importlib.util.module_from_spec(spec); "
        "spec.loader.exec_module(mod); "
        "print(sorted(m for m in ('yaml', 'httpx', 'pydantic', 'agentsmith') if m in sys.modules))"
    )
    done = subprocess.run(
        [sys.executable, "-I", "-c", probe, str(REPO / "agentsmith" / "_stdlib.py")],
        capture_output=True,
        text=True,
        check=True,
    )
    assert done.stdout.strip() == "[]", done.stdout


@pytest.mark.parametrize(
    ("files", "expected_stack", "expected_cmd"),
    [
        (["package.json"], "ts-react", "CI=true npm test"),
        (["package.json", "pnpm-lock.yaml"], "ts-react", "CI=true pnpm test"),
        (["pyproject.toml"], "python-fastapi", "pytest"),
        (["pyproject.toml", "uv.lock"], "python-fastapi", "uv run pytest"),
        (["pyproject.toml", "uv.lock", "requirements.txt"], "python-fastapi", "pytest"),
        (["requirements-dev.txt"], "python-fastapi", "pytest"),
        (["go.mod"], "go", "go test -race ./..."),
        ([], None, "echo 'No test command configured'"),
    ],
)
def test_detect_stack_and_callers_agree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    files: list[str],
    expected_stack: str | None,
    expected_cmd: str,
) -> None:
    for name in files:
        (tmp_path / name).write_text("", encoding="utf-8")

    assert _stdlib.detect_stack(tmp_path) == (expected_stack, expected_cmd)

    monkeypatch.syspath_prepend(str(SCRIPTS))
    import _shared

    gen = _shared.load_script("generate-ide-config")
    assert gen._detect_stack(tmp_path) == (expected_stack or "generic", expected_cmd)

    if expected_stack is None:
        with pytest.raises(adopt.AdoptError):
            adopt._detect_stack(tmp_path)
    else:
        assert adopt._detect_stack(tmp_path) == expected_stack


class _FakeHandler:
    def __init__(self) -> None:
        self.status: int | None = None
        self.headers: list[tuple[str, str]] = []
        self.headers_ended = False
        self.wfile = io.BytesIO()

    def send_response(self, status: int) -> None:
        self.status = status

    def send_header(self, name: str, value: str) -> None:
        self.headers.append((name, value))

    def end_headers(self) -> None:
        self.headers_ended = True


def test_send_json_response_headers_and_default_serializer() -> None:
    handler = _FakeHandler()
    now = datetime(2026, 12, 18, 0, 0, tzinfo=timezone.utc)
    _stdlib.send_json_response(
        handler,  # type: ignore[arg-type]
        201,
        {"ok": True, "at": now},
        headers={"X-AI-Generated": "true"},
        default=str,
    )
    assert handler.status == 201
    assert handler.headers_ended is True
    payload = handler.wfile.getvalue()
    assert json.loads(payload) == {"ok": True, "at": str(now)}
    header_map = dict(handler.headers)
    assert header_map["Content-Type"] == "application/json"
    assert header_map["Content-Length"] == str(len(payload))
    assert header_map["X-AI-Generated"] == "true"


def test_read_bounded_stdin_handles_stringio_eof_and_open_pipe() -> None:
    assert _stdlib.read_bounded_stdin(io.StringIO('{"a": 1}')) == '{"a": 1}'

    # Closed pipe returns immediately without invoking on_timeout.
    r_fd, w_fd = os.pipe()
    os.write(w_fd, b'{"ok":true}')
    os.close(w_fd)
    timed_out: list[float] = []
    with os.fdopen(r_fd, "r", encoding="utf-8") as reader:
        got = _stdlib.read_bounded_stdin(
            reader, deadline=0.5, skip_tty=False, on_timeout=timed_out.append
        )
        assert got == '{"ok":true}'
    assert timed_out == []

    # Open pipe with no writer returns "" at deadline and invokes on_timeout once.
    r_fd2, w_fd2 = os.pipe()
    try:
        start = time.monotonic()
        with os.fdopen(r_fd2, "r", encoding="utf-8") as reader2:
            result = _stdlib.read_bounded_stdin(reader2, deadline=0.1, skip_tty=False, on_timeout=timed_out.append)
        elapsed = time.monotonic() - start
        assert result == ""
        assert timed_out == [0.1]
        assert elapsed < 1.0
    finally:
        os.close(w_fd2)


@pytest.mark.parametrize(
    ("script_name", "argv"),
    [
        ("evals_port.py", ["run"]),
        ("rules_port.py", ["check"]),
    ],
)
def test_port_scripts_do_not_hang_on_open_pipe_stdin(script_name: str, argv: list[str]) -> None:
    r_fd, w_fd = os.pipe()
    try:
        start = time.monotonic()
        done = subprocess.run(
            [sys.executable, str(SCRIPTS / script_name), *argv],
            stdin=r_fd,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        elapsed = time.monotonic() - start
        assert elapsed < 10.0
        assert done.returncode in (0, 1, 2, 3), done.stderr
    finally:
        os.close(r_fd)
        os.close(w_fd)


def test_declared_mode_check_shared_skeleton(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from security.registry import ControlSpec, FrameworkTags
    from security.report import ControlResult
    from security.runners._shared import declared_mode_check, failed

    (tmp_path / ".agenticframework").mkdir()
    (tmp_path / ".agenticframework" / "tenant.yaml").write_text(
        "security:\n  prompt_guard: strict\n", encoding="utf-8"
    )
    control = ControlSpec(
        id="SEC-TEST-001",
        title="Test",
        status="active",
        owner="tenant",
        frameworks=FrameworkTags(owasp=["LLM01"], nist=[], atlas=[], iso42001=[]),
        runner="prompt_guard",
        check_type="contract",
        mechanism="test",
    )

    called: list[bool] = []

    def ok_provider() -> tuple[ControlResult | None, str]:
        called.append(True)
        return None, "checked; "

    # Out of provider scope: provider_check is not called.
    ctx_tenant: dict[str, Any] = {
        "root": str(REPO),
        "tenant_root": str(tmp_path),
        "contract": True,
        "own": False,
    }
    mode, checked, early = declared_mode_check(
        control, ctx_tenant, "security.prompt_guard", ("off", "strict"), ok_provider
    )
    assert early is None
    assert mode == "strict"
    assert checked == ""
    assert called == []

    # In provider scope: provider_check runs and passes prefix through.
    ctx_own: dict[str, Any] = {
        "root": str(REPO),
        "tenant_root": str(tmp_path),
        "contract": True,
        "own": True,
    }
    mode, checked, early = declared_mode_check(
        control, ctx_own, "security.prompt_guard", ("off", "strict"), ok_provider
    )
    assert early is None
    assert mode == "strict"
    assert checked == "checked; "
    assert called == [True]

    # Provider failure short-circuits before declared_choice.
    def bad_provider() -> tuple[ControlResult | None, str]:
        return failed(control, "provider broken"), ""

    mode, checked, early = declared_mode_check(
        control, ctx_own, "security.prompt_guard", ("off", "strict"), bad_provider
    )
    assert early is not None
    assert early.status == "fail"
    assert early.message == "provider broken"
    assert mode is None
