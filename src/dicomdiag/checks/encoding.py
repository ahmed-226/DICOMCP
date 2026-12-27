from __future__ import annotations

import re

from dicomdiag.checks.base import FileContext, Finding

KNOWN_CHARSETS = {
    "ISO_IR 100",
    "ISO_IR 101",
    "ISO_IR 109",
    "ISO_IR 110",
    "ISO_IR 111",
    "ISO_IR 112",
    "ISO_IR 113",
    "ISO_IR 114",
    "ISO_IR 115",
    "ISO_IR 116",
    "ISO_IR 117",
    "ISO_IR 118",
    "ISO_IR 119",
    "ISO_IR 120",
    "ISO_IR 121",
    "ISO_IR 122",
    "ISO_IR 123",
    "ISO_IR 124",
    "ISO_IR 125",
    "ISO_IR 126",
    "ISO_IR 127",
    "ISO_IR 128",
    "ISO_IR 144",
    "ISO_IR 148",
    "ISO_IR 149",
    "ISO_IR 166",
    "ISO_IR 192",
    "GB18030",
    "GBK",
    "GB2312",
    "ISO 2022 IR 6",
    "ISO 2022 IR 13",
    "ISO 2022 IR 100",
    "ISO 2022 IR 101",
    "ISO 2022 IR 109",
    "ISO 2022 IR 110",
    "ISO 2022 IR 111",
    "ISO 2022 IR 112",
    "ISO 2022 IR 113",
    "ISO 2022 IR 114",
    "ISO 2022 IR 115",
    "ISO 2022 IR 116",
    "ISO 2022 IR 117",
    "ISO 2022 IR 118",
    "ISO 2022 IR 119",
    "ISO 2022 IR 120",
    "ISO 2022 IR 121",
    "ISO 2022 IR 122",
    "ISO 2022 IR 123",
    "ISO 2022 IR 124",
    "ISO 2022 IR 125",
    "ISO 2022 IR 126",
    "ISO 2022 IR 127",
    "ISO 2022 IR 128",
    "ISO 2022 IR 144",
    "ISO 2022 IR 148",
    "ISO 2022 IR 149",
    "ISO 2022 IR 166",
    "ISO 2022 IR 192",
    "JIS X 0208",
    "JIS X 0201",
}


def _is_known(token: str) -> bool:
    normalized = re.sub(r"\s+", " ", token.strip().upper()).replace("\\", "")
    return normalized in KNOWN_CHARSETS


def check_character_set(ctx: FileContext) -> list[Finding]:
    if ctx.unsupported_dataset_encoding:
        return []
    el = ctx.get_element("SpecificCharacterSet")
    if el is None or el.value is None:
        return []
    raw = el.value.decode("ascii", errors="replace").strip("\x00 ")
    if not raw:
        return []
    unknown = [t.strip() for t in raw.split("\\") if t.strip() and not _is_known(t.strip())]
    if not unknown:
        return []
    return [
        Finding(
            code="CHARACTER_SET_MISMATCH",
            offset=el.value_offset,
            tag="(0008,0005)",
            evidence={"declared": raw, "unknown_values": unknown},
        )
    ]
