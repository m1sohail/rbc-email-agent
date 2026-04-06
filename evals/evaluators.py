"""Evaluator functions for the email agent.

Mirrors the reference implementation's graders structure:
  - item_level_deterministic_grader  → category_accuracy_grader (rule-based)
  - narrative_quality_evaluator      → response_quality_evaluator (LLM-as-judge, rubric)
  - run_level_grader                 → run_level_grader (aggregate accuracy)

Langfuse v4 API: evaluators return Evaluation objects (from langfuse.experiment).
Evaluator signature: evaluator(*, input, output, expected_output, metadata, **kwargs)
Run-evaluator signature: evaluator(*, item_results, **kwargs)

LLM judge uses Google Gemini 2.5-Flash via LangChain structured output —
the same model the agent uses, matching the reference's pattern.
"""

import os
import sys
from pathlib import Path
from typing import Literal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langfuse.experiment import Evaluation, ExperimentItemResult
from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Judge infrastructure — mirrors reference's LLMJudgeResponse + structured call
# ---------------------------------------------------------------------------

class JudgeOutput(BaseModel):
    score: int
    reasoning: str
    label: Literal["pass", "fail"]


def _load_rubric(rubric_path: str | Path) -> str:
    path = Path(rubric_path)
    if not path.is_absolute():
        path = Path(__file__).parent / rubric_path
    return path.read_text(encoding="utf-8")


def _call_llm_judge(system_prompt: str, user_prompt: str) -> JudgeOutput:
    """Call Gemini 2.5-Flash with structured output. Mirrors reference's run_structured_parse_call."""
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.0)
    structured = llm.with_structured_output(JudgeOutput)
    return structured.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ])


# ---------------------------------------------------------------------------
# 3d-i: Item-level deterministic grader
# Mirrors: item_level_deterministic_grader in reference
# ---------------------------------------------------------------------------

def category_accuracy_grader(
    *,
    input: dict,
    output: dict,
    expected_output: dict,
    metadata: dict,
    **kwargs,
) -> list[Evaluation]:
    """Rule-based grader: checks if the agent classified the email correctly.

    Mirrors reference's item_level_deterministic_grader which checks is_laundering
    and pattern_type against ground truth.
    """
    predicted = (output.get("category") or "").strip()
    expected = (expected_output.get("expected_category") or "").strip()
    score = 1.0 if predicted == expected else 0.0

    evaluations = [
        Evaluation(
            name="category_accuracy",
            value=score,
            comment=f"predicted='{predicted}' expected='{expected}'",
            data_type="NUMERIC",
        )
    ]

    # Bonus: check required substrings appear in the final response
    response_text = (
        output.get("draft_response", "") or output.get("new_application_response", "")
    ).lower()
    required_substrings = expected_output.get("response_must_contain", [])
    if required_substrings:
        hits = sum(1 for s in required_substrings if s.lower() in response_text)
        coverage = hits / len(required_substrings)
        evaluations.append(
            Evaluation(
                name="response_coverage",
                value=round(coverage, 4),
                comment=f"{hits}/{len(required_substrings)} required substrings found",
                data_type="NUMERIC",
            )
        )

    return evaluations


# ---------------------------------------------------------------------------
# 3d-ii: Item-level LLM-as-judge evaluator
# Mirrors: narrative_quality_evaluator in reference (rubric-based LLM judge)
# ---------------------------------------------------------------------------

_RESPONSE_QUALITY_RUBRIC = _load_rubric("rubrics/response_quality.md")

_SYSTEM_PROMPT_TEMPLATE = """\
You are an expert evaluator assessing the quality of a mortgage customer service email response.

## Rubric
{rubric}

## Instructions
Evaluate the AGENT RESPONSE below against the CUSTOMER EMAIL and EXPECTED OUTPUT.
Return a structured result with:
  - score: integer 1–5 (per rubric)
  - reasoning: one or two sentences citing specific evidence
  - label: "pass" if score >= 3, "fail" if score <= 2
"""

_USER_PROMPT_TEMPLATE = """\
## Customer Email
{email}

## Attachments
{attachments}

## Expected Output (ground truth)
{expected_output}

## Agent Response
{agent_response}
"""


def response_quality_evaluator(
    *,
    input: dict,
    output: dict,
    expected_output: dict,
    metadata: dict,
    **kwargs,
) -> Evaluation:
    """LLM-as-judge evaluator for response quality.

    Mirrors reference's narrative_quality_evaluator: loads a rubric markdown,
    renders system + user prompts, calls Gemini with structured output.
    The raw 1–5 rubric score is normalised to [0, 1] to match reference convention.
    """
    agent_response = (
        output.get("draft_response") or output.get("new_application_response") or ""
    )

    system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(rubric=_RESPONSE_QUALITY_RUBRIC)
    user_prompt = _USER_PROMPT_TEMPLATE.format(
        email=input.get("email", ""),
        attachments=", ".join(input.get("attachments", [])) or "none",
        expected_output=str(expected_output),
        agent_response=agent_response,
    )

    try:
        result: JudgeOutput = _call_llm_judge(system_prompt, user_prompt)
        normalised = round((result.score - 1) / 4, 4)  # map 1–5 → 0.0–1.0
        return Evaluation(
            name="response_quality",
            value=normalised,
            comment=f"raw={result.score}/5 | {result.label} | {result.reasoning}",
            data_type="NUMERIC",
        )
    except Exception as exc:
        return Evaluation(
            name="response_quality",
            value=0.0,
            comment=f"judge_error: {exc}",
            data_type="NUMERIC",
        )


# ---------------------------------------------------------------------------
# 3d-iii: Run-level grader
# Mirrors: run_level_grader in reference (aggregate precision/recall/F1)
# ---------------------------------------------------------------------------

def run_level_grader(
    *,
    item_results: list[ExperimentItemResult],
    **kwargs,
) -> list[Evaluation]:
    """Aggregate evaluator across all dataset items.

    Mirrors reference's run_level_grader which computes precision/recall/F1.
    Computes mean category_accuracy and mean response_coverage.
    """
    accuracy_scores = []
    coverage_scores = []

    for r in item_results:
        for e in r.evaluations:
            if e.name == "category_accuracy":
                accuracy_scores.append(float(e.value))
            elif e.name == "response_coverage":
                coverage_scores.append(float(e.value))

    run_evaluations = []

    if accuracy_scores:
        mean_acc = sum(accuracy_scores) / len(accuracy_scores)
        run_evaluations.append(
            Evaluation(
                name="category_accuracy_mean",
                value=round(mean_acc, 4),
                comment=f"over {len(accuracy_scores)} items",
                data_type="NUMERIC",
            )
        )

    if coverage_scores:
        mean_cov = sum(coverage_scores) / len(coverage_scores)
        run_evaluations.append(
            Evaluation(
                name="response_coverage_mean",
                value=round(mean_cov, 4),
                comment=f"over {len(coverage_scores)} items",
                data_type="NUMERIC",
            )
        )

    return run_evaluations
