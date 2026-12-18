"""Pure-stdlib shared helpers for both `agentsmith/` and standalone `scripts/`.

Zero third-party imports, zero `agentsmith` package imports. `agentsmith/`
imports this module normally (`from agentsmith._stdlib import ...`);
`scripts/_shared.py` loads this file directly by path via
`load_module_from_path` so standalone scripts never import the `agentsmith`
package or pull third-party dependencies into `sys.modules`.
"""

from __future__ import annotations

import json
import os
import select
import sys
import time
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import IO, Any, Callable, Optional
from urllib.parse import urlparse

# ── URL validation, refusal messages, and credential redaction ───────────────

LOOPBACK_HOSTS: tuple[str, ...] = ("localhost", "127.0.0.1", "::1")

WEB_URL_RULE = "must be https, or http to this machine"
NO_HOST = "has no host"
BAD_PORT = "has a port that is not one (0–65535)"
DOES_NOT_PARSE = "does not parse as an address"

UNPARSED_URL = "<an address that does not parse>"
ENTANGLED_URL = "<an address whose credential cannot be separated>"


def is_web_url(url: str) -> bool:
    """True when `url` is https to any host, or plain http to this machine.

    An address that does not parse or carries an out-of-range/non-numeric port
    is refused rather than raised.
    """
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        parsed.port  # noqa: B018 -- read for its ValueError: `:6006x`, `:99999` pass urlparse, then fail in urllib
    except ValueError:  # e.g. an unclosed IPv6 bracket, or a port that is not one
        return False
    return bool(host) and (parsed.scheme == "https" or (parsed.scheme == "http" and host in LOOPBACK_HOSTS))


def web_url_refusal(url: str) -> str:
    """What a refusal by `is_web_url` says: the first thing the operator must
    change. In order: an address that does not parse; a scheme that is neither
    https nor http (the rule); no host; plain http to another host (the rule);
    then a port urllib cannot use (`:6006x`, `:99999`), named only once the rest
    would pass. "must be https" would be false for `https://` or
    `http://localhost:600600`."""
    try:
        parsed = urlparse(url)
        host = parsed.hostname
    except ValueError:
        return DOES_NOT_PARSE
    if parsed.scheme not in ("https", "http"):
        return WEB_URL_RULE
    if not host:
        return NO_HOST
    if parsed.scheme == "http" and host not in LOOPBACK_HOSTS:
        return WEB_URL_RULE
    try:
        parsed.port  # noqa: B018 -- read for its ValueError
    except ValueError:
        return BAD_PORT
    return WEB_URL_RULE


def display_url(url: str) -> str:
    """`url` as a message may show it: scheme, host, port and path, without
    userinfo, query or fragment. The docs put the auth sidecar's password in the
    collector address (`https://ops:<password>@host`), and a refusal printed
    whole put it in logs and session context. Not for an address whose path is
    the secret (a Slack or Teams webhook): name its variable instead."""
    if not url:
        return url
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port
    except ValueError:  # an unclosed IPv6 bracket, a port that is not a number
        # With no `@` there is no userinfo to drop, and the typo is in the value.
        return UNPARSED_URL if "@" in url else url.split("#", 1)[0].split("?", 1)[0]
    # A password holding `/`, `?` or `#` ends the netloc early, so the rest of
    # it reads as path, query or fragment (`https://ops:123/s3cr3t@host` parses
    # as host `ops`, port 123): any `@` there, or userinfo with no host, means the
    # credential cannot be told apart from the address.
    if "@" in parsed.path + parsed.params + parsed.query + parsed.fragment or ("@" in parsed.netloc and not host):
        return ENTANGLED_URL
    if not host:  # `phoenix:6006`, `https://`: no userinfo to drop, and the value is the clue
        return url.split("#", 1)[0].split("?", 1)[0]
    netloc = f"[{host}]" if ":" in host else host
    if port is not None:
        netloc += f":{port}"
    return f"{parsed.scheme}://{netloc}{parsed.path}"


