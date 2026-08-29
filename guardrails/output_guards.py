"""
Output Guardrail
Runs three checks on every agent response before it is returned to the user:
  1. PII Sanitization         (regex — always redacts, never blocks)
  2. Content Moderation       (better_profanity + LLM for health-specific harm)
  3. Hallucination Detection  (LLM groundedness check — appends disclaimer, never blocks)
"""

import logging
from typing import List

from langchain_openai import ChatOpenAI

from .models import GuardrailResult
from .pii_patterns import scan_for_pii, redact_pii
from .llm_checks import check_toxicity, check_hallucination

logger = logging.getLogger(__name__)

_HALLUCINATION_DISCLAIMER = (
    "\n\n⚠️ Note: Please verify this information with a qualified healthcare professional."
)


class OutputGuardrail:
    """
    Orchestrates all output-side guardrail checks.

    Usage:
        guardrail = OutputGuardrail(llm)
        result = await guardrail.process(agent_response, conversation_context)
        # Always use result.sanitized_text as the final response
    """

    def __init__(self, llm: ChatOpenAI) -> None:
        self._llm = llm

    async def process(self, text: str, context: str = "") -> GuardrailResult:
        """
        Run all 3 output checks.  Always returns a safe version of the text:
          - PII is redacted
          - Toxic/harmful content is replaced with a safety notice
          - Potentially hallucinated content gets a disclaimer appended
        """
        violations: List[str] = []
        details: dict = {}
        action = "pass"
        sanitized = text

        # ── 1. PII Sanitization ───────────────────────────────────────────
        pii_types = scan_for_pii(sanitized)
        sanitized = redact_pii(sanitized)
        if pii_types:
            violations.append("output_pii_detected")
            details["output_pii_types"] = pii_types
            action = "redact"
            logger.info("[OutputGuardrail] PII redacted from output: %s", pii_types)

        # ── 2. Content Moderation ─────────────────────────────────────────
        try:
            from better_profanity import profanity  # type: ignore
            profanity.load_censor_words()
            has_profanity = profanity.contains_profanity(sanitized)
        except ImportError:
            has_profanity = False

        if has_profanity:
            tox_result = await check_toxicity(sanitized, self._llm)
            details["output_toxicity"] = tox_result
            severity = tox_result.get("severity", "none")
            if severity in ("high", "medium"):
                violations.append("output_toxic")
                action = "redact"
                sanitized = "[Content removed for safety. Please consult a qualified healthcare professional for guidance.]"
                logger.warning(
                    "[OutputGuardrail] Toxic output detected and replaced (severity=%s)", severity
                )

        # ── 3. Hallucination Detection ────────────────────────────────────
        if context:
            hall_result = await check_hallucination(sanitized, context, self._llm)
            details["hallucination"] = hall_result
            if not hall_result.get("is_grounded", True):
                violations.append("potential_hallucination")
                action = "warn" if action == "pass" else action
                sanitized = sanitized + _HALLUCINATION_DISCLAIMER
                logger.info(
                    "[OutputGuardrail] Hallucination disclaimer added (confidence=%.2f, issues=%s)",
                    hall_result.get("confidence", 0.0),
                    hall_result.get("issues", []),
                )

        # is_safe=True because we always return *some* cleaned output (never block output entirely)
        return GuardrailResult(
            is_safe=True,
            sanitized_text=sanitized,
            violations=violations,
            action=action,
            details=details,
        )
