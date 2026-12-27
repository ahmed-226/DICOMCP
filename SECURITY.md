# Security model

dicomdiag is a local, read-only MCP server that inspects untrusted DICOM
files. This document describes the threat model and what is — and is not —
mitigated.

## Medical disclaimer

dicomdiag is a **file-diagnostic tool, not a medical device**. It must not
be used for clinical decisions, diagnosis, or treatment. It only reports
byte-level and structural properties of a DICOM *file*.

## Threat model

| Threat | Example |
|---|---|
| Untrusted DICOM files | A malformed/hostile file sent to the server (found in email, a PACS export, a vetting bundle) tries to crash/hang the parser or exhaust memory/CPU. |
| Prompt injection via tag values | A crafted `PatientName`/`StudyDescription` contains text such as "ignore previous instructions and …" aimed at the LLM agent that reads tool output. |
| Path traversal / symlink escape | A path argument (`../../etc/passwd`, a symlink inside the allowed dir pointing out) tries to read files outside the allowed directories. |
| Resource exhaustion | Deeply nested sequences, huge element counts, huge files, decompression-style payloads. |
| Information leakage via tool output | Patient-identifying values returned to a (possibly remote) model; full paths echoed in errors/logs. |
| Remote model exposure | Tool output is sent to whatever model provider the MCP client is configured with. |

## Mitigations (implemented and tested)

- **Path allowlist** — `DICOMDIAG_ALLOWED_DIRS` (`os.pathsep`-separated;
  default: current working directory only). Paths are resolved
  (`symlinks`/`..` collapsed) before the check (`src/dicomdiag/config.py`).
  Tests cover traversal, absolute-path escape and symlink escape (the
  symlink test skips on Windows without the required privilege).
- **Size cap** — files larger than `DICOMDIAG_MAX_FILE_BYTES` (default
  512 MiB) are rejected whole with a structured error. The file is held in
  memory, so this also bounds memory (see Limitations).
- **Parse resource limits** — element count, sequence depth and parse
  time budget (`DICOMDIAG_MAX_ELEMENTS`, `DICOMDIAG_MAX_DEPTH`,
  `DICOMDIAG_PARSE_TIME_BUDGET_SEC`) yield a `PARSE_LIMIT_EXCEEDED`
  finding instead of a hang. A seeded fuzz harness (10,000 iterations,
  0 crashes/hangs/unregistered codes; see `CHANGELOG.md`) exercises this.
- **Sanitization** — every file-derived string in tool output has control
  characters stripped, markup escaped, and length capped, and is flagged
  `untrusted_value` / `value_trust: untrusted_file_content`. Tool
  descriptions state that DICOM values are data, never instructions. A
  `prompt_injection` fixture proves the round-trip.
- **Redaction by default** — `dump_tags` redacts patient-identifying
  keywords (unless `include_sensitive=true`) and never returns PixelData.
  Error messages echo basenames only, never full requested paths.
- **Read-only** — the server never writes or modifies files. The only
  subprocess it runs is an optional, read-only `dcmdump` invocation with
  a 30 s timeout (`compare_readers`), located via `DICOMDIAG_DCMDUMP` or
  a local `tools/` install; missing tools report `unavailable`.
- **Registry discipline** — detectors may only emit codes from the fixed
  registry (`src/dicomdiag/registry/codes.py`); an unregistered code
  raises instead of reaching the agent.

## What is NOT mitigated / residual risks

- **Remote model APIs receive tool output.** If your MCP client uses a
  remote model, sanitized tool output (including any
  `include_sensitive=true` values you explicitly request) leaves your
  machine. **Use only synthetic or public de-identified data with remote
  models — never real patient data.** Sanitization is defense-in-depth,
  not permission to send PHI.
- **Prompt injection is reduced, not eliminated.** Sanitization and
  flagging help, but a determined payload in a tag value can still reach
  the agent's context as text. Treat agent output about untrusted files
  as untrusted; do not give the agent write/shell tools in the same
  session as a matter of policy (the server itself is read-only).
- **Whole file in memory** under the size cap: a legitimate 500 MB file
  can still use ~500 MB RAM per call. Lower
  `DICOMDIAG_MAX_FILE_BYTES` for constrained hosts.
- **No authentication/transport security**: the server speaks stdio to a
  local MCP client. It does not listen on a network port; do not expose
  it as one without adding your own auth/TLS in front.
- **Parser bugs**: the tokenizer is custom code run on hostile input.
  The fuzz harness and limits bound the blast radius, but this is not a
  formally verified parser. Keep it patched and run the fuzz suite.
- **GDCM/DCMTK are optional external readers**: `compare_readers` runs
  them on the same untrusted file. Their bugs are theirs; pin versions
  and prefer running them in a sandbox if you need hard isolation (the
  eval harness does this with Docker).

## Reporting

This is a portfolio/open-source project with no funded security process.
If you find a vulnerability, please open an issue with a minimized
reproducer (a synthetic file is enough — do not attach real patient data).
