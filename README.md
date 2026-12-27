# dicomdiag — DICOM Diagnostic MCP Server

dicomdiag is a local, read-only MCP server that lets an LLM agent diagnose
**why a DICOM file fails to load** — missing `DICM` marker, truncated pixel
data, wrong transfer syntax, inconsistent image attributes — using
byte-level checks that work regardless of which viewer (Horos, Weasis,
3D Slicer, …) rejected the file. The design contract is **code decides
what is broken, the agent only explains it**: deterministic detectors emit
findings from a fixed registry of 15 codes in ordered, gated stages (a
fatal structural fault suppresses downstream semantic noise), and the
agent ranks causes and writes the explanation without inventing codes.

> dicomdiag is a file-diagnostic tool, **not a medical device**, and must
> not be used for clinical decisions. No real patient data was used in
> this project: fixtures are synthetic and external samples are public
> test files (see [THIRD_PARTY.md](THIRD_PARTY.md)).

CI: [`.github/workflows/ci.yml`](.github/workflows/ci.yml) (Linux +
Windows × Python 3.10/3.12). _Add the GitHub Actions badge here once a
git remote exists._

## Quickstart

```bash
python -m venv .venv
# Linux/macOS:  source .venv/bin/activate
# Windows (PowerShell):  .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q
```

Run the server (stdio MCP transport — normally launched by your MCP
client, below):

```bash
python -m dicomdiag.server   # or the `dicomdiag` console entry point
```

### OpenCode

This repo's `opencode.json` registers the server for OpenCode sessions
opened in this directory (`python -m dicomdiag.server`, cwd = repo
root). Run `/mcps` to see `dicomdiag ✓ connected`. Activate the venv
(so `python` finds the installed package) or adjust the command locally
— do not commit an absolute local path. See
[`examples/opencode.example.json`](examples/opencode.example.json).

### Generic MCP client

```json
{
  "mcpServers": {
    "dicomdiag": {
      "command": "python",
      "args": ["-m", "dicomdiag.server"],
      "env": { "DICOMDIAG_ALLOWED_DIRS": "." }
    }
  }
}
```

(`examples/mcp-generic.example.json`.) Then ask the agent, e.g.
*"Why does `broken.dcm` (in the allowed directory) fail to open?"*

## Demo

Example diagnosis (tool output verbatim for
`tests/fixtures/truncated_overrun.dcm`; agent wording illustrative):

```json
{
  "file": "truncated_overrun.dcm",
  "verdict": "unloadable",
  "findings": [{
    "code": "ELEMENT_LENGTH_OVERRUN",
    "severity": "fatal",
    "category": "structural",
    "offset": 552,
    "tag": "(7FE0,0010)",
    "evidence": {"declared_length": 24, "remaining_bytes": 19}
  }],
  "skipped_stages": ["transfer_syntax", "semantic", "encoding"]
}
```

Agent: *"The file is truncated: PixelData `(7FE0,0010)` at offset 552
declares 24 bytes but only 19 remain (`ELEMENT_LENGTH_OVERRUN`, fatal).
Re-export or re-transfer the file; the downstream checks were skipped
because the structural fault makes them unreliable."*

> 📹 **Demo recording: placeholder** — a short screen recording of this
> flow will be added by the project owner. (Not yet recorded; nothing
> above depends on it.)

## Tools (9)

| Tool | Purpose |
|---|---|
| `validate_file(path)` | Full diagnosis: verdict + findings (code, severity, category, offset, tag, evidence, likely causes, next step), skipped stages |
| `inspect_header(path)` | DICM marker, file size, transfer syntax, SOP class/instance |
| `dump_tags(path, group?, keyword?, max_value_bytes=64, include_sensitive=false)` | Elements with tag/VR/length/offset; patient values redacted by default, PixelData never returned |
| `check_pixel_data(path)` | Expected vs actual pixel bytes, compression + decoder status |
| `find_truncation(path)` | Last valid offset, first broken offset, reason |
| `compare_readers(path)` | Differential check: pydicom strict/`force`, GDCM and `dcmdump` (optional readers report `unavailable`) |
| `validate_directory(path)` | Series-level: files grouped by SeriesInstanceUID; duplicate/missing slices, inconsistent Rows/Columns/orientation/spacing |
| `list_failure_codes(category?)` | The registered diagnostic vocabulary |
| `explain_code(code)` | One registry entry in detail |

