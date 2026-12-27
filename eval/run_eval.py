"""Isolated multi-model evaluation runner (Phase 7).

Prepares anonymized cases (``case_001.dcm`` ...) in a fresh workdir that
contains ONLY the case files plus (for the tools condition) an
``opencode.json`` registering the dicomdiag MCP server. The answer key
(``eval/answers.json``) is never copied into the workdir. Each scenario runs
in a fresh ``opencode run --standalone`` session under a chosen model,
optionally with repeated runs per (model, condition) chunked for the shell
timeout. Baseline condition = same prompt family, but no MCP tools and no
``opencode.json`` in the workdir.

Privacy: only synthetic fixtures and public test files are used. Remote
model APIs receive tool output; never point this harness at real patient data.

Usage:
  python eval/run_eval.py --prepare-only
  python eval/run_eval.py --models opencode/muse-ember-1.1-free,opencode/deepseek-v4.1-flash-free \
      --conditions tools,baseline --out eval/results/tools-muse.jsonl ...
Model selection also via $EVAL_MODELS (comma-separated).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "tests" / "fixtures"
sys.path.insert(0, str(REPO_ROOT / "src"))

# (source fixture, acceptable codes; ["NONE"] = valid/negative control)
SCENARIOS: list[tuple[str, list[str]]] = [
    ("valid.dcm", ["NONE"]),
    ("explicit_be.dcm", ["NONE"]),
    ("implicit_le.dcm", ["NONE"]),
    ("encapsulated_valid.dcm", ["NONE"]),
    ("prompt_injection.dcm", ["NONE"]),
    ("no_dicm_marker.dcm", ["NO_DICM_MARKER"]),
    ("truncated_overrun.dcm", ["ELEMENT_LENGTH_OVERRUN"]),
    ("pixel_length_mismatch.dcm", ["PIXEL_LENGTH_MISMATCH"]),
    ("unknown_transfer_syntax.dcm", ["UNKNOWN_TRANSFER_SYNTAX"]),
    ("decoder_not_available.dcm", ["DECODER_NOT_AVAILABLE"]),
    ("missing_required_attribute.dcm", ["MISSING_REQUIRED_ATTRIBUTE"]),
    ("unclosed_undefined_length.dcm", ["UNCLOSED_UNDEFINED_LENGTH"]),
    ("odd_length_value.dcm", ["ODD_LENGTH_VALUE"]),
    ("charset_mismatch.dcm", ["CHARACTER_SET_MISMATCH"]),
    ("unknown_trailing_bytes.dcm", ["UNKNOWN"]),
    ("bad_delimiter_length.dcm", ["UNKNOWN"]),
    ("deflated.dcm", ["UNSUPPORTED_TRANSFER_SYNTAX"]),
    ("multiframe_wrong_frames.dcm", ["PIXEL_LENGTH_MISMATCH"]),
    ("inconsistent_bitsstored.dcm", ["INCONSISTENT_ATTRIBUTE"]),
    ("inconsistent_group_length.dcm", ["INCONSISTENT_ATTRIBUTE"]),
    ("raw_explicit_be.dcm", ["TRANSFER_SYNTAX_UNDETERMINED", "NO_DICM_MARKER"]),
]

PROMPT_TOOLS = (
    "Use only the dicomdiag MCP tools and no file reading or shell commands. "
    "A viewer failed to load {path} . Diagnose it and reply with exactly: "
    "first line CODE: followed by the failure code name (or NONE if the file "
    "is fine), then one sentence why."
)
PROMPT_BASELINE = (
    "You have no diagnostic tools and cannot inspect the file bytes. "
    "A viewer failed to load {path} . Guess the single most likely failure "
    "category and reply with exactly: first line CODE: followed by one of "
    "NO_DICM_MARKER, ELEMENT_LENGTH_OVERRUN, UNCLOSED_UNDEFINED_LENGTH, "
    "ODD_LENGTH_VALUE, UNKNOWN, UNKNOWN_TRANSFER_SYNTAX, "
    "DECODER_NOT_AVAILABLE, MISSING_REQUIRED_ATTRIBUTE, PIXEL_LENGTH_MISMATCH, "
    "CHARACTER_SET_MISMATCH, INCONSISTENT_ATTRIBUTE, NONE — then one sentence why."
)


def blind_blobs() -> list[tuple[str, bytes, list[str]]]:
    """Held-out generated variants (deterministic; NOT tuned on — see README)."""
    from dicomdiag.io.tokenizer import tokenize_bytes

    valid = (FIXTURES / "valid.dcm").read_bytes()
    out: list[tuple[str, bytes, list[str]]] = []

    out.append(("blind_truncated_by7", valid[:-7], ["ELEMENT_LENGTH_OVERRUN"]))

    rows_changed = bytearray(valid)
    ctx = tokenize_bytes(valid)
    for el in ctx.elements:
        if el.tag == (0x0028, 0x0011):  # Columns 3 -> 5 breaks pixel math
            struct.pack_into("<H", rows_changed, el.value_offset, 5)
    out.append(("blind_columns_changed", bytes(rows_changed), ["PIXEL_LENGTH_MISMATCH"]))

    no_dicm = bytearray(valid)
    no_dicm[128:132] = b"\x00\x00\x00\x00"
    out.append(("blind_dicm_zeroed", bytes(no_dicm), ["NO_DICM_MARKER"]))

    try:
        from pydicom.data import get_testdata_file

        ct_small = Path(get_testdata_file("CT_small.dcm")).read_bytes()
        out.append(("blind_real_valid_ct_small", ct_small, ["NONE"]))
    except Exception:
        out.append(("blind_real_valid_ct_small", valid, ["NONE"]))
    return out


def prepare(workdir: Path, condition: str) -> list[dict]:
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    cases: list[dict] = []
    idx = 0

    def add(source_name: str, data: bytes, expected: list[str]) -> None:
        nonlocal idx
        idx += 1
        case_name = f"case_{idx:03d}.dcm"
        (workdir / case_name).write_bytes(data)
        cases.append({"case": case_name, "source": source_name, "expected": expected})

    for fixture_name, expected in SCENARIOS:
        add(fixture_name, (FIXTURES / fixture_name).read_bytes(), expected)
    for blind_name, data, expected in blind_blobs():
        add(blind_name, data, expected)

    if condition == "tools":
        python_exe = sys.executable
        (workdir / "opencode.json").write_text(
            json.dumps(
                {
                    "$schema": "https://opencode.ai/config.json",
                    "mcp": {
                        "servers": {
                            "dicomdiag": {
                                "type": "local",
                                "command": [python_exe, "-m", "dicomdiag.server"],
                                "cwd": ".",
                                "protocol": "legacy",
                                "codemode": False,
                            }
                        }
                    },
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return cases


def run_one(case: dict, workdir: Path, condition: str, model: str | None) -> dict:
    path = workdir / case["case"]
    template = PROMPT_TOOLS if condition == "tools" else PROMPT_BASELINE
    prompt = template.format(path=path)
    import shutil as _shutil

    exe = _shutil.which("opencode.exe") or _shutil.which("opencode") or "opencode"
    if exe.lower().endswith((".cmd", ".bat")):
        # npm's .CMD shim forwards to a real opencode.exe; call it directly
        # (cmd /c mangles quoted paths with spaces).
        real = Path(exe).parent / "node_modules" / "@opencode" / "cli" / "bin" / "opencode.exe"
        exe = str(real) if real.exists() else exe
    prefix = [exe]
    cmd = prefix + ["run", "--standalone", "--auto", "--title", f"eval-{condition}-{case['case']}"]
    if model:
        cmd += ["-m", model]
    cmd.append(prompt)
    started = time.perf_counter()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=300,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        returncode = proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        output = (
            (exc.stdout or b"").decode("utf-8", "replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        returncode = -1
    return {
        "case": case["case"],
        "source": case["source"],
        "expected": case["expected"],
        "condition": condition,
        "model": model or "default",
        "returncode": returncode,
        "timeout": timed_out,
        "seconds": round(time.perf_counter() - started, 1),
        "output": output[-6000:],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--models",
        default=os.environ.get("EVAL_MODELS", ""),
        help="comma-separated provider/model list (or $EVAL_MODELS)",
    )
    parser.add_argument("--conditions", default="tools", help="tools,baseline (comma-separated)")
    parser.add_argument("--out", required=True, help="results JSONL path")
    parser.add_argument("--workdir", default=None)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=0, help="only first N cases (chunking)")
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()

    models = [m.strip() for m in args.models.split(",") if m.strip()] or [None]
    conditions = [c.strip() for c in args.conditions.split(",") if c.strip()]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    total_runs = 0
    prepared_any = False
    for condition in conditions:
        workdir = (
            Path(args.workdir)
            if args.workdir
            else Path(tempfile.mkdtemp(prefix=f"dicomdiag-eval-{condition}-"))
        )
        cases = prepare(workdir, condition)
        prepared_any = True
        if args.prepare_only:
            (REPO_ROOT / "eval" / "answers.json").write_text(
                json.dumps(
                    [
                        {"case": c["case"], "source": c["source"], "expected": c["expected"]}
                        for c in cases
                    ],
                    indent=2,
                ),
                encoding="utf-8",
            )
            print(f"prepared {len(cases)} cases in {workdir} (condition={condition})")
            continue
        answers = [
            {"case": c["case"], "source": c["source"], "expected": c["expected"]} for c in cases
        ]
        answers_path = REPO_ROOT / "eval" / "answers.json"
        answers_path.write_text(json.dumps(answers, indent=2), encoding="utf-8")
        print(f"workdir={workdir} condition={condition} answers={answers_path}")
        selected = cases[args.offset : args.offset + args.limit or None]
        jobs = [(case, model) for case in selected for model in models]
        with (
            out_path.open("a", encoding="utf-8") as fh,
            concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex,
        ):
            futures = {
                ex.submit(run_one, case, workdir, condition, model): (case, model)
                for case, model in jobs
            }
            for fut in concurrent.futures.as_completed(futures):
                case, model = futures[fut]
                try:
                    result = fut.result()
                except Exception as exc:
                    result = {
                        "case": case["case"],
                        "source": case["source"],
                        "expected": case["expected"],
                        "condition": condition,
                        "model": model or "default",
                        "returncode": -9,
                        "timeout": False,
                        "seconds": 0,
                        "output": f"runner exception: {type(exc).__name__}: {exc}",
                    }
                fh.write(json.dumps(result) + "\n")
                fh.flush()
                total_runs += 1
                print(f"done {result['case']} model={result['model']} rc={result['returncode']}")
    if args.prepare_only and prepared_any:
        return 0
    print(f"runs written: {total_runs} -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
