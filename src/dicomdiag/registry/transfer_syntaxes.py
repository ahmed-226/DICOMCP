"""Known transfer syntax UIDs. Compressed syntaxes are detected, not decoded."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class TransferSyntaxInfo:
    uid: str
    name: str
    encoding: Literal["explicit", "implicit"]
    endian: str  # "<" little, ">" big
    compressed: bool = False
    decoder_available: bool = True
    deflated: bool = False
    decoder_hints: tuple[str, ...] = ()


_JPEG_HINTS = ("pip install pylibjpeg pylibjpeg-libjpeg-turbo", "DCMTK dcmdjpeg", "GDCM gdcmconv")
_JPEGLS_HINTS = ("pip install pylibjpeg pylibjpeg-libjpeg (CharLS)", "DCMTK dcmdjpls", "GDCM")
_JPEG2000_HINTS = ("pip install pylibjpeg pylibjpeg-openjpeg", "DCMTK dcmdjpeg2000", "GDCM")
_RLE_HINTS = ("pip install pylibjpeg pylibjpeg-rle", "DCMTK dcmdjpeg", "GDCM")

IMPLICIT_LE = TransferSyntaxInfo("1.2.840.10008.1.2", "Implicit VR Little Endian", "implicit", "<")
EXPLICIT_LE = TransferSyntaxInfo(
    "1.2.840.10008.1.2.1", "Explicit VR Little Endian", "explicit", "<"
)
EXPLICIT_BE = TransferSyntaxInfo("1.2.840.10008.1.2.2", "Explicit VR Big Endian", "explicit", ">")

TRANSFER_SYNTAXES: dict[str, TransferSyntaxInfo] = {
    info.uid: info
    for info in (
        IMPLICIT_LE,
        EXPLICIT_LE,
        EXPLICIT_BE,
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.1.99",
            "Deflated Explicit VR Little Endian",
            "explicit",
            "<",
            False,
            False,
            deflated=True,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.50",
            "JPEG Baseline (Process 1)",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEG_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.51",
            "JPEG Extended (Process 2 & 4)",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEG_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.57",
            "JPEG Lossless (Process 14)",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEG_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.70",
            "JPEG-LS Lossless",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEGLS_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.71", "JPEG-LS", "explicit", "<", True, False, False, _JPEGLS_HINTS
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.80",
            "JPEG 2000 Lossless Only",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEG2000_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.81",
            "JPEG 2000",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEG2000_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.90",
            "JPEG 2000 Lossless (based on 91)",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEG2000_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.4.91",
            "JPEG 2000 (based on 93)",
            "explicit",
            "<",
            True,
            False,
            False,
            _JPEG2000_HINTS,
        ),
        TransferSyntaxInfo(
            "1.2.840.10008.1.2.5", "RLE Lossless", "explicit", "<", True, False, False, _RLE_HINTS
        ),
    )
}


def lookup(uid: str | None) -> TransferSyntaxInfo | None:
    return TRANSFER_SYNTAXES.get(uid) if uid else None


def dataset_encoding(uid: str | None) -> TransferSyntaxInfo:
    """Encoding of the dataset after file meta; explicit LE fallback if unknown."""
    info = lookup(uid)
    if info is not None:
        return info
    return EXPLICIT_LE
