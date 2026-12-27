# Evaluation harness — conditions, rubric, and reproducibility

This harness tests whether the dicomdiag MCP tools help an LLM agent
diagnose why a DICOM file fails to load, compared with baselines.
**Read the honesty notes below before citing any number.** Full results:
`docs/evaluation-docker.md` (Docker, primary) and
`docs/evaluation.md` (earlier native runs). Proposal for a harder,
comparable evaluation: `docs/evaluation-next.md` (not yet built).

## Privacy note

Remote model APIs receive tool output. **Only synthetic fixtures,
generated variants, and public test files may be used here — never real
patient data.** Tool output is sanitized and patient-identifying values
are redacted by default, but that is defense-in-depth, not permission
to use PHI. Raw transcripts are git-ignored (`eval/results/`) because
they can contain local temp paths; sanitize paths before sharing any
excerpt. `eval/provider.local.json` (if present) may contain a provider
key and an ngrok/Kaggle-style endpoint — it is git-ignored, must never
be committed, and should be treated as compromised if ever shared.
Prefer environment variables for keys (below).

## Conditions (defined explicitly)

| Condition | Tools | Shell / Python | How it was run in the published results |
|---|---|---|---|
| **A — no tools, no shell** (only the file path) | No MCP server | Forbidden by prompt; **not enforced by harness config** in the published runs | `PROMPT_BASELINE` in `run_eval.py` implements A in intent. `opencode run --auto` still exposes shell/file tools, and some transcripts show `ls -la /work/cases` attempts before quota failures, while completed baseline answers show no tool traces (just a guessed `CODE:` line). Treat published "baseline" as *intended-A, unenforced*. |
| **B — shell + Python, no MCP** | No MCP server | Allowed (hex dump, `pydicom`, `dcmdump`, …) | **Not run as a defined condition in the published results.** If a future baseline scores near-perfect, check first whether it was actually condition B (or A-unenforced with a strong model using shell). Do not compare B against tools-condition A numbers as if they were A. |
| **tools** | dicomdiag MCP only (per prompt) | Forbidden by prompt, same enforcement caveat | `PROMPT_TOOLS`; transcripts of completed tools runs show `dicomdiag_*` calls (e.g. nemotron Docker: 23 mentions / 23 completed runs). |

The published Docker baseline completed only 4 runs (nemotron,
cases 001–004, all valid controls) before free-quota exhaustion; the
native baseline completed 0 runs. Later "remaining-chunk" Docker runs
with two other free models (hy4-flash, iceman) completed 5 and 15 runs
respectively — different models, different case subsets. **These cannot
be pooled into a single baseline accuracy.** See
`docs/evaluation-next.md` for the enforced-condition protocol proposed
next.

> Note on a reported "baseline 24/25": the project owner reported a
> later baseline result of 24/25 alongside tools 23/23. **No file in
> this repository (`eval/results/*.jsonl` or `docs/`) contains a
> 24/25 baseline run** — every baseline file present scores 0/4
> (nemotron Docker, 21 INFRA), 0/5 (hy4, 16 INFRA), or 3/15 (iceman,
> 1 INFRA), with the native baselines at 0 completed. Until that run's
> transcript (model, condition A vs B, case list) is added to
> `eval/results/` and scored, the 24/25 figure is **not cited** in the
> README or results docs. If it was condition B with a capable model,
> see the analysis below for why that would not contradict the tools
> being useful on harder cases.

## Why a strong baseline is plausible (analysis)

For the reported-but-unfiled 24/25, and for any future strong baseline:

1. **Shell availability.** If the agent could run shell/Python
   (condition B, or A-unenforced under `--auto`), a capable model can
   hex-dump bytes 128–131 for `DICM`, run `pydicom`, or call `dcmdump`
   itself — reinventing a subset of dicomdiag. That measures "model +
   generic tools", not "model alone".
2. **Obvious scenarios.** 21 of 25 scenarios are single-fault fixture
   mutations (zeroed DICM, truncated pixel data, wrong Rows) plus
   valid controls; the 4 held-out variants are truncate-by-7,
   Columns 3→5, zeroed DICM, and one real valid CT. Most faults are
   findable by inspection without domain tools.
3. **Scoring on identified cause.** Both conditions are scored by
   `eval/score.py`: extract the last `CODE:` line, check membership in
   the expected code list (`eval/answers.json`). The baseline cannot
   "name registry codes" from tool output, but its prompt *lists* 11
   codes + `NONE`, so naming the right cause from that list counts the
   same as naming it via tools. Caveats: the baseline list omits
   `TRANSFER_SYNTAX_UNDETERMINED`, `UNSUPPORTED_TRANSFER_SYNTAX`,
   `PARSE_LIMIT_EXCEEDED`, `SERIES_INCONSISTENCY` (case_017, deflated,
   is unwinnable in baseline), and both prompts assert "A viewer failed
   to load …" even for valid controls, priming false alarms.

## Rubric (same for both conditions)

- **Correct:** last `CODE: X` in output, `X ∈ expected[case]`
  (`answers.json`). `NONE` correct only on negative controls.
- **False alarm:** control (`expected == ["NONE"]`) where agent named
  any code other than `NONE`/no-code.
- **Invented code:** named code ∉ registry (15 codes in
  `src/dicomdiag/registry/codes.py`; `NONE` excluded).
- **INFRA:** `returncode != 0` with "Free usage limit" in output (or
  timeout) — quota/provider failures, **excluded from denominators**,
  listed with case IDs. Never count INFRA as a model miss, and never
  drop it silently.
- Report per (model × condition): correct/completed, false alarms
  x/y controls, invented, no-CODE, infra count, mean seconds, and
  tool mentions. Tokens are not recorded by this harness (JSONL fields:
  `case, source, expected, condition, model, returncode, timeout,
  seconds, output[, execution]`) — do not invent token numbers.
