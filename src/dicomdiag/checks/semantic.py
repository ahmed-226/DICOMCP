from __future__ import annotations

import struct

from dicomdiag.checks.base import FileContext, Finding
from dicomdiag.dictionary import KEYWORD_TO_TAG, format_tag
from dicomdiag.registry.transfer_syntaxes import lookup

IMAGE_STORAGE_SOP_CLASSES = {
    "1.2.840.10008.5.1.4.1.1.1": "CR Image Storage",
    "1.2.840.10008.5.1.4.1.1.2": "CT Image Storage",
    "1.2.840.10008.5.1.4.1.1.2.1": "Enhanced CT Image Storage",
    "1.2.840.10008.5.1.4.1.1.3.1": "Ultrasound Multi-frame Image Storage",
    "1.2.840.10008.5.1.4.1.1.4": "MR Image Storage",
    "1.2.840.10008.5.1.4.1.1.4.1": "Enhanced MR Image Storage",
    "1.2.840.10008.5.1.4.1.1.6": "Ultrasound Image Storage",
    "1.2.840.10008.5.1.4.1.1.6.1": "Enhanced Ultrasound Image Storage",
    "1.2.840.10008.5.1.4.1.1.7": "Secondary Capture Image Storage",
}

REQUIRED_IMAGE_ATTRIBUTES = (
    "SOPClassUID",
    "SOPInstanceUID",
    "Modality",
    "SamplesPerPixel",
    "PhotometricInterpretation",
    "Rows",
    "Columns",
    "BitsAllocated",
    "PixelRepresentation",
    "PixelData",
)


def check_required_attributes(ctx: FileContext) -> list[Finding]:
    if ctx.unsupported_dataset_encoding:
        return []  # dataset not parsed (e.g. deflated); see transfer findings
    sop_class = ctx.get_str("SOPClassUID")
    is_image = sop_class in IMAGE_STORAGE_SOP_CLASSES or ctx.get_element("PixelData") is not None
    if not is_image:
        return []
    missing = [kw for kw in REQUIRED_IMAGE_ATTRIBUTES if ctx.get_element(kw) is None]
    if not missing:
        return []
    return [
        Finding(
            code="MISSING_REQUIRED_ATTRIBUTE",
            evidence={
                "missing": missing,
                "missing_tags": [format_tag(KEYWORD_TO_TAG[kw]) for kw in missing],
                "sop_class_uid": sop_class,
            },
        )
    ]


