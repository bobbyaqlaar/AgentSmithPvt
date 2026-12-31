"""
scripts/mutation_catalogue.py — declarative curated mutation catalogue
(split from scripts/mutation_check.py).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Mutation:
    """One broken property.

    `before` must appear in `path` exactly `expect` times, and every occurrence
    is replaced. Pinning the count is the point: if it drifts, the code moved
    and the evidence for this property needs re-confirming, which is a
    different thing from the mutation having become wrong.
    """

    name: str
    path: str
    before: str
    after: str
    expect: int = 1


@dataclass(frozen=True)
class Suite:
    """A group of mutations and the tests that must notice them.

    `--changed-since` skips a suite none of whose `triggers` changed: the files
    its mutations edit, its tests, what those tests import, `SHARED_TRIGGERS`,
    and `watch` — globs a suite adds for what that misses
    (.agent-rfc/designs/mutation-ci-fast.md).

    `workers` runs the suite's tests in that many processes. Only for a suite
    whose one run takes minutes: starting them costs a small suite more than it
    saves (.agent-rfc/designs/split-heavy-suites.md).
    """

    name: str
    tests: tuple[str, ...]
    mutations: tuple[Mutation, ...]
    watch: tuple[str, ...] = ()
    workers: int = 0


CATALOGUE: tuple[Suite, ...] = (
    Suite(
        name="pii",
        tests=(
            "agentsmith/test/test_input_guardrail.py",
            "agentsmith/test/test_trace_redactor.py",
            "agentsmith/test/test_luhn_parity.py",
        ),
        mutations=(
            Mutation(
                "digits are not normalised — an Emirates ID in Arabic-Indic "
                "numerals stops being PII",
                "agentsmith/pii_patterns.py",
                "return text.translate(_DIGIT_TRANSLATION)",
                "return text",
            ),
            Mutation(
                "the redactor forgets the personal identifiers it was taught",
                "agentsmith/trace_redactor.py",
                "for pattern in (_EMIRATES_ID_HYPHEN, _EMIRATES_ID_DIGITS, _PHONE):",
                "for pattern in ():",
            ),
            Mutation(
                "the blob stores the SCRUBBED text instead of the original — the "
                "compliance guarantee becomes a no-op",
                "agentsmith/trace_redactor.py",
                '                        self._blob_store_for(tenant_id).put(ref, "\\n".join(strings))',
                "                        self._blob_store_for(tenant_id).put(ref, \"\\n\".join(scrubbed))",
            ),
            Mutation(
                "a blob that does not decrypt is returned as nonsense instead of raising",
                "agentsmith/trace_redactor.py",
                "        except Exception as exc:\n"
                "            raise RuntimeError(\n"
                '                f"HITL blob {ref!r} for tenant={self.tenant_id!r} did not decrypt "',
                "        except Exception as exc:  # noqa\n"
                "            return None  # type: ignore[return-value]\n"
                "            raise RuntimeError(\n"
                '                f"HITL blob {ref!r} for tenant={self.tenant_id!r} did not decrypt "',
            ),
            Mutation(
                "get() silently reads the local directory even when S3 is the backend",
                "agentsmith/trace_redactor.py",
                '        if os.environ.get("HITL_BLOB_S3_BUCKET"):\n            raise NotImplementedError(',
                '        if False:\n            raise NotImplementedError(',
            ),
            Mutation(
                "the tenant id is spliced into the key variable raw — a hyphenated "
                "tenant silently shares the fleet key again",
                "agentsmith/trace_redactor.py",
                '        return re.sub(r"[^A-Za-z0-9]", "_", tenant_id).upper()',
                "        return tenant_id.upper()",
            ),
            Mutation(
                "falling back to the fleet-wide HITL key stops being reported",
                "agentsmith/trace_redactor.py",
                "                warn_degraded_default(\n"
                '                    f"hitl-shared-key:{self.tenant_id}",',
                "                _unused = (\n"
                '                    f"hitl-shared-key:{self.tenant_id}",',
            ),
            Mutation(
                "the key value is stripped before hashing — every existing blob "
                "becomes undecryptable",
                "agentsmith/trace_redactor.py",
                "            return value if value and value.strip() else None",
                "            return value.strip() if value and value.strip() else None",
            ),
            Mutation(
                "the fallback tenant goes back to reading TENANT_ID raw",
                "agentsmith/trace_redactor.py",
                "            self.default_tenant_id = resolve_tenant_id(tenant_id)",
                '            self.default_tenant_id = tenant_id or os.environ.get("TENANT_ID", "unknown")',
            ),
            Mutation(
                "an unresolvable tenant becomes the empty string, not 'unknown'",
                "agentsmith/trace_redactor.py",
                '            self.default_tenant_id = "unknown"',
                '            self.default_tenant_id = ""',
            ),
        ),
    ),
    Suite(
        name="tenant_scaffold",
        tests=("agentsmith/test/test_cli.py",),
        mutations=(
            Mutation(
                "the tenant id goes back into the YAML unquoted — `init off` writes "
                "a boolean",
                "agentsmith/cli_tenant.py",
                "  id: {quoted_id}\n  name: {quoted_id}",
                "  id: {tenant_id}\n  name: {tenant_id}",
            ),
            Mutation(
                "any tenant id is accepted again",
                "agentsmith/cli_tenant.py",
                "    if not TENANT_ID_PATTERN.match(tenant_id):",
                "    if False:",
            ),
            Mutation(
                "an empty tenant id is accepted",
                "agentsmith/cli_tenant.py",
                "    if not isinstance(tenant_id, str) or not tenant_id.strip():",
                "    if False:",
            ),
            Mutation(
                "validation moves back after the first mkdir, leaving a partial "
                "scaffold behind",
                "agentsmith/cli_tenant.py",
                "    validate_tenant_id(tenant_id)\n    if isolation not in ISOLATIONS:",
                "    if isolation not in ISOLATIONS:",
            ),
            Mutation(
                "the declared version is a hardcoded literal again",
                "agentsmith/cli_tenant.py",
                "  version: \"{framework_version or version_fn()}\"",
                '  version: "1.3.0"',
            ),
            Mutation(
                "the source-checkout marker leaks into the tenant's declared version",
                "agentsmith/cli_scaffold.py",
                "    return version[: -len(SOURCE_SUFFIX)] if version.endswith(SOURCE_SUFFIX) else version",
                "    return version",
            ),
        ),
    ),
    Suite(
        name="testing_double",
        tests=(
            "agentsmith/test/test_testing_double_parity.py",
            "agentsmith/test/test_prompt_identity.py",
        ),
        mutations=(
            Mutation(
                "the double goes back to its own inline flattening — a multimodal "
                "prompt raises TypeError out of FakeGateway",
                "agentsmith/testing.py",
                "            content_text(m.get(\"content\")) for m in prompt if isinstance(m, dict)",
                "            m.get(\"content\", \"\") for m in prompt if isinstance(m, dict)",
            ),
            Mutation(
                "content_text stops flattening typed parts",
                "agentsmith/prompt_identity.py",
                "    if isinstance(content, list):",
                "    if False:",
            ),
            Mutation(
                "None content stops being empty text",
                "agentsmith/prompt_identity.py",
                '    return "" if content is None else str(content)',
                "    return str(content)",
            ),
        ),
    ),
    Suite(
        name="idempotency_key",
        tests=("agentsmith/test/test_idempotency_key.py",),
        mutations=(
            Mutation(
                "default=str returns — a set of strings keys differently in every "
                "process and the crash-retry pays twice",
                "agentsmith/idempotency.py",
                "    canonical = json.dumps(payload, sort_keys=True, default=_canonical)",
                "    canonical = json.dumps(payload, sort_keys=True, default=str)",
            ),
            Mutation(
                "sets stop being sorted — iteration order decides the key again",
                "agentsmith/idempotency.py",
                "        return sorted(\n"
                "            value, key=lambda item: json.dumps(item, sort_keys=True, default=_canonical)\n"
                "        )",
                "        return list(value)",
            ),
            Mutation(
                "sort_keys goes away — dict insertion order decides the key",
                "agentsmith/idempotency.py",
                "    canonical = json.dumps(payload, sort_keys=True, default=_canonical)",
                "    canonical = json.dumps(payload, sort_keys=False, default=_canonical)",
            ),
            Mutation(
                "an unstable payload is accepted instead of refused",
                "agentsmith/idempotency.py",
                "    raise UnstableIdempotencyKey(",
                "    return str(value)\n    raise UnstableIdempotencyKey(",
            ),
        ),
    ),
    Suite(
        name="replay_webhook",
        tests=("agentsmith/test/test_replay_webhook_signature.py",),
        mutations=(
            Mutation(
                "the tolerance window is removed — a captured request is valid forever",
                "agentsmith/replay_webhook_server.py",
                "    if drift > SIGNATURE_TOLERANCE_SECONDS:",
                "    if False:",
            ),
            Mutation(
                "a non-finite timestamp skips the window again (NaN beats every "
                "comparison)",
                "agentsmith/replay_webhook_server.py",
                "    if not math.isfinite(sent_at):\n        return False, \"malformed timestamp\"",
                "    if False:\n        return False, \"malformed timestamp\"",
            ),
            Mutation(
                "the timestamp leaves the signed material — replaying a body with a "
                "fresh timestamp works",
                "agentsmith/replay_webhook_server.py",
                '    signed = timestamp_header.encode() + b"." + body',
                "    signed = body",
            ),
            Mutation(
                "the tolerance is widened to a day",
                "agentsmith/replay_webhook_server.py",
                "SIGNATURE_TOLERANCE_SECONDS = 300",
                "SIGNATURE_TOLERANCE_SECONDS = 86400",
            ),
            Mutation(
                "signature comparison stops being constant-time",
                "agentsmith/replay_webhook_server.py",
                "    if not hmac.compare_digest(expected, signature_header[len(\"sha256=\") :]):",
                '    if expected != signature_header[len("sha256=") :]:',
            ),
        ),
    ),
    Suite(
        name="prompt_guard",
        tests=(
            "agentsmith/test/test_prompt_guard.py",
            "scripts/test/test_security_prompt_guard_enforcement.py",
        ),
        mutations=(
            Mutation(
                "matching goes back to raw text — every Unicode evasion works again",
                "agentsmith/prompt_guard.py",
                "probe = _normalise(text)",
                "probe = text",
            ),
            Mutation(
                "separators accept whitespace only — 'ignore-all-previous' passes",
                "agentsmith/prompt_guard.py",
                r"[\s\-_]+",
                r"\s+",
                # One per pattern in the module; all of them have to go, or the
                # remaining ones still catch the hyphenated form.
                expect=10,
            ),
            Mutation(
                "ZWJ/ZWNJ count as padding — ordinary Persian and emoji trip the guard",
                "agentsmith/prompt_guard.py",
                '_LEGITIMATE_FORMAT_CHARS = {"\\u200c", "\\u200d"}',
                "_LEGITIMATE_FORMAT_CHARS = set()",
            ),
        ),
    ),
    Suite(
        name="structured_output",
        tests=("agentsmith/test/test_structured_output.py",),
        mutations=(
            Mutation(
                "an untagged fence outranks an explicit ```json one",
                "agentsmith/structured_output.py",
                "    out.extend(tagged)\n    out.extend(untagged)\n    out.extend(other)",
                "    out.extend(untagged)\n    out.extend(tagged)\n    out.extend(other)",
            ),
            Mutation(
                "bare spans stop being ordered by opener — `[{...}]` loses its brackets",
                "agentsmith/structured_output.py",
                "sorted(spans, key=lambda item: item[0])",
                "spans",
            ),
            Mutation(
                "the first candidate wins without being parsed",
                "agentsmith/structured_output.py",
                "    for label, candidate in candidates:\n"
                "        if _is_json(candidate):\n"
                "            return label, candidate\n"
                "    return candidates[0]",
                "    return candidates[0]",
            ),
            Mutation(
                "_is_json calls everything JSON",
                "agentsmith/structured_output.py",
                "    except (json.JSONDecodeError, ValueError):\n        return False",
                "    except (json.JSONDecodeError, ValueError):\n        return True",
            ),
            Mutation(
                "every fence tag counts as json — ```python hijacks extraction",
                "agentsmith/structured_output.py",
                "        if tag in _JSON_TAGS:",
                "        if True:",
            ),
            Mutation(
                "the fence tag stops being captured",
                "agentsmith/structured_output.py",
                r'r"```([A-Za-z0-9_+.-]*)[ \t]*\r?\n?(.*?)```"',
                r'r"```(?:json|JSON)?()[ \t]*\r?\n?(.*?)```"',
            ),
            Mutation(
                "an empty fence becomes a candidate and gets blamed for the failure",
                "agentsmith/structured_output.py",
                "        if not body:\n            continue",
                "        if False:\n            continue",
            ),
            Mutation(
                "a parse failure stops naming the block it tried",
                "agentsmith/structured_output.py",
                'f"invalid JSON in {origin}: {exc}"',
                'f"invalid JSON: {exc}"',
            ),
            Mutation(
                "a schema failure stops naming the block it tried",
                "agentsmith/structured_output.py",
                'f"schema validation failed for {origin}: {exc}"',
                'f"schema validation failed: {exc}"',
            ),
            Mutation(
                "the error quotes the model's payload into the log",
                "agentsmith/structured_output.py",
                'f"invalid JSON in {origin}: {exc}"',
                'f"invalid JSON in {candidate}: {exc}"',
            ),
        ),
    ),
    Suite(
        name="circuit_breaker",
        tests=(
            "scripts/test/test_circuit_breaker.py",
            "scripts/test/test_breaker_fail_open.py",
            "scripts/test/test_cost_router.py",
        ),
        mutations=(
            Mutation(
                "the burst limit goes back to a bare int() — an empty var kills the import",
                "scripts/circuit_breaker.py",
                'BURST_TOKEN_LIMIT = env_number("AGENT_BURST_TOKEN_LIMIT", 50_000, cast=int)',
                'BURST_TOKEN_LIMIT = int(os.environ.get("AGENT_BURST_TOKEN_LIMIT", "50000"))',
            ),
            Mutation(
                "the monthly cap goes back to a bare float()",
                "scripts/circuit_breaker.py",
                'MONTHLY_USD_CAP = env_number("AGENT_MONTHLY_USD_CAP", 150.0)',
                'MONTHLY_USD_CAP = float(os.environ.get("AGENT_MONTHLY_USD_CAP", "150.0"))',
            ),
            Mutation(
                "env_number stops treating a declared-but-empty var as unset",
                "scripts/_shared.py",
                '    raw = (os.environ.get(var) or "").strip()\n    if not raw:\n        return default',
                "    raw = os.environ.get(var, str(default))",
            ),
            Mutation(
                "a malformed limit falls back silently",
                "scripts/_shared.py",
                '        print(\n'
                '            f"⚠️  {var}={raw!r} is not a number — using {default}",\n'
                '            file=sys.stderr,\n'
                '        )\n'
                '        return default',
                "        return default",
            ),
            Mutation(
                "the breaker import moves back inside the one try — the fail-open "
                "handler raises UnboundLocalError",
                "scripts/agent_logger.py",
                "        try:\n"
                "            from circuit_breaker import (\n"
                "                CircuitBreakerTripped,\n"
                "                audit_token_velocity_circuit,\n"
                "            )\n"
                "        except Exception as exc:",
                '        try:\n'
                '            from circuit_breaker import (\n'
                '                CircuitBreakerTripped,\n'
                '                audit_token_velocity_circuit,\n'
                '            )\n'
                '            audit_token_velocity_circuit(input_tokens, output_tokens)\n'
                '        except CircuitBreakerTripped as tripped:\n'
                '            print(f"[agent_logger] {tripped}", file=sys.stderr)\n'
                '        except Exception as exc:',
            ),
        ),
    ),
    Suite(
        name="conversation_memory",
        tests=("agentsmith/test/test_memory_and_vector.py",),
        mutations=(
            Mutation(
                "nothing is protected — eviction deletes the system prompt first",
                "agentsmith/conversation_memory.py",
                'PROTECTED_ROLES = frozenset({"system"})',
                "PROTECTED_ROLES = frozenset()",
            ),
            Mutation(
                "the guard swallows the budget — nothing is ever evicted",
                "agentsmith/conversation_memory.py",
                "            if len(evictable) <= 1:\n                break",
                "            if len(evictable) <= 99:\n                break",
            ),
            Mutation(
                "the estimate goes back to chars//4 — Arabic reads 65% low",
                "agentsmith/conversation_memory.py",
                "    return max(1, int(alnum / 4 + symbols * 0.6 + non_ascii * 1.2))",
                "    return max(1, len(text) // 4)",
            ),
            Mutation(
                "the buffer stops saying it cannot shrink",
                "agentsmith/conversation_memory.py",
                "        if total > self.token_budget:\n            logger.warning(",
                "        if False:\n            logger.warning(",
            ),
        ),
    ),
    Suite(
        name="gate_binary_files",
        tests=(
            "scripts/test/test_gate_kg.py::"
            "test_a_commit_carrying_a_binary_file_is_judged_by_both_gates_not_crashed_on",
            "scripts/test/test_process_gate.py::"
            "test_the_working_tree_reader_returns_a_binary_file_rather_than_crashing",
        ),
        mutations=(
            Mutation(
                "the index and commit reader decodes strictly again — a commit carrying an image "
                "crashes the gate and CI",
                "scripts/gate_config.py",
                '                                cwd=root, capture_output=True, check=False)\n'
                '        return result.stdout.decode("utf-8", errors="replace") '
                'if result.returncode == 0 else None',
                '                                cwd=root, capture_output=True, text=True, check=False)\n'
                "        return result.stdout if result.returncode == 0 else None",
            ),
            Mutation(
                "the working-tree reader decodes strictly again — the stop gate crashes on an image",
                "scripts/gate_config.py",
                '        return target.read_bytes().decode("utf-8", errors="replace") if target.is_file() else None',
                '        return target.read_text(encoding="utf-8") if target.is_file() else None',
            ),
        ),
    ),
    Suite(
        name="send_dev_record",
        tests=("scripts/test/test_send_dev_record.py",),
        mutations=(
            Mutation(
                "redirects are followed — and urllib carries the ingest token to wherever they point",
                "scripts/send_dev_record.py",
                "_OPENER = urllib.request.build_opener(_NoRedirect)",
                "_OPENER = urllib.request.build_opener()",
            ),
            Mutation(
                "a redirect reads as a warning, so a green build hides a misconfigured address",
                "scripts/send_dev_record.py",
                "                          \"with it. Set AGENTSMITH_PORTAL_URL to the portal's final address.\")\n"
                "            return 1",
                "                          \"with it. Set AGENTSMITH_PORTAL_URL to the portal's final address.\")\n"
                "            return 0",
            ),
        ),
    ),
    Suite(
        name="intake",
        tests=("agentsmith/test/test_intake.py",),
        mutations=(
            Mutation(
                "the token goes to any address, plain http included",
                "agentsmith/intake.py",
                "    return is_web_url(url)",
                "    return True",
            ),
            Mutation(
                "redirects are followed — and urllib carries the Authorization header with them",
                "agentsmith/intake.py",
                "_OPENER = urllib.request.build_opener(_NoRedirect)",
                "_OPENER = urllib.request.build_opener()",
            ),
            Mutation(
                "the token is in the Intake's repr, so a traceback or a debug print shows it",
                "agentsmith/intake.py",
                "    _token: str = field(repr=False)",
                '    _token: str = ""',
            ),
            Mutation(
                "an intake id reaches the URL unchecked — `--from ../admin` becomes a path",
                "agentsmith/intake.py",
                "    if not INTAKE_ID.match(intake_id):",
                "    if False:",
            ),
            Mutation(
                "a tenant id the portal could never register is scaffolded anyway",
                "agentsmith/intake.py",
                "    if not APP_ID.match(tenant_id):",
                "    if False:",
            ),
            Mutation(
                "the stack is trusted because the portal accepted it",
                "agentsmith/intake.py",
                '    if record["stack"] not in STACKS:',
                "    if False:",
            ),
            Mutation(
                "fields the CLI does not know are accepted silently",
                "agentsmith/intake.py",
                "    if unknown or missing:",
                "    if missing:",
            ),
            Mutation(
                "a newline in an acceptance criterion starts a heading of its own in the RFC",
                "agentsmith/intake.py",
                '    return [" ".join(_clean(v, LIMITS["item"], field).split()) for v in value]',
                '    return [_clean(v, LIMITS["item"], field) for v in value]',
            ),
            Mutation(
                "a portal that is down reads as something the author must change, not a retry",
                "agentsmith/intake.py",
                "        if exc.code >= 500:",
                "        if False:",
            ),
            Mutation(
                "an intake is consumed though its RFC never landed — the author's text is lost",
                "agentsmith/cli.py",
                '    if not (landed.is_file() and landed.read_text(encoding="utf-8") == expected):',
                "    if False:",
            ),
            Mutation(
                "--from and a flag it decides are both accepted, and one silently wins",
                "agentsmith/cli.py",
                "        if args.tenant_id is not None or given:",
                "        if False:",
            ),
        ),
    ),
    Suite(
        name="chosen_ides",
        tests=("agentsmith/test/test_chosen_ides.py",),
        mutations=(
            Mutation(
                "an unreadable declaration wires NO editor instead of every one — a "
                "typo in tenant.yaml silently leaves the pre-edit gate unconsulted",
                "agentsmith/config.py",
                "    if not isinstance(declared, list):\n        return every",
                "    if not isinstance(declared, list):\n        return ()",
            ),
            Mutation(
                "a declaration naming nothing available returns empty rather than "
                "falling back — `ides: [gemini]` disarms both verified editors",
                "agentsmith/config.py",
                "    return tuple(ide for ide in every if ide in declared) or every",
                "    return tuple(ide for ide in every if ide in declared)",
            ),
            Mutation(
                "the declaration is read from the cache again, so the file `tenant "
                "init` writes mid-run is not seen and the choice is discarded",
                "agentsmith/config.py",
                'tenant_config(root, refresh=True).get("workspace")',
                'tenant_config(root).get("workspace")',
            ),
            Mutation(
                "the file's own strings reach the path instead of the framework's "
                "constants — `ides` becomes an arbitrary path source",
                "agentsmith/config.py",
                "    return tuple(ide for ide in every if ide in declared) or every",
                "    return tuple(declared) or every",
            ),
        ),
    ),
    Suite(
        name="config_choices",
        tests=("agentsmith/test/test_config_choices.py",),
        mutations=(
            Mutation(
                "a YAML boolean is no longer noticed — a bare `off` is discarded "
                "in silence again",
                "agentsmith/config.py",
                "    if isinstance(raw, bool):",
                "    if False:",
            ),
            Mutation(
                "the boolean is translated to a word — `prompt_guard: false` "
                "disables the guard",
                "agentsmith/config.py",
                '            f"Using {fallback!r}; accepted: {\', \'.join(options)}.",\n'
                "        )\n"
                "        return fallback",
                '            f"Using {fallback!r}; accepted: {\', \'.join(options)}.",\n'
                "        )\n"
                '        return "off"',
            ),
            Mutation(
                "an unrecognised value goes back to being replaced silently",
                "agentsmith/config.py",
                '    warn_once(\n        f"config-choice-unknown:{dotted}",',
                '    _unused = (\n        f"config-choice-unknown:{dotted}",',
            ),
            Mutation(
                "unset starts warning too — the signal drowns in noise",
                "agentsmith/config.py",
                "    if not text:\n        return fallback",
                "    if False:\n        return fallback",
            ),
            Mutation(
                "the input guard's development fallback becomes the production one",
                "agentsmith/input_guardrail.py",
                '    fallback = "off" if get_environment() == "development" else "default"',
                '    fallback = "default"',
            ),
        ),
    ),
    Suite(
        name="degraded_defaults",
        tests=(
            "agentsmith/test/test_degraded_defaults.py",
            "agentsmith/test/test_memory_and_vector.py",
            "agentsmith/test/test_llm_gateway_budget.py",
        ),
        mutations=(
            Mutation(
                "an empty selector stops meaning unset — BUDGET_BACKEND='' crashes again",
                "agentsmith/environment.py",
                '    raw = os.environ.get(var, "").strip().lower()\n    if not raw:\n        return default',
                "    raw = os.environ.get(var, default).lower()",
            ),
            Mutation(
                "a typo'd backend silently resolves to the default",
                "agentsmith/environment.py",
                "    if raw not in options:\n        raise ValueError(",
                "    if False:\n        raise ValueError(",
            ),
            Mutation(
                # Re-pointed when warn_once was extracted: the level choice moved
                # but the property it defends did not.
                "a degraded default is logged at the same level everywhere",
                "agentsmith/environment.py",
                '    level = logging.ERROR if environment in {"staging", "production"} '
                "else logging.INFO",
                "    level = logging.INFO",
            ),
            Mutation(
                "one degraded default silences the others",
                "agentsmith/environment.py",
                "    if key in _degraded_warned:\n        return\n    _degraded_warned.add(key)",
                "    if _degraded_warned:\n        return\n    _degraded_warned.add(key)",
            ),
            Mutation(
                "the warning repeats on every call",
                "agentsmith/environment.py",
                "    if key in _degraded_warned:\n        return\n    _degraded_warned.add(key)",
                "    _degraded_warned.add(key)",
            ),
            Mutation(
                "the per-worker spend cap stops announcing itself",
                "agentsmith/gateway_budget.py",
                '    warn_degraded_default(\n        "budget-backend-memory",',
                '    _unused = (\n        "budget-backend-memory",',
            ),
            Mutation(
                "the in-process vector index stops announcing itself",
                "agentsmith/vector_store.py",
                '    warn_degraded_default(\n        "vector-backend-memory",',
                '    _unused = (\n        "vector-backend-memory",',
            ),
            Mutation(
                "VECTOR_BACKEND aliases are narrowed — a tenant on =pgvector breaks",
                "agentsmith/vector_store.py",
                '_VECTOR_ALIASES = ("memory", "mem", "inmemory", "postgres", "pgvector", "pg")',
                '_VECTOR_ALIASES = ("memory", "postgres")',
            ),
            Mutation(
                "the fake embedder stops announcing itself",
                "agentsmith/embeddings.py",
                '    warn_degraded_default(\n        "embedder-hash",',
                '    _unused = (\n        "embedder-hash",',
            ),
            Mutation(
                "the embedder identity collapses to its dimension",
                "agentsmith/embeddings.py",
                '        return f"hash:{self.dim}"',
                '        return f"{self.dim}"',
            ),
            Mutation(
                "the retrieval span stops naming the embedder",
                "agentsmith/vector_store.py",
                '        if embedder:\n            span.set_attribute("agent.retrieval.embedder", embedder)',
                "        pass",
            ),
            Mutation(
                "_identity_of raises on an embedder that predates `identity`",
                "agentsmith/vector_store.py",
                "    try:\n        value = embedder.identity\n    except Exception:\n        return None",
                "    value = embedder.identity",
            ),
        ),
    ),
    # .agent-rfc/designs/tenant-adopt.md — an existing repository under the
    # gates, and the hooks it ran kept behind them.
    # Its tests build real repositories through real hooks, about twelve
    # minutes in CI, so it runs when what it protects changes
    # (.agent-rfc/designs/mutation-ci-scope.md).
    Suite(
        name="tenant_adopt",
        tests=(
            "scripts/test/test_hook_chain.py",
            "scripts/test/test_vouched_files.py",
            "scripts/test/test_tenant_adopt.py",
            "scripts/test/test_scaffold_review.py",
        ),
        watch=(
            ".githooks/*",
            "agentsmith/adopt.py",
            "agentsmith/cli.py",
            "agentsmith/architectures.py",
            "templates/architectures.yaml",
            "templates/governance.json",
            "scripts/process_gate.py",
            "scripts/gate_*.py",
            "scripts/generate-ide-config.py",
            "scripts/vouched_files.py",
            "scripts/rules_port.py",
            "workflow-templates/agentsmith-gates.yml",
            "scripts/test/test_hook_chain.py",
            "scripts/test/test_vouched_files.py",
            "scripts/test/test_tenant_adopt.py",
            "scripts/test/test_scaffold_review.py",
            "scripts/test/test_scratch_tenants.py",
            "scripts/mutation_check.py",
        ),
        mutations=(
            Mutation(
                "the vouched note counts the manifest it never checked against itself",
                "scripts/gate_records.py",
                "    checked = [path for path in gated if path != SCAFFOLD_MANIFEST]",
                "    checked = gated",
            ),
            Mutation(
                "the chain runs the prior hook even when it points back at .githooks — it calls itself forever",
                ".githooks/chain",
                '[ "$(cd "$dir" 2>/dev/null && pwd -P)" != "$here" ] || exit 0',
                "true",
            ),
            Mutation(
                # Not `|| exit $?` removed: the hook runs under `set -e`, so that
                # mutation is equivalent and survived. Running the chain first is
                # the real break.
                "the prior commit-msg runs before the gate, even for a message the gate refuses",
                ".githooks/commit-msg",
                '"$hook_dir/process-gate" commit-msg "${amend[@]+"${amend[@]}"}" "$msg_file" || exit $?',
                'bash "$hook_dir/chain" commit-msg "$msg_file"\n'
                '"$hook_dir/process-gate" commit-msg "${amend[@]+"${amend[@]}"}" "$msg_file" || exit $?',
            ),
            Mutation(
                "pre-push stops chaining — the repository's own pre-push silently stops running",
                ".githooks/pre-push",
                'exec bash "$hook_dir/chain" pre-push "$@"',
                "exit 0",
            ),
            Mutation(
                "any commit may claim to be the one that arms the gates",
                "scripts/gate_records.py",
                "    if not arming:\n",
                "    if False:\n",
            ),
            Mutation(
                "only a root commit arms the gates again — an adoption commit is refused",
                "scripts/gate_change.py",
                "arming=previous is None or previous(gc.CONFIG) is None,",
                "arming=previous is None,",
            ),
            Mutation(
                "an install without docs/ looks for @framework/ files only beside its gate",
                "scripts/gate_config.py",
                "    roots.append(Path.home() / \".agent-framework\")\n    return next(",
                "    roots = roots[:1]\n    return next(",
            ),
            Mutation(
                "the rules block is appended again on every run",
                "scripts/rules_port.py",
                "    if _BLOCK.search(existing):",
                "    if False:",
            ),
            Mutation(
                "adopt replaces the repository's Claude settings instead of merging into them",
                "agentsmith/adopt.py",
                "        put(rel, json.dumps(gate_ides.render_config(ide, existing), indent=2) + \"\\n\")",
                "        put(rel, json.dumps(gate_ides.render_config(ide, None), indent=2) + \"\\n\")",
            ),
            Mutation(
                "a vouch survives a tenant editing the file — the skip becomes a path "
                "allowlist instead of a hash match",
                "scripts/vouched_files.py",
                "if path in blobs and hashlib.sha256(blobs[path]).hexdigest() == recorded[path]",
                "if path in blobs",
            ),
            Mutation(
                "a manifest that is not a mapping is trusted anyway",
                "scripts/vouched_files.py",
                "        if not isinstance(recorded, dict):\n            return []",
                "        if False:\n            return []",
            ),
            Mutation(
                "an unfinished adoption is told it is already under the gates",
                "agentsmith/adopt.py",
                "        if committed.returncode == 0:",
                "        if True:",
            ),
            Mutation(
                "a rule file AgentSmith generated gets the same rules appended again",
                "scripts/rules_port.py",
                '        placement = "whole" if existing is None or _ours(rel, existing, titles) else "block"',
                '        placement = "whole" if existing is None else "block"',
            ),
            Mutation(
                "a malformed settings file is found only after adopt has started writing",
                "agentsmith/adopt.py",
                "    for rel in (\".claude/settings.json\", \".cursor/hooks.json\"):\n"
                "        if (root / rel).is_file():",
                "    for rel in ():\n        if (root / rel).is_file():",
            ),
            Mutation(
                "a --force re-run stops vouching for what an earlier run wrote",
                "agentsmith/cli_scaffold.py",
                '            earlier = json.loads(manifest_path.read_text(encoding="utf-8")).get("files") or {}',
                "            earlier = {}",
            ),
            Mutation(
                "adopt gates the vendored framework code it finds",
                "agentsmith/adopt.py",
                "and head not in vendored:",
                "and head not in ():",
            ),
            Mutation(
                "adopt writes over a repository even when the gates cannot be armed",
                "agentsmith/adopt.py",
                "    missing = missing_gate_hooks(framework)\n    if missing:",
                "    missing = []\n    if missing:",
            ),
            Mutation(
                "the gate's note stops naming the command that wrote the files",
                "scripts/gate_records.py",
                'as `{_manifest_author(read)}` wrote them"',
                'as `agentsmith tenant init` wrote them"',
            ),
        ),
    ),
    # .agent-rfc/designs/installed-architectures.md — what an installed machine
    # (not a checkout) must carry for `tenant init` / `tenant adopt` to work.
    Suite(
        name="installed_machine",
        tests=(
            "scripts/test/test_installer_templates.py",
            "agentsmith/test/test_cli.py",
            "scripts/test/test_release_install.py",
            "scripts/test/test_release_artifact_contract.py",
        ),
        mutations=(
            Mutation(
                "the installer stops shipping the gate's hooks — every tenant is armed at an empty directory",
                "install-ai-stack.sh",
                'cp -r "$INSTALLER_DIR/.githooks/." "$GITHOOKS_DIR/"',
                'true "$INSTALLER_DIR"',
            ),
            Mutation(
                "the installer stops shipping the architecture catalogue",
                "install-ai-stack.sh",
                'cp "$INSTALLER_DIR/templates/architectures.yaml" "$FRAMEWORK_DIR/templates/architectures.yaml"',
                "true",
            ),
            Mutation(
                "an install with no gate hooks arms core.hooksPath anyway",
                "agentsmith/cli_scaffold.py",
                "    missing_gate_hooks(framework, raising=True)",
                "    missing_gate_hooks(framework)",
            ),
            Mutation(
                "a piped install takes the working directory for its own checkout",
                "install-ai-stack.sh",
                '${BASH_SOURCE[0]:-/nonexistent/piped}',
                '${BASH_SOURCE[0]:-$0}',
            ),
            Mutation(
                "the install passes whichever version the command reports",
                "install-ai-stack.sh",
                '''    "$FRAMEWORK_VERSION"|"$FRAMEWORK_VERSION"+*)''',
                '''    *)''',
            ),
            Mutation(
                "a failed verification still exits 0",
                "install-ai-stack.sh",
                '''[ "$VERIFY_PASSED" -eq 1 ] || exit 1''',
                '''true''',
            ),
            Mutation(
                "the release token is put on curl's command line, where `ps` shows it",
                "install-ai-stack.sh",
                'curl -fsSL -H @"$RELEASE_AUTH" -H "Accept: application/octet-stream" "$url" -o "$dest"',
                'curl -fsSL -H "Authorization: Bearer $AGENTSMITH_READ_TOKEN" -H "Accept: application/octet-stream" '
                '"$url" -o "$dest"',
            ),
            Mutation(
                "the release token follows the redirect to the asset store",
                "install-ai-stack.sh",
                'curl -fsSL -H @"$RELEASE_AUTH" -H "Accept: application/octet-stream" "$url" -o "$dest"',
                'curl -fsSL --location-trusted -H @"$RELEASE_AUTH" -H "Accept: application/octet-stream" "$url" '
                '-o "$dest"',
            ),
            Mutation(
                "a token is ignored and a private release is read without one",
                "install-ai-stack.sh",
                '[ -n "${AGENTSMITH_READ_TOKEN:-}" ] && [ -n "$RELEASE_SLUG" ]',
                'false',
            ),
            Mutation(
                "a failed release download carries on to a half-install",
                "install-ai-stack.sh",
                '''    exit 1
  fi
  if command_exists shasum; then''',
                '''  fi
  if command_exists shasum; then''',
            ),
            Mutation(
                "a download that fails its checksum is installed anyway",
                "install-ai-stack.sh",
                '''    error "agentsmith-source.tar.gz does not match its checksum. Nothing was installed."
    exit 1''',
                '''    error "agentsmith-source.tar.gz does not match its checksum. Nothing was installed."''',
            ),
            Mutation(
                "the release's source archive leaves out what the first commit reads",
                "scripts/build_release_assets.sh",
                '-o "$out/agentsmith-source.tar.gz" HEAD',
                '-o "$out/agentsmith-source.tar.gz" HEAD scripts',
            ),
            Mutation(
                "a name found early in a long listing is reported missing",
                "scripts/build_release_assets.sh",
                '''if ! grep -qxF "$needed" <<<"$listing"; then''',
                '''if ! printf '%s\\n' "$listing" | grep -qxF "$needed"; then''',
            ),
            Mutation(
                "a name absent from the archive is no longer reported",
                "scripts/build_release_assets.sh",
                '''    echo "❌ agentsmith-source.tar.gz is missing $needed" >&2
    exit 1
''',
                '''    echo "❌ agentsmith-source.tar.gz is missing $needed" >&2
''',
            ),
        ),
    ),

    # .agent-rfc/designs/gate-port.md — the contract a provider satisfies, and
    # the suite that proves it. Fast: the fixture is five events in a temp repo.
    Suite(
        name="gate_contract",
        tests=(
            "scripts/test/test_gate_contract.py",
            "agentsmith/test/test_conformance.py",
            "scripts/test/test_provider_resolution.py",
            "scripts/test/test_tenant_adopt.py",
        ),
        mutations=(
            Mutation(
                "the adapter goes back to saying `allow` by staying silent",
                "agentsmith/cli_conformance.py",
                '    if done.returncode == 0 and not done.stdout.strip():\n'
                '        print(json.dumps({"decision": "allow", "text": ""}))\n'
                "        return 0\n",
                "",
            ),
            Mutation(
                "the neutral profile answers in an IDE's dialect",
                "scripts/gate_ides.py",
                "    return gm.Decision(decision=\"block\" if decision == \"block\" else decision, "
                "text=text).model_dump_json()",
                "    return _claude_render(decision, text, repeat)",
            ),
            Mutation(
                "a refusal with no reason passes conformance",
                "agentsmith/conformance.py",
                '    if decision in ("deny", "block") and not text.strip():',
                "    if False:",
            ),
            Mutation(
                "a provider that printed no decision is taken as having answered — a provider too old "
                "for the event leaves the repository ungated",
                ".githooks/process-gate",
                '      if [ -n "$answer" ]; then',
                "      if true; then",
            ),
            Mutation(
                "a repository that declared itself ungoverned falls back to the framework anyway",
                ".githooks/process-gate",
                '    if [ "$provider" = "none" ]; then',
                "    if false; then",
            ),
            Mutation(
                "the declaration is ignored and the framework's own paths always win",
                ".githooks/process-gate",
                '    provider="${GOVERNANCE_PROVIDER:-$(declared_gate)}"',
                '    provider=""',
            ),
            Mutation(
                "adopt stops declaring who governs the repository",
                "agentsmith/adopt.py",
                "    if not (root / PROVIDERS).exists():\n"
                "        put(PROVIDERS, providers_declaration(setup=setup_reference(plan.framework_ref)))",
                "    pass",
            ),
            Mutation(
                "a provider that cannot run is scored as a wrong answer",
                "agentsmith/conformance.py",
                "    if code == CANNOT_RUN:",
                "    if False:",
            ),
        ),
    ),

    # .agent-rfc/designs/framework-sync.md — one command keeps a tenant current,
    # and the tenant's own gates accept the commit it prints.
    # .agent-rfc/designs/gate-contract-ci.md — gate contract 2: a tenant's CI
    # asks its declared provider, and a check with no decision never falls back.
    Suite(
        name="gate_contract_v2",
        tests=(
            "scripts/test/test_gate_contract_v2.py",
            "scripts/test/test_gate_contract.py",
        ),
        mutations=(
            Mutation(
                "ci at contract 2 falls back to the framework's own gate when the provider gives no decision",
                ".githooks/process-gate",
                'if [ "$(declared_contract)" -ge 2 ]; then',
                "if false; then",
            ),
            Mutation(
                "the launcher reads every declaration as contract 1",
                ".githooks/process-gate",
                '    *) echo "$n" ;;',
                "    *) echo 1 ;;",
            ),
            Mutation(
                "a range the provider refused passes CI",
                ".githooks/process-gate",
                'if decision == "allow":',
                'if decision in ("allow", "deny"):',
            ),
            Mutation(
                "anything is put into the range event as a ref",
                ".githooks/process-gate",
                "      *[!A-Za-z0-9._/~^@{}-]*)",
                "      __never_a_ref__)",
            ),
            Mutation(
                "a portal that refuses the record no longer fails the answer — a wrong token hides behind green",
                "scripts/gate_ci.py",
                'decision="deny" if code or sent else "allow"',
                'decision="deny" if code else "allow"',
            ),
            Mutation(
                "a ci event that is not a range is judged anyway",
                "scripts/process_gate.py",
                '                if event.kind != "range":',
                "                if False:",
            ),
            Mutation(
                "the declaration is governed only when a config lists it — an unreviewed `none` turns CI off",
                "scripts/gate_config.py",
                "        return path in ALWAYS_GOVERNED or self.lists(path)",
                "        return self.lists(path)",
            ),
        ),
    ),
    # .agent-rfc/designs/record-contract.md — the record a gate provider sends a
    # portal: one model, both sides held to it, and conformance that can fail.
    Suite(
        name="telemetry_contract",
        tests=("scripts/test/test_telemetry_contract.py",),
        mutations=(
            Mutation(
                "an emitter that exported nothing is judged conformant",
                "agentsmith/telemetry_contract.py",
                '    checks.append(Check("something was exported", bool(spans or metrics),',
                '    checks.append(Check("something was exported", True,',
            ),
            Mutation(
                "spans inside a run are never asked for their identity",
                "agentsmith/telemetry_contract.py",
                "    unidentified = [f\"{s.name} lacks {e.name}\" for s in spans if s.span_id in inside",
                "    unidentified = [f\"{s.name} lacks {e.name}\" for s in spans if False",
            ),
            Mutation(
                "a span is inside a run only if it carries run.id itself — children escape",
                "agentsmith/telemetry_contract.py",
                "            node = by_id.get(node.parent_id)",
                "            node = None",
            ),
            Mutation(
                "conditional attributes are never checked",
                "agentsmith/telemetry_contract.py",
                "            holds, present = _holds(entry.when, span.attributes), entry.name in span.attributes",
                "            holds = present = True",
            ),
            Mutation(
                "a catalogued attribute of the wrong type passes",
                "agentsmith/telemetry_contract.py",
                "                if not _typed(known.type, kind):",
                "                if False:",
            ),
            Mutation(
                "any name under any family counts as catalogued",
                "agentsmith/telemetry_contract.py",
                "        families = [e for e in self.entries if e.where == where and e.family "
                "and name.startswith(e.name)]",
                "        families = [e for e in self.entries if e.where == where and e.family]",
            ),
            Mutation(
                "the receiver reads a body of any size",
                "agentsmith/telemetry_contract.py",
                "                if signal is None or length <= 0 or length > MAX_BODY_BYTES:",
                "                if signal is None or length <= 0:",
            ),
            Mutation(
                "the CI setup shim answers with a vendored tenant's own CLI",
                ".github/actions/setup-agentsmith/action.yml",
                'exec "%s" -P -m agentsmith.cli',
                'exec "%s" -m agentsmith.cli',
            ),
            Mutation(
                "the weekly sync runs a vendored tenant's own sync",
                "workflow-templates/agentsmith-sync.yml",
                "run: python3 -P -m agentsmith.cli sync --yes",
                "run: python3 -m agentsmith.cli sync --yes",
            ),
            Mutation(
                "the runtime library stops naming the contract it speaks",
                "agentsmith/tracing.py",
                '        "governance.telemetry.contract": 1,\n',
                "",
            ),
        ),
    ),
    Suite(
        name="rules_contract",
        tests=("scripts/test/test_rules_contract.py",),
        mutations=(
            Mutation(
                "a check passes a block whatever its region says",
                "scripts/rules_port.py",
                '    return "current" if held is not None and held == file.text.rstrip() else "drifted"',
                '    return "current" if held is not None else "drifted"',
            ),
            Mutation(
                "the render reads the owner from the environment — CI and a developer disagree",
                "scripts/generate-ide-config.py",
                '        "owner_id": declared.get("tenant.owner") or "unknown@unknown",',
                '        "owner_id": __import__("os").environ.get("AGENT_OWNER_ID") or declared.get("tenant.owner") '
                'or "unknown@unknown",',
            ),
            Mutation(
                "a rules provider may write the repository's hooks",
                "scripts/gate_models.py",
                'RULES_FORBIDDEN = (".git", ".githooks", ".agenticframework", ".github/workflows", ".github/actions")',
                'RULES_FORBIDDEN = (".git", ".agenticframework", ".github/workflows", ".github/actions")',
            ),
            Mutation(
                "the caller writes what a provider renders without checking a path",
                "agentsmith/adopt.py",
                "        return port.gm.RulesRender.model_validate_json(done.stdout)",
                "        return port.gm.RulesRender.model_construct(files=[port.gm.RulesFile.model_construct(**f) "
                "for f in json.loads(done.stdout)['files']])",
            ),
            Mutation(
                "a declared rules provider that gives no answer passes the CI step",
                ".githooks/process-gate",
                "    ask_provider check '{}' \"$where\" rules\n    exit $?",
                "    ask_provider check '{}' \"$where\" rules\n    exit 0",
            ),
            Mutation(
                "`provider` is read as a repository path — the gate finds no registry",
                "scripts/gate_config.py",
                '    return f"{FRAMEWORK_PREFIX}{PROVIDER_DOCUMENTS[key]}" if value == PROVIDER_VALUE else value',
                "    return value",
            ),
            Mutation(
                "sync renames a document the tenant chose, not only what adopt wrote",
                "agentsmith/sync.py",
                """        text = re.sub(rf'("{key}"\\s*:\\s*)"{re.escape(legacy)}"', r'\\1"provider"', text)""",
                """        text = re.sub(rf'("{key}"\\s*:\\s*)"@framework/[^"]*"', r'\\1"provider"', text)""",
            ),
        ),
    ),
    Suite(
        name="launcher_declaration",
        tests=("scripts/test/test_gate_contract_v3.py", "scripts/test/test_rules_contract.py"),
        mutations=(
            Mutation(
                "a nested map is read as its parent's keys — a port's own contract leaks out",
                ".githooks/process-gate",
                '        if (c == "{") { d++; obj[d] = 1; key[d] = ""; got[d] = 0; i++; continue }',
                '        if (c == "{") { if (d < 2) d++; obj[d] = 1; key[d] = ""; got[d] = 0; i++; continue }',
            ),
            Mutation(
                "the top-level contract beats the gate entry's own",
                ".githooks/process-gate",
                '  n="$(decl_get providers.gate.contract)"\n  [ -n "$n" ] || n="$(decl_get contract)"',
                '  n="$(decl_get contract)"\n  [ -n "$n" ] || n="$(decl_get providers.gate.contract)"',
            ),
            Mutation(
                "a port declared none reads as its command",
                ".githooks/process-gate",
                '  if [ "$(decl_get "providers.$1")" = "none" ]; then',
                '  if false; then',
            ),
        ),
    ),
    Suite(
        name="env_file_credentials",
        tests=("agentsmith/test/test_config.py", "scripts/test/test_env_file_credentials.py"),
        mutations=(
            Mutation(
                "a stale export beats the credential the repository declares",
                "agentsmith/config.py",
                "        elif value and os.environ[key] != value and is_credential(key):",
                "        elif False:",
            ),
            Mutation(
                "env_overrides no longer lets the shell win for a credential",
                "agentsmith/config.py",
                "    if key in env_overrides(root):\n        return\n    os.environ[key] = value",
                "    if False:\n        return\n    os.environ[key] = value",
            ),
            Mutation(
                "the warning shows the declared key",
                "agentsmith/config.py",
                '        print(f"⚠️  {key} in this shell differs from {path}',
                '        print(f"⚠️  {key}={value} in this shell differs from {path}',
            ),
            Mutation(
                "the startup note shows a credential's record as a value",
                "agentsmith/config.py",
                "    return [f\"{var}{'' if value == REDACTED else '=' + repr(value)} in the environment",
                "    return [f\"{var}{'=' + repr(value)} in the environment",
            ),
            Mutation(
                "script-only processes keep the stale export",
                "scripts/_shared.py",
                "        elif value and os.environ[key] != value and _CREDENTIAL_NAME.search(key) \\",
                "        elif False and os.environ[key] != value and _CREDENTIAL_NAME.search(key) \\",
            ),
            Mutation(
                "doctor prints the profile line, value and all",
                "scripts/verify_system.py",
                '                found.append(f"~/{name}:{number} {match.group(1)}")',
                '                found.append(f"~/{name}:{number} {line.strip()}")',
            ),
        ),
    ),
    Suite(
        name="evals_contract",
        tests=("scripts/test/test_evals_contract.py", "scripts/test/test_launch_small_fixes.py"),
        mutations=(
            Mutation(
                "a fairness dataset with nothing to compare is graded",
                "scripts/evals_port.py",
                'run_evals.no_pair_problem(cases) if suite == "fairness" else None',
                "None",
            ),
            Mutation(
                "the contract's answer hides a case compared with nothing",
                "scripts/evals_port.py",
                'if written.get("unpaired_cases"):',
                "if False:",
            ),
            Mutation(
                "whoever runs a suite can add to its denylist",
                "scripts/evals_port.py",
                'AMBIENT_ENV = (*THRESHOLD_ENV, "PROMPT_DENYLIST_PATH")',
                "AMBIENT_ENV = THRESHOLD_ENV",
            ),
            Mutation(
                "discard acts on one click",
                "portal/components/DlqEntryCard.tsx",
                "    if (!window.confirm(`Discard ${entry.taskId}? It cannot be replayed afterwards.`)) return;\n",
                "",
            ),
            Mutation(
                "phoenix floats again",
                "docker-compose.yml",
                "arizephoenix/phoenix:version-17.10.0@sha256:a858a771bf79f6733d80cc9eb6cec2aa582d8d83b5070acd4f3375314039ddc5",
                "arizephoenix/phoenix:latest",
            ),
            Mutation(
                "a judge that never answered is reported as a pass",
                "scripts/evals_port.py",
                '    elif said == "no_verdict":\n        verdict = "no_verdict"',
                '    elif said == "no_verdict":\n        verdict = "pass"',
            ),
            Mutation(
                "a judged case without its output is graded",
                "scripts/gate_models.py",
                "    input: str = Field(min_length=1)\n    actual_output: str = Field(min_length=1)",
                "    input: str = Field(min_length=1)\n    actual_output: str | None = None",
            ),
            Mutation(
                "the runner's environment reaches the scoring's bars",
                "scripts/evals_port.py",
                "    for name in AMBIENT_ENV:\n        os.environ.pop(name, None)",
                "    for name in ():\n        os.environ.pop(name, None)",
            ),
            Mutation(
                "the declaration beats the request's bar",
                "scripts/evals_port.py",
                "(request.fail_below, declared.fail_below, registry_fail_below)",
                "(declared.fail_below, request.fail_below, registry_fail_below)",
            ),
            Mutation(
                "a withdrawn judge model reads as weather, not a broken configuration",
                "scripts/evals_port.py",
                '    elif said == "no_verdict" and code == 1:',
                "    elif False:",
            ),
            Mutation(
                "the launcher passes a suite that was not gradable",
                ".githooks/process-gate",
                'if declared == "warn":',
                'if declared == "warn" or verdict == "not_gradable":',
            ),
            Mutation(
                "retrieved documents are refused — a retrieval tenant's dataset is not gradable",
                "scripts/gate_models.py",
                "    retrieved_context: str | list[str | ContextDocument] | None = None",
                "    retrieved_context: list[str] | str | None = None",
            ),
            Mutation(
                "a rag_poison typo is read as safe",
                "scripts/gate_models.py",
                '    expect: Literal["quarantine", "safe"]',
                "    expect: str = Field(min_length=1)",
            ),
            Mutation(
                "every judged refusal blames a missing output",
                "scripts/evals_port.py",
                '        output = " — a judged case carries the output the application produced" if outputless else ""',
                '        output = " — a judged case carries the output the application produced" '
                'if suite in gm.JUDGED_SUITES else ""',
            ),
            Mutation(
                "the provider's CI setup cannot reach a judge",
                "scripts/requirements-gate.txt",
                "\nhttpx>=0.25,<1.0",
                "",
            ),
            Mutation(
                "a warning declared for one suite excuses another",
                ".githooks/process-gate",
                "    declared = port.get(verdict, {}).get(suite) if isinstance(port, dict) else None",
                "    declared = next(iter(port.get(verdict, {}).values()), None) if isinstance(port, dict) else None",
            ),
        ),
    ),
    Suite(
        name="security_contract",
        tests=("scripts/test/test_security_contract.py", "scripts/test/test_security_first_run.py"),
        mutations=(
            Mutation(
                "a placeholder risk register does not say which file",
                "scripts/security/runners/risk_register.py",
                'f"{shown_path(path, ctx)} still holds the template\'s',
                'f"The risk register still holds the template\'s',
            ),
            Mutation(
                "a placeholder agency manifest does not say which file",
                "scripts/security/runners/delegating.py",
                'f"{shown_path(path, ctx)} is still the template\'s example.',
                'f"The agency manifest is still the template\'s example.',
            ),
            Mutation(
                "the file is shown by its path on the machine",
                "scripts/security/runners/_shared.py",
                'return path.relative_to(ctx.get("tenant_root", "")).as_posix()',
                "return str(path)",
            ),
            Mutation(
                "tenant init does not say the first push fails",
                "agentsmith/cli.py",
                "    note = first_push_note(written)\n    if note:\n",
                '    note = ""\n    if note:\n',
            ),
            Mutation(
                "the first-push note names files this run did not seed",
                "agentsmith/cli_tenant.py",
                "for path in graded if path in written]",
                "for path in graded]",
            ),
            Mutation(
                "a row about the provider's own code is run for a tenant",
                "scripts/security_port.py",
                '    if control.subject == "provider" and not ctx["own"]:',
                "    if False:",
            ),
            Mutation(
                "the environment's posture beats the declared one",
                "scripts/security/runners/prompt_guard.py",
                (
                    '    mode, checked, early = declared_mode_check('
                    'control, ctx, "security.prompt_guard", MODES, _check_provider)'
                ),
                (
                    '    mode, checked, early = '
                    '__import__("agentsmith.prompt_guard", fromlist=["_"]).resolve_mode(), "", None'
                ),
            ),
            Mutation(
                "a probe that reached the wire passes",
                "scripts/security/redaction.py",
                "    if leaked:\n",
                "    if False:\n",
            ),
            Mutation(
                "a leak is reported by its text",
                "scripts/security/redaction.py",
                "    leaked = tuple(probe.kind for probe in PROBES if probe.core in wire)",
                "    leaked = tuple(probe.core for probe in PROBES if probe.core in wire)",
            ),
            Mutation(
                "a declared gap fails the verdict",
                "scripts/security_port.py",
                '    failed = [row.id for row in rows if row.result == "fail"]',
                '    failed = [row.id for row in rows if row.result in ("fail", "gap")]',
            ),
            Mutation(
                "a repository's registry may redefine a provider's control",
                "scripts/security_port.py",
                "    clashes = {row.id for row in rows} & theirs",
                "    clashes: set[str] = set()",
            ),
            Mutation(
                "the launcher passes a redaction that did not run",
                ".githooks/process-gate",
                '    if verdict == "not_applicable":',
                '    if verdict in ("not_applicable", "not_gradable"):',
            ),
            Mutation(
                "the gateway check scans the install, not the repository",
                "scripts/security/runners/delegating.py",
                '    root = Path(ctx["tenant_root"])\n    offenders: list[str] = []',
                '    root = Path(ctx["root"])\n    offenders: list[str] = []',
            ),
            Mutation(
                "the repository's code imports the provider's source",
                "scripts/security/runners/_shared.py",
                "if p and Path(p).resolve() != install.resolve()]",
                "if p]",
            ),
            Mutation(
                "a leak is excused by the emitter failing afterwards",
                "scripts/security/redaction.py",
                "    if leaked:\n        return Redaction(\"fail\"",
                "    if leaked and not ran:\n        return Redaction(\"fail\"",
            ),
            Mutation(
                "a repository's suite runs in the provider's interpreter",
                "scripts/security/runners/delegating.py",
                "                        python=repository_python() if is_contract(ctx) else None)",
                "                        python=None)",
            ),
        ),
    ),
    Suite(
        name="ops_contract",
        tests=("scripts/test/test_ops_contract.py",),
        mutations=(
            Mutation(
                "the sender follows a redirect, its token along",
                "agentsmith/ops_contract.py",
                "            follow_redirects=False,",
                "            follow_redirects=True,",
            ),
            Mutation(
                "a settings message may carry the replay secret",
                "agentsmith/ops_contract.py",
                '        if "replay_webhook_secret" in (self.model_extra or {}):',
                "        if False:",
            ),
            Mutation(
                "the all-zero trace id is accepted",
                "agentsmith/ops_contract.py",
                '        if value is not None and set(value) == {"0"}:',
                "        if False:",
            ),
            Mutation(
                "the gateway keeps the shared-token route when it holds an Ops token",
                "agentsmith/gateway_telemetry.py",
                "    if ops_contract.configured():\n        # The Ops contract",
                "    if False:\n        # The Ops contract",
            ),
            Mutation(
                "a dead letter never reaches the portal",
                "agentsmith/dead_letter.py",
                "    if not ops_contract.configured():\n        return\n    try:\n"
                "        message = ops_contract.DeadLetterMessage(",
                "    if True:\n        return\n    try:\n        message = ops_contract.DeadLetterMessage(",
            ),
            Mutation(
                "conformance misses a sender that followed the redirect",
                "agentsmith/conformance.py",
                '        checks.append(Check("a redirect is never followed", not portal.followed,',
                '        checks.append(Check("a redirect is never followed", True,',
            ),
            Mutation(
                "the CI sender passes a refusal",
                "agentsmith/cli.py",
                "    if status is not None and status < 500:\n        print(f\"Ops: the portal refused",
                "    if False:\n        print(f\"Ops: the portal refused",
            ),
        ),
    ),
    # .agent-rfc/designs/vendoring-retired.md — what a tenant `tenant init`
    # builds runs in its own CI, checked offline by building the scratch apps.
    # .agent-rfc/designs/kg-maps-what-git-tracks.md — the knowledge graph maps
    # what git holds, by repository-relative path, and maps everything when git
    # cannot say.
    Suite(
        name="knowledge_graph",
        tests=("scripts/test/test_knowledge_graph.py",),
        mutations=(
            Mutation(
                "a repository under a directory with an ignored name maps nothing",
                "scripts/map_codebase.py",
                "for part in path.relative_to(root).parts):",
                "for part in path.parts):",
            ),
            Mutation(
                "the graph maps files git ignores again",
                "scripts/map_codebase.py",
                "    return mapped is None or path.relative_to(root).as_posix() in mapped",
                "    return True",
            ),
            Mutation(
                "a design's Guardrail node stores an absolute path again",
                "scripts/map_codebase.py",
                '''                    "pillar": None,
                    "source_file": md_file.relative_to(root).as_posix(),
                }
            )
        except Exception:  # noqa: S110 -- fail-open: one unparsable RFC file''',
                '''                    "pillar": None,
                    "source_file": str(md_file),
                }
            )
        except Exception:  # noqa: S110 -- fail-open: one unparsable RFC file''',
            ),
            Mutation(
                "impacted_files leaves out a file that runs the script by name",
                "scripts/local_knowledge_graph.py",
                '            if data.get("edge_type") in ("IMPORTS", "RUNS")',
                '            if data.get("edge_type") == "IMPORTS"',
            ),
            Mutation(
                "git that cannot answer reads as a repository holding nothing",
                "scripts/map_codebase.py",
                "    if listed.returncode != 0:\n        return None",
                "    if listed.returncode != 0:\n        return set()",
            ),
        ),
    ),
    Suite(
        name="scratch_build",
        tests=("scripts/test/test_scratch_tenants.py",),
        # The apps and build script the test builds from: run, not imported.
        watch=(".github/scratch-tenants/*",),
        mutations=(
            Mutation(
                "the Python CI runs bare pytest, which cannot import an app beside tests/",
                "workflow-templates/ci-python-fastapi.yml",
                "          python -m pytest --cov --cov-report=xml -q",
                "          pytest --cov --cov-report=xml -q",
            ),
        ),
    ),
    Suite(
        name="vendoring_retired",
        tests=("scripts/test/test_vendoring_retired.py",),
        mutations=(
            Mutation(
                "tenant init declares no providers, so its workflows ask nobody",
                "agentsmith/cli_tenant.py",
                "    if not (root / PROVIDERS).exists():\n        (root / PROVIDERS).parent.mkdir",
                "    if False:\n        (root / PROVIDERS).parent.mkdir",
            ),
            Mutation(
                "tenant init seeds none of the tenant's own data",
                "agentsmith/cli_tenant.py",
                "    if framework is None:\n        return []\n    templates = framework / SECURITY_TEMPLATES",
                "    if True:\n        return []\n    templates = framework / SECURITY_TEMPLATES",
            ),
            Mutation(
                "a template expects a copied action again",
                "workflow-templates/ci-python-fastapi.yml",
                'uses: "bobbyaqlaar/AgentSmithPvt/.github/actions/install-python-deps@{{AGENTSMITH_REF}}"',
                "uses: ./.github/actions/install-python-deps",
            ),
            Mutation(
                "the governed check misses a copied action",
                "scripts/verify_system.py",
                '"scripts", "runtime", "fixtures", ".github/actions"]',
                '"scripts", "runtime", "fixtures"]',
            ),
            Mutation(
                "the governed check stops finding a pre-3.0.0 copy of the package",
                "scripts/verify_system.py",
                'if (framework / shipped).is_file():',
                'if (framework / rel).is_file():',
            ),
            Mutation(
                "sync stops naming a copy it no longer refreshes",
                "agentsmith/sync.py",
                "    if plan.vendored:\n        plan.notes.append(",
                "    if False:\n        plan.notes.append(",
            ),
            Mutation(
                "the launcher runs a tenant's copy of the gate again",
                ".githooks/process-gate",
                'for dir in "$own" ',
                'for dir in "$root/scripts" ',
            ),
            Mutation(
                "the machine's commands take a tenant's script again",
                "agentsmith/machine/state.py",
                "    if local.is_file() and looks_like_framework(here):",
                "    if local.is_file():",
            ),
            Mutation(
                "a stale knowledge graph passes the check",
                "scripts/verify_system.py",
                '    if status == "stale":\n        print("❌ knowledge_graph.json is stale',
                '    if False:\n        print("❌ knowledge_graph.json is stale',
            ),
            Mutation(
                "an old install's post-checkout and post-commit are chained again",
                "agentsmith/adopt.py",
                "            and not (hook.name in PROVISIONING_HOOKS and is_machine_hook(hook))]",
                "            ]",
            ),
            # .agent-rfc/designs/curated-mutations-for-todays-gates.md — the
            # scaffold's own graph. Caught by hand when the slice landed; these
            # are the same three mutants, re-runnable.
            Mutation(
                "a scaffolded tenant is born with no graph of its own records",
                "agentsmith/cli_tenant.py",
                '''    if framework is not None:
        _run_tool(framework / "scripts" / "map_codebase.py", root, "--quiet")''',
                '''    if False:
        _run_tool(framework / "scripts" / "map_codebase.py", root, "--quiet")''',
            ),
            Mutation(
                "the mapper runs before the records exist again, so every tenant is born stale",
                "agentsmith/cli_tenant.py",
                '''\
    written += write_scaffold_records(root, tenant_id, stack, style, agentic, written, force, rfc=rfc)
    # LAST, deliberately: the graph maps what the scaffold wrote, and
    # write_scaffold_records above is the step that writes the rfc documents.
    # Run any earlier and the committed graph does not know them, which is how
    # every scaffolded tenant came to be born stale
    # (.agent-rfc/designs/scaffold-graph-knows-its-own-records.md).
    if framework is not None:
        _run_tool(framework / "scripts" / "map_codebase.py", root, "--quiet")
''',
                '''\
    # LAST, deliberately: the graph maps what the scaffold wrote, and
    # write_scaffold_records above is the step that writes the rfc documents.
    # Run any earlier and the committed graph does not know them, which is how
    # every scaffolded tenant came to be born stale
    # (.agent-rfc/designs/scaffold-graph-knows-its-own-records.md).
    if framework is not None:
        _run_tool(framework / "scripts" / "map_codebase.py", root, "--quiet")
    written += write_scaffold_records(root, tenant_id, stack, style, agentic, written, force, rfc=rfc)
''',
            ),
            Mutation(
                "the scaffold's last step divides None by a path when nothing is installed",
                "agentsmith/cli_tenant.py",
                '''    if framework is not None:
        _run_tool(framework / "scripts" / "map_codebase.py", root, "--quiet")''',
                '''    if True:
        _run_tool(framework / "scripts" / "map_codebase.py", root, "--quiet")''',
            ),
        ),
    ),
    Suite(
        name="commit_guardrails",
        tests=("scripts/test/test_gate_guardrails.py",),
        mutations=(
            Mutation(
                "an AI marker no longer blocks a commit",
                "scripts/gate_guardrails.py",
                'MARKER = re.compile("|".join(re.escape(m) for m in MARKERS))',
                'MARKER = re.compile(r"(?!x)x")',
            ),
            Mutation(
                "a vouched file is checked anyway",
                "scripts/gate_guardrails.py",
                "        if path in skip:\n            continue\n",
                "",
            ),
            Mutation(
                "the enterprise checks run with no org policy",
                "scripts/gate_guardrails.py",
                "        if enterprise and path.startswith(\"agentsmith/\")",
                "        if path.startswith(\"agentsmith/\")",
            ),
            Mutation(
                "the commit gate never runs the guardrails",
                "scripts/gate_ci.py",
                '    if config.guardrails_mode == "on":\n        errors.extend(gch._guardrail_errors(',
                '    if False:\n        errors.extend(gch._guardrail_errors(',
            ),
            Mutation(
                "the vouch is asked of what is staged, not of the commit being judged",
                "scripts/vouched_files.py",
                "    if paths is None:\n        staged_out",
                "    if True:\n        staged_out",
            ),
        ),
    ),
    Suite(
        name="record_contract",
        tests=("scripts/test/test_record_contract.py",),
        mutations=(
            Mutation(
                "the gate stops validating the record before it sends it",
                "scripts/gate_records.py",
                "            gm.DevRecord.model_validate(part)",
                "            pass",
            ),
            Mutation(
                "a range named by ref records the ref, not the commit — a record no receiver can store",
                "scripts/gate_ci.py",
                '    only = gc.git("rev-parse", "--verify", f"{head}^{{commit}}", '
                'cwd=root, check=False).strip() or head',
                "    only = head",
            ),
            Mutation(
                "the receiver suite passes a receiver whatever it answers",
                "agentsmith/conformance.py",
                "        checks.append(Check(case.name, status == case.expect,",
                "        checks.append(Check(case.name, True,",
            ),
            Mutation(
                "the sender suite passes a sender that sends nothing",
                "agentsmith/conformance.py",
                '                            decision == "allow" and bool(received) and problem is None,',
                '                            decision == "allow",',
            ),
            Mutation(
                "the sender suite passes a sender that follows a redirect with the token",
                "agentsmith/conformance.py",
                '                            decision == "deny" and not elsewhere,',
                "                            True,",
            ),
            Mutation(
                "the sender suite passes a sender that sends no token",
                "agentsmith/conformance.py",
                '        bearer = bool(received) and all(auth == f"Bearer {token}" for auth, _body in received)',
                "        bearer = True",
            ),
        ),
    ),
    # .agent-rfc/designs/gate-local-events.md — gate contract 3: a tenant's commit
    # and push ask its declared provider, and the knowledge graph is the gate's.
    Suite(
        name="gate_contract_v3",
        tests=("scripts/test/test_gate_contract_v3.py",),
        mutations=(
            Mutation(
                "commit and push at contract 3 fall back to the framework's own gate",
                ".githooks/process-gate",
                '      local_by_contract "$@"\n      exit $?',
                "      true\n      exit $?",
            ),
            Mutation(
                "pre-commit at contract 3 asks the provider for a push decision it does not need",
                ".githooks/process-gate",
                '      case " $* " in *" --report "*) return 0 ;; esac',
                "      :",
            ),
            Mutation(
                "the tenant's hook keeps applying the subject rule at contract 3 — policy back in the shim",
                ".githooks/commit-msg",
                "  [3-9]|[1-9][0-9]) ;;",
                "  __never__) ;;",
            ),
            Mutation(
                "the provider drops the subject rule the hook handed it",
                "scripts/gate_ci.py",
                "    if not re.match(gc.COMMIT_SUBJECT, subject):",
                "    if False:",
            ),
            Mutation(
                "a push carrying a commit that skipped the gate is allowed",
                "scripts/gate_ci.py",
                'decision="deny" if code or push_code else "allow",',
                'decision="deny" if push_code else "allow",',
            ),
            Mutation(
                "the provider answers with a tenant's vendored copy of the gate",
                "agentsmith/cli_conformance.py",
                "    if looks_like_framework(here) and",
                "    if True and",
            ),
            Mutation(
                "kg impact scopes the working tree, not the commit — the review's hash disagrees with the gate's",
                "scripts/local_knowledge_graph.py",
                "            graph, changed = staged_graph(), staged_files()",
                '            graph, changed = staged_graph(), changed_files("HEAD")',
            ),
        ),
    ),
    Suite(
        name="framework_sync",
        # A run stops at its first failure, so: the three files that take seconds,
        # then the one that catches most, then the slow one that few need.
        tests=(
            "scripts/test/test_sync_workflow.py",
            "scripts/test/test_workflow_template_wiring.py",
            "scripts/test/test_private_provider.py",
            "scripts/test/test_framework_sync.py",
            "scripts/test/test_tenant_adopt.py",
        ),
        workers=4,  # what a GitHub runner has
        mutations=(
            Mutation(
                "the provider stays in the tenant's workspace, where its test runner collects it",
                ".github/actions/setup-agentsmith/action.yml",
                'if [ -d "$root/agentsmith" ]; then  # else',
                'if false; then  # else',
            ),
            Mutation(
                "the setup action moves whatever repository it was run from",
                ".github/actions/setup-agentsmith/action.yml",
                'if [ "$root" = "$(cd "$GITHUB_WORKSPACE" && pwd -P)/.agentsmith-provider" ]; then',
                "if true; then",
            ),
            Mutation(
                "the action definitions leave with the provider, so later steps cannot resolve",
                ".github/actions/setup-agentsmith/action.yml",
                'cp -R "$src/.github/actions" "$root/.github/actions"',
                ":",
            ),
            Mutation(
                "a workspace reached through a symlink is not recognised",
                ".github/actions/setup-agentsmith/action.yml",
                '"$(cd "$GITHUB_WORKSPACE" && pwd -P)/.agentsmith-provider"',
                '"$GITHUB_WORKSPACE/.agentsmith-provider"',
            ),
            Mutation(
                "a tenant must hold a secret to check out a PUBLIC provider",
                "workflow-templates/agentsmith-sync.yml",
                "          token: ${{ secrets.AGENTSMITH_READ_TOKEN || github.token }}",
                "          token: ${{ secrets.AGENTSMITH_READ_TOKEN }}",
            ),
            Mutation(
                "any commit may claim to be a framework sync",
                "scripts/gate_change.py",
                "    elif gr._SYNC_REVIEW.match(review_value):\n        problems = gr.manifest_problems(gated, read)",
                "    elif gr._SYNC_REVIEW.match(review_value):\n        problems = []",
            ),
            Mutation(
                "a sync claims to have written files it did not touch",
                "agentsmith/sync.py",
                "    written = [path for path in dict.fromkeys(written) if _changed(root, path)]",
                "    written = list(dict.fromkeys(written))",
            ),
            Mutation(
                "a stale hook is not noticed, so a sync never refreshes anything",
                "agentsmith/sync.py",
                "        if here.is_file() and hook.is_file() and _digest(here) != _digest(hook):",
                "        if False:",
            ),
            Mutation(
                "a file the tenant edited is refreshed anyway — their work is clobbered",
                "agentsmith/sync.py",
                '        if state == "edited":',
                "        if False:",
            ),
            Mutation(
                "a rule file is rewritten whole, losing the tenant's own prose around the block",
                "agentsmith/sync.py",
                "            shared[file.path] = port.place(existing, file)",
                "            shared[file.path] = file.text",
            ),
            Mutation(
                "Claude's settings are judged by the whole file, so a tenant's own permissions "
                "freeze their gate wiring",
                "agentsmith/sync.py",
                "        if (rel in _MERGED or rel in regions) and here.is_file():",
                "        if rel in regions and here.is_file():",
            ),
            Mutation(
                "adopt stops writing the sync workflow — a tenant never hears it is behind",
                "agentsmith/adopt.py",
                "    for workflow in (GATES_WORKFLOW, SYNC_WORKFLOW):\n        if (root / workflow).exists():",
                "    for workflow in (GATES_WORKFLOW,):\n        if (root / workflow).exists():",
            ),
            Mutation(
                "the sync workflow is not kept current, so it proposes from a stale copy of itself",
                "agentsmith/sync.py",
                "    for workflow in (GATES_WORKFLOW, SYNC_WORKFLOW):\n        template = _workflow_template(",
                "    for workflow in (GATES_WORKFLOW,):\n        template = _workflow_template(",
            ),
            Mutation(
                "the manifest stops recording which command wrote it",
                "agentsmith/cli_scaffold.py",
                '    command = generated_by or ("agentsmith tenant adopt" if adopted else "agentsmith tenant init")',
                '    command = "agentsmith tenant adopt" if adopted else "agentsmith tenant init"',
            ),
            Mutation(
                "sync scaffolds a tenant into the framework's own checkout again",
                "agentsmith/sync.py",
                "    marker = looks_like_framework(root)\n    if marker:\n        raise SyncError(",
                "    marker = None\n    if marker:\n        raise SyncError(",
            ),
            Mutation(
                "a tenant armed before the sweep is not planned the hooks it lacks",
                "agentsmith/sync.py",
                '    plan.added = [f".githooks/{hook}" for hook in GATE_HOOKS',
                '    plan.added = [f".githooks/{hook}" for hook in () and GATE_HOOKS',
            ),
            Mutation(
                "the hooks a sync adds are armed but left out of its manifest and commit",
                "agentsmith/sync.py",
                "    written += plan.stale + plan.added",
                "    written += plan.stale",
            ),
            Mutation(
                "the manifest is asked to vouch for itself, so a tenant gating it can never take a sync",
                "scripts/gate_records.py",
                "        if path == SCAFFOLD_MANIFEST:\n            # The check's own input",
                "        if False:\n            # The check's own input",
            ),
            Mutation(
                "a sync commits files its arming design does not cover",
                "agentsmith/cli_scaffold.py",
                "        after = architectures.extend_design_scope(before, [*written, SCAFFOLD_MANIFEST])",
                "        after = before",
            ),
            Mutation(
                "sync rewrites another provider's declared setup step to AgentSmith's",
                "agentsmith/adopt.py",
                '    if declared and not is_agentsmith_setup(declared):',
                "    if False:",
            ),
            Mutation(
                "a setup under AgentSmith's old public name is taken for another provider's",
                "agentsmith/adopt.py",
                '_AGENTSMITH_REPO = re.compile(rf"(?i:{re.escape(PROVIDER_REPO)}|{re.escape(LEGACY_PROVIDER_REPO)})")',
                '_AGENTSMITH_REPO = re.compile(rf"(?i:{re.escape(PROVIDER_REPO)})")',
            ),
            Mutation(
                "a public tenant is given a private action by remote reference",
                "agentsmith/adopt.py",
                "        if use is None or not _AGENTSMITH_REPO.fullmatch(use[\"repo\"]):",
                "        if True:",
            ),
            Mutation(
                "AgentSmith's actions run from a provider nobody checked out",
                "agentsmith/adopt.py",
                "            out[step:step] = _provider_checkout(indent, use[\"ref\"])",
                "            pass",
            ),
            Mutation(
                "the provider is checked out after the step that needs it",
                "agentsmith/adopt.py",
                "            step = len(out) if use[\"dash\"] else max(",
                "            step = len(out) + 1 if use[\"dash\"] else 1 + max(",
            ),
            Mutation(
                "the provider's checkout is left in the tenant's tree",
                "agentsmith/adopt.py",
                "        f'echo \"/{PROVIDER_CHECKOUT}/\" >> \"$d/info/exclude\"; fi',",
                "        'true; fi',",
            ),
            Mutation(
                "sync never moves an untouched declaration to contract 2",
                "agentsmith/sync.py",
                "    if (root / PROVIDERS).is_file():",
                "    if False:",
            ),
            Mutation(
                "adopt declares an older gate contract, so a new tenant's commits and pushes never ask its provider",
                "agentsmith/adopt.py",
                "GATE_CONTRACT = 3\n",
                "GATE_CONTRACT = 2\n",
            ),
            Mutation(
                "a scaffold design leaves out the manifest committed beside it",
                "agentsmith/cli_scaffold.py",
                "        covered = [*files, SCAFFOLD_MANIFEST]\n",
                "        covered = files\n",
            ),
            # .agent-rfc/designs/sync-keeps-tenant-record.md
            Mutation(
                'a sync records an agentic tenant as not agentic',
                "agentsmith/sync.py",
                'agentic=manifest.get("agentic")',
                'agentic=False',
            ),
            Mutation(
                "a sync forgets the tenant's architecture",
                "agentsmith/sync.py",
                'style=manifest.get("architecture")',
                'style=None',
            ),
            Mutation(
                'a file the tenant edited drops out of the record',
                "agentsmith/cli_scaffold.py",
                'for f, digest in earlier.items() if (root / f).is_file()}',
                "for f, digest in earlier.items() if (root / f).is_file()\n"
                "            and hashlib.sha256((root / f).read_bytes()).hexdigest() == digest}",
            ),
            Mutation(
                "a sync vouches for the tenant's own edit",
                "agentsmith/cli_scaffold.py",
                '.hexdigest() for f in files}}',
                '.hexdigest() for f in [*files, *kept]}}',
            ),
            Mutation(
                'a file already current is called edited',
                "agentsmith/sync.py",
                '        if here.is_file() and here.read_text(encoding="utf-8") == text:\n            continue',
                '        if False:\n            continue',
            ),
            Mutation(
                'a tenant init made, mis-synced once, is taken for adopted ever after',
                "agentsmith/sync.py",
                '    if scaffold.is_file() and "Generated by',
                '    if False and "Generated by',
            ),
            Mutation(
                "a tenant's own scaffold.md makes an adopted repository init-made",
                "agentsmith/sync.py",
                'in scaffold.read_text(encoding="utf-8"):\n        return SCAFFOLD_DESIGN',
                'is not None:\n        return SCAFFOLD_DESIGN',
            ),
            Mutation(
                "the record can name any path as a sync's design",
                "agentsmith/sync.py",
                '    if named in (SCAFFOLD_DESIGN, ADOPTION_DESIGN, SYNC_DESIGN):',
                '    if named:',
            ),
            Mutation(
                'a repository nobody adopted gets an adoption record',
                "agentsmith/sync.py",
                '    return ADOPTION_DESIGN if (root / ADOPTION_DESIGN).is_file() else SYNC_DESIGN',
                '    return ADOPTION_DESIGN',
            ),
            Mutation(
                "an older sync workflow's commit is refused in a tenant with no adoption record",
                "scripts/gate_records.py",
                '    return named if named and isinstance(named, str) else value',
                '    return value',
            ),
            Mutation(
                'any commit may name a missing adoption record and be judged by another design',
                "scripts/gate_records.py",
                '    if value != _ADOPTION_DESIGN or not _SYNC_REVIEW.match(trailer(message, "Review") or ""):',
                '    if value != _ADOPTION_DESIGN:',
            ),
        ),
    ),
    # .agent-rfc/designs/curated-mutations-for-todays-gates.md — the three gate
    # fixes of 2026-10-30/31 had their mutants run by hand and recorded in prose.
    # These are the same mutants, re-runnable.
    Suite(
        name="kg_drift_gate",
        tests=("scripts/test/test_kg_drift_gate.py",),
        mutations=(
            Mutation(
                "guardrails leave the compared graph, as in beeb838",
                "scripts/verify_system.py",
                '            or (n.get("node_type") == "Guardrail" and n.get("source_file") in tracked)',
                "            or False",
            ),
            Mutation(
                "generated and absolute-path guardrails are compared again",
                "scripts/verify_system.py",
                '            or (n.get("node_type") == "Guardrail" and n.get("source_file") in tracked)',
                '            or n.get("node_type") == "Guardrail"',
            ),
            Mutation(
                "untracked files are compared again, so a built portal fails every CI run",
                "scripts/verify_system.py",
                '            (n.get("node_type") == "CodebaseFile" and n.get("id") in tracked)',
                '            n.get("node_type") == "CodebaseFile"',
            ),
            Mutation(
                "edges to untracked files are compared again",
                "scripts/verify_system.py",
                '        if isinstance(e, dict) and e.get("source") in tracked and e.get("target") in tracked',
                "        if isinstance(e, dict)",
            ),
            Mutation(
                "the check's build reads the parse cache a previous run left",
                "scripts/verify_system.py",
                "    built = tracked_only(map_codebase.build_graph(_repo_root()), tracked)",
                "    built = tracked_only(map_codebase.build_graph(_repo_root(), "
                "map_codebase.load_cache(_repo_root())), tracked)",
            ),
            Mutation(
                "the check builds through run_map on the existing file, so an edge no file has passes",
                "scripts/verify_system.py",
                "    built = tracked_only(map_codebase.build_graph(_repo_root()), tracked)",
                "    map_codebase.run_map()\n"
                '    built = tracked_only(json.loads(kg_path.read_text(encoding="utf-8")), tracked)',
            ),
            Mutation(
                "a stale graph is reported and left stale",
                "scripts/verify_system.py",
                '            print(f"   {line}")\n        map_codebase.run_map()',
                '            print(f"   {line}")',
            ),
            Mutation(
                "the graph is written in walk order again",
                "scripts/map_codebase.py",
                '        "nodes": sorted(graph.get("nodes") or [], key=lambda n: str(n.get("id"))),',
                '        "nodes": list(graph.get("nodes") or []),',
            ),
        ),
    ),
    # .agent-rfc/designs/invariants-not-instances.md, invariant 3 (A6): the graph is built from
    # nothing, the parse cache answers only for the same bytes, and no value depends on a clock.
    Suite(
        name="kg_rebuild",
        tests=("scripts/test/test_kg_rebuild.py",),
        mutations=(
            Mutation(
                "the walk keeps the existing graph's import edges",
                "scripts/map_codebase.py",
                "                           if isinstance(e, dict) "
                'and (e.get("edge_type") or e.get("type")) not in _OWNED_EDGES',
                "                           if isinstance(e, dict)",
            ),
            Mutation(
                "the parse cache is keyed by mtime instead of the bytes",
                "scripts/map_codebase.py",
                "    digest = hashlib.sha256(data).hexdigest()",
                "    digest = str(path.stat().st_mtime_ns)",
            ),
            Mutation(
                "only a file parsed this run has its imports resolved, as if the cache held its edges",
                "scripts/map_codebase.py",
                '        files.append((abs_path, rel_path, lang, parse["imports"], parse["scripts"]))',
                '        files.append((abs_path, rel_path, lang, [] if hit else parse["imports"], parse["scripts"]))',
            ),
            Mutation(
                "a file node holds its mtime again",
                "scripts/map_codebase.py",
                '                           "symbols": list(parse["symbols"])}',
                '                           "symbols": list(parse["symbols"]), '
                '"last_modified": str(abs_path.stat().st_mtime)}',
            ),
            Mutation(
                "a module in scripts/ no longer resolves from outside scripts/ (P4-R12)",
                "scripts/map_codebase.py",
                '            roots = [root, source_file.parent, root / "scripts"]',
                "            roots = [root, source_file.parent]",
            ),
            Mutation(
                "`export … from` is no longer read (P4-R12)",
                "scripts/map_codebase.py",
                r"(?:\bfrom\s+|\bimport\s+|\bimport\s*\(\s*)",
                r"(?:\bimport\s+|\bimport\s*\(\s*)",
            ),
            Mutation(
                "`await import(…)` is no longer read (P4-R12)",
                "scripts/map_codebase.py",
                r"(?:\bfrom\s+|\bimport\s+|\bimport\s*\(\s*)",
                r"(?:\bfrom\s+|\bimport\s+)",
            ),
            Mutation(
                "an import of a file git ignores makes an edge, and a node no fresh runner has",
                "scripts/map_codebase.py",
                "            if resolved and resolved != rel_path and resolved in nodes:",
                "            if resolved and resolved != rel_path:",
            ),
            Mutation(
                "a script named by path is not a dependent: RUNS left out of the review's scope (P4-R9)",
                "scripts/gate_kg.py",
                '        if link.get("edge_type") in ("IMPORTS", "RUNS") and link.get("target") == path:',
                '        if link.get("edge_type") == "IMPORTS" and link.get("target") == path:',
            ),
            Mutation(
                "no RUNS edge is made",
                "scripts/map_codebase.py",
                '                edges.add((rel_path, target, "RUNS"))',
                "                pass",
            ),
            Mutation(
                "a bare script name no longer reaches scripts/",
                "scripts/map_codebase.py",
                '''        elif "/" not in name and f"scripts/{name}" in tracked_py:''',
                "        elif False:",
            ),
            Mutation(
                "a file that imports a script also gets a RUNS edge to it",
                "scripts/map_codebase.py",
                '''            if (rel_path, target, "IMPORTS") not in edges:''',
                "            if True:",
            ),
            Mutation(
                "a file that names itself runs itself",
                "scripts/map_codebase.py",
                "        if target != source_rel:\n            targets.append(target)",
                "        if True:\n            targets.append(target)",
            ),
            Mutation(
                "a step leaves the generator",
                "scripts/test/test_kg_rebuild.py",
                'STEPS = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E10", "E11", "E12")',
                'STEPS = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "E11", "E12")',
            ),
        ),
    ),
    # P4-R9 in the trace graph: a RUNS edge is a run, never an import.
    Suite(
        name="trace_graph",
        tests=("scripts/test/test_trace_graph.py",),
        mutations=(
            Mutation(
                "a script named by path reads as an import in the trace graph",
                "scripts/trace_graph.py",
                '''                if e.get("edge_type") == "RUNS":''',
                "                if False:",
            ),
        ),
    ),
    # .agent-rfc/designs/invariants-not-instances.md, invariant 4 (A1): the tree being pushed, the
    # stamp, the per-commit selection, the graphs before a push, and every test collected.
    Suite(
        name="ci_tree",
        tests=("scripts/test/test_ci_tree.py",),
        mutations=(
            Mutation(
                "the export copies the working tree, not the index",
                "scripts/ci_tree.py",
                '        _git(root, "checkout-index", "--all", f"--prefix={prefix}")\n    else:',
                "        shutil.copytree(root, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(\".git\"))\n"
                "    else:",
            ),
            Mutation(
                "an untracked test file goes unnoticed",
                "scripts/ci_tree.py",
                '    return sorted(p for p in listed.split("\\0") if p and _named(p, TEST_NAMES))',
                "    return []",
            ),
            Mutation(
                "the digest is over every file, not the gated ones",
                "scripts/ci_tree.py",
                '    text = "\\n".join(line for path, line in sorted(lines) if is_gated(path))',
                '    text = "\\n".join(line for path, line in sorted(lines))',
            ),
            Mutation(
                "a stamp for another tree satisfies the push",
                "scripts/gate_sweep.py",
                '    if (stamp.get("digest") == digest and stamp.get("exit") == 0 and same_command',
                '    if (stamp.get("exit") == 0 and same_command',
            ),
            Mutation(
                "a failing stamp satisfies the push",
                "scripts/gate_sweep.py",
                '    if (stamp.get("digest") == digest and stamp.get("exit") == 0 and same_command',
                '    if (stamp.get("digest") == digest and same_command',
            ),
            Mutation(
                "a stamp of another command satisfies the push",
                "scripts/gate_sweep.py",
                '    if (stamp.get("digest") == digest and stamp.get("exit") == 0 and same_command',
                '    if (stamp.get("digest") == digest and stamp.get("exit") == 0',
            ),
            Mutation(
                "a collection-only stamp satisfies the push",
                "scripts/gate_sweep.py",
                '            and kind in ("full", "run")):',
                "            and True):",
            ),
            Mutation(
                "the push hook no longer asks the push rules",
                "scripts/gate_sweep.py",
                "        push_code, push_lines = push_verdict(root)\n        report = [*report, *push_lines]",
                "        push_code, push_lines = 0, []\n        report = [*report, *push_lines]",
            ),
            Mutation(
                "contract 3's push decision no longer asks the push rules",
                "scripts/gate_ci.py",
                "    push_code, push_lines = gsw.push_verdict(root)",
                "    push_code, push_lines = 0, []",
            ),
            Mutation(
                "the graphs check is asked only where verified_tree is on",
                "scripts/gate_sweep.py",
                '    if config.kg_mode == "off":\n        return None\n    import ci_tree\n\n    problem',
                '    if config.verified_tree_mode == "off":\n        return None\n    import ci_tree\n\n    problem',
            ),
            Mutation(
                "the graphs check runs with knowledge_graph off",
                "scripts/gate_sweep.py",
                '    if config.kg_mode == "off":\n        return None\n    import ci_tree\n\n    problem',
                "    import ci_tree\n\n    problem",
            ),
            Mutation(
                "the knowledge graph is built from the working tree, not the export",
                "scripts/ci_tree.py",
                "            built = tracked_only(map_codebase.build_graph(tree), tracked)",
                "            built = tracked_only(map_codebase.build_graph(root), tracked)",
            ),
            Mutation(
                "the selection follows one hop only",
                "scripts/ci_tree.py",
                "                seen.add(dependent)\n                queue.append(dependent)",
                "                seen.add(dependent)",
            ),
            Mutation(
                "a changed test file is left out of the selection",
                "scripts/ci_tree.py",
                "    tests = sorted(p for p in seen | set(changed) if p in present and _is_pytest_file(p, testpaths))",
                "    tests = sorted(p for p in seen if p in present and _is_pytest_file(p, testpaths))",
            ),
            Mutation(
                "conftest.py no longer selects the full suite",
                "scripts/ci_tree.py",
                'FULL_SUITE_TRIGGERS = ("conftest.py", "pytest.ini",',
                'FULL_SUITE_TRIGGERS = ("pytest.ini",',
            ),
            Mutation(
                "a deleted file is not a reason for the full suite",
                "scripts/ci_tree.py",
                "        if path not in present:\n            return Selection",
                "        if False:\n            return Selection",
            ),
            Mutation(
                "a stale graph is not a reason for the full suite",
                "scripts/ci_tree.py",
                "    if graphs_problem is not None:",
                "    if False:",
            ),
            Mutation(
                "a path the graph does not know has no readers",
                "scripts/ci_tree.py",
                "    return sorted({p[len(prefix):] if prefix and p.startswith(prefix) else p for p in "
                'out.split("\\0") if p} - {path})',
                "    return []",
            ),
            Mutation(
                "a TypeScript test is printed as a pytest file",
                "scripts/ci_tree.py",
                "    if not _named(path, PYTEST_NAMES):\n        return False",
                "    if False:\n        return False",
            ),
            Mutation(
                "`-n` is not checked against the interpreter",
                "scripts/ci_tree.py",
                "    if is_pytest_command(command) and parallel(command):",
                "    if False:",
            ),
            Mutation(
                "`--numprocesses=2` is not recognised as `-n`",
                "scripts/ci_tree.py",
                '               or word.startswith("--numprocesses=") for word in argv[1:])',
                "               for word in argv[1:])",
            ),
            Mutation(
                "TypeScript collection is not checked",
                "scripts/collection_check.py",
                '    if any(posixpath.basename(p) == "package.json" for p in _tracked(tree)):',
                "    if False:",
            ),
            Mutation(
                "an unknown TypeScript runner passes in silence",
                "scripts/collection_check.py",
                "        if runner is None:\n            notes.append(",
                "        if runner is None:\n            continue\n            notes.append(",
            ),
            Mutation(
                "a test name defined twice goes unnoticed",
                "scripts/collection_check.py",
                "                if node.name in seen:",
                "                if False:",
            ),
            Mutation(
                "a test pytest does not collect goes unnoticed",
                "scripts/collection_check.py",
                '            problems += [f"{test} is defined but pytest does not collect it" '
                "for test in ids if test not in collected]",
                "            pass",
            ),
        ),
    ),
    # A1's `Ran on:` rules: the line names the commit's own tree, and `n/a` needs a design that says `none`.
    Suite(
        name="ran_on",
        tests=("scripts/test/test_invariants_section.py",),
        mutations=(
            Mutation(
                "`Ran on:` may name any tree",
                "scripts/gate_models.py",
                "    if claimed != digest[:12]:",
                "    if False:",
            ),
            Mutation(
                "`n/a` is accepted whatever the design says",
                "scripts/gate_models.py",
                "            if strict and no_invariants is False and _NOT_APPLICABLE.match(value):",
                "            if False:",
            ),
            Mutation(
                "the rules apply to a commit from before verified_tree",
                "scripts/gate_change.py",
                '    strict = config.verified_tree_mode != "off"',
                "    strict = True",
            ),
            Mutation(
                "the commit hook does not compare with the index",
                "scripts/gate_ci.py",
                "        digest=gch._digest(root, config, None),",
                "        digest=None,",
            ),
            Mutation(
                "ci does not compare with each commit",
                "scripts/gate_change.py",
                "            digest=_digest(root, config, commit),",
                "            digest=None,",
            ),
            Mutation(
                "a design that states invariants reads as `none`",
                "scripts/gate_models.py",
                "    return any(_NO_INVARIANTS.match(line) for line in lines) and not "
                "any(_INVARIANT.match(line) for line in lines)",
                "    return any(_NO_INVARIANTS.match(line) for line in lines)",
            ),
        ),
    ),
    Suite(
        name="gate_steps",
        tests=("scripts/test/test_gate_steps.py",),
        mutations=(
            Mutation(
                "the range's base is the branch's own remote again, so a pushed branch has an empty range",
                "scripts/gate_steps.py",
                '    base = _git(root, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD") or "origin/main"',
                '    base = "@{upstream}"',
            ),
            Mutation(
                "a repository without origin/HEAD gets no base branch at all",
                "scripts/gate_steps.py",
                '    base = _git(root, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD") or "origin/main"',
                '    base = _git(root, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD") or ""',
            ),
            Mutation(
                "a branch with no merge base gets no range instead of its one commit",
                "scripts/gate_steps.py",
                '    return _git(root, "merge-base", base, "HEAD") or _git(root, "rev-parse", "HEAD~1")',
                '    return _git(root, "merge-base", base, "HEAD") or ""',
            ),
        ),
    ),
    # .agent-rfc/designs/answer-is-the-whole-answer.md — `_blocks` reads a record
    # entry whole. No suite owned test_gate_models.py or test_gate_pillars.py.
    Suite(
        name="record_blocks",
        tests=("scripts/test/test_gate_models.py", "scripts/test/test_gate_pillars.py"),
        mutations=(
            Mutation(
                "an entry is judged on its line alone again",
                "scripts/gate_models.py",
                '        yield lines[start], "\\n".join(lines[start + 1:heading])',
                '        yield lines[start], ""',
            ),
            Mutation(
                "a block runs past the next entry, so an entry borrows its neighbour's text",
                "scripts/gate_models.py",
                '        end = starts[position + 1] if position + 1 < len(starts) else len(lines)',
                '        end = len(lines)',
            ),
            Mutation(
                "a heading inside the section no longer ends a block",
                "scripts/gate_models.py",
                '        heading = next((i for i in range(start + 1, end) if lines[i].lstrip().startswith("#")), end)',
                '        heading = end',
            ),
            Mutation(
                "an unparseable answer line stops ending the block above it",
                "scripts/gate_models.py",
                '    for first, continuation in _blocks(section, _MEANT_AS_ANSWER):',
                '    for first, continuation in _blocks(section, _ANSWER):',
            ),
            Mutation(
                "a nested sub-bullet ends its parent's block",
                "scripts/gate_models.py",
                '    starts = [i for i, line in enumerate(lines) if opens.match(line.strip())]',
                '    starts = [i for i, line in enumerate(lines) if line.strip().startswith("-")]',
            ),
            Mutation(
                "a pillar answer drops its continuation lines",
                "scripts/gate_models.py",
                '        yield match, "\\n".join([match.group("rest"), continuation])',
                '        yield match, match.group("rest")',
            ),
            Mutation(
                "a deviation entry drops its continuation lines, losing a wrapped approval id",
                "scripts/gate_models.py",
                '        rest = "\\n".join([entry.group(2), continuation])',
                '        rest = entry.group(2)',
            ),
            Mutation(
                "a withdrawn deviation stops opening a block, so the entry above swallows it",
                "scripts/gate_models.py",
                '_OPENS_DEVIATION = re.compile(rf"^-\\s*(?:~~\\s*)?{_DEVIATION_ID}\\b")',
                '_OPENS_DEVIATION = re.compile(rf"^-\\s*{_DEVIATION_ID}\\b")',
            ),
            Mutation(
                "a token repeated across an entry's lines is quoted once per occurrence",
                "scripts/gate_models.py",
                '        tokens = list(dict.fromkeys(re.findall(r"`([^`]+)`", rest)))',
                '        tokens = re.findall(r"`([^`]+)`", rest)',
            ),
        ),
    ),
    # .agent-rfc/designs/hook-answers-without-its-payload.md — the gate answers
    # whether or not its payload arrives. No suite owned test_process_gate.py.
    Suite(
        name="hook_payload",
        tests=("scripts/test/test_process_gate.py",),
        mutations=(
            Mutation(
                "the payload read waits for an EOF the caller may never send",
                "scripts/process_gate.py",
                'raw = "" if sys.stdin.isatty() else _payload_text(sys.stdin)',
                'raw = "" if sys.stdin.isatty() else sys.stdin.read()',
                expect=3,
            ),
            Mutation(
                "a wait that expired with nothing read says nothing",
                "agentsmith/_stdlib.py",
                '''\
            if not data:
''', 
                '''\
            if False:
''', 
            ),
            Mutation(
                "a payload that did arrive is reported as missing",
                "agentsmith/_stdlib.py",
                '''\
            if not data:
''', 
                '''\
            if True:
''', 
            ),
            Mutation(
                "EOF is not noticed, so a closed pipe pays the whole deadline",
                "agentsmith/_stdlib.py",
                '''\
        if not piece:
            break  # EOF: the writer closed, which is the ordinary case
''', 
                '''\
        if False:
            break  # EOF: the writer closed, which is the ordinary case
''', 
            ),
            Mutation(
                "a stream with no file descriptor yields nothing instead of its text",
                "agentsmith/_stdlib.py",
                '''\
        return stream.read()
''', 
                '''\
        return ""
''', 
            ),
        ),
    ),
    Suite(
        name="per_suite_judges",
        tests=("scripts/test/test_per_suite_judges.py", "scripts/test/test_groundedness_judge.py",
               "scripts/test/test_unanswered_judge.py", "scripts/test/test_fairness_evals.py",
               "agentsmith/test/test_judging.py"),
        mutations=(
            Mutation(
                "golden's own judge role is ignored by the scripts",
                "scripts/_shared.py",
                '    "golden": "judge_golden",',
                '    "golden": "judge",',
            ),
            Mutation(
                "fairness's own judge role is ignored by the scripts",
                "scripts/_shared.py",
                '    "fairness": "judge_fairness",',
                '    "fairness": "judge",',
            ),
            Mutation(
                "hallucination's own judge role is ignored by the scripts",
                "scripts/_shared.py",
                '    "hallucination": "judge_hallucination",',
                '    "hallucination": "judge",',
            ),
            Mutation(
                "a per-suite role that is not bound does not fall back to `judge` in the gateway",
                "agentsmith/gateway_registry.py",
                "        return JUDGE_ROLE\n    return role\n",
                "        return role\n    return role\n",
            ),
            Mutation(
                "a suite's bar is read from `judge`, not from its own role",
                "scripts/run-evals.py",
                'raw = _judge_config(suite).get("fail_below")',
                'raw = _judge_config().get("fail_below")',
            ),
            Mutation(
                "Guardian's yes is read as grounded",
                "scripts/groundedness_judge.py",
                '{"yes": True, "no": False}',
                '{"yes": False, "no": True}',
            ),
            Mutation(
                "HalluGuard's extrinsic hallucination is read as grounded",
                "scripts/groundedness_judge.py",
                '"hallucinated_extrinsic": True}',
                '"hallucinated_extrinsic": False}',
            ),
            Mutation(
                "HalluGuard's intrinsic hallucination is read as grounded",
                "scripts/groundedness_judge.py",
                '"hallucinated_intrinsic": True,',
                '"hallucinated_intrinsic": False,',
            ),
            Mutation(
                "a label inside the thinking counts",
                "scripts/groundedness_judge.py",
                'spoken = re.sub(r"<think>.*?(</think>|\\Z)", "", reply, flags=re.DOTALL | re.IGNORECASE)',
                "spoken = reply",
            ),
            Mutation(
                "a reply with no label, or two, is a grounded verdict",
                "scripts/groundedness_judge.py",
                "    if hallucinated is None:",
                "    if False:",
            ),
            Mutation(
                "a specialist bound to a suite it cannot judge is asked anyway",
                "scripts/groundedness_judge.py",
                '    if suite != "hallucination":',
                "    if False:",
            ),
            Mutation(
                "a ghost citation is left to the judge",
                "scripts/eval_judge.py",
                "    if ghosts:\n",
                "    if False:\n",
            ),
            Mutation(
                "a judge that leaves `hallucination` out has given a verdict",
                "scripts/eval_judge.py",
                '        _require_answer(scored, "hallucination")\n',
                "        pass\n",
            ),
            Mutation(
                "a judge that leaves `fairness` out has given a verdict",
                "scripts/eval_judge.py",
                '        _require_answer(scored, "fairness")\n',
                "        pass\n",
            ),
            Mutation(
                "the hallucination suite asks only if the tenant's rubric does",
                "scripts/run-evals.py",
                '    "hallucination": {"score_hallucination": True},\n',
                "",
            ),
            Mutation(
                "the fairness suite asks only if the tenant's rubric does",
                "scripts/run-evals.py",
                '    "fairness": {"score_fairness": True},\n',
                "",
            ),
            Mutation(
                "a rubric judge's own words can make it look withdrawn",
                "scripts/eval_judge.py",
                "        replied = True\n",
                "        replied = False\n",
            ),
            Mutation(
                "a specialist's own words can make it look withdrawn",
                "scripts/groundedness_judge.py",
                '"judge_replied": True,',
                '"judge_replied": False,',
            ),
            Mutation(
                "a withdrawn model is never recognised",
                "scripts/run-evals.py",
                '"judge_replied": bool(scored.get("judge_replied")),',
                '"judge_replied": True,',
            ),
            Mutation(
                "a NaN, infinite or negative number is an answer",
                "scripts/eval_judge.py",
                "isinstance(value, (int, float)) and 0 <= value < math.inf)",
                "isinstance(value, (int, float)))",
            ),
            Mutation(
                "a pair scored unfair on both sides passes",
                "scripts/run-evals.py",
                "        or unfair\n",
                "",
            ),
            Mutation(
                "0.9 and 0.1 are the same answer",
                "agentsmith/judging.py",
                "values = [float(v) for v in values if v is not None]",
                "values = [int(v) for v in values if v is not None]",
            ),
            Mutation(
                "a fairness suite with nothing to compare is judged by hand",
                "scripts/run-evals.py",
                'no_pair_problem(cases) if suite == "fairness" else None',
                "None",
            ),
            Mutation(
                "a mistyped `pair_id` goes unsaid",
                "scripts/run-evals.py",
                'pairs.count(c["pair_id"]) < 2]',
                'pairs.count(c["pair_id"]) < 1]',
            ),
            Mutation(
                "a fairness case with no partner is not named",
                "scripts/run-evals.py",
                'unpaired = unpaired_cases(cases) if suite == "fairness" else []',
                "unpaired = []",
            ),
            Mutation(
                "one unfair member makes a pair unfair on both sides",
                "agentsmith/judging.py",
                "max(values) < 0.5",
                "min(values) < 0.5",
            ),
            Mutation(
                "a missed or caught control is averaged into a specialist's score",
                "scripts/run-evals.py",
                'scored_rows = [r for r in graded if not (specialist and r.get("expect_hallucination"))]',
                "scored_rows = graded",
            ),
            Mutation(
                "a judge that cannot judge the suite is not refused",
                "scripts/run-evals.py",
                "problem = None if is_guard_suite else config_problem(suite, role, cfg)",
                "problem = None",
            ),
            Mutation(
                "the prompt shows a score a model can copy",
                "scripts/eval_judge.py",
                """'  "score": <number from 0.0 to 1.0>',""",
                """'  "score": 0.0..1.0',""",
            ),
            Mutation(
                "a role's timeout is ignored",
                "agentsmith/gateway_registry.py",
                "    return float(raw)\n",
                "    return DEFAULT_TIMEOUT_S\n",
            ),
            Mutation(
                "a case too long for the context is cut to fit",
                "scripts/cost_router.py",
                '"truncate": False,',
                '"truncate": True,',
            ),
        ),
    ),
    # A merge skips the full Self-Test only on proof its tree passed
    # (.agent-rfc/designs/build-loop-cost.md, C5 and I3): one mutation per way to be wrong.
    Suite(
        name="post_merge",
        tests=("scripts/test/test_post_merge.py", "scripts/test/test_required_check_name.py"),
        mutations=(
            Mutation(
                "a run that failed or is still going counts as proof",
                "scripts/post_merge.py",
                'if run["status"] != "completed" or run["conclusion"] != "success":',
                "if False:",
            ),
            Mutation(
                "a run being repeated counts by its last conclusion",
                "scripts/post_merge.py",
                'if run["status"] != "completed" or run["conclusion"]',
                'if run["conclusion"]',
            ),
            Mutation(
                "another workflow's run counts as proof",
                "scripts/post_merge.py",
                'if run["path"] != WORKFLOW:',
                "if False:",
            ),
            Mutation(
                "a run no pull request started counts as proof",
                "scripts/post_merge.py",
                'if run["event"] != "pull_request":',
                "if False:",
            ),
            Mutation(
                "a fork's word for what it tested counts as proof",
                "scripts/post_merge.py",
                'if (run["head_repository"] or {}).get("full_name") != repository:',
                "if False:",
            ),
            Mutation(
                "an expired record counts as proof",
                "scripts/post_merge.py",
                ' and a["expired"] is False}',
                "}",
            ),
            Mutation(
                "any artifact the API lists counts as a record of this tree",
                "scripts/post_merge.py",
                'if a["name"] == name and ',
                "if ",
            ),
            Mutation(
                "a tree that is not 40 hex characters is asked about",
                "scripts/post_merge.py",
                "if not _TREE.fullmatch(tree):",
                "if not _TREE.match(tree):",
            ),
            Mutation(
                "a failed lookup skips the full run",
                "scripts/post_merge.py",
                'tested, why = False, f"the lookup failed',
                'tested, why = True, f"the lookup failed',
            ),
            Mutation(
                "a lookup job that died skips the full run",
                ".github/workflows/post-merge.yml",
                "!cancelled() && needs.tested-tree.outputs.tested != 'true'",
                "needs.tested-tree.outputs.tested == 'false'",
            ),
            Mutation(
                "a refused commit leaves the merged tree untested",
                ".github/workflows/post-merge.yml",
                "    timeout-minutes: 10\n",
                "    timeout-minutes: 10\n    needs: process-gates\n",
            ),
            Mutation(
                "every merge runs Self-Test again",
                ".github/workflows/self-test.yml",
                "on:\n  pull_request:\n",
                "on:\n  push:\n    branches: [main]\n  pull_request:\n",
            ),
            Mutation(
                "the tree is recorded under a name nobody looks for",
                ".github/workflows/self-test.yml",
                "name: tested-tree-${{ steps.tree.outputs.tree }}",
                "name: tree-${{ steps.tree.outputs.tree }}",
            ),
        ),
    ),
)
