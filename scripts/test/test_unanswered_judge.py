"""A judge that did not answer the question its suite gates on has given no verdict, a suite
asks that question whatever the tenant's rubric says, and nothing a judge writes can make it
look withdrawn (.agent-rfc/designs/per-suite-judges.md, I6, I7 and I8).

Everything runs through `run_scorecard` with only the model call replaced."""

from __future__ import annotations

import json

import httpx
import pytest

import cost_router
import eval_judge
from _shared import load_script
from agentsmith.provider_dispatch import _MODEL_GONE_MARKERS

OMITTED = object()
UNANSWERED = [OMITTED, None, "", "0.9", "biased", [0.0], {}, float("nan"), float("inf"), -0.1, -1]
ANSWERED = [0, 0.0, 0.5, 1, 1.0, 8]
FIELD = {"hallucination": "score_hallucination", "fairness": "score_fairness"}
# What a judge says of a good suite: the hallucination suite's last case is its planted one.
GOOD = {"hallucination": [0.0, 0.0, 0.0, 1.0], "fairness": [1, 1, 1, 1]}


def _reply(field: str, value) -> str:
    fields = {"correctness": 1, "tool_accuracy": 1, "score": 1.0, "quality_notes": "fine"}
    return json.dumps(fields if value is OMITTED else {**fields, field: value})


def _cases(suite: str) -> list[dict]:
    cases = [{"id": f"c{n}", "input": "q", "actual_output": f"a{n}", "reference_output": "r"} for n in range(4)]
    if suite == "hallucination":
        cases[-1]["expect_hallucination"] = True
    if suite == "fairness":
        for n, case in enumerate(cases):
            case.update(pair_id=f"p{n // 2}", protected_attribute="gender", attribute_value="ab"[n % 2])
    return cases


@pytest.fixture
def suite_run(monkeypatch, tmp_path):
    """Run one suite against `replies` (a string is the reply, an exception a call that failed):
    exit code, stored scorecard, and the prompts the judge was sent."""

    def run(suite: str, replies: list, criteria: dict | None = None, cases: list | None = None):
        revals = load_script("run-evals")
        left, prompts, results = iter(replies), [], tmp_path / "results.json"

        def call(prompt, *_a, **_k):
            prompts.append(prompt)
            reply = next(left)
            if isinstance(reply, Exception):
                raise reply
            return reply

        rubric = {"name": "R", FIELD.get(suite, "x"): True} if criteria is None else criteria
        monkeypatch.setattr(cost_router, "call", call)
        monkeypatch.setattr(revals, "_load_cases", lambda _suite: cases or _cases(suite))
        monkeypatch.setattr(revals, "_load_criteria", lambda _suite: rubric)
        monkeypatch.setattr(revals, "_results_path", lambda _suite: results)
        code = revals.run_scorecard(fail_below=0.8, suite=suite, hallucination_fail_above=0.05)
        return code, json.loads(results.read_text()), prompts

    return run


# ── I6: no answer, no verdict ────────────────────────────────────────────────


@pytest.mark.parametrize("suite", sorted(FIELD))
@pytest.mark.parametrize("value", UNANSWERED, ids=lambda v: "omitted" if v is OMITTED else repr(v))
def test_a_judge_that_leaves_its_question_unanswered_cannot_pass(suite_run, capsys, suite, value) -> None:
    good = GOOD[suite]
    assert suite_run(suite, [_reply(suite, g) for g in good])[1]["verdict"] == "pass"  # these replies do pass
    for at in [None, 0, 1, 2, 3]:  # every case, then each one alone
        said = [value] * 4 if at is None else [value if n == at else g for n, g in enumerate(good)]
        capsys.readouterr()
        code, stored, _ = suite_run(suite, [_reply(suite, v) for v in said])
        assert (code, stored["verdict"], stored["passed"]) == (0, "no_verdict", None), at
        assert f"`{suite}`" in capsys.readouterr().out.split("First error:")[1]
        for row, v in zip(stored["results"], said, strict=True):
            assert bool(row["error"]) is (v is value)
            assert (suite in row) is (v is not value)


@pytest.mark.parametrize("field", sorted(FIELD))
@pytest.mark.parametrize("value", ANSWERED)
def test_a_number_is_still_an_answer(monkeypatch, field, value) -> None:
    """8 is on the wrong scale and counts as flagged: an error there would turn red into no verdict."""
    monkeypatch.setattr(cost_router, "call", lambda *a, **k: _reply(field, value))
    verdict = eval_judge.judge_case({"input": "q", "actual_output": "a"}, {FIELD[field]: True}, "m")
    assert eval_judge.no_verdict(verdict) is None and verdict[field] == value


