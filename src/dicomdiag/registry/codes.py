"""Finding registry: the single source of truth for every code a detector may emit."""

from __future__ import annotations

from dicomdiag.checks.base import FindingSpec

REGISTRY: dict[str, FindingSpec] = {
    "NO_DICM_MARKER": FindingSpec(
        code="NO_DICM_MARKER",
        category="container",
        severity="error",
        summary="Bytes 128-131 do not contain the 'DICM' prefix.",
        likely_causes=(
            "File is a raw dataset without a Part 10 header",
            "File was written by a tool that dropped the preamble",
            "File is truncated before byte 132",
        ),
        next_step="Check file size and the first 132 bytes; try parsing from offset 0 as a raw dataset.",
    ),
    "ELEMENT_LENGTH_OVERRUN": FindingSpec(
        code="ELEMENT_LENGTH_OVERRUN",
        category="structural",
        severity="fatal",
        summary="A data element's declared length extends past the end of the file.",
        likely_causes=(
            "File truncated during transfer or write",
            "Corrupted length field",
            "Wrong transfer syntax assumed (implicit vs explicit VR)",
        ),
        next_step="Compare declared length with remaining bytes; check the element's tag and VR.",
    ),
    "UNCLOSED_UNDEFINED_LENGTH": FindingSpec(
        code="UNCLOSED_UNDEFINED_LENGTH",
        category="structural",
        severity="fatal",
        summary="An undefined-length element never reaches its delimiter (FFFE,E0DD).",
        likely_causes=(
            "File truncated inside a sequence or encapsulated pixel data",
            "Sequence delimiter was stripped or corrupted",
            "Item delimiter missing inside a sequence",
        ),
        next_step="Inspect the sequence at the reported offset and check for the (FFFE,E0DD) delimiter.",
    ),
    "ODD_LENGTH_VALUE": FindingSpec(
        code="ODD_LENGTH_VALUE",
        category="structural",
        severity="warning",
        summary="A string-valued element has an odd length; DICOM values are padded to even length.",
        likely_causes=(
            "Padding byte stripped by a non-conformant writer",
            "Length field corrupted",
        ),
        next_step="Check the element at the reported offset; the following element will be misaligned by one byte.",
    ),
    "PARSE_LIMIT_EXCEEDED": FindingSpec(
        code="PARSE_LIMIT_EXCEEDED",
        category="structural",
        severity="fatal",
        summary="Parsing stopped because a configured resource limit was reached.",
        likely_causes=(
            "Sequence nesting deeper than the configured maximum",
            "More elements than the configured maximum (e.g. a decompression-style payload)",
            "Parse time budget exceeded on a very large or pathological file",
        ),
        next_step="Raise DICOMDIAG_MAX_ELEMENTS / DICOMDIAG_MAX_DEPTH / DICOMDIAG_PARSE_TIME_BUDGET_SEC if this file is legitimate, or treat it as hostile/corrupt.",
    ),
    "UNKNOWN": FindingSpec(
        code="UNKNOWN",
        category="structural",
        severity="warning",
        summary="An anomaly was detected that no registered check explains.",
        likely_causes=(
            "Unhandled edge case",
            "Trailing garbage at end of file",
            "Unrecognised VR bytes",
        ),
        next_step="Inspect the raw evidence and consider adding a registry entry.",
    ),
    "UNKNOWN_TRANSFER_SYNTAX": FindingSpec(
        code="UNKNOWN_TRANSFER_SYNTAX",
        category="transfer_syntax",
        severity="error",
        summary="The transfer syntax UID is not a registered DICOM transfer syntax.",
        likely_causes=(
            "Transfer syntax UID corrupted or mistyped in file meta",
            "File written with a private/experimental syntax",
            "Dataset parsed with the wrong assumed syntax",
        ),
        next_step="Compare the UID in evidence against the registry (list_failure_codes); check element (0002,0010).",
    ),
    "TRANSFER_SYNTAX_UNDETERMINED": FindingSpec(
        code="TRANSFER_SYNTAX_UNDETERMINED",
        category="transfer_syntax",
        severity="warning",
        summary="The dataset encoding could not be determined from file meta; an assumed encoding was used.",
        likely_causes=(
            "Raw dataset without a Part 10 file meta header",
            "File meta present but TransferSyntaxUID (0002,0010) missing",
            "Declared encoding does not parse but an alternative encoding does (see evidence.attempts)",
        ),
        next_step="Check evidence.assumed_encoding and evidence.attempts; if the file should have meta, restore (0002,0010).",
    ),
    "UNSUPPORTED_TRANSFER_SYNTAX": FindingSpec(
        code="UNSUPPORTED_TRANSFER_SYNTAX",
        category="transfer_syntax",
        severity="warning",
        summary="Transfer syntax is recognised but this server does not parse its dataset encoding (deflated datasets need inflation). This is a tool limitation, not necessarily file corruption.",
        likely_causes=(
            "Valid Deflated Explicit VR Little Endian file",
            "Dataset compressed with zlib per DICOM PS3.5",
        ),
        next_step="Inflate/transcode with pydicom or DCMTK (dcmdump), or re-save as Explicit VR Little Endian, then re-run diagnosis.",
    ),
    "DECODER_NOT_AVAILABLE": FindingSpec(
        code="DECODER_NOT_AVAILABLE",
        category="transfer_syntax",
        severity="warning",
        summary="Pixel data uses a compressed transfer syntax and no decoder is available here.",
        likely_causes=(
            "JPEG / JPEG-LS / JPEG 2000 / RLE compressed pixel data",
            "Decoder library not installed on this machine",
        ),
        next_step="Install one of the decoders in evidence.decoder_hints (pylibjpeg plugins, GDCM, or the matching DCMTK tool), or transcode the file to uncompressed Explicit VR Little Endian.",
    ),
    "MISSING_REQUIRED_ATTRIBUTE": FindingSpec(
        code="MISSING_REQUIRED_ATTRIBUTE",
        category="semantic",
        severity="error",
        summary="An attribute required for an image storage object is absent.",
        likely_causes=(
            "Writer omitted a mandatory attribute",
            "Header element lost during anonymisation or transcoding",
        ),
        next_step="Restore the attributes listed in evidence.missing.",
    ),
    "PIXEL_LENGTH_MISMATCH": FindingSpec(
        code="PIXEL_LENGTH_MISMATCH",
        category="semantic",
        severity="error",
        summary="Pixel Data length does not equal Rows x Columns x SamplesPerPixel x bytesPerSample x frames.",
        likely_causes=(
            "Rows, Columns or BitsAllocated has the wrong value",
            "Pixel Data truncated",
            "Multi-frame file missing NumberOfFrames or with a wrong value",
        ),
        next_step="Compare expected and actual byte counts in evidence; check NumberOfFrames.",
    ),
    "INCONSISTENT_ATTRIBUTE": FindingSpec(
        code="INCONSISTENT_ATTRIBUTE",
        category="semantic",
        severity="warning",
        summary="Related attributes contradict each other (see evidence.field).",
        likely_causes=(
            "Writer computed a derived attribute incorrectly",
            "Attribute edited by a tool that did not update its dependents",
            "File written for a different photometric interpretation or bit depth than declared",
        ),
        next_step="Compare evidence.expected vs evidence.actual for evidence.field; fix the attribute named in evidence.tags.",
    ),
    "SERIES_INCONSISTENCY": FindingSpec(
        code="SERIES_INCONSISTENCY",
        category="semantic",
        severity="warning",
        summary="Files in one series disagree with each other (see evidence.kind).",
        likely_causes=(
            "Missing or duplicated slices in the series",
            "Slices from different acquisitions mixed in one folder",
            "One slice transcoded with different Rows/Columns or spacing",
        ),
        next_step="Check evidence.kind: restore missing slices, remove duplicates, or separate the mismatched files.",
    ),
    "CHARACTER_SET_MISMATCH": FindingSpec(
        code="CHARACTER_SET_MISMATCH",
        category="encoding",
        severity="warning",
        summary="SpecificCharacterSet declares a character set that is not recognised.",
        likely_causes=(
            "Bogus or mistyped charset name in (0008,0005)",
            "Writer declared a charset it did not use",
        ),
        next_step="Check SpecificCharacterSet against known values (e.g. ISO_IR 100, ISO_IR 192 for UTF-8).",
    ),
}
