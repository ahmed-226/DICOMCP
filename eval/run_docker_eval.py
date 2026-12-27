"""Phase 7 Docker isolation runner (WSL Docker daemon).

Prepares anonymized cases on the HOST (answers.json never enters the
container), then per scenario runs a fresh container with the cases mounted
read-only at /work/cases. The dicomdiag MCP server inside the image is the
only tool surface in the tools condition; the baseline condition mounts a
workdir without opencode.json (no MCP servers configured in a fresh image).

Usage (host):
  python eval/run_docker_eval.py --model <provider/model> --condition tools \
      --out eval/results/docker-tools.jsonl [--limit N --offset M]
Docker must be reachable as `docker` on PATH, or set $DICOMDIAG_DOCKER.
Model credentials come from the environment (e.g. $OPENCODE_API_KEY /
provider env vars) or a git-ignored eval/provider.local.json - never
commit either. Prefer environment variables; see eval/README.md.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "eval"))
sys.path.insert(0, str(REPO_ROOT / "src"))

from run_eval import (  # noqa: E402
    PROMPT_BASELINE,
    PROMPT_TOOLS,
    SCENARIOS,
    blind_blobs,
)

IMAGE = "dicomdiag-eval"


def docker_exe() -> list[str]:
    explicit = os.environ.get("DICOMDIAG_DOCKER")
    if explicit:
        return [explicit]
    found = shutil.which("docker")
    if found:
        return [found]
    # In this dev environment the daemon lives in WSL: route through wsl.exe.
    wsl = shutil.which("wsl")
    if wsl:
        return [wsl, "--", "docker"]
    return ["docker"]


def wsl_path(windows_path: Path) -> str:
    drive = windows_path.drive.rstrip(":").lower()
    rest = str(windows_path)[2:].replace("\\", "/")
    return f"/mnt/{drive}{rest}"


def prepare_cases(staging: Path, condition: str) -> list[dict]:
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    cases: list[dict] = []

    def add(source: str, data: bytes, expected: list[str]) -> None:
        name = f"case_{len(cases) + 1:03d}.dcm"
        (staging / name).write_bytes(data)
        cases.append({"case": name, "source": source, "expected": expected})

    fixtures = REPO_ROOT / "tests" / "fixtures"
    for fixture_name, expected in SCENARIOS:
        add(fixture_name, (fixtures / fixture_name).read_bytes(), expected)
    for blind_name, data, expected in blind_blobs():
        add(blind_name, data, expected)

    config: dict = {"$schema": "https://opencode.ai/config.json"}
    provider_file = REPO_ROOT / "eval" / "provider.local.json"
    if provider_file.exists():
        # User-supplied local provider settings (git-ignored). Prefer env
        # vars; this file may contain a key - never commit or share it.
        config["provider"] = json.loads(provider_file.read_text(encoding="utf-8"))["provider"]
    if condition == "tools":
        config["mcp"] = {
            "servers": {
                "dicomdiag": {
                    "type": "local",
                    "command": ["python", "-m", "dicomdiag.server"],
                    "cwd": ".",
                    "protocol": "legacy",
                    "codemode": False,
                    "environment": {"DICOMDIAG_ALLOWED_DIRS": "/work/cases"},
                }
            }
        }
    (staging / "opencode.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    (REPO_ROOT / "eval" / "answers.json").write_text(json.dumps(cases, indent=2), encoding="utf-8")
    return cases


def run_one(
    case: dict, staging: Path, condition: str, model: str, extra_env: dict[str, str]
) -> dict:
    prompt_template = PROMPT_TOOLS if condition == "tools" else PROMPT_BASELINE
    prompt = prompt_template.format(path=f"/work/cases/{case['case']}")
    cmd = docker_exe() + [
        "run",
        "--rm",
        "-v",
        f"{wsl_path(staging)}:/work/cases:ro",
        "-w",
        "/work/cases",
        "-e",
        "HOME=/home/dicomdiag",
    ]
    for key, value in extra_env.items():
        cmd += ["-e", f"{key}={value}"]
    cmd += [
        IMAGE,
        "opencode",
        "run",
        "--standalone",
        "--auto",
        "-m",
        model,
        "--title",
        f"docker-eval-{case['case']}",
        prompt,
    ]
    started = time.perf_counter()
    timed_out = False
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=420,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        output, returncode = (proc.stdout or "") + (proc.stderr or ""), proc.returncode
    except subprocess.TimeoutExpired:
        timed_out, output, returncode = True, "", -1
    return {
        "case": case["case"],
        "source": case["source"],
        "expected": case["expected"],
        "condition": condition,
        "model": model,
        "returncode": returncode,
        "timeout": timed_out,
        "seconds": round(time.perf_counter() - started, 1),
        "output": output[-6000:],
        "execution": "docker-wsl",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--condition", choices=["tools", "baseline"], default="tools")
    parser.add_argument("--out", required=True)
    parser.add_argument("--staging", default=None)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument(
        "--cases", default="", help="comma-separated case_*.dcm subset (remaining-only reruns)"
    )
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()

    staging = (
        Path(args.staging)
        if args.staging
        else (REPO_ROOT / "eval" / f"container-cases-{args.condition}")
    )
    cases = prepare_cases(staging, args.condition)
    print(f"prepared {len(cases)} cases at {staging} (condition={args.condition})")
    if args.prepare_only:
        return 0

    extra_env = {k: v for k, v in os.environ.items() if k in ("PACKET_API_KEY",) and v}
    selected = cases[args.offset : args.offset + args.limit or None]
    if args.cases:
        wanted = {c.strip() for c in args.cases.split(",") if c.strip()}
        selected = [c for c in selected if c["case"] in wanted]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = 0
    with (
        out_path.open("a", encoding="utf-8") as fh,
        concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex,
    ):
        futures = {
            ex.submit(run_one, case, staging, args.condition, args.model, extra_env): case
            for case in selected
        }
        for fut in concurrent.futures.as_completed(futures):
            case = futures[fut]
            try:
                result = fut.result()
            except Exception as exc:
                result = {
                    "case": case["case"],
                    "source": case["source"],
                    "expected": case["expected"],
                    "condition": args.condition,
                    "model": args.model,
                    "returncode": -9,
                    "timeout": False,
                    "seconds": 0,
                    "output": f"runner exception: {type(exc).__name__}: {exc}",
                    "execution": "docker-wsl",
                }
            fh.write(json.dumps(result) + "\n")
            fh.flush()
            done += 1
            print(f"done {result['case']} rc={result['returncode']}")
    print(f"runs written: {done} -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
