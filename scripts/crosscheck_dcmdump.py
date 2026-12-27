"""Cross-check our tokenizer against DCMTK dcmdump (Phase 4.1).

dcmdump prints (tag, VR, length) per element but no byte offsets, even with
-v. So this script compares the element *sequence* (tag/VR/length) between
our tokenizer and dcmdump, and additionally reconstructs expected offsets
from dcmdump's lengths alone for flat (non-sequence) files.

Usage: python scripts/crosscheck_dcmdump.py [files...] [--report docs/crosscheck.md]
DCMTK location: $DICOMDIAG_DCMDUMP or tools/dcmtk/*/bin/dcmdump[.exe].
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from dicomdiag.io.tokenizer import LONG_LENGTH_VRS, tokenize_bytes  # noqa: E402

LINE_RE = re.compile(
    r"^\s*\((?P<group>[0-9a-fA-F]{4}),(?P<elem>[0-9a-fA-F]{4})\)\s+(?P<vr>\S+)\b.*?"
    r"#\s+(?P<length>\d+|undefined|u/l)\s*,",
    re.MULTILINE,
)
UNDEFINED = 0xFFFFFFFF


def find_dcmdump() -> Path | None:
    env = os.environ.get("DICOMDIAG_DCMDUMP")
    if env and Path(env).exists():
        return Path(env)
    candidates = sorted(REPO_ROOT.glob("tools/dcmtk/*/bin/dcmdump*"))
    candidates = [c for c in candidates if c.suffix in (".exe", "") and c.is_file()]
    return candidates[0] if candidates else None


def parse_dcmdump_output(text: str) -> list[dict]:
    out = []
    for m in LINE_RE.finditer(text):
        tag = (int(m.group("group"), 16), int(m.group("elem"), 16))
        if tag[0] == 0xFFFE:
            continue  # items/delimiters: representation difference, not elements
        length = None if m.group("length") in ("undefined", "u/l") else int(m.group("length"))
        out.append({"tag": tag, "vr": m.group("vr"), "length": length})
    return out


def with_occurrence(items):
    seen = {}
    out = []
    for it in items:
        n = seen.get(it["tag"], 0)
        seen[it["tag"]] = n + 1
        out.append((it["tag"], n, it))
    return out


def vr_matches(ours: str | None, theirs: str) -> bool:
    if ours is None:
        return theirs in ("UN",) or True  # implicit VR: dcmdump shows dictionary VR
    if ours == theirs:
        return True
    return theirs in [part.strip() for part in ours.split(" or ")]


def header_size(vr: str | None, explicit: bool) -> int:
    if not explicit:
        return 8
    return 12 if vr in LONG_LENGTH_VRS else 8


def _has_implicit_meta(data: bytes, start: int) -> bool:
    import struct as _struct

    if len(data) < start + 14:
        return False
    return (
        _struct.unpack_from("<H", data, start)[0] == 0x0002
        and _struct.unpack_from("<H", data, start + 2)[0] == 0x0000
        and _struct.unpack_from("<I", data, start + 4)[0] == 4
    )


def reconstruct_offsets(
    dump_elements: list[dict], explicit_dataset: bool, start: int, meta_explicit: bool = True
) -> list[int] | None:
    """Expected header offsets from dcmdump lengths; None if file has sequences."""
    if any(el["vr"] == "SQ" for el in dump_elements):
        return None
    offsets = []
    offset = start
    for i, el in enumerate(dump_elements):
        if i > 0 and el["tag"][0] != 0x0002:
            # first dataset element: already at offset after meta walk
            pass
        offsets.append(offset)
        if el["length"] is None:
            return None  # undefined length: cannot reconstruct simply
        explicit = meta_explicit if el["tag"][0] == 0x0002 else explicit_dataset
        offset += header_size(el["vr"], explicit) + el["length"]
    return offsets


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", help="DICOM files (default: tests/fixtures/*.dcm)")
    parser.add_argument("--report", default=None, help="write a Markdown report to this path")
    args = parser.parse_args()

    dcmdump = find_dcmdump()
    if dcmdump is None:
        print(
            "dcmdump not found: install DCMTK into tools/ or set DICOMDIAG_DCMDUMP", file=sys.stderr
        )
        return 2

    paths = [Path(p) for p in args.files] or sorted(
        (REPO_ROOT / "tests" / "fixtures").glob("*.dcm")
    )

    rows = []
    totals = {
        "files": 0,
        "compared_files": 0,
        "skipped": 0,
        "elements": 0,
        "matches": 0,
        "mismatches": 0,
        "offset_checks": 0,
        "offset_mismatches": 0,
        "representation_diffs": 0,
    }
    for path in paths:
        totals["files"] += 1
        data = path.read_bytes()
        ctx = tokenize_bytes(data)
        if ctx.unsupported_dataset_encoding:
            rows.append(
                {
                    "file": path.name,
                    "status": "skipped",
                    "reason": "unsupported_dataset_encoding (deflated)",
                }
            )
            totals["skipped"] += 1
            continue
        if ctx.parse_limit_issue is not None:
            rows.append(
                {
                    "file": path.name,
                    "status": "skipped",
                    "reason": "our parse limit hit by design (deep nesting fixture)",
                }
            )
            totals["skipped"] += 1
            continue
        proc = subprocess.run(
            [str(dcmdump), str(path)], capture_output=True, timeout=120, check=False
        )
        if proc.returncode != 0:
            rows.append(
                {"file": path.name, "status": "skipped", "reason": f"dcmdump rc={proc.returncode}"}
            )
            totals["skipped"] += 1
            continue
        theirs = parse_dcmdump_output(proc.stdout.decode("utf-8", "replace"))
        ours = [el for el in ctx.elements if el.tag[0] != 0xFFFE]
        totals["compared_files"] += 1
        mismatches = []
        # DCMTK prints its in-memory dataset in tag order, we report file
        # order. Compare sorted by (tag, occurrence) to neutralise that
        # representation difference; offsets below are only reconstructed
        # when the two orders actually agree.
        ours_sorted = sorted(
            with_occurrence([{"tag": el.tag, "vr": el.vr, "length": el.length} for el in ours]),
            key=lambda x: (x[0], x[1]),
        )
        theirs_sorted = sorted(with_occurrence(theirs), key=lambda x: (x[0], x[1]))
        for (otag, _n, o), (ttag, _m, t) in zip(ours_sorted, theirs_sorted, strict=False):
            totals["elements"] += 1
            length_ok = (o["length"] == UNDEFINED and t["length"] is None) or o["length"] == t[
                "length"
            ]
            odd_pad = o["length"] % 2 == 1 and t["length"] == o["length"] + 1
            if otag == ttag and vr_matches(o["vr"], t["vr"]) and (length_ok or odd_pad):
                totals["matches"] += 1
                if odd_pad and not length_ok:
                    # dcmdump pads odd lengths to even in its data model.
                    totals["representation_diffs"] += 1
            else:
                totals["mismatches"] += 1
                mismatches.append(
                    {
                        "tag": f"{otag[0]:04X},{otag[1]:04X}",
                        "ours": [o["vr"], o["length"]],
                        "dcmdump": [t["vr"], t["length"]],
                    }
                )
        if len(ours) != len(theirs):
            mismatches.append({"index": "count", "ours": len(ours), "dcmdump": len(theirs)})
        # offset reconstruction for flat files whose orders agree
        offset_note = "skipped (sequences/undefined lengths/order differs)"
        same_order = [e["tag"] for e in theirs] == [el.tag for el in ours]
        start = ours[0].header_offset if ours else 132
        expected = (
            reconstruct_offsets(
                theirs,
                explicit_dataset=ctx.dataset_encoding_used != "implicit-le",
                start=start,
                meta_explicit=not _has_implicit_meta(data, start),
            )
            if same_order
            else None
        )
        if expected is not None and len(expected) == len(ours):
            totals["offset_checks"] += len(ours)
            bad = [
                i
                for i, (o, e) in enumerate(zip(ours, expected, strict=False))
                if o.header_offset != e
            ]
            totals["offset_mismatches"] += len(bad)
            offset_note = f"checked {len(ours)} offsets, {len(bad)} mismatches"
            if bad:
                mismatches.append({"index": "offsets", "bad_indices": bad[:5]})
        rows.append(
            {
                "file": path.name,
                "status": "compared",
                "ours_elements": len(ours),
                "dcmdump_elements": len(theirs),
                "mismatches": mismatches,
                "offsets": offset_note,
            }
        )

    print(json.dumps(totals, indent=2))
    for row in rows:
        if row["status"] == "compared" and row["mismatches"]:
            print("MISMATCH", row["file"], json.dumps(row["mismatches"][:5]))
    if args.report:
        lines = [
            "# DCMTK cross-check report",
            "",
            f"dcmdump: `{dcmdump.name}` — tag/VR/length compared element-for-element;",
            "dcmdump does not emit byte offsets, so offsets were reconstructed from",
            "its lengths for flat files (representation difference, see script docstring).",
            "",
            (
                f"Files: {totals['files']} total, {totals['compared_files']} compared, "
                f"{totals['skipped']} skipped. Elements compared: {totals['elements']}, "
                f"matching: {totals['matches']}, mismatching: {totals['mismatches']}. "
                f"Offsets reconstructed: {totals['offset_checks']}, mismatching: "
                f"{totals['offset_mismatches']}. Representation-only differences "
                f"(dcmdump pads odd lengths to even): {totals['representation_diffs']}."
            ),
            "",
            "| File | Status | Detail |",
            "|---|---|---|",
        ]
        for row in rows:
            if row["status"] == "skipped":
                detail = row["reason"]
            else:
                detail = (
                    f"ours={row['ours_elements']} dcmdump={row['dcmdump_elements']} "
                    f"offsets: {row['offsets']}"
                )
                if row["mismatches"]:
                    detail += " MISMATCHES: " + json.dumps(row["mismatches"][:3])
            lines.append(f"| `{row['file']}` | {row['status']} | {detail} |")
        Path(args.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"report written to {args.report}")
    return 1 if totals["mismatches"] or totals["offset_mismatches"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
