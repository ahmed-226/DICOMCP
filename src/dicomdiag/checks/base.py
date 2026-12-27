"""Core data model shared by parser, detectors and runner."""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from dicomdiag.dictionary import KEYWORD_TO_TAG

Category = Literal["container", "structural", "transfer_syntax", "semantic", "encoding"]
Severity = Literal["fatal", "error", "warning", "info"]

UNDEFINED_LENGTH = 0xFFFFFFFF


@dataclass(frozen=True)
class FindingSpec:
    code: str
    category: Category
    severity: Severity
    summary: str
    likely_causes: tuple[str, ...]
    next_step: str


@dataclass
class Finding:
    code: str
    offset: int | None = None
    tag: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    spec: FindingSpec | None = None


@dataclass
class ParsedElement:
    tag: tuple[int, int]
    vr: str | None
    length: int
    value_offset: int
    header_offset: int = 0
    value: bytes | None = None
    undefined_length: bool = False
    unclosed: bool = False
    endian: str = "<"
    depth: int = 0
    encapsulated_bytes: int | None = None

    @property
    def end_offset(self) -> int:
        return self.value_offset + self.length


@dataclass
class FileContext:
    name: str
    data: bytes
    elements: list[ParsedElement] = field(default_factory=list)
    unknown_issues: list[dict[str, Any]] = field(default_factory=list)
    broken_offset: int | None = None
    last_valid_end: int = 0
    parse_limit_issue: dict[str, Any] | None = None
    # Set during Phase 2 encoding trials for meta-less datasets.
    transfer_syntax_determined: bool = True
    dataset_encoding_used: str | None = None
    assumed_encoding: str | None = None
    encoding_attempts: dict[str, Any] = field(default_factory=dict)
    unsupported_dataset_encoding: bool = False

    @property
    def has_dicm_marker(self) -> bool:
        return len(self.data) >= 132 and self.data[128:132] == b"DICM"

    def get_element_by_tag(self, tag: tuple[int, int]) -> ParsedElement | None:
        for el in self.elements:
            if el.tag == tag and el.depth == 0:
                return el
        for el in self.elements:  # raw dataset: everything is depth 0 anyway
            if el.tag == tag:
                return el
        return None

    def get_element(self, keyword: str) -> ParsedElement | None:
        tag = KEYWORD_TO_TAG.get(keyword)
        return self.get_element_by_tag(tag) if tag else None

    def get_str(self, keyword: str, default: str | None = None) -> str | None:
        el = self.get_element(keyword)
        if el is None or el.value is None:
            return default
        text = el.value.decode("utf-8", errors="replace")
        return text.strip("\x00 ").split("\\")[0].strip() or default

    def get_int(self, keyword: str, default: int | None = None) -> int | None:
        el = self.get_element(keyword)
        if el is None or el.value is None:
            return default
        raw = el.value
        try:
            if el.vr in ("US",) and len(raw) >= 2:
                return struct.unpack_from(el.endian + "H", raw)[0]
            if el.vr in ("SS",) and len(raw) >= 2:
                return struct.unpack_from(el.endian + "h", raw)[0]
            if el.vr in ("UL",) and len(raw) >= 4:
                return struct.unpack_from(el.endian + "I", raw)[0]
            if el.vr in ("SL",) and len(raw) >= 4:
                return struct.unpack_from(el.endian + "i", raw)[0]
            text = raw.decode("ascii", errors="replace").strip("\x00 ").split("\\")[0]
            return int(text) if text else default
        except (struct.error, ValueError):
            return default


class Detector(Protocol):
    def __call__(self, ctx: FileContext) -> list[Finding]: ...
