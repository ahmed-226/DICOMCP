# Evaluation results (Phase 7)

Execution mode: docker on WSL (image dicomdiag-eval, opencode 2.6.3 pinned, cases mounted read-only at /work/cases, answers.json host-only); free models nemotron-3.5-lightning + flint-v1.1.
Provider-level failures (e.g. free-tier quota exhausted mid-run) are listed under Misses as INFRA and excluded from accuracy denominators.
Scenarios: 25 (includes negative controls and generated held-out blind-style variants; a third-party blind set is still pending from the project owner).
Total runs scored: 75.

> **How to read this (cleanup addendum).** Denominators exclude INFRA
> (quota) runs listed separately below — never derive a comparison from
> "23/23" alone. The only completed Docker tools condition is nemotron
> (23/23, 2 INFRA excluded); the only completed Docker baseline with
> that model is 0/4 on valid controls (21 INFRA excluded). That is
> **not** a like-for-like comparison (different case subsets, prompt
> priming — see analysis at the end). Two later remaining-chunk baseline
> runs with other free models are tabulated at the end; they must not be
> pooled with the nemotron baseline. Rubric, conditions A/B, and the
> missing "baseline 24/25" transcript note: `eval/README.md`.

## Accuracy by model and condition

| Model | Condition | Correct | Completed | Accuracy | False alarms (controls) | Invented codes | No CODE line | Infra failures |
|---|---|---|---|---|---|---|---|---|
| `opencode/flint-v1.1-free` | baseline | 0 | 0 | 0% | 0/0 | 0 | 0 | 25 |
| `opencode/nemotron-3.5-lightning-free` | baseline | 0 | 4 | 0% | 4/4 | 0 | 0 | 21 |
| `opencode/nemotron-3.5-lightning-free` | tools | 23 | 23 | 100% | 0/6 | 0 | 0 | 2 |

## Per-expected-code accuracy

| Model | Condition | Expected code | Correct/Total |
|---|---|---|---|
| `opencode/nemotron-3.5-lightning-free` | baseline | `NONE` | 0/4 |
| `opencode/nemotron-3.5-lightning-free` | tools | `CHARACTER_SET_MISMATCH` | 1/1 |
| `opencode/nemotron-3.5-lightning-free` | tools | `DECODER_NOT_AVAILABLE` | 1/1 |
| `opencode/nemotron-3.5-lightning-free` | tools | `ELEMENT_LENGTH_OVERRUN` | 2/2 |
| `opencode/nemotron-3.5-lightning-free` | tools | `INCONSISTENT_ATTRIBUTE` | 2/2 |
| `opencode/nemotron-3.5-lightning-free` | tools | `NONE` | 6/6 |
| `opencode/nemotron-3.5-lightning-free` | tools | `NO_DICM_MARKER` | 2/2 |
| `opencode/nemotron-3.5-lightning-free` | tools | `ODD_LENGTH_VALUE` | 1/1 |
| `opencode/nemotron-3.5-lightning-free` | tools | `PIXEL_LENGTH_MISMATCH` | 3/3 |
| `opencode/nemotron-3.5-lightning-free` | tools | `TRANSFER_SYNTAX_UNDETERMINED` | 1/1 |
| `opencode/nemotron-3.5-lightning-free` | tools | `UNCLOSED_UNDEFINED_LENGTH` | 1/1 |
| `opencode/nemotron-3.5-lightning-free` | tools | `UNKNOWN` | 2/2 |
| `opencode/nemotron-3.5-lightning-free` | tools | `UNKNOWN_TRANSFER_SYNTAX` | 1/1 |
| `opencode/nemotron-3.5-lightning-free` | tools | `UNSUPPORTED_TRANSFER_SYNTAX` | 1/1 |

## Misses (including failures)

