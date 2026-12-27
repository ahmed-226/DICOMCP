from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from dicomdiag.checks.base import Finding
from dicomdiag.sanitize import sanitize_evidence


def verdict_for(findings: list[Finding]) -> str:
    severities = {f.spec.severity for f in findings if f.spec is not None}
    if "fatal" in severities:
        return "unloadable"
    if "error" in severities:
        return "likely_load_failure"
    if findings:
        return "warnings_only"
    return "no_issues_found"


def finding_to_dict(finding: Finding) -> dict[str, Any]:
    spec = finding.spec
    return {
        "code": finding.code,
        "severity": spec.severity if spec else None,
        "category": spec.category if spec else None,
        "offset": finding.offset,
        "tag": finding.tag,
        "evidence": sanitize_evidence(finding.evidence),
        "summary": spec.summary if spec else None,
        "likely_causes": list(spec.likely_causes) if spec else [],
        "next_step": spec.next_step if spec else None,
    }


@dataclass
class Report:
    file: str
    findings: list[Finding] = field(default_factory=list)
    skipped_stages: list[str] = field(default_factory=list)
    verdict: str = "no_issues_found"

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "verdict": self.verdict,
            "findings": [finding_to_dict(f) for f in self.findings],
            "skipped_stages": list(self.skipped_stages),
        }
