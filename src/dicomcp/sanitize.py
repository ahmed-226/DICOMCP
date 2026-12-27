"""Sanitize file-derived text before it reaches tool output.

DICOM string values are attacker-controlled: they may contain control
characters, markup, or prompt-injection text aimed at the agent reading
the report. Sanitization strips control/format characters, escapes
markup-significant characters, and caps length. File-derived strings in
tool output are additionally flagged via ``untrusted_value``.
"""

from __future__ import annotations

import unicodedata
from typing import Any

DEFAULT_MAX_LENGTH = 128
HARD_MAX_DUMP_LENGTH = 512


def sanitize_text(value: str, max_length: int = DEFAULT_MAX_LENGTH) -> str:
    max_length = max(0, min(int(max_length), HARD_MAX_DUMP_LENGTH))
    cleaned = "".join(
        ch
        for ch in value
        if not (ord(ch) < 32 or 127 <= ord(ch) < 160 or unicodedata.category(ch) in ("Cc", "Cf"))
    )
    cleaned = cleaned.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if len(cleaned) > max_length:
        if max_length >= 3:
            cleaned = cleaned[: max_length - 3] + "..."
        else:
            cleaned = cleaned[:max_length]
    return cleaned


def sanitize_evidence(obj: Any, max_length: int = DEFAULT_MAX_LENGTH) -> Any:
    if isinstance(obj, str):
        return sanitize_text(obj, max_length)
    if isinstance(obj, dict):
        return {
            sanitize_text(str(k), max_length): sanitize_evidence(v, max_length)
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [sanitize_evidence(v, max_length) for v in obj]
    return obj
