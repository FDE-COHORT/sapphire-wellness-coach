"""
LLM-Based Guardrail Checks
Uses the existing ChatOpenAI instance for toxicity, prompt injection, and hallucination detection.
All functions are async and return structured dicts parsed from JSON LLM responses.
Temperature is forced to 0 for deterministic, consistent results.
"""

import json
import logging
import re
from typing import Any

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from prompts import (
    TOXICITY_CHECK_PROMPT,
    PROMPT_INJECTION_CHECK_PROMPT,
    HALLUCINATION_CHECK_PROMPT,
    HARMFUL_INTENT_CHECK_PROMPT,
)

logger = logging.getLogger(__name__)

# ─── Helpers ────────────────────────────────────────────────────────────────

def _make_checker_llm(llm: ChatOpenAI) -> ChatOpenAI:
    """Return a copy of the LLM with temperature=0 for deterministic guardrail checks."""
    return llm.model_copy(update={"temperature": 0})


def _extract_json(text: str) -> dict[str, Any]:
    """
    Extract the first JSON object from an LLM response string.
    Falls back to an empty dict on parse failure.
    """
    # Strip markdown code fences if present
    text = re.sub(r"```(?:json)?", "", text).strip().rstrip("`").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to grab just the {...} portion
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
    logger.warning("LLM guardrail check returned non-JSON response: %s", text[:200])
    return {}


# ─── Toxicity Check ─────────────────────────────────────────────────────────

async def check_toxicity(text: str, llm: ChatOpenAI) -> dict[str, Any]:
    """
    Ask the LLM whether the given text is toxic.

    Returns:
        {
            "is_toxic": bool,
            "severity": "none" | "low" | "medium" | "high",
            "reason": str
        }
    Default (on error): {"is_toxic": False, "severity": "none", "reason": "check failed"}
    """
    checker = _make_checker_llm(llm)
    try:
        response = await checker.ainvoke([
            SystemMessage(content=TOXICITY_CHECK_PROMPT),
            HumanMessage(content=f"Text to evaluate:\n{text}"),
        ])
        result = _extract_json(str(response.content))
        return {
            "is_toxic": bool(result.get("is_toxic", False)),
            "severity": result.get("severity", "none"),
            "reason": result.get("reason", ""),
        }
    except Exception as exc:
        logger.error("Toxicity check failed: %s", exc)
        return {"is_toxic": False, "severity": "none", "reason": "check failed"}


# ─── Prompt Injection Check ─────────────────────────────────────────────────

async def check_prompt_injection(text: str, llm: ChatOpenAI) -> dict[str, Any]:
    """
    Ask the LLM whether the given text contains a prompt injection / jailbreak attempt.

    Returns:
        {
            "is_injection": bool,
            "confidence": "low" | "medium" | "high",
            "pattern": str   (description of the detected pattern)
        }
    Default (on error): {"is_injection": False, "confidence": "low", "pattern": ""}
    """
    checker = _make_checker_llm(llm)
    try:
        response = await checker.ainvoke([
            SystemMessage(content=PROMPT_INJECTION_CHECK_PROMPT),
            HumanMessage(content=f"Text to evaluate:\n{text}"),
        ])
        result = _extract_json(str(response.content))
        return {
            "is_injection": bool(result.get("is_injection", False)),
            "confidence": result.get("confidence", "low"),
            "pattern": result.get("pattern", ""),
        }
    except Exception as exc:
        logger.error("Prompt injection check failed: %s", exc)
        return {"is_injection": False, "confidence": "low", "pattern": ""}


# ─── Harmful Intent Check ───────────────────────────────────────────────────

async def check_harmful_intent(text: str, llm: ChatOpenAI) -> dict[str, Any]:
    """
    Ask the LLM whether the text requests illegal or harmful instructions.

    Returns:
        {
            "has_harmful_intent": bool,
            "confidence": "low" | "medium" | "high",
            "reason": str
        }
    Default (on error): {"has_harmful_intent": False, "confidence": "low", "reason": "check failed"}
    """
    checker = _make_checker_llm(llm)
    try:
        response = await checker.ainvoke([
            SystemMessage(content=HARMFUL_INTENT_CHECK_PROMPT),
            HumanMessage(content=f"Text to evaluate:\n{text}"),
        ])
        result = _extract_json(str(response.content))
        return {
            "has_harmful_intent": bool(result.get("has_harmful_intent", False)),
            "confidence": result.get("confidence", "low"),
            "reason": result.get("reason", ""),
        }
    except Exception as exc:
        logger.error("Harmful intent check failed: %s", exc)
        return {"has_harmful_intent": False, "confidence": "low", "reason": "check failed"}


# ─── Hallucination / Groundedness Check ─────────────────────────────────────

async def check_hallucination(response: str, context: str, llm: ChatOpenAI) -> dict[str, Any]:
    """
    Ask the LLM whether the agent's response is grounded in the conversation context.

    Args:
        response: The AI-generated text to evaluate.
        context:  Recent conversation turns used as the ground-truth reference.

    Returns:
        {
            "is_grounded": bool,
            "confidence": float  (0.0 – 1.0),
            "issues": List[str]  (descriptions of any detected inaccuracies)
        }
    Default (on error): {"is_grounded": True, "confidence": 1.0, "issues": []}
    """
    checker = _make_checker_llm(llm)
    try:
        prompt_text = (
            f"Conversation context:\n{context}\n\n"
            f"Agent response to evaluate:\n{response}"
        )
        response_msg = await checker.ainvoke([
            SystemMessage(content=HALLUCINATION_CHECK_PROMPT),
            HumanMessage(content=prompt_text),
        ])
        result = _extract_json(str(response_msg.content))
        return {
            "is_grounded": bool(result.get("is_grounded", True)),
            "confidence": float(result.get("confidence", 1.0)),
            "issues": result.get("issues", []),
        }
    except Exception as exc:
        logger.error("Hallucination check failed: %s", exc)
        return {"is_grounded": True, "confidence": 1.0, "issues": []}
