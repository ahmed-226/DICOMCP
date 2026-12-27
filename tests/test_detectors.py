import pytest
from conftest import FIXTURE_EXPECTED, fixture_path

from dicomdiag.runner import check_pixel_data, diagnose_path


@pytest.mark.parametrize("name,expected", FIXTURE_EXPECTED.items(), ids=list(FIXTURE_EXPECTED))
def test_fixture_produces_exactly_its_code(name, expected):
    report = diagnose_path(fixture_path(name))
    codes = [f["code"] for f in report["findings"]]
    if expected is None:
        expected_codes = []
    elif isinstance(expected, str):
        expected_codes = [expected]
    else:
        expected_codes = list(expected)
    assert codes == expected_codes


def _only_finding(name):
    return diagnose_path(fixture_path(name))["findings"][0]


def test_valid_file_has_no_findings():
    report = diagnose_path(fixture_path("valid.dcm"))
    assert report["verdict"] == "no_issues_found"
    assert report["skipped_stages"] == []


def test_pixel_mismatch_evidence():
    f = _only_finding("pixel_length_mismatch.dcm")
    assert f["tag"] == "(7FE0,0010)" and f["offset"] is not None
    assert f["evidence"]["expected"] == 12
    assert f["evidence"]["actual"] == 24
    assert f["evidence"]["rows"] == 2 and f["evidence"]["columns"] == 3


def test_length_overrun_evidence():
    f = _only_finding("truncated_overrun.dcm")
    assert f["evidence"]["declared_length"] > f["evidence"]["remaining_bytes"]
    assert f["tag"] == "(7FE0,0010)"


def test_missing_required_attribute_evidence():
    f = _only_finding("missing_required_attribute.dcm")
    assert "BitsAllocated" in f["evidence"]["missing"]
    assert "(0028,0100)" in f["evidence"]["missing_tags"]


def test_unknown_transfer_syntax_evidence():
    f = _only_finding("unknown_transfer_syntax.dcm")
    assert f["evidence"]["transfer_syntax_uid"] == "1.2.840.10008.1.2.9"


def test_decoder_not_available_evidence_and_pixel_tool():
    f = _only_finding("decoder_not_available.dcm")
    assert f["evidence"]["compressed"] is True
    assert f["evidence"]["decoder_available"] is False
    info = check_pixel_data(fixture_path("decoder_not_available.dcm"))
    assert info["compressed"] is True and info["decoder_available"] is False
    assert info["undefined_length"] is True
    assert info["expected_length"] is None


def test_no_dicm_evidence():
    f = _only_finding("no_dicm_marker.dcm")
    assert f["offset"] == 128 and f["category"] == "container"
