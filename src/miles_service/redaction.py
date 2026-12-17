"""Remove customer details before a lesson is shared (FR-CLO-004, CHK-16).

Deterministic and conservative: it replaces known customer terms, member
names, email addresses and phone numbers. The model is asked to write without
customer names too, but this step does not depend on it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_CANDIDATE = re.compile(r"(?<![\w-])\+?\d[\d ().-]{7,}\d(?![\w-])")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _term_pattern(term: str) -> re.Pattern[str]:
    words = [re.escape(w) for w in term.split()]
    return re.compile(r"(?<!\w)" + r"[\s-]+".join(words) + r"(?:'s|’s)?(?!\w)", re.IGNORECASE)


def redact(text: str, customer_terms: Iterable[str] = (), member_names: Iterable[str] = ()) -> tuple[str, int]:
    """Return (redacted_text, number_of_replacements)."""
    count = 0

    def sub(pattern: re.Pattern[str], placeholder: str, value: str) -> str:
        nonlocal count
        value, n = pattern.subn(placeholder, value)
        count += n
        return value

    text = sub(EMAIL, "[EMAIL]", text)
    for term in sorted({t.strip() for t in customer_terms if t and t.strip()}, key=len, reverse=True):
        text = sub(_term_pattern(term), "[CUSTOMER]", text)
    for name in sorted({n.strip() for n in member_names if n and n.strip()}, key=len, reverse=True):
        text = sub(_term_pattern(name), "[PERSON]", text)

    def phone(match: re.Match[str]) -> str:
        nonlocal count
        raw = match.group(0)
        digits = sum(ch.isdigit() for ch in raw)
        if digits < 9 or ISO_DATE.match(raw):
            return raw
        count += 1
        return "[PHONE]"

    text = PHONE_CANDIDATE.sub(phone, text)
    return text, count