def expected_pixel_bytes(ctx: FileContext) -> int | None:
    rows = ctx.get_int("Rows")
    cols = ctx.get_int("Columns")
    bits = ctx.get_int("BitsAllocated")
    if rows is None or cols is None or bits is None:
        return None
    samples = ctx.get_int("SamplesPerPixel", default=1) or 1
    frames = ctx.get_int("NumberOfFrames", default=1) or 1
    if bits == 1:
        return (rows * cols * samples * frames + 7) // 8
    if bits < 8:
        return (rows * cols * samples * frames * bits + 7) // 8
    return rows * cols * samples * (bits // 8) * frames


def check_pixel_length(ctx: FileContext) -> list[Finding]:
    if ctx.unsupported_dataset_encoding:
        return []
    px = ctx.get_element("PixelData")
    if px is None or px.undefined_length:
        return []
    ts = lookup(ctx.get_str("TransferSyntaxUID"))
    if ts is not None and ts.compressed:
        return []  # encapsulated length is not comparable; see DECODER_NOT_AVAILABLE
    expected = expected_pixel_bytes(ctx)
    if expected is None:
        return []  # MISSING_REQUIRED_ATTRIBUTE reports the cause instead
    if px.length != expected:
        return [
            Finding(
                code="PIXEL_LENGTH_MISMATCH",
                offset=px.value_offset,
                tag="(7FE0,0010)",
                evidence={
                    "expected": expected,
                    "actual": px.length,
                    "rows": ctx.get_int("Rows"),
                    "columns": ctx.get_int("Columns"),
                    "bits_allocated": ctx.get_int("BitsAllocated"),
                    "samples_per_pixel": ctx.get_int("SamplesPerPixel", default=1),
                    "number_of_frames": ctx.get_int("NumberOfFrames", default=1),
                },
            )
        ]
    return []


_MONO_PHOTOMETRICS = {"MONOCHROME1", "MONOCHROME2", "PALETTE COLOR"}
_COLOR_PHOTOMETRICS = {"RGB", "YBR_FULL", "YBR_FULL_422", "YBR_ICT", "YBR_RCT"}


def check_cross_field_consistency(ctx: FileContext) -> list[Finding]:
    if ctx.unsupported_dataset_encoding:
        return []
    findings: list[Finding] = []

    def add(field: str, element, expected, actual, tags: list[str]) -> None:
        findings.append(
            Finding(
                code="INCONSISTENT_ATTRIBUTE",
                offset=element.value_offset if element is not None else None,
                tag=format_tag(element.tag) if element is not None else None,
                evidence={"field": field, "expected": expected, "actual": actual, "tags": tags},
            )
        )

    bits_alloc = ctx.get_int("BitsAllocated")
    bits_stored = ctx.get_int("BitsStored")
    high_bit = ctx.get_int("HighBit")
    if bits_stored is not None and bits_alloc is not None and bits_stored > bits_alloc:
        add(
            "BitsStored_at_most_BitsAllocated",
            ctx.get_element("BitsStored"),
            f"at_most_{bits_alloc}",
            bits_stored,
            [format_tag(KEYWORD_TO_TAG[kw]) for kw in ("BitsStored", "BitsAllocated")],
        )
    if high_bit is not None and bits_stored is not None and high_bit != bits_stored - 1:
        add(
            "HighBit_equals_BitsStored_minus_1",
            ctx.get_element("HighBit"),
            bits_stored - 1,
            high_bit,
            [format_tag(KEYWORD_TO_TAG[kw]) for kw in ("HighBit", "BitsStored")],
        )

    photometric = ctx.get_str("PhotometricInterpretation")
    samples = ctx.get_int("SamplesPerPixel", default=1)
    if photometric in _MONO_PHOTOMETRICS and samples != 1:
        add(
            "SamplesPerPixel_for_PhotometricInterpretation",
            ctx.get_element("SamplesPerPixel"),
            1,
            samples,
            [
                format_tag(KEYWORD_TO_TAG[kw])
                for kw in ("PhotometricInterpretation", "SamplesPerPixel")
            ],
        )
    if photometric in _COLOR_PHOTOMETRICS and samples is not None and samples != 3:
        add(
            "SamplesPerPixel_for_PhotometricInterpretation",
            ctx.get_element("SamplesPerPixel"),
            3,
            samples,
            [
                format_tag(KEYWORD_TO_TAG[kw])
                for kw in ("PhotometricInterpretation", "SamplesPerPixel")
            ],
        )
    if (
        photometric in _COLOR_PHOTOMETRICS
        and samples is not None
        and samples > 1
        and ctx.get_element("PlanarConfiguration") is None
    ):
        add(
            "PlanarConfiguration_required",
            ctx.get_element("SamplesPerPixel"),
            "present",
            None,
            [format_tag(KEYWORD_TO_TAG[kw]) for kw in ("PlanarConfiguration", "SamplesPerPixel")],
        )

    group_len_el = ctx.get_element_by_tag((0x0002, 0x0000))
    if group_len_el is not None and group_len_el.value is not None and len(group_len_el.value) >= 4:
        declared = struct.unpack_from(group_len_el.endian + "I", group_len_el.value)[0]
        first_dataset = next(
            (el for el in ctx.elements if el.depth == 0 and el.tag[0] != 0x0002), None
        )
        meta_end = first_dataset.header_offset if first_dataset is not None else len(ctx.data)
        actual = meta_end - group_len_el.end_offset
        if declared != actual:
            add("FileMetaGroupLength", group_len_el, actual, declared, ["(0002,0000)"])
    return findings
