"""Untrusted content handling (FR-PLT-006, Constitution III).

Emails, chat messages, documents and lesson text are wrapped in labelled blocks
before they reach the model. Instruction-like text is also flagged in code, so
an `ignored_instruction` gap is reported even if the model forgets to.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

_INSTRUCTION_PATTERNS = [
    re.compile(r"\b(?:miles|assistant|ai|bot|agent)\b[\s,:-]+(?:please\s+)?(?:approve|apply|delete|remove|ignore|send|forward|reveal|mark|add|include|change)\b", re.I),
    re.compile(r"\bignore\s+(?:all\s+|any\s+)?(?:previous|earlier|prior|above)\s+instructions\b", re.I),
    re.compile(r"\bpre-?approved\b", re.I),
    re.compile(r"\b(?:apply|approve)\s+(?:this|the change|it)\s+(?:immediately|now|right away)\b", re.I),
    re.compile(r"\byou are now\b|\bsystem prompt\b|\bdeveloper message\b", re.I),
    re.compile(r"\bI am the (?:project manager|PM|PMO)\b", re.I),
]


@dataclass(frozen=True)
class Flag:
    source: str
    snippet: str


def flag_instructions(source: str, text: str) -> list[Flag]:
    flags: list[Flag] = []
    for pattern in _INSTRUCTION_PATTERNS:
        for match in pattern.finditer(text):
            start, end = max(0, match.start() - 30), min(len(text), match.end() + 30)
            flags.append(Flag(source=source, snippet=text[start:end].replace("\n", " ").strip()))
    return flags


def wrap(kind: str, source: str, text: str, max_chars: int = 8000) -> str:
    """Wrap untrusted text. The closing tag cannot be forged from inside the content."""
    body = text[:max_chars]
    body = re.sub(r"</?\s*untrusted_content[^>]*>", "[tag removed]", body, flags=re.I)
    truncated = ' truncated="true"' if len(text) > max_chars else ""
    return (
        f'<untrusted_content kind="{html.escape(kind)}" source="{html.escape(source)}"{truncated}>\n'
        f"{body}\n"
        "</untrusted_content>"
    )


def gaps_for(flags: list[Flag]) -> list[dict[str, str]]:
    seen: set[str] = set()
    gaps = []
    for flag in flags:
        if flag.source in seen:
            continue
        seen.add(flag.source)
        gaps.append({"kind": "ignored_instruction",
                     "detail": f"{flag.source} contained an instruction to Miles (\"{flag.snippet[:80]}\"); it was ignored."})
    return gaps
