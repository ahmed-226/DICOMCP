import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"

# fixture filename -> the single finding code it must produce (valid.dcm -> none)
FIXTURE_EXPECTED = {
    "valid.dcm": None,
    "no_dicm_marker.dcm": "NO_DICM_MARKER",
    "truncated_overrun.dcm": "ELEMENT_LENGTH_OVERRUN",
    "pixel_length_mismatch.dcm": "PIXEL_LENGTH_MISMATCH",
    "unknown_transfer_syntax.dcm": "UNKNOWN_TRANSFER_SYNTAX",
    "decoder_not_available.dcm": "DECODER_NOT_AVAILABLE",
    "missing_required_attribute.dcm": "MISSING_REQUIRED_ATTRIBUTE",
    "unclosed_undefined_length.dcm": "UNCLOSED_UNDEFINED_LENGTH",
    "odd_length_value.dcm": "ODD_LENGTH_VALUE",
    "charset_mismatch.dcm": "CHARACTER_SET_MISMATCH",
    "unknown_trailing_bytes.dcm": "UNKNOWN",
    "prompt_injection.dcm": None,
    "deep_nesting_parse_limit.dcm": "PARSE_LIMIT_EXCEEDED",
    "explicit_be.dcm": None,
    "implicit_le.dcm": None,
    "od_pixel_data.dcm": None,
    "deflated.dcm": "UNSUPPORTED_TRANSFER_SYNTAX",
    "raw_explicit_le.dcm": ["NO_DICM_MARKER", "TRANSFER_SYNTAX_UNDETERMINED"],
    "raw_explicit_be.dcm": ["NO_DICM_MARKER", "TRANSFER_SYNTAX_UNDETERMINED"],
    "raw_implicit.dcm": ["NO_DICM_MARKER", "TRANSFER_SYNTAX_UNDETERMINED"],
    "one_bit.dcm": None,
    "multiframe_valid.dcm": None,
    "multiframe_wrong_frames.dcm": "PIXEL_LENGTH_MISMATCH",
    "defined_sequence.dcm": None,
    "nested_sequences.dcm": None,
    "encapsulated_valid.dcm": None,
    "inconsistent_bitsstored.dcm": "INCONSISTENT_ATTRIBUTE",
    "inconsistent_highbit.dcm": "INCONSISTENT_ATTRIBUTE",
    "inconsistent_photometric.dcm": "INCONSISTENT_ATTRIBUTE",
    "inconsistent_planar.dcm": "INCONSISTENT_ATTRIBUTE",
    "inconsistent_group_length.dcm": "INCONSISTENT_ATTRIBUTE",
    "implicit_meta.dcm": None,
    "bad_delimiter_length.dcm": "UNKNOWN",
}


def _generate_fixtures() -> None:
    spec = importlib.util.spec_from_file_location(
        "make_fixtures", REPO_ROOT / "scripts" / "make_fixtures.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("make_fixtures", module)
    spec.loader.exec_module(module)
    module.generate(FIXTURES_DIR)


@pytest.fixture(scope="session", autouse=True)
def fixtures_ready():
    if not (FIXTURES_DIR / "valid.dcm").exists():
        _generate_fixtures()
    return FIXTURES_DIR


def fixture_path(name: str) -> Path:
    return FIXTURES_DIR / name
