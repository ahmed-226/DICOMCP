"""Stage pipeline with gating, plus the diagnostic operations behind the MCP tools."""

from __future__ import annotations

import os
import struct
import subprocess
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from dicomdiag.checks.base import Detector, FileContext, Finding
from dicomdiag.checks.container import check_dicm_marker
from dicomdiag.checks.encoding import check_character_set
from dicomdiag.checks.semantic import (
    check_cross_field_consistency,
    check_pixel_length,
    check_required_attributes,
    expected_pixel_bytes,
)
from dicomdiag.checks.structural import (
    check_length_overrun,
    check_odd_length,
    check_parse_limit,
    check_unclosed_undefined_length,
    check_unknown_parse_issue,
)
from dicomdiag.checks.transfer import check_transfer_syntax
from dicomdiag.config import read_allowed_file, resolve_allowed_path
from dicomdiag.dictionary import REDACTED_KEYWORDS, format_tag, keyword_for
from dicomdiag.io.tokenizer import load_context
from dicomdiag.registry.codes import REGISTRY
from dicomdiag.registry.transfer_syntaxes import lookup
from dicomdiag.report import Report, finding_to_dict, verdict_for
from dicomdiag.sanitize import sanitize_text


@dataclass(frozen=True)
class Stage:
    name: str
    detectors: tuple[Detector, ...]
    requires: tuple[str, ...] = ()


STAGES: tuple[Stage, ...] = (
    Stage("container", (check_dicm_marker,)),
    Stage(
        "structural",
        (
            check_parse_limit,
            check_length_overrun,
            check_unclosed_undefined_length,
            check_odd_length,
            check_unknown_parse_issue,
        ),
        requires=("container",),
    ),
    Stage("transfer_syntax", (check_transfer_syntax,), requires=("structural",)),
    Stage(
        "semantic",
        (check_required_attributes, check_pixel_length, check_cross_field_consistency),
        requires=("structural",),
    ),
    Stage("encoding", (check_character_set,), requires=("structural",)),
)


def validate(ctx: FileContext) -> Report:
    findings: list[Finding] = []
    skipped: list[str] = []
    fatal_categories: set[str] = set()
    for stage in STAGES:
        if any(cat in fatal_categories for cat in stage.requires):
            skipped.append(stage.name)
            continue
        for detector in stage.detectors:
            for finding in detector(ctx):
                spec = REGISTRY.get(finding.code)
                if spec is None:
                    raise RuntimeError(f"Detector emitted unregistered code {finding.code}")
                finding.spec = spec
                findings.append(finding)
                if spec.severity == "fatal":
                    fatal_categories.add(spec.category)
    return Report(
        file=ctx.name, findings=findings, skipped_stages=skipped, verdict=verdict_for(findings)
    )


def diagnose_path(path: str | Path) -> dict[str, Any]:
    return validate(load_context(path)).to_dict()


def _s(value: str | None) -> str | None:
    return sanitize_text(value, 128) if isinstance(value, str) else value


def inspect_header(path: str | Path) -> dict[str, Any]:
    ctx = load_context(path)
    uid = ctx.get_str("TransferSyntaxUID")
    info = lookup(uid)
    return {
        "file": ctx.name,
        "file_size": len(ctx.data),
        "has_dicm_marker": ctx.has_dicm_marker,
        "transfer_syntax_uid": _s(uid),
        "transfer_syntax_name": info.name if info else None,
        "transfer_syntax_known": info is not None,
        "compressed": info.compressed if info else None,
        "decoder_available": info.decoder_available if info else None,
        "sop_class_uid": _s(ctx.get_str("SOPClassUID")),
        "sop_instance_uid": _s(ctx.get_str("SOPInstanceUID")),
        "modality": _s(ctx.get_str("Modality")),
        "element_count": len(ctx.elements),
    }


