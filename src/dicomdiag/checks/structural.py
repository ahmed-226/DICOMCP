from __future__ import annotations

from dicomdiag.checks.base import FileContext, Finding
from dicomdiag.dictionary import format_tag

STRING_VRS = {
    "AE",
    "AS",
    "CS",
    "DA",
    "DS",
    "DT",
    "IS",
    "LO",
    "LT",
    "PN",
    "SH",
    "ST",
    "TM",
    "UC",
    "UR",
    "UT",
    "UI",
}


def check_length_overrun(ctx: FileContext) -> list[Finding]:
    findings = []
    for el in ctx.elements:
        if el.undefined_length or el.tag == (0xFFFE, 0xE000):
            continue
        end = el.end_offset
        if end > len(ctx.data):
            findings.append(
                Finding(
                    code="ELEMENT_LENGTH_OVERRUN",
                    offset=el.value_offset,
                    tag=format_tag(el.tag),
                    evidence={
                        "declared_length": el.length,
                        "remaining_bytes": len(ctx.data) - el.value_offset,
                    },
                )
            )
    return findings


def check_unclosed_undefined_length(ctx: FileContext) -> list[Finding]:
    return [
        Finding(
            code="UNCLOSED_UNDEFINED_LENGTH",
            offset=el.header_offset,
            tag=format_tag(el.tag),
            evidence={"vr": el.vr, "value_offset": el.value_offset, "file_size": len(ctx.data)},
        )
        for el in ctx.elements
        if el.unclosed and el.tag != (0xFFFE, 0xE000)
    ]


def check_odd_length(ctx: FileContext) -> list[Finding]:
    return [
        Finding(
            code="ODD_LENGTH_VALUE",
            offset=el.value_offset,
            tag=format_tag(el.tag),
            evidence={"vr": el.vr, "declared_length": el.length},
        )
        for el in ctx.elements
        if not el.undefined_length and el.vr in STRING_VRS and el.length % 2 == 1
    ]


def check_parse_limit(ctx: FileContext) -> list[Finding]:
    if ctx.parse_limit_issue is None:
        return []
    return [
        Finding(
            code="PARSE_LIMIT_EXCEEDED",
            offset=ctx.parse_limit_issue.get("offset"),
            evidence=dict(ctx.parse_limit_issue),
        )
    ]


def check_unknown_parse_issue(ctx: FileContext) -> list[Finding]:
    return [
        Finding(code="UNKNOWN", offset=issue.get("offset"), evidence=dict(issue))
        for issue in ctx.unknown_issues
    ]
