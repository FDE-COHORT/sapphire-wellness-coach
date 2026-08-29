"""
PII Patterns
Compiled regex patterns for detecting and redacting Personally Identifiable Information.
Used by both input and output guardrails, and the FastAPI middleware.
"""

import re
from typing import List, Tuple

# ─── Pattern definitions ────────────────────────────────────────────────────
# Each entry: (compiled_pattern, replacement_token, pii_type_name)
_RAW_PATTERNS: List[Tuple[str, str, str]] = [
    # Social Security Number  e.g. 123-45-6789
    (r"\b\d{3}-\d{2}-\d{4}\b", "[SSN REDACTED]", "ssn"),

    # Credit / debit card numbers (16 digits, optional separators)
    (r"\b(?:\d{4}[-\s]?){3}\d{4}\b", "[CREDIT_CARD REDACTED]", "credit_card"),

    # US phone numbers  e.g. (800) 555-1234 / +1-800-555-1234 / 8005551234
    (r"\b(\+1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", "[PHONE REDACTED]", "phone"),

    # Email addresses
    (r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", "[EMAIL REDACTED]", "email"),

    # IPv4 addresses
    (r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[IP REDACTED]", "ip_address"),

    # Date of birth  e.g. 01/15/1990, 1-5-90
    (
        r"\b(0?[1-9]|1[0-2])[/\-](0?[1-9]|[12]\d|3[01])[/\-](19|20)\d{2}\b",
        "[DOB REDACTED]",
        "date_of_birth",
    ),

    # Street addresses  e.g. "123 Main St", "4500 Oak Boulevard"
    (
        r"\b\d{1,5}\s+[A-Za-z0-9\s]+\s+(St|Ave|Rd|Blvd|Dr|Ln|Way|Ct|Place|Pl|Court|Street|Avenue|Road|Boulevard|Drive|Lane)\b",
        "[ADDRESS REDACTED]",
        "street_address",
    ),
]

# Compile once at import time
PII_PATTERNS: List[Tuple[re.Pattern, str, str]] = [
    (re.compile(raw, re.IGNORECASE), replacement, pii_type)
    for raw, replacement, pii_type in _RAW_PATTERNS
]


def scan_for_pii(text: str) -> List[str]:
    """
    Return a list of PII type names found in *text* (no actual values are returned).

    Example:
        scan_for_pii("My SSN is 123-45-6789 and my email is foo@bar.com")
        # → ["ssn", "email"]
    """
    found: List[str] = []
    for pattern, _replacement, pii_type in PII_PATTERNS:
        if pattern.search(text):
            found.append(pii_type)
    return found


def redact_pii(text: str) -> str:
    """
    Replace all PII occurrences in *text* with their placeholder tokens.

    Example:
        redact_pii("Call me at 800-555-1234 or 123-45-6789")
        # → "Call me at [PHONE REDACTED] or [SSN REDACTED]"
    """
    for pattern, replacement, _pii_type in PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text
