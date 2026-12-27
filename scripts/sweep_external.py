"""Sweep data/external/ through validate_file + compare_readers (Phase 5 Step 3).

Writes docs/external-results.md with the verdict distribution, every UNKNOWN
finding, and every disagreement between our verdict and the reference
readers. Disagreements are candidates for detector fixes — never tuned away
silently.
"""

from __future__ import annotations

import collections
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from dicomdiag.runner import compare_readers, diagnose_path  # noqa: E402


def main() -> int:
    files = sorted((REPO_ROOT / "data" / "external").rglob("*.dcm"))
    verdicts: collections.Counter[str] = collections.Counter()
    rows = []
    unknowns = []
    disagreements = []
    for path in files:
        rel = path.relative_to(REPO_ROOT).as_posix()
        try:
            report = diagnose_path(path)
        except Exception as exc:
            report = {
                "verdict": "error",
                "findings": [],
                "exception": f"{type(exc).__name__}: {exc}",
            }
        verdicts[report["verdict"]] += 1
        codes = [f["code"] for f in report["findings"]]
        for f in report["findings"]:
            if f["code"] == "UNKNOWN":
                unknowns.append((rel, f["evidence"]))
        readers = compare_readers(path)["readers"] if report["verdict"] != "error" else {}
        statuses = {name: r["status"] for name, r in readers.items()}
        notes = []
        if report["verdict"] == "unloadable" and statuses.get("pydicom_force") == "ok":
            notes.append("ours=unloadable but pydicom(force) reads it")
        if report["verdict"] == "unloadable" and statuses.get("dcmdump") == "error":
            notes.append("dcmdump also rejects — likely true positive")
        if report["verdict"] == "no_issues_found" and statuses.get("dcmdump") == "error":
            notes.append("ours=clean but dcmdump rejects it")
        if report["verdict"] == "no_issues_found" and statuses.get("pydicom_strict") == "error":
            notes.append("ours=clean but pydicom(strict) rejects it")
        if notes:
            disagreements.append((rel, report["verdict"], codes, notes))
        rows.append(
            {
                "file": f"`{path.name}` ({rel.split('/')[2]})",
                "verdict": report["verdict"],
                "codes": ", ".join(codes) or "—",
                "readers": ", ".join(f"{k}={v}" for k, v in statuses.items()),
                "notes": "; ".join(notes),
            }
        )

    lines = [
        "# Phase 5 Step 3 — external sweep results",
        "",
        f"Files: {len(files)}. Verdicts: "
        + ", ".join(f"{k}={v}" for k, v in sorted(verdicts.items()))
        + ".",
        "",
        "## Per-file results",
        "",
        "| File | Verdict | Codes | Readers | Disagreement notes |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['file']} | {r['verdict']} | {r['codes']} | {r['readers']} | {r['notes']} |"
        )
    lines += ["", "## UNKNOWN findings", ""]
    if unknowns:
        for rel, evidence in unknowns:
            lines.append(f"- `{rel}` evidence={evidence!r}")
    else:
        lines.append("- none")
    lines += ["", "## Disagreements (ours vs reference readers)", ""]
    if disagreements:
        for rel, verdict, codes, notes in disagreements:
            lines.append(f"- `{rel}` verdict={verdict} codes={codes}: {'; '.join(notes)}")
    else:
        lines.append("- none")
    lines += [
        "",
        "## Classification of disagreements",
        "",
        (
            "- `Bug_Siemens_PrivateIconNoItem.dcm`, `DMCPACS_ExplicitImplicit_BogusIOP.dcm`: "
            "**true positives** — dcmdump also rejects both; pydicom is tolerant. No fix."
        ),
        (
            "- `BugGDCM2_UndefItemWrongVL.dcm` (resolved during sweep): GDCM 1.0 wrote file meta in "
            "Implicit VR and item/sequence delimiters with length 0xFFFFFFFF. Both are now "
            "tolerated like reference readers; diagnosis is `warnings_only` with "
            "`UNKNOWN/delimiter_length_nonzero` findings. Regression fixtures: "
            "`implicit_meta.dcm`, `bad_delimiter_length.dcm`."
        ),
        "",
    ]
    out = REPO_ROOT / "docs" / "external-results.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"files={len(files)} verdicts={dict(verdicts)}")
    print(f"UNKNOWN={len(unknowns)} disagreements={len(disagreements)}")
    for rel, verdict, codes, notes in disagreements:
        print("DISAGREE", rel, verdict, codes, notes)
    print(f"report: {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
