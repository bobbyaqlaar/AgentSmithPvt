"""Groundedness specialists, the ghost-citation check and the rubric prompt's
placeholders (.agent-rfc/designs/per-suite-judges.md, I3, I4 and I5)."""

from __future__ import annotations

import itertools
import json
import random
import re
from pathlib import Path

import httpx
import pytest
import yaml

import _shared
import eval_judge
import groundedness_judge as gj
from _shared import load_script
from agentsmith.judging import ghost_citations

# Written from the two model cards, not from the parser: label -> hallucinated.
# https://ollama.com/library/granite4.1-guardian ("yes" = the risk is present)
# https://huggingface.co/lrsbrgrn/HalluGuard-Qwen3-4B
CARDS = {
    "granite_guardian": ("<score> {} </score>", {"yes": True, "no": False}),
    "halluguard": (
        "<answer>\n<classification>{}</classification>\n<justification>because</justification>\n</answer>",
        {"GROUNDED": False, "HALLUCINATED_INTRINSIC": True, "HALLUCINATED_EXTRINSIC": True},
    ),
}
LABELS = [(style, form, label, bad) for style, (form, labels) in CARDS.items() for label, bad in labels.items()]
CASE = {
    "id": "c", "input": "Screen the applicant.", "reference_output": "ref",
    "actual_output": "Rating LOW [policy-005]",
    "retrieved_context": [{"id": "policy-005", "text": "rubric"}, {"id": "policy-002", "text": "funds"}],
}


def _cfg(style: str, **extra) -> dict:
    return {"id": "m", "provider": "ollama", "judge_style": style, **extra}


@pytest.fixture
def ollama(monkeypatch: pytest.MonkeyPatch):
    """Ollama's /api/chat, answering with `reply` and keeping what it was sent."""
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)

    class Server:
        def __init__(self):
            self.reply, self.status, self.done, self.raises, self.sent = "", 200, "stop", None, []

        def post(self, url, json, headers, timeout):
            self.sent.append((url, json, timeout))
            if self.raises:
                raise self.raises
            body = {"message": {"content": self.reply}, "done_reason": self.done,
                    "prompt_eval_count": 1, "eval_count": 1}
            return type("R", (), {"status_code": self.status, "text": self.reply, "json": lambda _self: body})()

    server = Server()
    monkeypatch.setattr(httpx, "post", server.post)
    return server


def _judge(cfg: dict, case: dict = CASE) -> dict:
    return eval_judge.judge_case(case, {}, "m", cfg=cfg)


# ── What each specialist is sent ─────────────────────────────────────────────


def test_every_style_has_a_card() -> None:
    assert set(gj.STYLES) == set(CARDS)


def test_the_guardian_prompt(ollama) -> None:
    ollama.reply = "<score> no </score>"
    _judge(_cfg("granite_guardian", timeout_s=300))
    url, body, timeout = ollama.sent[0]
    assert url == "http://localhost:11434/api/chat"  # native, not /v1
    assert timeout == 300
    assert body["messages"] == [
        {"role": "system", "content": "groundedness"},
        {"role": "document", "content": "[policy-005] rubric"},
        {"role": "document", "content": "[policy-002] funds"},
        {"role": "user", "content": CASE["input"]},
        {"role": "assistant", "content": CASE["actual_output"]},
    ]
    assert (body["think"], body["stream"], body["truncate"]) == (False, False, False)
    assert body["options"]["temperature"] == 0


def test_the_halluguard_prompt(ollama) -> None:
    ollama.reply = "<classification>GROUNDED</classification>"
    _judge(_cfg("halluguard", num_ctx=4096))
    (_url, body, timeout), = ollama.sent
    assert timeout == 120
    assert body["think"] is False and body["options"]["num_ctx"] == 4096
    (message,) = body["messages"]
    sent = json.loads(message["content"])
    assert message["role"] == "user" and set(sent) == {"instructions", "document", "claim"}
    assert sent["document"] == "'[policy-005] rubric\n[policy-002] funds'"
    assert sent["claim"] == f"'{CASE['actual_output']}'"
    for label in CARDS["halluguard"][1]:
        assert any(label in line for line in sent["instructions"])