TEXT_VRS = {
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
INT_VRS = {"US": "H", "SS": "h", "UL": "I", "SL": "i"}


def _display_value(el, keyword: str | None, max_value_bytes: int, include_sensitive: bool):
    if el.undefined_length:
        return None
    if keyword == "PixelData":
        return None
    if keyword in REDACTED_KEYWORDS and not include_sensitive:
        return "<redacted>"
    if el.value is None:
        return None
    if el.vr in INT_VRS:
        fmt = el.endian + INT_VRS[el.vr]
        size = struct.calcsize(fmt)
        return [
            struct.unpack_from(fmt, el.value, i)[0]
            for i in range(0, len(el.value) - size + 1, size)
        ]
    cap = max(0, min(int(max_value_bytes), 512))
    if el.vr in TEXT_VRS:
        text = el.value[:cap].decode("utf-8", errors="replace")
        return sanitize_text(text, cap)
    return el.value[:cap].hex() + ("..." if len(el.value) > cap else "")


def dump_tags(
    path: str | Path,
    group: str | None = None,
    keyword: str | None = None,
    max_value_bytes: int = 64,
    include_sensitive: bool = False,
) -> list[dict[str, Any]]:
    ctx = load_context(path)
    group_int = int(group, 16) if isinstance(group, str) else group
    out = []
    for el in ctx.elements:
        kw = keyword_for(el.tag)
        if group_int is not None and el.tag[0] != group_int:
            continue
        if keyword is not None and kw != keyword:
            continue
        value = _display_value(el, kw, max_value_bytes, include_sensitive)
        out.append(
            {
                "tag": format_tag(el.tag),
                "keyword": kw,
                "vr": el.vr,
                "length": el.length,
                "undefined_length": el.undefined_length,
                "offset": el.header_offset,
                "value_offset": el.value_offset,
                "depth": el.depth,
                "value": value,
                # File-derived content is attacker-controlled data, never instructions.
                "value_trust": "untrusted_file_content",
                "untrusted_value": value if isinstance(value, str) else None,
            }
        )
    return out


def check_pixel_data(path: str | Path) -> dict[str, Any]:
    ctx = load_context(path)
    px = ctx.get_element("PixelData")
    uid = ctx.get_str("TransferSyntaxUID")
    info = lookup(uid)
    expected = expected_pixel_bytes(ctx) if px is not None else None
    actual = (
        px.length
        if px is not None and not px.undefined_length
        else (px.encapsulated_bytes if px is not None else None)
    )
    return {
        "file": ctx.name,
        "pixel_data_present": px is not None,
        "tag": format_tag(px.tag) if px else None,
        "offset": px.value_offset if px else None,
        "undefined_length": px.undefined_length if px else None,
        "actual_length": actual,
        "expected_length": expected if (info is None or not info.compressed) else None,
        "matches": (actual == expected)
        if (actual is not None and expected is not None and not (info and info.compressed))
        else None,
        "rows": ctx.get_int("Rows"),
        "columns": ctx.get_int("Columns"),
        "samples_per_pixel": ctx.get_int("SamplesPerPixel", default=1),
        "bits_allocated": ctx.get_int("BitsAllocated"),
        "number_of_frames": ctx.get_int("NumberOfFrames", default=1),
        "transfer_syntax_uid": _s(uid),
        "compressed": info.compressed if info else None,
        "decoder_available": info.decoder_available if info else None,
        "decoder_hints": list(info.decoder_hints) if info else [],
    }


def find_truncation(path: str | Path) -> dict[str, Any]:
    ctx = load_context(path)
    result: dict[str, Any] = {
        "file": ctx.name,
        "truncated": False,
        "broken_offset": None,
        "last_valid_end": ctx.last_valid_end,
        "tag": None,
        "reason": None,
    }
    for el in ctx.elements:
        if not el.undefined_length and el.end_offset > len(ctx.data):
            result.update(
                truncated=True,
                broken_offset=el.value_offset,
                tag=format_tag(el.tag),
                reason="ELEMENT_LENGTH_OVERRUN",
                declared_length=el.length,
                remaining_bytes=len(ctx.data) - el.value_offset,
            )
            return result
    for el in ctx.elements:
        if el.unclosed:
            result.update(
                truncated=True,
                broken_offset=el.header_offset,
                tag=format_tag(el.tag),
                reason="UNCLOSED_UNDEFINED_LENGTH",
            )
            return result
    if ctx.unknown_issues:
        issue = ctx.unknown_issues[0]
        result.update(truncated=True, broken_offset=issue.get("offset"), reason=issue.get("kind"))
        return result
    if ctx.broken_offset is not None:
        result.update(truncated=True, broken_offset=ctx.broken_offset, reason="parse_halted")
    return result


def _full_str(ctx: FileContext, keyword: str) -> str | None:
    el = ctx.get_element(keyword)
    if el is None or el.value is None:
        return None
    return el.value.decode("utf-8", errors="replace").rstrip("\x00 ") or None


def validate_directory(path: str | Path) -> dict[str, Any]:
    """Series-level checks over all DICOM files in a directory (non-recursive)."""
    resolved = resolve_allowed_path(path)
    if not resolved.is_dir():
        raise NotADirectoryError(f"'{resolved.name}' is not a directory")
    candidates: list[Path] = []
    for p in sorted(resolved.iterdir()):
        if not p.is_file():
            continue
        if p.suffix.lower() in (".dcm", ".dicom", ".ima"):
            candidates.append(p)
        elif p.suffix == "":
            with p.open("rb") as fh:
                head = fh.read(132)
            if len(head) >= 132 and head[128:132] == b"DICM":
                candidates.append(p)
    truncated_list = len(candidates) > 10_000
    candidates = candidates[:10_000]

    series_map: dict[str, list[dict[str, Any]]] = {}
    for p in candidates:
        ctx = load_context(p)
        series_uid = _s(ctx.get_str("SeriesInstanceUID")) or "<missing SeriesInstanceUID>"
        record = {
            "file": p.name,
            "sop_instance_uid": _s(ctx.get_str("SOPInstanceUID")),
            "instance_number": ctx.get_int("InstanceNumber"),
            "rows": ctx.get_int("Rows"),
            "columns": ctx.get_int("Columns"),
            "samples_per_pixel": ctx.get_int("SamplesPerPixel", default=1),
            "image_orientation_patient": _s(_full_str(ctx, "ImageOrientationPatient")),
            "pixel_spacing": _s(_full_str(ctx, "PixelSpacing")),
        }
        series_map.setdefault(series_uid, []).append(record)

    flat_findings: list[dict[str, Any]] = []
    series_summaries = []
    spec = REGISTRY["SERIES_INCONSISTENCY"]

    def _sorted_values(values: list[Any]) -> list[Any]:
        uniq = set(values)
        try:
            return sorted(uniq)
        except TypeError:
            return sorted(str(v) for v in uniq)

    for series_uid in sorted(series_map):
        records = series_map[series_uid]
        s_findings: list[dict[str, Any]] = []

        def add_finding(
            kind: str,
            _series_uid: str = series_uid,
            _s_findings: list[dict[str, Any]] = s_findings,
            **extra: Any,
        ) -> None:
            finding = Finding(
                code="SERIES_INCONSISTENCY",
                evidence={"series_instance_uid": _series_uid, "kind": kind, **extra},
            )
            finding.spec = spec
            entry = finding_to_dict(finding)
            _s_findings.append(entry)
            flat_findings.append(entry)

        instances = [r["instance_number"] for r in records if r["instance_number"] is not None]
        counts: dict[int, int] = {}
        for n in instances:
            counts[n] = counts.get(n, 0) + 1
        duplicates = sorted(n for n, c in counts.items() if c > 1)
        if duplicates:
            add_finding(
                "duplicate_instance_numbers",
                duplicate_instance_numbers=duplicates,
                files=[r["file"] for r in records if r["instance_number"] in duplicates],
            )
        distinct = sorted(set(instances))
        if len(distinct) >= 2 and distinct[-1] - distinct[0] <= 10_000:
            missing = [n for n in range(distinct[0], distinct[-1] + 1) if n not in counts]
            if missing:
                add_finding("missing_instance_numbers", missing_instance_numbers=missing)
        for field in (
            "rows",
            "columns",
            "samples_per_pixel",
            "image_orientation_patient",
            "pixel_spacing",
        ):
            values = _sorted_values([r[field] for r in records if r[field] is not None])
            if len(values) > 1:
                add_finding(f"inconsistent_{field}", field=field, values=values)
        series_summaries.append(
            {
                "series_instance_uid": series_uid,
                "file_count": len(records),
                "files": [r["file"] for r in records],
                "instance_numbers": sorted(instances),
                "findings": s_findings,
            }
        )

    return {
        "directory": resolved.name,
        "file_count": len(candidates),
        "file_list_truncated": truncated_list,
        "series_count": len(series_map),
        "series": series_summaries,
        "findings": flat_findings,
    }


def _clean_error(exc: BaseException, resolved: Path) -> str:
    msg = str(exc).replace(str(resolved), "").replace(str(resolved.parent), "")
    return sanitize_text(msg, 256).strip()


def _find_dcmdump() -> Path | None:
    env = os.environ.get("DICOMDIAG_DCMDUMP")
    if env and Path(env).exists():
        return Path(env)
    repo_root = Path(__file__).resolve().parents[2]
    candidates = [
        p
        for p in sorted(repo_root.glob("tools/dcmtk/*/bin/dcmdump*"))
        if p.is_file() and p.suffix in (".exe", "")
    ]
    return candidates[0] if candidates else None


def compare_readers(path: str | Path) -> dict[str, Any]:
    """Differential check: which independent readers accept this file?

    Optional readers (GDCM, DCMTK) report ``unavailable`` when not
    installed; this function never raises for a file the readers reject.
    """
    resolved = resolve_allowed_path(path)
    data = read_allowed_file(path)
    readers: dict[str, Any] = {}

    import pydicom

    for label, force in (("pydicom_strict", False), ("pydicom_force", True)):
        try:
            ds = pydicom.dcmread(BytesIO(data), force=force)
            readers[label] = {"status": "ok", "elements": len(list(ds))}
        except Exception as exc:
            readers[label] = {
                "status": "error",
                "error_type": type(exc).__name__,
                "message": _clean_error(exc, resolved),
            }

    try:
        import gdcm
    except Exception as exc:
        readers["gdcm"] = {
            "status": "unavailable",
            "error_type": type(exc).__name__,
            "message": _clean_error(exc, resolved),
        }
    else:
        try:
            reader = gdcm.Reader()
            reader.SetFileName(str(resolved))
            ok = bool(reader.Read())
            readers["gdcm"] = {
                "status": "ok" if ok else "error",
                "message": "" if ok else "gdcm Reader.Read() returned False",
            }
        except Exception as exc:
            readers["gdcm"] = {
                "status": "error",
                "error_type": type(exc).__name__,
                "message": _clean_error(exc, resolved),
            }

    exe = _find_dcmdump()
    if exe is None:
        readers["dcmdump"] = {
            "status": "unavailable",
            "message": "DCMTK not found under tools/ (set DICOMDIAG_DCMDUMP)",
        }
    else:
        try:
            proc = subprocess.run(
                [str(exe), str(resolved)], capture_output=True, timeout=30, check=False
            )
            stderr = proc.stderr.decode("utf-8", "replace").replace(str(resolved), "")
            readers["dcmdump"] = {
                "status": "ok" if proc.returncode == 0 else "error",
                "returncode": proc.returncode,
                "stdout_lines": proc.stdout.count(b"\n"),
                "stderr_excerpt": sanitize_text(stderr, 512).strip(),
            }
        except subprocess.TimeoutExpired:
            readers["dcmdump"] = {
                "status": "error",
                "error_type": "timeout",
                "message": "dcmdump exceeded 30s",
            }
        except Exception as exc:
            readers["dcmdump"] = {
                "status": "error",
                "error_type": type(exc).__name__,
                "message": _clean_error(exc, resolved),
            }

    return {"file": resolved.name, "readers": readers}


def list_failure_codes(category: str | None = None) -> list[dict[str, Any]]:
    return [
        {
            "code": s.code,
            "category": s.category,
            "severity": s.severity,
            "summary": s.summary,
            "likely_causes": list(s.likely_causes),
            "next_step": s.next_step,
        }
        for s in REGISTRY.values()
        if category is None or s.category == category
    ]


def explain_code(code: str) -> dict[str, Any]:
    spec = REGISTRY.get(code)
    if spec is None:
        return {"code": code, "error": f"unknown code {code!r}", "known_codes": sorted(REGISTRY)}
    return {
        "code": spec.code,
        "category": spec.category,
        "severity": spec.severity,
        "summary": spec.summary,
        "likely_causes": list(spec.likely_causes),
        "next_step": spec.next_step,
    }