## Finding codes (15)

| Code | Category | Severity | Summary |
|---|---|---|---|
| `NO_DICM_MARKER` | container | error | Bytes 128-131 do not contain the 'DICM' prefix. |
| `ELEMENT_LENGTH_OVERRUN` | structural | fatal | A data element's declared length extends past the end of the file. |
| `UNCLOSED_UNDEFINED_LENGTH` | structural | fatal | An undefined-length element never reaches its delimiter (FFFE,E0DD). |
| `ODD_LENGTH_VALUE` | structural | warning | A string-valued element has an odd length; DICOM values are padded to even length. |
| `PARSE_LIMIT_EXCEEDED` | structural | fatal | Parsing stopped because a configured resource limit was reached. |
| `UNKNOWN` | structural | warning | An anomaly was detected that no registered check explains. |
| `UNKNOWN_TRANSFER_SYNTAX` | transfer_syntax | error | The transfer syntax UID is not a registered DICOM transfer syntax. |
| `TRANSFER_SYNTAX_UNDETERMINED` | transfer_syntax | warning | The dataset encoding could not be determined from file meta; an assumed encoding was used. |
| `UNSUPPORTED_TRANSFER_SYNTAX` | transfer_syntax | warning | Recognised syntax this server does not parse (deflated datasets need inflation) — a tool limitation, not necessarily corruption. |
| `DECODER_NOT_AVAILABLE` | transfer_syntax | warning | Pixel data uses a compressed transfer syntax and no decoder is available here. |
| `MISSING_REQUIRED_ATTRIBUTE` | semantic | error | An attribute required for an image storage object is absent. |
| `PIXEL_LENGTH_MISMATCH` | semantic | error | Pixel Data length does not equal Rows × Columns × SamplesPerPixel × bytesPerSample × frames. |
| `INCONSISTENT_ATTRIBUTE` | semantic | warning | Related attributes contradict each other (see evidence.field). |
| `SERIES_INCONSISTENCY` | semantic | warning | Files in one series disagree with each other (see evidence.kind). |
| `CHARACTER_SET_MISMATCH` | encoding | warning | SpecificCharacterSet declares a character set that is not recognised. |

## Evidence

Validation of the *detectors* (not the agent): 78 tests pass (1 skipped —
the symlink test needs privilege on Windows); a seeded fuzz run of
10,000 iterations had 0 crashes/hangs/unregistered codes
([CHANGELOG.md](CHANGELOG.md)); the tokenizer matches DCMTK `dcmdump`
element-for-element on compared fixtures (585/585 elements, 444/444
reconstructed offsets — [docs/crosscheck.md](docs/crosscheck.md)); a
157-file pydicom smoke run had 0 crashes (74 clean / 52 warnings-only /
27 likely-load-failure / 4 unloadable — [docs/triage.md](docs/triage.md));
an external sweep of 17 local test files (GDCM bug files + OSS-Fuzz
seeds) gave 12 clean / 2 warnings / 1 likely-failure / 2 unloadable
([docs/external-results.md](docs/external-results.md)).

Agent evaluation (25 scenarios: valid controls + largely single-fault
fixtures + 4 generated held-out variants; rubric in
[eval/README.md](eval/README.md)):

| Run | Correct / completed | False alarms | INFRA excluded | Source |
|---|---|---|---|---|
| Docker, nemotron, tools | 23/23 | 0/6 | 2 | [docs/evaluation-docker.md](docs/evaluation-docker.md) |
| Docker, nemotron, baseline | 0/4 | 4/4 | 21 | [docs/evaluation-docker.md](docs/evaluation-docker.md) |
| Docker remaining, hy4 / iceman, baseline | 0/5; 3/15 | 1/1 each | 16; 1 | [docs/evaluation-docker.md](docs/evaluation-docker.md) |
| Native earlier, muse-ember / deepseek, tools | 25/25; 19/20 | 0/6; 1/5 | 0; 5 | [docs/evaluation.md](docs/evaluation.md) |

