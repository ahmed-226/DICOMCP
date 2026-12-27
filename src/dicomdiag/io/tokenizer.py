"""Byte-level DICOM tokenizer: walks data elements, records exact offsets.

Deliberately does NOT repair problems (unlike a normal reader): a length
overrun records the element and halts; an unclosed undefined-length element
is flagged ``unclosed``. Detectors turn these facts into findings.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

from dicomdiag.checks.base import UNDEFINED_LENGTH, FileContext, ParsedElement
from dicomdiag.config import read_allowed_file
from dicomdiag.dictionary import format_tag, vr_for_tag
from dicomdiag.io.reader import ByteReader, TruncatedReadError
from dicomdiag.registry.transfer_syntaxes import dataset_encoding

LONG_LENGTH_VRS = {
    "OB",
    "OD",
    "OF",
    "OL",
    "OV",
    "OW",
    "SQ",
    "SV",
    "UC",
    "UN",
    "UR",
    "UT",
    "UV",
}
KNOWN_VRS = {
    "AE",
    "AS",
    "AT",
    "CS",
    "DA",
    "DS",
    "DT",
    "FL",
    "FD",
    "IS",
    "LO",
    "LT",
    "OB",
    "OD",
    "OF",
    "OL",
    "OW",
    "PN",
    "SH",
    "SL",
    "SQ",
    "SS",
    "ST",
    "SV",
    "TM",
    "UC",
    "UI",
    "UL",
    "UN",
    "UR",
    "US",
    "UT",
    "UV",
}
ITEM = (0xFFFE, 0xE000)
ITEM_DELIMITER = (0xFFFE, 0xE00D)
SEQUENCE_DELIMITER = (0xFFFE, 0xE0DD)
PIXEL_DATA_TAG = (0x7FE0, 0x0010)
MAX_STORED_VALUE = 1 << 20
MAX_DEPTH = 50


@dataclass(frozen=True)
class ParseLimits:
    max_elements: int = 1_000_000
    max_depth: int = MAX_DEPTH
    time_budget_s: float = 10.0


def default_limits() -> ParseLimits:
    def _int_env(name: str, default: int) -> int:
        try:
            value = int(os.environ.get(name, ""))
            return value if value > 0 else default
        except ValueError:
            return default

    def _float_env(name: str, default: float) -> float:
        try:
            value = float(os.environ.get(name, ""))
            return value if value > 0 else default
        except ValueError:
            return default

    return ParseLimits(
        max_elements=_int_env("DICOMDIAG_MAX_ELEMENTS", 1_000_000),
        max_depth=_int_env("DICOMDIAG_MAX_DEPTH", MAX_DEPTH),
        time_budget_s=_float_env("DICOMDIAG_PARSE_TIME_BUDGET_SEC", 10.0),
    )


@dataclass(frozen=True)
class Encoding:
    explicit: bool
    endian: str = "<"


EXPLICIT_LE = Encoding(True, "<")


class Tokenizer:
    def __init__(
        self,
        data: bytes,
        limits: ParseLimits | None = None,
        forced_encoding: Encoding | None = None,
    ):
        self.reader = ByteReader(data)
        self.elements: list[ParsedElement] = []
        self.unknown_issues: list[dict] = []
        self.broken_offset: int | None = None
        self.last_valid_end = 0
        self.halted = False
        self.limits = limits if limits is not None else default_limits()
        self.forced_encoding = forced_encoding
        self.parse_limit_issue: dict | None = None
        self._start_time: float | None = None
        self._limit_calls = 0
        self.dataset_encoding_used: str | None = None
        self.unsupported_dataset_encoding = False

    def _check_limits(self, offset: int, depth: int) -> bool:
        """Return True when parsing must stop due to a resource limit."""
        if self.parse_limit_issue is not None:
            return True
        self._limit_calls += 1
        issue: dict | None = None
        if len(self.elements) >= self.limits.max_elements:
            issue = {
                "kind": "max_elements",
                "limit": self.limits.max_elements,
                "observed": len(self.elements),
                "offset": offset,
            }
        elif depth > self.limits.max_depth:
            issue = {
                "kind": "max_depth",
                "limit": self.limits.max_depth,
                "observed": depth,
                "offset": offset,
            }
        elif self._start_time is not None and (
            self._limit_calls == 1 or self._limit_calls % 256 == 0
        ):
            elapsed = time.monotonic() - self._start_time
            if elapsed >= self.limits.time_budget_s:
                issue = {
                    "kind": "time_budget",
                    "limit": self.limits.time_budget_s,
                    "observed": round(elapsed, 3),
                    "offset": offset,
                }
        if issue is not None:
            self.parse_limit_issue = issue
            self.broken_offset = offset
            self.halted = True
            return True
        return False

    # -- entry point -------------------------------------------------------
    def tokenize(self) -> FileContext:
        self._start_time = time.monotonic()
        data = self.reader.data
        start = self._start_offset()
        self.last_valid_end = start
        offset = start
        encoding = Encoding(False, "<") if self._looks_implicit_meta(start) else EXPLICIT_LE
        switched = False
        while offset < len(data) and not self.halted:
            if self.reader.remaining(offset) < 4:
                self.unknown_issues.append(
                    {
                        "kind": "trailing_bytes",
                        "offset": offset,
                        "remaining_bytes": self.reader.remaining(offset),
                    }
                )
                self.broken_offset = offset
                break
            if not switched:
                group = self.reader.u16(offset, encoding.endian)
                if group != 0x0002:
                    if self.forced_encoding is not None:
                        encoding = self.forced_encoding
                        self.dataset_encoding_used = _encoding_name(encoding)
                        switched = True
                        # fall through to parsing with the forced encoding
                        next_offset = self._parse_single(offset, encoding, bound=None, depth=0)
                        if next_offset <= offset:
                            break
                        offset = next_offset
                        continue
                    ts_uid = self._meta_transfer_syntax()
                    if ts_uid is None and self._looks_implicit(offset):
                        # Raw dataset without file meta: no transfer syntax to
                        # trust. If the first element's would-be VR bytes are
                        # not a known VR, it is an Implicit VR dataset.
                        encoding = Encoding(False, "<")
                    else:
                        info = dataset_encoding(ts_uid)
                        if info.deflated:
                            # Clean stop after file meta: report unsupported
                            # instead of parsing the zlib stream as elements.
                            self.unsupported_dataset_encoding = True
                            self.dataset_encoding_used = "deflated-explicit-le"
                            self.halted = True
                            break
                        encoding = Encoding(info.encoding == "explicit", info.endian)
                    self.dataset_encoding_used = _encoding_name(encoding)
                    switched = True
            next_offset = self._parse_single(offset, encoding, bound=None, depth=0)
            if next_offset <= offset:
                break
            offset = next_offset
        return FileContext(
            name="",
            data=data,
            elements=self.elements,
            unknown_issues=self.unknown_issues,
            broken_offset=self.broken_offset,
            last_valid_end=self.last_valid_end,
            parse_limit_issue=self.parse_limit_issue,
            transfer_syntax_determined=self._meta_transfer_syntax() is not None,
            dataset_encoding_used=self.dataset_encoding_used,
            assumed_encoding=self.dataset_encoding_used,
            unsupported_dataset_encoding=self.unsupported_dataset_encoding,
        )

    def _start_offset(self) -> int:
        data = self.reader.data
        if len(data) >= 132 and data[128:132] == b"DICM":
            return 132
        # DICM marker damaged/stripped but preamble+meta still in place:
        # element (0002,0000) starts at 132 in little endian.
        if len(data) >= 134 and self.reader.u16(132, "<") == 0x0002:
            return 132
        return 0

    def _looks_implicit_meta(self, offset: int) -> bool:
        """Some legacy writers (e.g. GDCM 1.0) encoded file meta as Implicit VR.

        Meta must be Explicit VR LE per Part 10, but reference readers accept
        the implicit form. Detect: (0002,0000) with 4-byte length 4 followed
        by another group-0002 element. Explicit meta has VR 'UL' at +4, so
        its u32 there is never 4.
        """
        if self.reader.remaining(offset) < 16:
            return False
        return (
            self.reader.u16(offset, "<") == 0x0002
            and self.reader.u16(offset + 2, "<") == 0x0000
            and self.reader.u32(offset + 4, "<") == 4
            and self.reader.u16(offset + 12, "<") == 0x0002
        )

    def _looks_implicit(self, offset: int) -> bool:
        if self.reader.remaining(offset) < 6:
            return False
        vr = self.reader.data[offset + 4 : offset + 6].decode("ascii", errors="replace")
        return vr not in KNOWN_VRS

    def _meta_transfer_syntax(self) -> str | None:
        for el in self.elements:
            if el.tag == (0x0002, 0x0010) and el.value is not None:
                return el.value.decode("ascii", errors="replace").strip("\x00 ") or None
        return None

    # -- single element ----------------------------------------------------
    def _parse_single(self, offset: int, enc: Encoding, bound: int | None, depth: int) -> int:
        data_len = len(self.reader.data)
        if self._check_limits(offset, depth):
            return offset
        try:
            tag = self.reader.tag(offset, enc.endian)
            if enc.explicit:
                vr: str | None = self.reader.slice(offset + 4, 2).decode("ascii", errors="replace")
                if vr in LONG_LENGTH_VRS:
                    length = self.reader.u32(offset + 8, enc.endian)
                    value_offset = offset + 12
                else:
                    length = self.reader.u16(offset + 6, enc.endian)
                    value_offset = offset + 8
                    if vr not in KNOWN_VRS and vr is not None and vr.isalpha():
                        # Letter-like but unregistered VR is a real anomaly.
                        # Non-letter bytes mean we probably mis-assumed the
                        # encoding; flagging every element would just flood.
                        self.unknown_issues.append(
                            {
                                "kind": "unknown_vr",
                                "offset": offset,
                                "tag": format_tag(tag),
                                "vr": vr,
                            }
                        )
            else:
                length = self.reader.u32(offset + 4, enc.endian)
                value_offset = offset + 8
                vr = vr_for_tag(tag)
        except TruncatedReadError:
            self.unknown_issues.append({"kind": "truncated_header", "offset": offset})
            self.broken_offset = offset
            self.halted = True
            return offset

        el = ParsedElement(
            tag=tag,
            vr=vr,
            length=length,
            value_offset=value_offset,
            header_offset=offset,
            endian=enc.endian,
            depth=depth,
        )
        self.elements.append(el)

        if length == UNDEFINED_LENGTH:
            el.undefined_length = True
            return self._parse_undefined_content(value_offset, el, enc, depth)

        end = value_offset + length
        if end > data_len or (bound is not None and end > bound):
            el.value = (
                self.reader.data[value_offset:data_len] if length <= MAX_STORED_VALUE else None
            )
            self.broken_offset = value_offset
            self.halted = True
            return end
        el.value = self.reader.data[value_offset:end] if length <= MAX_STORED_VALUE else None
        if vr == "SQ":
            self._parse_range(value_offset, end, enc, depth + 1, expect_items=True)
        if not self.halted:
            self.last_valid_end = max(self.last_valid_end, end)
        return end

    def _delimiter_advance(self, offset: int, enc: Encoding) -> int:
        """Advance past a delimitation item.

        Delimiters are 8 bytes (tag + length field) with a mandated length
        of 0. Some writers put garbage there (e.g. 0xFFFFFFFF, GDCM bug
        files); reference readers ignore the field, so we advance 8 bytes
        and record the anomaly instead of jumping by the bogus length.
        """
        declared = self.reader.u32(offset + 4, enc.endian)
        if declared != 0:
            self.unknown_issues.append(
                {
                    "kind": "delimiter_length_nonzero",
                    "offset": offset,
                    "declared_length": declared,
                }
            )
        return offset + 8

    # -- ranges / items ------------------------------------------------------
    def _parse_range(
        self, offset: int, end: int, enc: Encoding, depth: int, expect_items: bool = False
    ) -> int:
        while offset < end and not self.halted:
            if self.reader.remaining(offset) < 4:
                self.unknown_issues.append({"kind": "truncated_header", "offset": offset})
                self.broken_offset = offset
                self.halted = True
                break
            tag = self.reader.tag(offset, enc.endian)
            if tag == ITEM:
                offset = self._parse_item(offset, enc, depth, bound=end, pixel_fragment=False)
            elif tag in (ITEM_DELIMITER, SEQUENCE_DELIMITER):
                try:
                    offset = self._delimiter_advance(offset, enc)
                except TruncatedReadError:
                    self.halted = True
                    break
            elif expect_items:
                self.unknown_issues.append(
                    {
                        "kind": "expected_item",
                        "offset": offset,
                        "tag": format_tag(tag),
                    }
                )
                self.broken_offset = offset
                self.halted = True
                break
            else:
                offset = self._parse_single(offset, enc, bound=end, depth=depth)
        return offset

    def _parse_item(
        self, offset: int, enc: Encoding, depth: int, bound: int | None, pixel_fragment: bool
    ) -> int:
        if self._check_limits(offset, depth):
            return offset
        length = self.reader.u32(offset + 4, enc.endian)
        item = ParsedElement(
            tag=ITEM,
            vr=None,
            length=length,
            value_offset=offset + 8,
            header_offset=offset,
            endian=enc.endian,
            depth=depth,
        )
        self.elements.append(item)
        if length == UNDEFINED_LENGTH:
            item.undefined_length = True
            if pixel_fragment:
                self.unknown_issues.append({"kind": "undefined_length_fragment", "offset": offset})
                self.broken_offset = offset
                self.halted = True
                return offset
            next_offset, closed = self._parse_until_delimiter(
                offset + 8, ITEM_DELIMITER, enc, depth + 1, bound
            )
            item.unclosed = not closed
            return next_offset
        end = offset + 8 + length
        if end > len(self.reader.data):
            self.broken_offset = offset + 8
            self.halted = True
            return end
        if not pixel_fragment:
            self._parse_range(offset + 8, end, enc, depth + 1, expect_items=False)
        if not self.halted:
            self.last_valid_end = max(self.last_valid_end, end)
        return end

    def _parse_until_delimiter(
        self, offset: int, delimiter: tuple[int, int], enc: Encoding, depth: int, bound: int | None
    ) -> tuple[int, bool]:
        limit = bound if bound is not None else len(self.reader.data)
        while offset < limit and not self.halted:
            if self.reader.remaining(offset) < 4:
                return offset, False
            tag = self.reader.tag(offset, enc.endian)
            if tag == delimiter:
                try:
                    return self._delimiter_advance(offset, enc), True
                except TruncatedReadError:
                    return offset, False
            if tag == SEQUENCE_DELIMITER:
                return offset, False
            offset = self._parse_single(offset, enc, bound=bound, depth=depth)
        return offset, False

    def _parse_undefined_content(
        self, offset: int, owner: ParsedElement, enc: Encoding, depth: int
    ) -> int:
        if owner.vr == "UN":
            # CP-246 legacy encoding: undefined-length UN content is a
            # sequence of items encoded in Implicit VR Little Endian.
            enc = Encoding(False, "<")
        is_pixel = owner.tag == PIXEL_DATA_TAG
        encapsulated_total = 0
        while not self.halted:
            if offset >= len(self.reader.data) or self.reader.remaining(offset) < 8:
                owner.unclosed = True
                self.broken_offset = offset
                self.halted = True
                break
            tag = self.reader.tag(offset, enc.endian)
            if tag == SEQUENCE_DELIMITER:
                try:
                    next_offset = self._delimiter_advance(offset, enc)
                except TruncatedReadError:
                    owner.unclosed = True
                    self.halted = True
                    break
                if is_pixel:
                    owner.encapsulated_bytes = encapsulated_total
                if not self.halted:
                    self.last_valid_end = max(self.last_valid_end, next_offset)
                return next_offset
            if tag != ITEM:
                owner.unclosed = True
                self.broken_offset = offset
                self.halted = True
                break
            item_length = self.reader.u32(offset + 4, enc.endian)
            if is_pixel and item_length != UNDEFINED_LENGTH:
                encapsulated_total += item_length
            offset = self._parse_item(offset, enc, depth + 1, bound=None, pixel_fragment=is_pixel)
            if owner.undefined_length and self.halted:
                # _parse_item halted (overrun/unclosed item): owner never closed.
                if any(e.unclosed for e in self.elements if e.tag == ITEM):
                    owner.unclosed = True
                break
        if is_pixel and encapsulated_total:
            owner.encapsulated_bytes = encapsulated_total
        return offset


def _encoding_name(enc: Encoding) -> str:
    if enc.explicit:
        return "explicit-be" if enc.endian == ">" else "explicit-le"
    return "implicit-be" if enc.endian == ">" else "implicit-le"


def _is_clean_parse(ctx: FileContext) -> bool:
    if ctx.parse_limit_issue is not None or ctx.broken_offset is not None:
        return False
    if ctx.last_valid_end != len(ctx.data):
        return False
    return all(el.vr is None or el.vr in KNOWN_VRS or " or " in el.vr for el in ctx.elements)


def _attempt_record(ctx: FileContext) -> dict:
    return {
        "clean": _is_clean_parse(ctx),
        "elements": len(ctx.elements),
        "broken_offset": ctx.broken_offset,
    }


def tokenize_bytes(
    data: bytes, limits: ParseLimits | None = None, forced_encoding: Encoding | None = None
) -> FileContext:
    ctx = Tokenizer(data, limits=limits, forced_encoding=forced_encoding).tokenize()
    if forced_encoding is not None or ctx.unsupported_dataset_encoding:
        return ctx
    uid = ctx.get_str("TransferSyntaxUID")
    if uid is not None and _is_clean_parse(ctx):
        return ctx
    # Phase 2.2: no meta transfer syntax, or the declared/default encoding
    # did not parse cleanly. Try the remaining standard encodings; adopt a
    # uniquely clean one and mark the syntax undetermined (warning-level).
    attempts: dict[str, dict] = {}
    declared = ctx.dataset_encoding_used
    if declared:
        attempts[declared] = _attempt_record(ctx)
    adopted, adopted_name = ctx, declared
    for enc in (Encoding(True, "<"), Encoding(True, ">"), Encoding(False, "<")):
        name = _encoding_name(enc)
        if name == declared:
            continue
        candidate = Tokenizer(data, limits=limits, forced_encoding=enc).tokenize()
        attempts[name] = _attempt_record(candidate)
        if _is_clean_parse(candidate) and not _is_clean_parse(adopted):
            adopted, adopted_name = candidate, name
    if adopted is not ctx or uid is None:
        adopted.transfer_syntax_determined = False
        adopted.assumed_encoding = adopted_name
        adopted.encoding_attempts = attempts
    return adopted


def load_context(path: str | Path) -> FileContext:
    # Enforces the allowlist + size cap (Phase 0.1) before any parsing.
    data = read_allowed_file(path)
    ctx = tokenize_bytes(data)
    ctx.name = Path(path).name
    return ctx
