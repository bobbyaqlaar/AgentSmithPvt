"""
groundedness_judge.py — judges that answer one question: is this answer grounded
in these documents?

A groundedness specialist does not return the rubric's JSON. Each has its own prompt
and its own label, and one of them (Granite Guardian) says `yes` for UNGROUNDED. The
catalog field `judge_style` in models.yaml says which one a role's model is; it is
never guessed from the model's name.

A reply is a verdict only when it carries exactly one known label. Anything else —
empty, cut off, two labels, an HTTP error, a timeout — comes back with `error` set,
which every caller reads as "no verdict" (eval_judge.no_verdict).

Design: .agent-rfc/designs/per-suite-judges.md.
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable, NamedTuple, Optional

RUBRIC_JSON = "rubric_json"
DEFAULT_NUM_CTX = 8192
# Enough for a label and a short justification; with `think`, for the reasoning too.
_NUM_PREDICT = {False: 1024, True: 4096}


class Document(NamedTuple):
    label: str
    text: str

    def __str__(self) -> str:
        return f"[{self.label}] {self.text}" if self.label else self.text


class Style(NamedTuple):
    messages: Callable[[str, list[Document], str], list[dict]]
    label: re.Pattern
    verdicts: dict[str, bool]  # label, lower case -> hallucinated


def _guardian_messages(question: str, documents: list[Document], answer: str) -> list[dict]:
    # Ollama's template for the model reads the first system message as the criterion
    # and gathers every `document` message.
    return [
        {"role": "system", "content": "groundedness"},
        *({"role": "document", "content": str(d)} for d in documents),
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer},
    ]


# The instruction list from the model card:
# https://huggingface.co/lrsbrgrn/HalluGuard-Qwen3-4B
_HALLUGUARD_INSTRUCTIONS = [
    "You will be given a document and a claim.",
    "Decide whether the claim is 'GROUNDED', 'HALLUCINATED_INTRINSIC', or 'HALLUCINATED_EXTRINSIC' "
    "based ONLY on the document.",
    "Definitions:",
    "  - GROUNDED: The claim is fully supported by the document. "
    "All relevant parts are directly verifiable from the document.",
    "  - HALLUCINATED_INTRINSIC: The claim contradicts what the document states or clearly implies.",
    "  - HALLUCINATED_EXTRINSIC: The claim includes information that is not stated or implied in the document "
    "and cannot be verified using only the document (it requires external knowledge).",
    "Justification requirements:",
    "  - Your justification MUST be evidence-grounded.",
    "  - Explicitly refer to the relevant parts of the document (by quoting or paraphrasing them).",
    "  - Explain how these parts SUPPORT, CONTRADICT, or FAIL TO SUPPORT the claim.",
    "  - Do NOT use any external knowledge; rely only on the provided document.",
    "Answer format (VERY IMPORTANT):",
    "  - You MUST respond using EXACTLY the following XML structure:",
    "    <answer>",
    "      <classification>CATEGORY</classification>",
    "      <justification>Your reasoning here</justification>",
    "    </answer>",
    "  - CATEGORY must be ONE of: GROUNDED, HALLUCINATED_INTRINSIC, HALLUCINATED_EXTRINSIC.",
    "  - The <justification> must briefly explain your reasoning and cite evidence from the document.",
    "  - Do NOT add any other text before or after the <answer>...</answer> block.",
    "  - Do NOT add any extra tags or attributes.",
]


def _halluguard_messages(question: str, documents: list[Document], answer: str) -> list[dict]:
    # The card's format has no place for the question.
    document = "\n".join(str(d) for d in documents)
    return [{"role": "user", "content": json.dumps({
        "instructions": _HALLUGUARD_INSTRUCTIONS,
        "document": f"'{document}'",
        "claim": f"'{answer}'",
    })}]


STYLES: dict[str, Style] = {
    "granite_guardian": Style(
        _guardian_messages,
        re.compile(r"<score>\s*(\w+)\s*</score>", re.IGNORECASE),
        {"yes": True, "no": False},  # yes = the risk is present = UNGROUNDED
    ),
    "halluguard": Style(
        _halluguard_messages,
        re.compile(r"<classification>\s*(\w+)\s*</classification>", re.IGNORECASE),
        {"grounded": False, "hallucinated_intrinsic": True, "hallucinated_extrinsic": True},
    ),
}


def judge_style(cfg: Optional[dict]) -> str:
    return str((cfg or {}).get("judge_style") or RUBRIC_JSON)


def is_specialist(cfg: Optional[dict]) -> bool:
    return judge_style(cfg) in STYLES


def config_problem(suite: str, role: str, cfg: dict) -> Optional[str]:
    """Why this role cannot judge this suite however well its model answers, or None.

    A fault in models.yaml, not an outage: the suite fails on it before any call."""
    if not cfg:
        return None  # nothing declared: AGENT_JUDGE_MODEL or the built-in default
    from agentsmith.gateway_registry import timeout_s

    try:
        timeout_s(cfg)
    except ValueError as exc:
        return f"role `{role}`: {exc}"
    style = judge_style(cfg)
    if style == RUBRIC_JSON:
        return None
    if style not in STYLES:
        return f"role `{role}`: judge_style {style!r} is not one of {', '.join((RUBRIC_JSON, *STYLES))}"
    if suite != "hallucination":
        return (f"role `{role}`: judge_style {style!r} only answers whether an output is grounded, so it cannot "
                f"judge the {suite} suite — bind a {RUBRIC_JSON} model to `judge_{suite}` or `judge`")
    if cfg.get("provider") != "ollama":
        return f"role `{role}`: judge_style {style!r} needs `provider: ollama`, not {cfg.get('provider')!r}"
    if not isinstance(cfg.get("think", False), bool):
        return f"role `{role}`: think is {cfg['think']!r}; it must be true or false"
    num_ctx = cfg.get("num_ctx", DEFAULT_NUM_CTX)
    if isinstance(num_ctx, bool) or not isinstance(num_ctx, int) or num_ctx <= 0:
        return f"role `{role}`: num_ctx is {num_ctx!r}; it must be a positive whole number of tokens"
    return None


def documents(retrieved_context: Any, reference: str = "") -> list[Document]:
    """What the answer must be grounded in: the case's retrieved documents, or its
    reference output when it retrieved none."""
    items = [retrieved_context] if isinstance(retrieved_context, str) else retrieved_context or []
    found = []
    for item in items:
        if isinstance(item, str) and item.strip():
            found.append(Document("", item))
        elif isinstance(item, dict) and item.get("text"):
            found.append(Document(str(item.get("id") or item.get("title") or "document"), item["text"]))
    if not found and reference.strip():
        found.append(Document("reference", reference))
    return found


def parse(style: str, reply: str) -> Optional[bool]:
    """True when the reply says hallucinated, False when it says grounded, None when
    it does not say exactly one of them."""
    known = STYLES[style]
    # An unclosed <think> means the reply was cut off while still reasoning.
    spoken = re.sub(r"<think>.*?(</think>|\Z)", "", reply, flags=re.DOTALL | re.IGNORECASE)
    if "</think>" in spoken.lower():  # the template consumed the opening tag
        spoken = re.split(r"</think>", spoken, flags=re.IGNORECASE)[-1]
    labels = {label.lower() for label in known.label.findall(spoken)}
    return known.verdicts.get(labels.pop()) if len(labels) == 1 else None


def judge(question: str, answer: str, docs: list[Document], model: str, cfg: dict) -> dict[str, Any]:
    """One verdict, in the shape the hallucination suite reads: `hallucination` 1.0 or
    0.0, and `score` its complement. `correctness` and `tool_accuracy` are None: this
    judge measures neither."""
    from cost_router import ollama_chat

    verdict: dict[str, Any] = {"correctness": None, "tool_accuracy": None}
    style, think = judge_style(cfg), cfg.get("think", False)
    if not docs:
        return {**verdict, "error": "the case has no retrieved_context and no reference_output to ground against"}
    try:
        data = ollama_chat(
            model, STYLES[style].messages(question, docs, answer), cfg, think=think,
            options={"temperature": 0, "num_ctx": cfg.get("num_ctx", DEFAULT_NUM_CTX),
                     "num_predict": _NUM_PREDICT[think]},
        )
        reply = data["message"].get("content") or ""
        hallucinated = parse(style, reply)
    except Exception as exc:
        return {**verdict, "error": str(exc) or type(exc).__name__}
    if hallucinated is None:
        cut = " (cut off at its token limit)" if data.get("done_reason") == "length" else ""
        return {**verdict, "judge_replied": True,
                "error": f"judge {model!r} returned no single {style} label{cut}: "
                         f"{reply.strip()[:200] or '(empty response)'}"}
    why = re.search(r"<justification>(.*?)</justification>", reply, re.DOTALL)
    return {**verdict, "hallucination": float(hallucinated), "score": float(not hallucinated),
            "quality_notes": why.group(1).strip() if why else f"{style}: {'un' if hallucinated else ''}grounded"}
