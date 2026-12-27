from conftest import FIXTURE_EXPECTED, fixture_path

from dicomdiag.registry.codes import REGISTRY
from dicomdiag.runner import diagnose_path, validate_directory

CATEGORIES = {"container", "structural", "transfer_syntax", "semantic", "encoding"}
SEVERITIES = {"fatal", "error", "warning", "info"}


def test_registry_codes_match_fixture_coverage():
    covered = {
        code
        for expected in FIXTURE_EXPECTED.values()
        for code in ([expected] if isinstance(expected, str) else (expected or []))
    }
    # Directory-level codes are triggered by the series fixtures, not files.
    series_dir = fixture_path("series_inconsistent")
    if series_dir.is_dir():
        covered |= {f["code"] for f in validate_directory(series_dir)["findings"]}
    assert covered == set(REGISTRY), (
        f"registry/fixture drift: uncovered={set(REGISTRY) - covered}, "
        f"extra={covered - set(REGISTRY)}"
    )


def test_every_spec_is_complete():
    for spec in REGISTRY.values():
        assert spec.code in REGISTRY and REGISTRY[spec.code] is spec
        assert spec.category in CATEGORIES
        assert spec.severity in SEVERITIES
        assert spec.summary.strip()
        assert spec.next_step.strip()
        assert spec.likely_causes and all(c.strip() for c in spec.likely_causes)


def test_all_fixture_findings_use_registered_codes():
    for name in FIXTURE_EXPECTED:
        report = diagnose_path(fixture_path(name))
        for finding in report["findings"]:
            assert finding["code"] in REGISTRY
            assert finding["summary"]
            assert finding["next_step"]