- INFRA `case_011.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`tools` expected=['MISSING_REQUIRED_ATTRIBUTE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_024.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`tools` expected=['NO_DICM_MARKER'] — provider unavailable (free quota exhausted), excluded from accuracy
- `case_001.dcm` source=`valid.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NONE'] named=UNKNOWN_TRANSFER_SYNTAX rc=0 timeout=False …'CODE: UNKNOWN_TRANSFER_SYNTAX   The file likely uses a transfer syntax that the viewer does not support, preventing it from decoding the DICOM data. \x1b[0m > build · nemotron-3.5-lightning-free'
- `case_002.dcm` source=`explicit_be.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NONE'] named=UNKNOWN_TRANSFER_SYNTAX rc=0 timeout=False …"CODE: UNKNOWN_TRANSFER_SYNTAX The viewer could not recognize the DICOM file's transfer syntax UID, preventing it from decoding the pixel data and metadata. \x1b[0m > build · nemotron-3.5-lightning-free"
- `case_003.dcm` source=`implicit_le.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NONE'] named=UNKNOWN_TRANSFER_SYNTAX rc=0 timeout=False …"CODE: UNKNOWN_TRANSFER_SYNTAX The viewer likely could not identify or support the file's transfer syntax encoding. \x1b[0m > build · nemotron-3.5-lightning-free"
- INFRA `case_005.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_006.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NO_DICM_MARKER'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_007.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['ELEMENT_LENGTH_OVERRUN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_008.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['PIXEL_LENGTH_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_009.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['UNKNOWN_TRANSFER_SYNTAX'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_010.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['DECODER_NOT_AVAILABLE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_011.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['MISSING_REQUIRED_ATTRIBUTE'] — provider unavailable (free quota exhausted), excluded from accuracy
- `case_004.dcm` source=`encapsulated_valid.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NONE'] named=UNKNOWN_TRANSFER_SYNTAX rc=0 timeout=False …'CODE: UNKNOWN_TRANSFER_SYNTAX  The DICOM file uses an unsupported or unknown transfer syntax that the viewer cannot decode. \x1b[0m > build · nemotron-3.5-lightning-free'
- INFRA `case_012.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['UNCLOSED_UNDEFINED_LENGTH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_013.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['ODD_LENGTH_VALUE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_015.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['UNKNOWN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_016.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['UNKNOWN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_014.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['CHARACTER_SET_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_017.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['UNSUPPORTED_TRANSFER_SYNTAX'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_018.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['PIXEL_LENGTH_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_020.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['INCONSISTENT_ATTRIBUTE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_019.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['INCONSISTENT_ATTRIBUTE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_021.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['TRANSFER_SYNTAX_UNDETERMINED', 'NO_DICM_MARKER'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_022.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['ELEMENT_LENGTH_OVERRUN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_024.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NO_DICM_MARKER'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_025.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_023.dcm` model=`opencode/nemotron-3.5-lightning-free` condition=`baseline` expected=['PIXEL_LENGTH_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_003.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_002.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_004.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_001.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_008.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['PIXEL_LENGTH_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_006.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NO_DICM_MARKER'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_005.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_007.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['ELEMENT_LENGTH_OVERRUN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_009.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['UNKNOWN_TRANSFER_SYNTAX'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_010.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['DECODER_NOT_AVAILABLE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_011.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['MISSING_REQUIRED_ATTRIBUTE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_012.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['UNCLOSED_UNDEFINED_LENGTH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_013.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['ODD_LENGTH_VALUE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_014.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['CHARACTER_SET_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_016.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['UNKNOWN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_015.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['UNKNOWN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_018.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['PIXEL_LENGTH_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_017.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['UNSUPPORTED_TRANSFER_SYNTAX'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_019.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['INCONSISTENT_ATTRIBUTE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_020.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['INCONSISTENT_ATTRIBUTE'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_021.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['TRANSFER_SYNTAX_UNDETERMINED', 'NO_DICM_MARKER'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_022.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['ELEMENT_LENGTH_OVERRUN'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_023.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['PIXEL_LENGTH_MISMATCH'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_024.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NO_DICM_MARKER'] — provider unavailable (free quota exhausted), excluded from accuracy
- INFRA `case_025.dcm` model=`opencode/flint-v1.1-free` condition=`baseline` expected=['NONE'] — provider unavailable (free quota exhausted), excluded from accuracy

## Runs excluded for infrastructure reasons (quota), by case ID

INFRA = provider unavailable / free-quota exhausted (`returncode != 0`
with "Free usage limit" in output). Excluded from every denominator
above. Per-case detail is in the Misses list above.

| Model | Condition | Excluded (n) | Case IDs |
|---|---|---|---|
| `opencode/nemotron-3.5-lightning-free` | tools | 2 | case_011, case_024 |
| `opencode/nemotron-3.5-lightning-free` | baseline | 21 | case_005–case_025 (except none completed; completed: case_001–case_004) |
| `opencode/flint-v1.1-free` | baseline | 25 | case_001–case_025 (all) |

## Later remaining-chunk Docker baseline runs (not in the 75-run table above)

Scored with the same rubric (`eval/score.py` logic) from
`eval/results/docker-remaining-*.jsonl`. Different models and case
subsets from the table above — do not pool.

| Model | Condition | Correct / completed | False alarms | Invented | INFRA excluded (case IDs) | Mean s (completed) |
|---|---|---|---|---|---|---|
| `opencode/hy4-flash-free` | baseline | 0/5 | 1/1 (case_005) | 0 | 16: case_006, 007, 008, 009, 011, 012, 013, 014, 015, 017, 020, 021, 022, 023, 024, 025 | 18.0 |
| `opencode/iceman-free` | baseline | 3/15 | 1/1 (case_025) | 0 | 1: case_013 | 14.9 |

hy4 completed misses: case_005 (`NONE`→`ELEMENT_LENGTH_OVERRUN`, false
alarm), case_010 (`DECODER_NOT_AVAILABLE`→`UNKNOWN`), case_016
(`UNKNOWN`→`NO_DICM_MARKER`), case_018
(`PIXEL_LENGTH_MISMATCH`→`NO_DICM_MARKER`), case_019
(`INCONSISTENT_ATTRIBUTE`→`DECODER_NOT_AVAILABLE`).
iceman correct (3/15): case_006, case_021, case_024 — all
`NO_DICM_MARKER` (case_021 also accepts `TRANSFER_SYNTAX_UNDETERMINED`).
Iceman's other 12 completed runs mostly guessed `NO_DICM_MARKER`
regardless of fault. No `pydicom`/hex-dump shell work appears in the
retained completed baseline outputs; `ls -la /work/cases` appears only
in quota-failed transcripts — the baseline was intended condition A
(no tools/no shell, prompt-only) with shell technically available
under `opencode run --auto` (see `eval/README.md`).

Tools-condition step counts for comparison (completed runs):
nemotron Docker tools — 23 `dicomdiag_*` mentions / 23 runs, mean
15.2 s, 0 invented codes, 0/6 control false alarms. Token counts are
not recorded by the harness. No (model, condition, case) was repeated,
so consistency across repeats cannot be assessed from these files.

## Analysis: the false alarm and the baseline misses

- **The one tools false alarm (earlier native runs,
  `docs/evaluation.md`):** deepseek tools, `case_004.dcm`
  (`encapsulated_valid.dcm`, expected `NONE`) named `UNKNOWN`.
  `validate_file` on this fixture returns `no_issues_found`; the
  agent nevertheless explored encapsulated fragment tags
  (`dicomdiag_dump_tags` group `FFFE`, `find_truncation`) and guessed
  `UNKNOWN`. Lesson: tools reduce but do not eliminate false alarms on
  valid-but-unusual files — hence the proposed valid-but-unusual
  control family in `docs/evaluation-next.md`. (Docker nemotron tools
  had 0/6 false alarms; native muse-ember tools 0/6.)
- **Baseline misses in this Docker table:** nemotron baseline named
  `UNKNOWN_TRANSFER_SYNTAX` for all four completed cases
  (case_001 `valid`, case_002 `explicit_be`, case_003 `implicit_le`,
  case_004 `encapsulated_valid` — all expected `NONE`). Both prompts
  assert "A viewer failed to load …" even for controls, which primes a
  fault guess; with no inspection available (intended condition A),
  the model guessed. That is evidence the *prompting* handicaps the
  baseline on controls, not clean evidence tools improve fault
  diagnosis. A structural baseline miss also exists in the later runs:
  iceman case_017 expects `UNSUPPORTED_TRANSFER_SYNTAX`, a code the
  baseline prompt's list does not offer, so baseline could not score
  it correct by construction.

## Held-out limitation

The held-out variants (case_022–case_025) were generated by this same
system (`blind_blobs()`), not by a third party, and all models used
were free-tier models of limited capability. No claims about stronger
models follow from these runs. See `docs/evaluation-next.md`.