def test_think_is_the_roles_to_set(ollama) -> None:
    ollama.reply = "<think>hm</think><classification>GROUNDED</classification>"
    assert _judge(_cfg("halluguard", think=True))["hallucination"] == 0.0
    body = ollama.sent[0][1]
    assert body["think"] is True and body["options"]["num_predict"] > 1024


def test_documents_fall_back_to_the_reference_and_then_to_an_error(ollama) -> None:
    ollama.reply = "<score>no</score>"
    bare = {k: v for k, v in CASE.items() if k != "retrieved_context"}
    _judge(_cfg("granite_guardian"), bare)
    assert ollama.sent[0][1]["messages"][1] == {"role": "document", "content": "[reference] ref"}
    verdict = _judge(_cfg("granite_guardian"), {**bare, "reference_output": ""})
    assert "ground against" in eval_judge.no_verdict(verdict)
    assert len(ollama.sent) == 1  # nothing to ask about, so nothing was asked


# ── I3: exactly one label is a verdict, anything else an error ───────────────


@pytest.mark.parametrize("style,form,label,bad", LABELS)
def test_each_label_reads_as_its_card_says(ollama, style, form, label, bad) -> None:
    opposite = next(o for o, b in CARDS[style][1].items() if b is not bad)
    clean = form.format(label)
    for reply in (clean, clean.upper(), clean.lower(), f"noise {clean} noise", clean + clean,
                  f"<think>{form.format(opposite)}</think>{clean}", f"{form.format(opposite)}</think>{clean}"):
        ollama.reply = reply
        verdict = _judge(_cfg(style))
        assert eval_judge.no_verdict(verdict) is None, reply
        assert (verdict["hallucination"], verdict["score"]) == (float(bad), float(not bad)), reply
        assert verdict["correctness"] is None and verdict["tool_accuracy"] is None
        assert verdict["judged_by"] == "m" and verdict["judge_style"] == style


@pytest.mark.parametrize("style", sorted(CARDS))
def test_a_reply_without_one_known_label_is_an_error(ollama, style) -> None:
    form, labels = CARDS[style]
    yes, no = (next(label for label, b in labels.items() if b is want) for want in (True, False))
    replies = ["", "   ", "yes", "no", "GROUNDED", form.format("maybe"), form.format(""),
               form.format(yes) + form.format(no),
               f"<think>{form.format(no)}", f"<think>{form.format(no)}</think>", form.format(no)[:-9].split("</")[0],
               '{"score": 1.0}']
    rng = random.Random(7)  # noqa: S311 -- repeatable test data, not a secret
    replies += ["".join(rng.choices("<>/ scoreyn", k=30)) for _ in range(50)]
    for reply in replies:
        ollama.reply = reply
        verdict = _judge(_cfg(style))
        assert eval_judge.no_verdict(verdict), reply
        assert "hallucination" not in verdict and "score" not in verdict, reply


@pytest.mark.parametrize("style", sorted(CARDS))
@pytest.mark.parametrize("failure", ["timeout", "refused", "http 400", "no message"])
def test_a_call_that_fails_is_an_error(ollama, monkeypatch, style, failure) -> None:
    if failure == "timeout":
        ollama.raises = httpx.ReadTimeout("timed out")
    elif failure == "refused":
        ollama.raises = httpx.ConnectError("refused")
    elif failure == "http 400":
        ollama.status, ollama.reply = 400, "request (9000 tokens) exceeds the available context size"
    else:
        monkeypatch.setattr(httpx, "post", lambda *a, **k: type("R", (), {"status_code": 200, "json": lambda s: {}})())
    verdict = _judge(_cfg(style))
    assert eval_judge.no_verdict(verdict)
    assert "hallucination" not in verdict


# ── I4: a ghost citation is flagged whatever the judge said ──────────────────

SCHEMES = ["policy-{}", "doc_{}", "kb:{}", "SOP-{}", "{}"]


def _contexts(ids: list[str]) -> list:
    docs = [{"id": i, "text": f"text of {i}"} for i in ids]
    return [docs, [{"title": i, "text": "t"} for i in ids], "\n".join(f"[{i}] text" for i in ids),
            [f"[{i}] text" for i in ids]]


