"""Deterministic fuzz harness for the tokenizer + validator (Phase 1.1).

Seeds from the committed fixtures, applies random byte flips, truncations,
insertions, deletions and length-field mutations. For every mutated input
we assert: parsing terminates within the time budget, no unhandled
exception escapes, and the report is well-formed with only registered codes.

Failing inputs are saved to tests/regressions/ for regression tests.
"""

from __future__ import annotations

import argparse
import json
import random
import time
from collections import Counter
from pathlib import Path

from dicomdiag.io.tokenizer import ParseLimits, tokenize_bytes
from dicomdiag.registry.codes import REGISTRY
from dicomdiag.runner import validate

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "tests" / "fixtures"
REGRESSIONS = REPO_ROOT / "tests" / "regressions"
VALID_VERDICTS = {"unloadable", "likely_load_failure", "warnings_only", "no_issues_found"}


def _rand_bytes(rng: random.Random, n: int) -> bytes:
    return bytes(rng.getrandbits(8) for _ in range(n))


def _mutate(data: bytes, rng: random.Random, length_positions: list[int]) -> tuple[bytes, str]:
    kind = rng.choice(["flips", "truncate", "insert", "delete", "lengths", "flips"])
    buf = bytearray(data)
    if kind == "flips" and buf:
        for _ in range(rng.randint(1, 16)):
            pos = rng.randrange(len(buf))
            buf[pos] = rng.getrandbits(8)
    elif kind == "truncate" and buf:
        buf = buf[: rng.randrange(len(buf))]
    elif kind == "insert":
        pos = rng.randrange(len(buf) + 1) if buf else 0
        buf[pos:pos] = _rand_bytes(rng, rng.randint(1, 32))
    elif kind == "delete" and buf:
        pos = rng.randrange(len(buf))
        end = min(len(buf), pos + rng.randint(1, 32))
        del buf[pos:end]
    elif kind == "lengths" and length_positions:
        for _ in range(rng.randint(1, 4)):
            pos = rng.choice(length_positions)
            if 0 <= pos < len(buf):
                buf[pos] = rng.getrandbits(8)
    return bytes(buf), kind


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument(
        "--time-budget", type=float, default=2.0, help="per-input parse time budget in seconds"
    )
    args = parser.parse_args()

    seeds: list[tuple[bytes, list[int]]] = []
    for path in sorted(FIXTURES.glob("*.dcm")):
        data = path.read_bytes()
        try:
            ctx = tokenize_bytes(data)
            positions = sorted(
                {
                    el.value_offset - d
                    for el in ctx.elements
                    for d in (2, 4, 8)
                    if el.value_offset - d >= 0
                }
            )
        except Exception:
            positions = []
        seeds.append((data, positions))
    if not seeds:
        raise SystemExit("no fixture seeds found")

    rng = random.Random(args.seed)
    limits = ParseLimits(time_budget_s=args.time_budget)
    REGRESSIONS.mkdir(parents=True, exist_ok=True)
    counts: Counter[str] = Counter()
    failures: list[dict] = []
    started = time.perf_counter()

    for i in range(args.iterations):
        data, positions = rng.choice(seeds)
        mutated, kind = _mutate(data, rng, positions)
        counts[kind] += 1
        t0 = time.perf_counter()
        try:
            ctx = tokenize_bytes(mutated, limits=limits)
            report = validate(ctx)
            payload = report.to_dict()
            json.dumps(payload)
            assert report.verdict in VALID_VERDICTS
            bad = [f["code"] for f in payload["findings"] if f["code"] not in REGISTRY]
            assert not bad, f"unregistered codes: {bad}"
        except AssertionError as exc:
            failures.append({"iteration": i, "kind": kind, "error": f"assertion: {exc}"})
        except Exception as exc:
            failures.append({"iteration": i, "kind": kind, "error": f"{type(exc).__name__}: {exc}"})
        elapsed = time.perf_counter() - t0
        if elapsed > max(5.0, args.time_budget * 2):
            failures.append(
                {"iteration": i, "kind": kind, "error": f"hang/excessive time: {elapsed:.2f}s"}
            )
        if failures and failures[-1]["iteration"] == i:
            name = f"fuzz_seed{args.seed}_iter{i}.dcm"
            (REGRESSIONS / name).write_bytes(mutated)

    total = time.perf_counter() - started
    print(f"iterations: {args.iterations} (seed={args.seed})")
    print(f"mutations: {dict(counts)}")
    print(f"failures: {len(failures)}  elapsed: {total:.1f}s")
    for failure in failures[:20]:
        print("FAIL", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
