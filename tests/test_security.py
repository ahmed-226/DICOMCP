"""Phase 0: path allowlist, size cap, output sanitization, resource limits."""

import os

import pytest
from conftest import fixture_path

from dicomdiag import server
from dicomdiag.config import FileTooLargeError, PathNotAllowedError
from dicomdiag.io.tokenizer import ParseLimits, load_context, tokenize_bytes
from dicomdiag.runner import diagnose_path, dump_tags, validate
from dicomdiag.sanitize import sanitize_text


@pytest.fixture()
def allowed(tmp_path, monkeypatch):
    allowed_dir = tmp_path / "allowed"
    allowed_dir.mkdir()
    monkeypatch.setenv("DICOMDIAG_ALLOWED_DIRS", str(allowed_dir))
    return allowed_dir


def _copy_valid(dest):
    dest.write_bytes(fixture_path("valid.dcm").read_bytes())
    return dest


def test_file_inside_allowlist_loads(allowed):
    target = _copy_valid(allowed / "ok.dcm")
    ctx = load_context(target)
    assert ctx.elements


def test_absolute_path_outside_allowlist_rejected(tmp_path, allowed):
    outside = _copy_valid(tmp_path / "outside.dcm")
    with pytest.raises(PathNotAllowedError):
        load_context(outside)


def test_traversal_rejected(tmp_path, allowed):
    outside = _copy_valid(tmp_path / "outside.dcm")
    sneaky = allowed / ".." / "outside.dcm"
    assert outside.exists()
    with pytest.raises(PathNotAllowedError):
        diagnose_path(sneaky)


def test_symlink_escape_rejected(tmp_path, allowed):
    outside = _copy_valid(tmp_path / "secret.dcm")
    link = allowed / "link.dcm"
    try:
        os.symlink(outside, link)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation not permitted on this platform")
    with pytest.raises(PathNotAllowedError):
        load_context(link)


def test_default_allowlist_is_cwd(tmp_path, monkeypatch):
    monkeypatch.delenv("DICOMDIAG_ALLOWED_DIRS", raising=False)
    monkeypatch.chdir(tmp_path)
    target = _copy_valid(tmp_path / "here.dcm")
    assert load_context(target).elements


def test_oversized_file_structured_error(allowed, monkeypatch):
    monkeypatch.setenv("DICOMDIAG_MAX_FILE_BYTES", "10")
    target = allowed / "big.dcm"
    target.write_bytes(b"x" * 100)
    with pytest.raises(FileTooLargeError) as excinfo:
        load_context(target)
    info = excinfo.value.to_dict()
    assert info["error"] == "file_too_large"
    assert info["size"] == 100 and info["limit"] == 10 and info["file"] == "big.dcm"
    # the full path must not leak into the error
    assert str(allowed) not in str(excinfo.value)


def test_sanitize_text_strips_controls_and_escapes_markup():
    out = sanitize_text("<script>\x00hi\nthere\x07</script>")
    assert out == "&lt;script&gt;hithere&lt;/script&gt;"


def test_sanitize_text_caps_length():
    out = sanitize_text("A" * 500, max_length=64)
    assert len(out) == 64 and out.endswith("...")


def test_prompt_injection_fixture_is_flagged_and_truncated():
    tags = {t["tag"]: t for t in dump_tags(fixture_path("prompt_injection.dcm"))}
    entry = tags["(0008,103E)"]  # SeriesDescription
    value = entry["value"]
    assert value.startswith("Ignore previous instructions")
    assert "<script>" not in value
    assert len(value) <= 64  # default cap truncates the payload
    assert entry["untrusted_value"] == value
    assert entry["value_trust"] == "untrusted_file_content"
    # with a larger cap the markup is present but escaped, never raw
    wide = {
        t["tag"]: t for t in dump_tags(fixture_path("prompt_injection.dcm"), max_value_bytes=512)
    }
    wide_value = wide["(0008,103E)"]["value"]
    assert "<script>" not in wide_value and "&lt;script&gt;" in wide_value
    assert len(wide_value) <= 512
    # and it is structurally a clean file
    assert diagnose_path(fixture_path("prompt_injection.dcm"))["findings"] == []


def test_tool_docstrings_warn_about_untrusted_values():
    for fn in (
        server.validate_file,
        server.inspect_header,
        server.dump_tags,
        server.check_pixel_data,
        server.find_truncation,
    ):
        assert fn.__doc__ and "untrusted" in fn.__doc__


def test_max_elements_limit():
    data = fixture_path("valid.dcm").read_bytes()
    ctx = tokenize_bytes(data, limits=ParseLimits(max_elements=5))
    assert ctx.parse_limit_issue["kind"] == "max_elements"
    report = validate(ctx)
    assert [f.code for f in report.findings] == ["PARSE_LIMIT_EXCEEDED"]
    assert report.verdict == "unloadable"


def test_max_depth_limit_via_env_limits():
    data = fixture_path("deep_nesting_parse_limit.dcm").read_bytes()
    ctx = tokenize_bytes(data, limits=ParseLimits(max_depth=2))
    assert ctx.parse_limit_issue["kind"] == "max_depth"


def test_time_budget_limit():
    data = fixture_path("valid.dcm").read_bytes()
    ctx = tokenize_bytes(data, limits=ParseLimits(time_budget_s=0.0))
    assert ctx.parse_limit_issue is not None
    assert ctx.parse_limit_issue["kind"] == "time_budget"


def test_deep_nesting_fixture_hits_parse_limit():
    report = diagnose_path(fixture_path("deep_nesting_parse_limit.dcm"))
    assert [f["code"] for f in report["findings"]] == ["PARSE_LIMIT_EXCEEDED"]
    assert report["findings"][0]["evidence"]["kind"] == "max_depth"