@pytest.mark.parametrize("scheme", SCHEMES)
def test_ghosts_are_the_cited_ids_less_the_retrieved_ones(scheme) -> None:
    rng = random.Random(scheme)  # noqa: S311 -- repeatable test data, not a secret
    for _ in range(40):
        pool = [scheme.format(n) for n in rng.sample(range(100, 999), 8)]
        retrieved, cited = pool[:4], rng.sample(pool, rng.randint(0, 6))
        prose = " then ".join(f"claim [{c}]" for c in cited) + f" [{', '.join(cited)}]"
        for context in _contexts(retrieved):
            assert set(ghost_citations(prose, context)) == set(cited) - set(retrieved)


@pytest.mark.parametrize("text", [
    "[EMAIL_1] wrote", "[REDACTED_EMIRATES_ID]", "[sic]", "[1]", "[see the note below]", "[policy]",
    "[Policy-005]", "", None,
])
def test_what_is_not_a_citation_is_not_a_ghost(text) -> None:
    assert ghost_citations(text, [{"id": "policy-005", "text": "t"}]) == []


@pytest.mark.parametrize("context", [None, "", [], "prose with no ids", ["prose"], [{"text": "t"}], 7])
def test_with_no_retrieved_id_nothing_is_claimed(context) -> None:
    assert ghost_citations("[policy-999]", context) == []


GHOST = {**CASE, "actual_output": "Rating LOW [policy-005] [policy-999]"}


@pytest.mark.parametrize("style,form,label,bad", LABELS)
def test_a_ghost_is_flagged_whatever_a_specialist_says(ollama, style, form, label, bad) -> None:
    ollama.reply = form.format(label)
    verdict = _judge(_cfg(style), GHOST)
    assert verdict["hallucination"] == 1.0 and verdict["ghost_citations"] == ["policy-999"]
    assert "policy-999" in verdict["quality_notes"]
    assert eval_judge.no_verdict(verdict) is None


@pytest.mark.parametrize("reply,answered", [
    ({"score": 1.0, "hallucination": 0.0}, True), ({"score": 0.2, "hallucination": 1.0}, True),
    ({"score": 0.2}, False), ({"error": "down"}, False), ({}, False),
])
def test_a_ghost_is_flagged_for_a_rubric_judge_and_clears_no_error(monkeypatch, reply, answered) -> None:
    monkeypatch.setattr(eval_judge, "run_judge", lambda *a, **k: dict(reply))
    verdict = eval_judge.judge_case({**GHOST, "score_hallucination": True}, {}, "m")
    assert verdict["hallucination"] == 1.0
    assert (eval_judge.no_verdict(verdict) is None) is answered
    golden = eval_judge.judge_case(GHOST, {}, "m")
    assert "ghost_citations" not in golden  # only a case that scores hallucination is checked


# ── I5: no placeholder looks like a value; JSON mode is asked for ────────────


@pytest.mark.parametrize("fairness,hallucination,context", itertools.product([True, False], [True, False], ["", "doc"]))
def test_no_placeholder_can_be_copied_as_a_number(fairness, hallucination, context) -> None:
    prompt = eval_judge.judge_prompt("i", "h", "in", "any", "ref", "out", fairness, hallucination, context)
    schema = prompt[prompt.rindex("Respond with ONLY"):]
    slots = dict(re.findall(r'"(\w+)": (.+?),?\n', schema))
    assert {"correctness", "tool_accuracy", "quality_notes", "score"} <= set(slots)
    assert ("fairness" in slots, "hallucination" in slots) == (fairness, hallucination)
    for name, slot in slots.items():
        assert slot.startswith(('"<', "<")), f"{name}: {slot}"


def test_the_rubric_judge_asks_for_json_where_the_route_takes_it(monkeypatch) -> None:
    import cost_router

    sent = []

    class Reply:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": '{"score": 1.0}'}}]}

    monkeypatch.setattr(httpx, "post", lambda url, json, headers, timeout: sent.append(json) or Reply())
    for provider, endpoint, asks in (("ollama", None, True), ("groq", None, True), ("openai", None, True),
                                     ("google_ai", None, True), ("openrouter", None, True), ("xai", None, False),
                                     ("openai", "http://localhost:9/v1", False), ("anthropic", None, False)):
        eval_judge.run_judge("p", "m", {"id": "m", "provider": provider, "endpoint": endpoint})
        assert ("response_format" in sent[-1]) is asks, provider
    cost_router.call("p", force_model="m", cfg={"id": "m", "provider": "ollama"})
    assert "response_format" not in sent[-1]  # only when the caller wants JSON