- **Consistency:** no (model, condition, case) was repeated in the
  published runs, so repeat-consistency cannot be assessed from them.

### Published numbers (each traceable to a doc in this repo)

| Run | Correct / completed | False alarms | Invented | INFRA excluded | Mean s (completed) | Source |
|---|---|---|---|---|---|---|
| Docker, nemotron, tools | 23/23 | 0/6 | 0 | 2 (case_011, case_024) | 15.2 | `docs/evaluation-docker.md` |
| Docker, nemotron, baseline | 0/4 | 4/4 | 0 | 21 | 15.0 | `docs/evaluation-docker.md` |
| Docker, flint, baseline | 0/0 | — | 0 | 25 | — | `docs/evaluation-docker.md` |
| Docker remaining, hy4, baseline | 0/5 | 1/1 | 0 | 16 | 18.0 | `docs/evaluation-docker.md` § later runs |
| Docker remaining, iceman, baseline | 3/15 | 1/1 | 0 | 1 (case_013) | 14.9 | `docs/evaluation-docker.md` § later runs |
| Native earlier, muse-ember, tools | 25/25 | 0/6 | 0 | 0 | 12.6 | `docs/evaluation.md` |
| Native earlier, deepseek, tools | 19/20 | 1/5 | 0 | 5 | 20.7 | `docs/evaluation.md` |

**Do tools help?** On this evidence: **not shown either way.** Tools
23/23 vs a 0/4 baseline compares different case subsets (all four
completed baseline runs were valid controls the prompt primed as
failures); the native tools runs have no completed baseline at all.
The only clean signal is on controls: tools conditions produced
0–1 false alarms per 5–6 controls, while nemotron baseline produced
4/4 — suggestive, tiny-n, and confounded by prompt priming. A
like-for-like A/B comparison (same model, same cases, enforced
conditions, repeats) is proposed in `docs/evaluation-next.md` and has
not been run.

## Isolation model

- Runners build anonymized `case_001.dcm` … `case_025.dcm` workdirs.
  `eval/answers.json` stays on the host; it is never mounted into the
  container. Docker runs mount cases read-only at `/work/cases`
  (`eval/run_docker_eval.py`); native runs use a temp workdir
  (`eval/run_eval.py`). Answer key separation is identical; Docker adds
  container isolation (the native runs are therefore "earlier/less
  reliable" — see `docs/evaluation.md` header).
- The tools-condition workdir registers dicomdiag with
  `DICOMDIAG_ALLOWED_DIRS` limited to the case dir. The baseline
  workdir has no MCP server configured (a fresh image has none).
- Held-out variants come from `blind_blobs()` in `run_eval.py`
  (deterministic; generated by this same system, **not third-party**).
  A third-party blind set can be dropped into `SCENARIOS` /
  `blind_blobs()` without scoring changes.

## Reproducing the published results

Versions used: Python 3.12.8 (host), pydicom 3.0.2, mcp 1.30.0,
pytest 9.2.0, DCMTK `dcmdump` 3.7.1, OpenCode 2.6.3 (pinned in
`eval/Dockerfile`; base image `python:3.12-slim` — pin by digest for a
fully reproducible rebuild), Docker via WSL daemon on the dev machine
(`wsl docker …`; on Linux use plain `docker`, or set `$DICOMDIAG_DOCKER`).

```bash
# 1. Build the evaluation image (build only; no model calls, no secrets)
docker build -f eval/Dockerfile -t dicomdiag-eval .

# 2. Prepare anonymized cases (writes eval/answers.json on the host;
#    cases + a tools/baseline opencode.json under eval/container-cases-*/)
python eval/run_docker_eval.py --model <provider/model> --condition tools \
    --out eval/results/docker-tools.jsonl --prepare-only

# 3. Run one condition/model (fresh container per case; cases :ro).
#    Credentials via environment understood by OpenCode / your provider,
#    e.g. $OPENCODE_API_KEY, or a git-ignored eval/provider.local.json.
#    Never put key values in the repo or in these commands' history.
python eval/run_docker_eval.py --model <provider/model> --condition tools \
    --out eval/results/docker-tools.jsonl
python eval/run_docker_eval.py --model <provider/model> --condition baseline \
    --out eval/results/docker-baseline.jsonl

# Chunking for quota/timeouts: --offset N --limit M, or
# --cases case_006.dcm,case_007.dcm (remaining-chunk reruns).

# 4. Score (writes docs/evaluation.md; pass --out to avoid overwriting)
python eval/score.py eval/results/docker-tools.jsonl eval/results/docker-baseline.jsonl \
    --mode-note "docker on WSL (image dicomdiag-eval, opencode 2.6.3 pinned, cases mounted read-only at /work/cases, answers.json host-only)"
```

Native (earlier) runner, for reference:

```bash
python eval/run_eval.py --prepare-only
EVAL_MODELS="opencode/muse-ember-1.1-free,opencode/deepseek-v4.1-flash-free" \
  python eval/run_eval.py --conditions tools --models "$EVAL_MODELS" \
    --out eval/results/tools.jsonl
python eval/run_eval.py --conditions baseline --models "$EVAL_MODELS" \
    --out eval/results/baseline.jsonl
python eval/score.py eval/results/tools.jsonl eval/results/baseline.jsonl
```

Notes: `eval/run_docker_eval.py` also forwards `$PACKET_API_KEY` into
the container when set (legacy provider passthrough; free OpenCode
models do not need it). Results JSONL appends; use a fresh `--out`
per run to keep denominators clean. `make eval-build/eval-run/eval-score`
wraps the Docker flow (see `Makefile`).