def unopenable(url: str, hint: str) -> str:
    """Why urllib refused `url` (`http.client.InvalidURL`), for a message that
    must not quote it: that error's own text holds the address whole, password
    included. A user:password is named only when the address holds an `@`, with
    `hint` saying where the credential goes instead; a bad port is refused
    earlier, by `is_web_url`."""
    shown = display_url(url)
    if "@" in url:
        return (f"{shown} cannot be opened as written: a user:password in the address cannot be sent — "
                f"remove it; {hint}")
    return f"{shown} cannot be opened as written (a control character in it?)"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """An opener handler that does not follow a 3xx. urllib's redirect_request
    copies the Authorization header onto the next request, so following hands a
    token to wherever the redirect points — past the https rule the first
    address passed. The 3xx answers as itself (`HTTPError`)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


# ── .env value parsing ───────────────────────────────────────────────────────


def dotenv_value(raw: str) -> str:
    """Parse one `.env` value: quotes, then an unquoted inline comment.

    * `#` only starts a comment at a word boundary, so `http://h:1#frag` keeps
      its fragment while `KEY=v  # note` does not keep the note.
    * A quoted value keeps everything between the quotes (`PASS="a#b # c"`).
    * An unterminated quote takes the rest of the line.
    """
    raw = raw.strip()
    if raw[:1] in ("'", '"'):
        quote = raw[0]
        end = raw.find(quote, 1)
        if end != -1:
            return raw[1:end]
        return raw[1:]  # unterminated quote — take the rest
    for i, ch in enumerate(raw):
        if ch == "#" and (i == 0 or raw[i - 1] in " \t"):
            return raw[:i].strip()
    return raw


# ── Repository stack detection ───────────────────────────────────────────────


def detect_stack(root: Path) -> tuple[Optional[str], str]:
    """Return `(stack, default_test_cmd)` from manifest files in `root`.

    Order matches `tenant adopt`, `generate-ide-config.py`, and
    `hooks/post-checkout`. Returns `(None, default_cmd)` when no known stack
    manifest is present so callers can distinguish unknown from a detected stack.
    """
    if (root / "package.json").is_file():
        if (root / "pnpm-lock.yaml").is_file():
            return "ts-react", "CI=true pnpm test"
        return "ts-react", "CI=true npm test"
    if any((root / name).is_file() for name in ("pyproject.toml", "Pipfile", "setup.py")) \
            or list(root.glob("requirements*.txt")):
        uses_uv = (root / "uv.lock").is_file() and not (root / "requirements.txt").is_file()
        return "python-fastapi", "uv run pytest" if uses_uv else "pytest"
    if (root / "go.mod").is_file():
        return "go", "go test -race ./..."
    return None, "echo 'No test command configured'"


# ── JSON HTTP response writer ────────────────────────────────────────────────


def send_json_response(
    handler: BaseHTTPRequestHandler,
    status: int,
    body: dict[str, Any],
    headers: Optional[dict[str, str]] = None,
    *,
    default: Optional[Callable[[Any], Any]] = None,
) -> None:
    """Serialize `body` as JSON and write it with Content-Type / Content-Length."""
    data = json.dumps(body, default=default).encode()
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(data)))
    for name, value in (headers or {}).items():
        handler.send_header(name, value)
    handler.end_headers()
    handler.wfile.write(data)


# ── Bounded stdin reader ─────────────────────────────────────────────────────


def read_bounded_stdin(
    stream: Optional[IO[str]] = None,
    deadline: float = 1.0,
    *,
    skip_tty: bool = True,
    on_timeout: Optional[Callable[[float], None]] = None,
) -> str:
    """Read `stream` (default `sys.stdin`) until EOF or `deadline` seconds.

    Prevents open-pipe callers that never close stdin from hanging the process.
    Non-fd streams (e.g. `io.StringIO` in tests) cannot block and are read
    directly. `on_timeout(deadline)` is invoked only when `deadline` expires
    with zero bytes received — keeping EOF/empty-input distinct from timeout.
    """
    stream = sys.stdin if stream is None else stream
    if skip_tty:
        try:
            if stream.isatty():
                return ""
        except (AttributeError, OSError, ValueError):  # fail-open: stream without isatty() falls through to read
            pass
    try:
        fd = stream.fileno()
    except (AttributeError, OSError, ValueError):
        return stream.read()
    # A bytearray, not a list of chunks: an empty read must not be able to make
    # "something arrived" true.
    data = bytearray()
    end = time.monotonic() + deadline
    while True:
        left = end - time.monotonic()
        if left <= 0:
            if not data:
                if on_timeout is not None:
                    on_timeout(deadline)
            break
        if not select.select([fd], [], [], left)[0]:
            continue
        piece = os.read(fd, 65536)
        if not piece:
            break  # EOF: the writer closed, which is the ordinary case
        data += piece
    return bytes(data).decode("utf-8", "replace")