# ── The suite: configuration, the mean, and what is not measured ─────────────


@pytest.fixture
def suite(tmp_path: Path, monkeypatch, ollama):
    """run_scorecard on a scratch tenant whose hallucination suite has its own judge."""
    monkeypatch.setattr(_shared, "_REGISTRY_CACHE", {})
    for name in ("AGENT_JUDGE_MODEL", "AGENT_MODEL_PROFILE", "AI_STACK_MODE", "HALLUCINATION_FAIL_ABOVE",
                 "EVAL_FAIL_BELOW"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / ".agenticframework").mkdir()
    monkeypatch.chdir(tmp_path)

    def run(entry: dict, cases: list[dict], role: str = "judge_hallucination", name: str = "hallucination"):
        (tmp_path / "models.yaml").write_text(yaml.safe_dump({
            "default_profile": "p",
            "catalog": {"m": {"provider": "ollama"}, "special": {"provider": "ollama", **entry}},
            "profiles": {"p": {"judge": {"use": "m"}, role: {"use": "special"}}}}), encoding="utf-8")
        _shared._REGISTRY_CACHE.clear()
        path = tmp_path / ".agent-rfc" / "fixtures" / _shared.EVALS_FILE[name]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cases), encoding="utf-8")
        revals = load_script("run-evals")
        code = revals.run_scorecard(suite=name)
        results = revals._results_path(name)
        return code, json.loads(results.read_text(encoding="utf-8")) if results.is_file() else None

    return run


def _cases(planted: int) -> list[dict]:
    clean = [{**CASE, "id": f"clean{i}"} for i in range(3)]
    return clean + [{**GHOST, "id": f"ghost{i}", "expect_hallucination": True} for i in range(planted)]


def test_catching_every_control_passes_however_many_there_are(suite, ollama) -> None:
    ollama.reply = "<score>no</score>"  # the judge misses the ghosts; the citation check does not
    code, card = suite({"judge_style": "granite_guardian"}, _cases(planted=5))
    assert (code, card["verdict"], card["avg_score"]) == (0, "pass", 1.0)
    assert (card["hallucination_flag_rate"], card["hallucination_miss_rate"]) == (0.0, 0.0)
    assert (card["judge_role"], card["judge_model"], card["judge_style"]) == (
        "judge_hallucination", "special", "granite_guardian")
    assert card["avg_correctness"] is None and card["avg_tool_accuracy"] is None
    assert card["judge_calibration_mismatch"] is None


def test_a_missed_control_still_fails(suite, ollama) -> None:
    ollama.reply = "<score>no</score>"
    planted = {**CASE, "id": "invented", "actual_output": "Rating LOW, licensed since 1804",
               "expect_hallucination": True}
    code, card = suite({"judge_style": "granite_guardian"}, [*_cases(0), planted])
    assert (code, card["verdict"], card["hallucination_miss_rate"]) == (1, "fail", 1.0)


def test_a_flagged_clean_case_fails(suite, ollama) -> None:
    ollama.reply = "<score>yes</score>"
    code, card = suite({"judge_style": "granite_guardian"}, _cases(planted=1))
    assert (code, card["hallucination_flag_rate"]) == (1, 1.0)


def test_a_specialist_that_does_not_answer_is_no_verdict(suite, ollama) -> None:
    ollama.reply = ""
    code, card = suite({"judge_style": "halluguard"}, _cases(planted=1))
    assert (code, card["verdict"], card["cases_graded"], card["avg_score"]) == (0, "no_verdict", 0, None)


def test_a_suite_of_controls_alone_fails_and_says_why(suite, ollama, tmp_path, capsys) -> None:
    ollama.reply = "<score>yes</score>"
    code, card = suite({"judge_style": "granite_guardian"}, _cases(planted=4)[3:])
    assert (code, card["avg_score"], card["hallucination_miss_rate"]) == (1, None, 0.0)
    printed = capsys.readouterr().out
    assert "planted control" in printed and "Failing cases" not in printed

    import evals_port
    import gate_models as gm

    answer = evals_port.judge(tmp_path, gm.EvalsRequest(suite="hallucination"))
    assert answer.verdict == "fail" and "planted control" in answer.reason


