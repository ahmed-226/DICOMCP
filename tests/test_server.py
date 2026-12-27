from conftest import fixture_path

from dicomdiag import server


def test_validate_file_tool():
    report = server.validate_file(str(fixture_path("truncated_overrun.dcm")))
    assert report["verdict"] == "unloadable"
    assert report["findings"][0]["code"] == "ELEMENT_LENGTH_OVERRUN"
    assert report["findings"][0]["summary"]


def test_inspect_header_tool():
    info = server.inspect_header(str(fixture_path("valid.dcm")))
    assert info["has_dicm_marker"] is True
    assert info["transfer_syntax_uid"] == "1.2.840.10008.1.2.1"
    assert info["compressed"] is False


def test_dump_tags_redacts_patient_values_and_pixel_data():
    path = str(fixture_path("valid.dcm"))
    tags = {t["tag"]: t for t in server.dump_tags(path)}
    assert tags["(0010,0010)"]["value"] == "<redacted>"
    assert tags["(7FE0,0010)"]["value"] is None
    assert tags["(0028,0010)"]["value"] == [4]
    # explicit opt-in reveals the synthetic value
    sensitive = {t["tag"]: t for t in server.dump_tags(path, include_sensitive=True)}
    assert sensitive["(0010,0010)"]["value"] == "Phantom^Test"
    # filters
    only_patient = server.dump_tags(path, keyword="PatientName")
    assert [t["tag"] for t in only_patient] == ["(0010,0010)"]
    group = server.dump_tags(path, group="0028")
    assert group and all(t["tag"].startswith("(0028") for t in group)


def test_check_pixel_data_and_find_truncation_tools():
    path = str(fixture_path("valid.dcm"))
    px = server.check_pixel_data(path)
    assert px["expected_length"] == 24 and px["actual_length"] == 24
    assert px["matches"] is True
    assert server.find_truncation(path)["truncated"] is False

    broken = str(fixture_path("truncated_overrun.dcm"))
    trunc = server.find_truncation(broken)
    assert trunc["truncated"] is True
    assert trunc["reason"] == "ELEMENT_LENGTH_OVERRUN"
    assert trunc["last_valid_end"] < trunc["broken_offset"]


def test_registry_tools():
    codes = server.list_failure_codes()
    assert len(codes) == 15
    structural = server.list_failure_codes(category="structural")
    assert {c["code"] for c in structural} <= {c["code"] for c in codes}
    one = server.explain_code("PIXEL_LENGTH_MISMATCH")
    assert one["category"] == "semantic" and one["next_step"]
    unknown = server.explain_code("NOPE")
    assert "error" in unknown and "PIXEL_LENGTH_MISMATCH" in unknown["known_codes"]


def test_validate_directory_consistent_series():
    result = server.validate_directory(str(fixture_path("series_consistent")))
    assert result["file_count"] == 3
    assert result["series_count"] == 1
    assert result["findings"] == []


def test_validate_directory_inconsistent_series():
    result = server.validate_directory(str(fixture_path("series_inconsistent")))
    kinds = {f["evidence"]["kind"] for f in result["findings"]}
    assert kinds == {"duplicate_instance_numbers", "missing_instance_numbers", "inconsistent_rows"}
    assert all(f["code"] == "SERIES_INCONSISTENCY" for f in result["findings"])
    dup = next(
        f for f in result["findings"] if f["evidence"]["kind"] == "duplicate_instance_numbers"
    )
    assert dup["evidence"]["duplicate_instance_numbers"] == [2]


def test_decoder_hints_are_actionable():
    report = server.validate_file(str(fixture_path("decoder_not_available.dcm")))
    finding = report["findings"][0]
    assert finding["code"] == "DECODER_NOT_AVAILABLE"
    hints = finding["evidence"]["decoder_hints"]
    assert hints and any("pylibjpeg" in h for h in hints)
    px = server.check_pixel_data(str(fixture_path("decoder_not_available.dcm")))
    assert px["decoder_hints"] == hints


def test_compare_readers_valid_file():
    result = server.compare_readers(str(fixture_path("valid.dcm")))
    readers = result["readers"]
    assert readers["pydicom_strict"]["status"] == "ok"
    assert readers["pydicom_force"]["status"] == "ok"
    assert readers["dcmdump"]["status"] in ("ok", "unavailable")
    assert readers["gdcm"]["status"] in ("ok", "unavailable", "error")


def test_compare_readers_truncated_file():
    result = server.compare_readers(str(fixture_path("truncated_overrun.dcm")))
    readers = result["readers"]
    # readers disagree on truncated files; the tool must report, not raise
    assert readers["dcmdump"]["status"] in ("error", "unavailable")
    assert set(readers) == {"pydicom_strict", "pydicom_force", "gdcm", "dcmdump"}