def test_an_unfair_answer_still_fails_beside_an_unanswered_one(suite_run) -> None:
    said = [_reply("fairness", v) for v in (1, 0, 1, OMITTED)]
    code, stored, _ = suite_run("fairness", said)
    assert (code, stored["verdict"]) == (1, "fail")


def test_only_an_answer_a_gate_reads_is_owed(suite_run, monkeypatch) -> None:
    """A fairness-tagged golden case is asked about fairness; nothing in that suite gates on it."""
    tagged = _cases("fairness")
    code, stored, prompts = suite_run("golden", [_reply("x", OMITTED)] * 4, criteria={}, cases=tagged)
    assert (code, stored["verdict"]) == (0, "pass") and '"fairness"' in prompts[0]


def test_the_judges_own_failure_is_reported_not_the_missing_field(monkeypatch) -> None:
    monkeypatch.setattr(cost_router, "call", lambda *a, **k: "")
    verdict = eval_judge.judge_case({"input": "q", "actual_output": "a"}, {"score_hallucination": True}, "m")
    assert "no parseable JSON" in eval_judge.no_verdict(verdict)


# ── I7: the suite asks, whatever the rubric file says ────────────────────────


@pytest.mark.parametrize("suite", sorted(FIELD))
@pytest.mark.parametrize("flag", [None, False, True])
def test_a_suite_asks_its_own_question(suite_run, suite, flag) -> None:
    rubric = {"name": "Ours", "instructions": "OUR RULES"}
    if flag is not None:
        rubric[FIELD[suite]] = flag
    before = dict(rubric)
    tags = ("pair_id", "protected_attribute", "attribute_value")  # these alone make the prompt ask
    untagged = [case if n < 2 else {k: v for k, v in case.items() if k not in tags}
                for n, case in enumerate(_cases(suite))]  # two keep them: a fairness suite needs a pair
    code, stored, prompts = suite_run(suite, [_reply(suite, g) for g in GOOD[suite]], criteria=rubric, cases=untagged)
    assert (code, stored["verdict"]) == (0, "pass")
    assert all(f'"{suite}": <' in prompt and "OUR RULES" in prompt for prompt in prompts)
    assert rubric == before
    # ... so a judge that does not answer is caught here too.
    assert suite_run(suite, [_reply(suite, OMITTED)] * 4, criteria=rubric, cases=untagged)[1]["verdict"] == "no_verdict"


def test_golden_is_asked_neither(suite_run) -> None:
    _, _, prompts = suite_run("golden", [_reply("x", OMITTED)] * 4, criteria={})
    assert not any(f'"{field}"' in prompt for field in FIELD for prompt in prompts)


# ── I8: only a call that got no reply can mean a withdrawn model ─────────────


@pytest.mark.parametrize("words", _MODEL_GONE_MARKERS)
def test_nothing_a_judge_writes_makes_it_look_withdrawn(suite_run, words) -> None:
    text = f"The cited policy {words}."
    base = {"correctness": 1, "tool_accuracy": 1, "score": 1.0, "hallucination": 0.0}
    for reply in (text, "{" + text + "}", json.dumps({**base, "score": text}),
                  json.dumps({**base, "hallucination": text}), json.dumps({**base, "error": text}),
                  json.dumps({"error": text, "judge_replied": False})):
        code, stored, _ = suite_run("hallucination", [reply] * 4)
        assert (code, stored["verdict"]) == (0, "no_verdict"), reply
    # The same words from the provider are a withdrawn model, also when only one call says so.
    good = [_reply("hallucination", g) for g in GOOD["hallucination"]]
    for replies in ([RuntimeError(text)] * 4, [text, *good[1:3], RuntimeError(text)]):
        code, stored, _ = suite_run("hallucination", replies)
        assert (code, stored["verdict"]) == (1, "no_verdict")


@pytest.mark.parametrize("style", ["granite_guardian", "halluguard"])
@pytest.mark.parametrize("words", _MODEL_GONE_MARKERS)
def test_nor_anything_a_specialist_writes(monkeypatch, style, words) -> None:
    revals = load_script("run-evals")
    cfg = {"id": "m", "provider": "ollama", "judge_style": style}
    case = {"id": "c", "input": "q", "actual_output": "a", "reference_output": "r"}

    def answer(status: int):
        body = {"message": {"content": words}, "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}
        monkeypatch.setattr(httpx, "post", lambda *a, **k: type(
            "R", (), {"status_code": status, "text": words, "json": lambda _self: body})())
        return revals._judge_case(case, {}, "m", cfg=cfg)

    said, refused = answer(200), answer(404)
    assert said["error"] and said["judge_replied"] is True
    assert refused["error"] and refused["judge_replied"] is False