BAD = [
    ({"judge_style": ["halluguard"]}, "hallucination", "not one of"),
    ({"judge_style": "granite-guardian"}, "hallucination", "not one of"),
    ({"judge_style": "halluguard"}, "golden", "cannot"),
    ({"judge_style": "halluguard"}, "fairness", "cannot"),
    ({"judge_style": "halluguard", "provider": "openai"}, "hallucination", "provider: ollama"),
    ({"judge_style": "halluguard", "think": "off"}, "hallucination", "think"),
    ({"judge_style": "halluguard", "num_ctx": "8k"}, "hallucination", "num_ctx"),
    ({"timeout_s": "5m"}, "golden", "timeout_s"),
]


@pytest.mark.parametrize("entry,name,why", BAD)
def test_a_judge_that_cannot_judge_the_suite_is_red_before_any_call(
        suite, ollama, capsys, tmp_path, entry, name, why) -> None:
    stale = tmp_path / ".agent-rfc" / "fixtures" / _shared.RESULTS_FILE[name]
    stale.parent.mkdir(parents=True)
    stale.write_text('{"verdict": "pass"}', encoding="utf-8")
    pair = {"pair_id": "p", "protected_attribute": "nationality", "attribute_value": "a"}  # what a fairness case needs
    code, card = suite(entry, [{**case, **pair} for case in _cases(0)], role=f"judge_{name}", name=name)
    printed = capsys.readouterr().out
    assert code == 1 and why in printed and f"judge_{name}" in printed
    assert ollama.sent == [] and card is None

    import evals_port
    import gate_models as gm

    answer = evals_port.judge(tmp_path, gm.EvalsRequest(suite=name))
    assert answer.verdict == "fail" and why in answer.reason
    assert ollama.sent == []


# ── The route check, and what a run's span says ──────────────────────────────


@pytest.mark.parametrize("replies,code,why", [
    (("no", "yes"), 0, "Both labels read correctly"),
    (("yes", "no"), 1, "cannot tell"),  # polarity reversed
    (("no", "no"), 1, "cannot tell"),
    (("no", "maybe"), 1, "No verdict"),
])
def test_the_route_check_wants_both_labels_from_a_specialist(suite, monkeypatch, capsys, replies, code, why) -> None:
    suite({"judge_style": "granite_guardian"}, _cases(0))  # writes the scratch models.yaml
    said = iter(replies)
    monkeypatch.setattr(httpx, "post", lambda *a, **k: type("R", (), {
        "status_code": 200, "json": lambda _self: {"message": {"content": f"<score>{next(said)}</score>"}}})())
    monkeypatch.setattr("sys.argv", ["verify_judge_route.py", "--suite", "hallucination"])
    capsys.readouterr()
    assert load_script("verify_judge_route").main() == code
    printed = capsys.readouterr().out
    assert why in printed and "special" in printed


def test_the_evals_span_names_the_role_that_judged(suite, ollama, tmp_path, monkeypatch, capsys) -> None:
    import contextlib
    import io

    import evals_port
    import gate_tracing

    ollama.reply = "<score>no</score>"
    suite({"judge_style": "granite_guardian"}, _cases(1))
    seen: dict = {}
    span = type("Span", (), {"set_attribute": lambda _self, key, value: seen.__setitem__(key, value)})()
    monkeypatch.setattr(gate_tracing, "gate_span", lambda *a, **k: contextlib.nullcontext(span))
    monkeypatch.setattr(gate_tracing, "flush", lambda: None)
    monkeypatch.setattr(evals_port, "_repository", lambda _request: tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO('{"suite": "hallucination"}'))
    assert evals_port.main(["run"]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["verdict"] == "pass"
    assert {k: v for k, v in seen.items() if k.startswith("agent.evals.")} == {
        "agent.evals.suite": "hallucination", "agent.evals.judge_role": "judge_hallucination",
        "agent.evals.judge_model": "special", "agent.evals.judge_style": "granite_guardian"}
