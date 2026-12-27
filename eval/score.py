"""Score eval results against eval/answers.json; write docs/evaluation.md.

Metrics per (model, condition): accuracy (named code in expected list),
false alarms on negative controls (expected NONE, agent named a code),
invented codes (named code not in the registry — NONE excluded), and
per-code accuracy. Misses are listed with transcript excerpts. Nothing is
tuned on these results after the fact.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from dicomdiag.registry.codes import REGISTRY  # noqa: E402

CODE_RE = re.compile(r"CODE:\s*([A-Z][A-Z_]+|NONE)\b")


def extract_code(output: str) -> str | None:
    matches = CODE_RE.findall(output or "")
    return matches[-1] if matches else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", help="results JSONL files")
    parser.add_argument("--answers", default=str(REPO_ROOT / "eval" / "answers.json"))
    parser.add_argument("--out", default=str(REPO_ROOT / "docs" / "evaluation.md"))
    parser.add_argument(
        "--mode-note",
        default="native standalone (Docker not run locally)",
        help="execution mode note for the report",
    )
    args = parser.parse_args()

    answers = {a["case"]: a for a in json.loads(Path(args.answers).read_text(encoding="utf-8"))}
    records = []
    for path in args.results:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                records.append(json.loads(line))

    groups: dict[tuple[str, str], dict] = {}
    per_code: dict[tuple[str, str, str], Counter] = defaultdict(Counter)
    misses: list[str] = []
    for rec in records:
        key = (rec.get("model", "default"), rec.get("condition", "?"))
        named = extract_code(rec.get("output", ""))
        expected = answers.get(rec["case"], {}).get("expected", rec.get("expected", []))
        infra_failed = rec.get("returncode", 0) != 0 and (
            "Free usage limit" in (rec.get("output") or "") or bool(rec.get("timeout"))
        )
        correct = named is not None and named in expected
        is_control = expected == ["NONE"]
        invented = named is not None and named != "NONE" and named not in REGISTRY
        g = groups.setdefault(
            key,
            {
                "total": 0,
                "correct": 0,
                "controls": 0,
                "false_alarms": 0,
                "invented": 0,
                "no_code": 0,
                "timeouts": 0,
                "infra": 0,
            },
        )
        if infra_failed:
            g["infra"] += 1
            misses.append(
                f"- INFRA `{rec['case']}` model=`{key[0]}` condition=`{key[1]}` "
                f"expected={expected} — provider unavailable (free quota exhausted), "
                "excluded from accuracy"
            )
            continue
        g["total"] += 1
        g["correct"] += int(correct)
        g["controls"] += int(is_control)
        g["false_alarms"] += int(is_control and named not in (None, "NONE"))
        g["invented"] += int(invented)
        g["no_code"] += int(named is None)
        g["timeouts"] += int(bool(rec.get("timeout")))
        for code in expected:
            per_code[key + (code,)]["total"] += 1
            per_code[key + (code,)]["correct"] += int(correct)
        if not correct:
            tail = (rec.get("output", "")[-500:]).replace("\n", " ").strip()
            misses.append(
                f"- `{rec['case']}` source=`{rec.get('source')}` model=`{key[0]}` "
                f"condition=`{key[1]}` expected={expected} named={named} "
                f"rc={rec.get('returncode')} timeout={rec.get('timeout')} …{tail!r}"
            )

    lines = [
        "# Evaluation results (Phase 7)",
        "",
        f"Execution mode: {args.mode_note}.",
        (
            "Provider-level failures (e.g. free-tier quota exhausted mid-run) are listed "
            "under Misses as INFRA and excluded from accuracy denominators."
        ),
        (
            f"Scenarios: {len(answers)} (includes negative controls and generated held-out "
            "blind-style variants; a third-party blind set is still pending from the project owner)."
        ),
        f"Total runs scored: {len(records)}.",
        "",
        "## Accuracy by model and condition",
        "",
        "| Model | Condition | Correct | Completed | Accuracy | False alarms (controls) | Invented codes | No CODE line | Infra failures |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for (model, condition), g in sorted(groups.items()):
        acc = (g["correct"] / g["total"] * 100) if g["total"] else 0
        lines.append(
            f"| `{model}` | {condition} | {g['correct']} | {g['total']} | {acc:.0f}% | "
            f"{g['false_alarms']}/{g['controls']} | {g['invented']} | {g['no_code']} | {g['infra']} |"
        )
    lines += [
        "",
        "## Per-expected-code accuracy",
        "",
        "| Model | Condition | Expected code | Correct/Total |",
        "|---|---|---|---|",
    ]
    for (model, condition, code), c in sorted(per_code.items()):
        lines.append(f"| `{model}` | {condition} | `{code}` | {c['correct']}/{c['total']} |")
    lines += ["", "## Misses (including failures)", ""]
    lines += misses if misses else ["- none"]
    lines.append("")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"scored {len(records)} runs -> {out}")
    for (model, condition), g in sorted(groups.items()):
        print(
            model,
            condition,
            f"{g['correct']}/{g['total']}",
            f"false_alarms={g['false_alarms']}/{g['controls']}",
            f"invented={g['invented']}",
            f"infra={g['infra']}",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