**Do the tools improve accuracy? On this evidence, that has not been
shown.** Tools 23/23 must not be read as proof of value: the completed
Docker baseline (0/4) is a different case subset (all valid controls,
which the shared prompt primes as failures by asserting "a viewer
failed to load" the file), different models completed different chunks
under free-quota exhaustion, and the native baseline completed zero
runs. A baseline figure of 24/25 reported by the project owner has no
transcript in this repo, so it is not cited here; if it was produced
with shell/Python available it is a different condition (B) from the
no-tools baseline (A) — see [eval/README.md](eval/README.md) for the
condition definitions, rubric, and full analysis, and
[docs/evaluation-next.md](docs/evaluation-next.md) for the harder,
like-for-like evaluation proposed (not yet built, pending owner
approval). Held-out limitation: the held-out variants were generated
by this same system, not a third party, and the models were free-tier
models of limited capability — no claims about stronger models.

## Security model

Local stdio, **read-only**, path-allowlisted (`DICOMDIAG_ALLOWED_DIRS`,
symlinks/`..` resolved, default cwd only), size-capped (512 MiB
default, whole file in memory), parse-limited (elements/depth/time →
`PARSE_LIMIT_EXCEEDED`, never a hang), output sanitized and flagged
`untrusted_value` (controls stripped, markup escaped, length capped —
DICOM tag values are data, never instructions), patient-identifying
values redacted by default. Full threat model, mitigations, and
residual risks (including: remote model APIs receive tool output, so
use only synthetic or public de-identified data, never PHI):
[SECURITY.md](SECURITY.md).

Configuration (all optional): `DICOMDIAG_ALLOWED_DIRS`,
`DICOMDIAG_MAX_FILE_BYTES` (536870912), `DICOMDIAG_MAX_ELEMENTS`
(1000000), `DICOMDIAG_MAX_DEPTH` (50),
`DICOMDIAG_PARSE_TIME_BUDGET_SEC` (10), `DICOMDIAG_DCMDUMP` (path to a
`dcmdump` binary for `compare_readers`).

## Known limitations — and what was not verified

- Compressed pixel data (JPEG/JPEG-LS/JPEG 2000/RLE) is **detected, not
  decoded** (`DECODER_NOT_AVAILABLE`); deflated datasets are not
  inflated (`UNSUPPORTED_TRANSFER_SYNTAX`).
- Per-SOP-class required-attribute rules are **minimal** (a small
  image-storage set); this is not a full conformance validator.
- GDCM reader support is best-effort and **unavailable on Windows**
  (the PyPI wheel fails to load native DLLs); `compare_readers`
  reports it `unavailable` instead of failing.
- DIMSE and DICOMweb are out of scope; no file writing, no network.
- **Not verified:** third-party broken files (held-out set is
  self-generated); stronger/non-free models; viewer-specific error
  mapping (no viewer screenshots recorded yet); like-for-like
  tools-vs-baseline accuracy (see Evidence); compressed-pixel decoding.
  Details: [docs/limitations.md](docs/limitations.md).

## Development

```bash
pip install -e ".[dev]"     # pytest, ruff, mypy
pytest -q                   # 78 passed, 1 skipped (Windows symlink)
make fixtures               # regenerate synthetic fixtures
make fuzz                   # 500 seeded iterations (CI-sized)
python scripts/fuzz.py --iterations 10000 --seed 1234
make crosscheck             # tokenizer vs DCMTK dcmdump (needs dcmdump)
make lint typecheck         # ruff + mypy (src/)
make eval-build eval-run eval-score   # Docker eval (see eval/README.md)
```

`scripts/make_fixtures.py` builds a tiny synthetic phantom DICOM with
pydicom and derives one broken variant per code; tests assert each
fixture yields exactly its code and valid files yield nothing. CI
(`.github/workflows/ci.yml`) runs lint, type-check, tests and a short
500-iteration fuzz on Linux + Windows, plus a build-only job for
`eval/Dockerfile` (no model calls, no secrets). To add a finding code,
follow [CONTRIBUTING.md](CONTRIBUTING.md) — codes come only from
reproducible failures. Architecture:
[docs/architecture.md](docs/architecture.md); all docs:
[docs/README.md](docs/README.md); status: [docs/STATUS.md](docs/STATUS.md).

## License and third-party data

MIT — see [LICENSE](LICENSE) (replace the "dicomdiag contributors"
placeholder with the owner's name before publishing). Third-party
dependencies and data, with licenses and sources: [THIRD_PARTY.md](THIRD_PARTY.md).
Committed data is our own synthetic fixtures only; GDCM test files
(upstream: no license detected) and DCMTK tools stay local under
git-ignored `data/external/` and `tools/` and are never redistributed.
