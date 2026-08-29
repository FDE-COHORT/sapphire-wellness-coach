"""
Guardrails Models
Shared data structures for input and output guardrail results
"""

from dataclasses import dataclass, field
from typing import List


@dataclass
class GuardrailResult:
    """Result returned by any guardrail check"""
    is_safe: bool                          # True if the text passed all checks
    sanitized_text: str                    # PII-redacted / moderated version of the text
    violations: List[str] = field(default_factory=list)  # e.g. ["pii_detected", "toxic_language"]
    action: str = "pass"                   # "pass" | "block" | "redact" | "warn"
    details: dict = field(default_factory=dict)           # Extra metadata from each check
