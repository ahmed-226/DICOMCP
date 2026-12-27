# DICOMCP

[![CI](https://github.com/ahmed-226/dicomcp/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmed-226/dicomcp/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-stdio-blue)](https://modelcontextprotocol.io/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey)](#)

An MCP server that helps an AI agent explain **why a DICOM file fails to
load** — missing `DICM` marker, truncated data, wrong transfer syntax,
mismatched image attributes — no matter which viewer rejected it.

The code decides what is broken; the agent only explains it. Checks run
in stages, so a fatal structural problem (like truncation) stops further
checks instead of producing misleading extra warnings.

> This is a file-diagnostic tool, not a medical device. Do not use it for
> clinical decisions. No real patient data was used in this project.

## Quickstart

```bash
python -m venv .venv
# Linux/macOS:  source .venv/bin/activate
# Windows (PowerShell):  .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q
python -m dicomcp.server   # normally started by your MCP client
```

### OpenCode

Copy [`examples/opencode.example.json`](examples/opencode.example.json)
to `opencode.json` in this folder (that file is git-ignored — it's your
local config). Activate the venv first (so `python` finds the installed
package), then run `/mcps` — you should see `dicomcp` connected.

### Other MCP clients

```json
{
  "mcpServers": {
    "dicomcp": {
      "command": "python",
      "args": ["-m", "dicomcp.server"],
      "env": { "DICOMCP_ALLOWED_DIRS": "." }
    }
  }
}
```

Then ask the agent, for example: *"Why does `broken.dcm` fail to open?"*
The file must be inside an allowed directory (see Configuration).

## Example

For a truncated file, `validate_file` returns:

```json
{
  "file": "truncated_overrun.dcm",
  "verdict": "unloadable",
  "findings": [{
    "code": "ELEMENT_LENGTH_OVERRUN",
    "offset": 552,
    "tag": "(7FE0,0010)",
    "evidence": {"declared_length": 24, "remaining_bytes": 19}
  }],
  "skipped_stages": ["transfer_syntax", "semantic", "encoding"]
}
```

The agent can then explain in plain words: PixelData declares 24 bytes
but only 19 remain, so the file was probably truncated when it was
written or transferred — re-export or re-transfer it.

## Tools

| Tool | What it does |
|---|---|
| `validate_file` | Full diagnosis with codes, offsets, and evidence |
| `inspect_header` | DICM marker, size, transfer syntax, SOP identifiers |
| `dump_tags` | List elements (tag/VR/length/offset); patient values redacted by default |
| `check_pixel_data` | Expected vs actual pixel-data size |
| `find_truncation` | Where the file breaks |
| `compare_readers` | Ask pydicom/GDCM/DCMTK what they think |
| `validate_directory` | Check a whole series for missing/duplicate slices |
| `list_failure_codes` | List all diagnosis codes |
| `explain_code` | Explain one code |

Codes are grouped by category: container, structural, transfer syntax,
semantic, encoding. Use `list_failure_codes` to see them all.

## Configuration

All optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `DICOMCP_ALLOWED_DIRS` | current folder | Folders the server may read (`os.pathsep`-separated) |
| `DICOMCP_MAX_FILE_BYTES` | 536870912 (512 MiB) | Largest file accepted |
| `DICOMCP_MAX_ELEMENTS` | 1000000 | Parse limit |
| `DICOMCP_MAX_DEPTH` | 50 | Parse limit on nesting |
| `DICOMCP_PARSE_TIME_BUDGET_SEC` | 10 | Parse time budget |
| `DICOMCP_DCMDUMP` | — | Path to a `dcmdump` binary for `compare_readers` |

The server is read-only and runs locally over stdio. Text taken from
DICOM files is treated as untrusted data (sanitized and flagged), never
as instructions. See [SECURITY.md](SECURITY.md) before pointing a remote
model at real files — **use only synthetic or de-identified data with
remote models.**

## Limitations

Compressed pixel data is detected but not decoded; required-attribute
checks cover a minimal set; GDCM is unavailable on Windows. Full list:
[docs/limitations.md](docs/limitations.md). How it works internally:
[docs/architecture.md](docs/architecture.md).

## Development

```bash
pytest -q
make fixtures    # regenerate test fixtures
make fuzz        # short fuzz pass
make lint typecheck
make crosscheck  # compare against DCMTK dcmdump (needs dcmdump)
```

## License

This project is licensed under the MIT License. See the LICENSE file for details. Third-party dependencies and data are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
