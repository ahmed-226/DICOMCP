import json

import pytest
from conftest import fixture_path

from dicomdiag.checks.base import FileContext, Finding
from dicomdiag.runner import Stage, diagnose_path, validate


def test_gating_suppresses_downstream_stages_on_truncation():
    report = diagnose_path(fixture_path("truncated_overrun.dcm"))
    codes = [f["code"] for f in report["findings"]]
    assert codes == ["ELEMENT_LENGTH_OVERRUN"]
    assert "semantic" in report["skipped_stages"]
    assert "transfer_syntax" in report["skipped_stages"]
    assert "PIXEL_LENGTH_MISMATCH" not in codes


@pytest.mark.parametrize(
    "name,verdict",
    [
        ("valid.dcm", "no_issues_found"),
        ("odd_length_value.dcm", "warnings_only"),
        ("charset_mismatch.dcm", "warnings_only"),
        ("pixel_length_mismatch.dcm", "likely_load_failure"),
        ("no_dicm_marker.dcm", "likely_load_failure"),
        ("truncated_overrun.dcm", "unloadable"),
        ("unclosed_undefined_length.dcm", "unloadable"),
    ],
)
def test_verdicts(name, verdict):
    assert diagnose_path(fixture_path(name))["verdict"] == verdict


def test_report_is_json_serializable():
    json.dumps(diagnose_path(fixture_path("pixel_length_mismatch.dcm")))


def test_tiny_garbage_file_does_not_crash(tmp_path, monkeypatch):
    monkeypatch.setenv("DICOMDIAG_ALLOWED_DIRS", str(tmp_path))
    tiny = tmp_path / "tiny.dcm"
    tiny.write_bytes(b"hi")
    report = diagnose_path(tiny)
    assert "NO_DICM_MARKER" in [f["code"] for f in report["findings"]]


def test_unregistered_code_is_rejected(monkeypatch):
    import dicomdiag.runner as runner

    def bogus_detector(ctx):
        return [Finding(code="NOT_REGISTERED")]

    monkeypatch.setattr(runner, "STAGES", (Stage("bogus", (bogus_detector,)),))
    with pytest.raises(RuntimeError, match="unregistered code"):
        validate(FileContext(name="x.dcm", data=b""))
