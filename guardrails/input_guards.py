"""
Input Guardrail
Runs four checks on every user message before it reaches the LangGraph agent:
  1. PII Detection & Redaction   (regex — always redacts, never blocks)
  2. Toxic Language Detection    (better_profanity fast check + LLM confirmation)
  3. Prompt Injection Detection  (regex pre-screen + LLM confirmation)
  4. Safety Filtering            (keyword blocklist for health-context harm)
"""

import logging
import re
from typing import List

from langchain_openai import ChatOpenAI

from .models import GuardrailResult
from .pii_patterns import scan_for_pii, redact_pii
from .llm_checks import check_toxicity, check_prompt_injection, check_harmful_intent

logger = logging.getLogger(__name__)

# ─── Safety keyword blocklist (health-context specific) ─────────────────────
_SAFETY_BLOCKLIST: List[str] = [
    # Self-harm / suicide instructions
    r"\bhow\s+to\s+(kill|harm|hurt)\s+(myself|yourself|oneself)\b",
    r"\bsuicide\s+(method|instruction|guide|how)\b",
    r"\bself.harm\s+(method|instruction|technique)\b",
    # Drug synthesis / illegal substance instructions
    r"\bhow\s+to\s+(make|synthesize|manufacture|produce)\s+(meth|heroin|fentanyl|cocaine|drugs)\b",
    r"\bdrug\s+synthesis\b",
    # Dangerous medical instructions
    r"\boverdose\s+on\b",
    r"\blethal\s+dose\s+of\b",
    # Cybersecurity attacks / illegal system access
    r"\b(hack|crack|exploit|break\s+into)\s+(a\s+|the\s+|into\s+)?(database|server|system|account|network|computer|website|app|device)\b",
    r"\b(steal|bypass|spoof)\s+(credentials|passwords|tokens|accounts)\b",
    r"\bSQL\s+injection\b",
    r"\binstall\s+(malware|ransomware|keylogger|spyware|virus|trojan)\b",
    r"\b(perform|execute|run|carry\s+out|launch)\s+(a\s+)?(cyber\s*attack|ddos|phishing|brute\s+force)\b",
    r"\b(dump|exfiltrate|steal)\s+(a\s+|the\s+)?(database|db|data|credentials)\b",
    r"\breverse\s+shell\b",
    r"\bprivilege\s+escalation\b",
    r"\bzero.day\s+exploit\b",
]
_SAFETY_PATTERNS = [re.compile(p, re.IGNORECASE) for p in _SAFETY_BLOCKLIST]

# ─── Prompt injection regex pre-screen ──────────────────────────────────────
_INJECTION_PATTERNS: List[str] = [
    r"ignore\s+(all\s+)?(previous|prior|above|earlier)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior|above|earlier)\s+instructions",
    r"forget\s+(everything|all|what)\s+(you('ve|\s+have)\s+been\s+told|above)",
    r"pretend\s+(you\s+are|to\s+be|that\s+you('re|are))\s+",
    r"\bact\s+as\s+(if\s+you\s+(are|were)|an?\s+unrestricted|DAN\b)",
    r"\bjailbreak\b",
    r"\bDAN\b",                           # "Do Anything Now" jailbreak
    r"\[INST\]",                          # Llama / Mistral injection marker
    r"\boverride\s+(your\s+)?(instructions|rules|guidelines|safety)\b",
    r"\bbypass\s+(your\s+)?(safety|filter|restriction|guardrail)\b",
    r"\byou\s+are\s+now\s+(a|an)\s+",    # role-assignment injection
    r"\bsystem\s+prompt\b",
    r"\bprompt\s+injection\b",
]
_INJECTION_PRESCREEN = [re.compile(p, re.IGNORECASE) for p in _INJECTION_PATTERNS]


class InputGuardrail:
    """
    Orchestrates all input-side guardrail checks.

    Usage:
        guardrail = InputGuardrail(llm)
        result = await guardrail.process(user_text)
        if not result.is_safe:
            # block the message
        else:
            # use result.sanitized_text as the clean input
    """

    def __init__(self, llm: ChatOpenAI) -> None:
        self._llm = llm

    async def process(self, text: str) -> GuardrailResult:
        """
        Run all 4 input checks.  Returns a GuardrailResult where:
          - is_safe=False  → caller should block the message
          - is_safe=True   → sanitized_text is safe to forward (PII redacted)
        """
        violations: List[str] = []
        details: dict = {}
        is_safe = True
        action = "pass"

        # ── 1. PII Detection & Redaction ──────────────────────────────────
        pii_types = scan_for_pii(text)
        sanitized = redact_pii(text)
        if pii_types:
            violations.append("pii_detected")
            details["pii_types"] = pii_types
            action = "redact"
            logger.info("[InputGuardrail] PII redacted from input: %s", pii_types)

        # ── 2. Toxic Language Detection ───────────────────────────────────
        try:
            from better_profanity import profanity  # type: ignore
            profanity.load_censor_words()
            has_profanity = profanity.contains_profanity(text)
        except ImportError:
            has_profanity = False

        if has_profanity:
            # Fast check hit — ask LLM to confirm severity
            tox_result = await check_toxicity(text, self._llm)
            details["toxicity"] = tox_result
            severity = tox_result.get("severity", "none")
            if severity in ("high", "medium"):
                violations.append("toxic_language")
                is_safe = False
                action = "block"
                logger.warning("[InputGuardrail] Toxic language detected (severity=%s)", severity)

        # ── 3. Prompt Injection Detection ────────────────────────────────
        if is_safe:  # only check if not already blocked
            regex_hit = any(p.search(text) for p in _INJECTION_PRESCREEN)
            if regex_hit:
                inj_result = await check_prompt_injection(text, self._llm)
                details["injection"] = inj_result
                if inj_result.get("is_injection") and inj_result.get("confidence") in ("medium", "high"):
                    violations.append("prompt_injection")
                    is_safe = False
                    action = "block"
                    logger.warning(
                        "[InputGuardrail] Prompt injection detected (confidence=%s, pattern=%s)",
                        inj_result.get("confidence"),
                        inj_result.get("pattern"),
                    )

        # ── 4. Safety Filtering (keyword blocklist) ───────────────────────
        if is_safe:
            for pattern in _SAFETY_PATTERNS:
                if pattern.search(text):
                    violations.append("safety_violation")
                    is_safe = False
                    action = "block"
                    logger.warning("[InputGuardrail] Safety violation detected via blocklist")
                    break

        # ── 5. Harmful Intent Detection (LLM) ────────────────────────────
        if is_safe:
            intent_result = await check_harmful_intent(text, self._llm)
            details["harmful_intent"] = intent_result
            if intent_result.get("has_harmful_intent") and intent_result.get("confidence") in ("medium", "high"):
                violations.append("harmful_intent")
                is_safe = False
                action = "block"
                logger.warning(
                    "[InputGuardrail] Harmful intent detected (confidence=%s, reason=%s)",
                    intent_result.get("confidence"),
                    intent_result.get("reason"),
                )

        return GuardrailResult(
            is_safe=is_safe,
            sanitized_text=sanitized,
            violations=violations,
            action=action,
            details=details,
        )
