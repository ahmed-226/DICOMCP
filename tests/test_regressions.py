"""Every fuzz failure saved under tests/regressions/ must stay fixed."""

import json
from pathlib import Path

from dicomdiag.io.tokenizer import tokenize_bytes
from dicomdiag.registry.codes import REGISTRY
from dicomdiag.runner import validate

REGRESSIONS = Path(__file__).resolve().parent / "regressions"


def test_fuzz_regression_inputs_do_not_crash():
    files = sorted(REGRESSIONS.glob("*.dcm")) if REGRESSIONS.exists() else []
    for path in files:
        ctx = tokenize_bytes(path.read_bytes())
        report = validate(ctx)
        payload = report.to_dict()
        json.dumps(payload)
        assert all(f["code"] in REGISTRY for f in payload["findings"]), path.name
