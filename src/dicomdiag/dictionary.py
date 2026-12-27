"""Tag -> VR / keyword lookup, delegating the DICOM dictionary to pydicom."""

from __future__ import annotations

from pydicom.datadict import dictionary_keyword, dictionary_VR

# Keywords whose values must never leave the machine in dump_tags output.
REDACTED_KEYWORDS = {
    "PatientName",
    "PatientID",
    "PatientBirthDate",
    "PatientSex",
    "OtherPatientIDs",
    "OtherPatientNames",
    "PatientAge",
    "PatientSize",
    "PatientWeight",
    "MedicalAlerts",
    "Allergies",
    "EthnicGroup",
    "AdditionalPatientHistory",
}

KEYWORD_TO_TAG: dict[str, tuple[int, int]] = {
    "TransferSyntaxUID": (0x0002, 0x0010),
    "SpecificCharacterSet": (0x0008, 0x0005),
    "SOPClassUID": (0x0008, 0x0016),
    "SOPInstanceUID": (0x0008, 0x0018),
    "Modality": (0x0008, 0x0060),
    "SeriesInstanceUID": (0x0020, 0x000E),
    "InstanceNumber": (0x0020, 0x0013),
    "ImageOrientationPatient": (0x0020, 0x0037),
    "NumberOfFrames": (0x0028, 0x0008),
    "Rows": (0x0028, 0x0010),
    "Columns": (0x0028, 0x0011),
    "SamplesPerPixel": (0x0028, 0x0002),
    "PhotometricInterpretation": (0x0028, 0x0004),
    "BitsAllocated": (0x0028, 0x0100),
    "BitsStored": (0x0028, 0x0101),
    "HighBit": (0x0028, 0x0102),
    "PixelRepresentation": (0x0028, 0x0103),
    "PlanarConfiguration": (0x0028, 0x0006),
    "PixelSpacing": (0x0028, 0x0030),
    "PixelData": (0x7FE0, 0x0010),
}


def tag_int(tag: tuple[int, int]) -> int:
    return (tag[0] << 16) | tag[1]


def format_tag(tag: tuple[int, int]) -> str:
    return f"({tag[0]:04X},{tag[1]:04X})"


def keyword_for(tag: tuple[int, int]) -> str | None:
    try:
        return dictionary_keyword(tag_int(tag))
    except KeyError:
        return None


def vr_for_tag(tag: tuple[int, int]) -> str | None:
    try:
        return dictionary_VR(tag_int(tag))
    except KeyError:
        return None
