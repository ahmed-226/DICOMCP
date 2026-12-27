# Architecture

dicomdiag is a local, read-only MCP server. The design contract is:
**code decides what is broken, the agent only explains it.** Detectors
emit findings from a fixed registry of codes; the LLM ranks causes and
writes prose, but never invents a code.

```mermaid
flowchart TD
    A[DICOM file bytes<br/>untrusted] --> B[IO layer<br/>reader.py / tokenizer.py<br/>bounds-checked, exact offsets]
    B --> C[FileContext<br/>elements, meta, parse issues<br/>resource limits]
    C --> D[Runner stages + gating<br/>runner.py STAGES]
    D --> E1[container<br/>DICM marker]
    D --> E2[structural<br/>overrun, unclosed, odd length,<br/>parse limit, UNKNOWN]
    D --> E3[transfer_syntax<br/>unknown / undetermined /<br/>unsupported / decoder]
    D --> E4[semantic<br/>required attrs, pixel length,<br/>cross-field consistency]
    D --> E5[encoding<br/>character set]
    E1 --> F[Registry<br/>registry/codes.py<br/>single source of truth]
    E2 --> F
    E3 --> F
    E4 --> F
    E5 --> F
    F --> G[Report<br/>report.py<br/>verdict + findings + skipped stages]
    G --> H[MCP layer<br/>server.py — 9 tools, stdio]
    H --> I[LLM agent<br/>explains, never decides codes]
```

## Layers

| Layer | Files | Responsibility |
|---|---|---|
| Parser | `src/dicomdiag/io/reader.py`, `io/tokenizer.py` | Bounds-checked tokenizing with exact byte offsets. No silent repair (the opposite of what a diagnostic tool wants). Own tokenizer — pydicom is used only for the tag→VR/keyword dictionary (`dictionary.py`). Handles Explicit VR LE, Implicit VR LE, Explicit VR BE (after file meta), undefined-length sequences and encapsulated pixel data structurally. |
| Registry | `src/dicomdiag/registry/codes.py`, `registry/transfer_syntaxes.py` | Every code a detector may emit (15 today): category, severity, summary, likely causes, next step. Plus the transfer-syntax UID table (known/compressed/decoder hints). |
| Detectors | `src/dicomdiag/checks/` (`container`, `structural`, `transfer`, `semantic`, `encoding`) | One function per check; each returns `Finding`s with evidence (offset, tag, declared vs remaining, …) and no prose diagnosis. |
| Staged gating | `src/dicomdiag/runner.py` (`STAGES`, `validate`) | Ordered stages — container → structural → transfer_syntax/semantic/encoding. A `fatal` finding in a stage suppresses downstream stages that depend on it, so e.g. a truncation does not also produce semantic noise about Rows/Columns. Skipped stages are reported. |
| Report | `src/dicomdiag/report.py`, `src/dicomdiag/sanitize.py` | Verdict (`no_issues_found` / `warnings_only` / `likely_load_failure` / `unloadable`), sanitized finding dicts. All file-derived strings are sanitized and flagged `untrusted_value`. |
| MCP layer | `src/dicomdiag/server.py` | Thin FastMCP wrappers: 9 tools, stdio transport, tool descriptions warning that DICOM values are untrusted data, never instructions. Domain logic lives in `runner.py` functions (`diagnose_path`, `dump_tags`, …) so it is testable without MCP. |
| Config/security | `src/dicomdiag/config.py` | Path allowlist (`DICOMDIAG_ALLOWED_DIRS`, resolved symlinks/`..`), size cap (`DICOMDIAG_MAX_FILE_BYTES`, default 512 MiB), parse limits. See `SECURITY.md`. |

## Walkthrough: `validate_file` from bytes to findings

1. **Load** — `config.read_allowed_file` resolves the path against the
   allowlist, enforces the size cap, and reads the bytes.
   `io.tokenizer.load_context` tokenizes them into a `FileContext`:
   file-meta elements, dataset elements (tag, VR, length, header/value
   offsets, depth), DICM-marker flag, encoding actually used (declared,
   or the cleanest of Explicit LE/BE/Implicit LE trials for meta-less or
   mismatched files), and any `unknown_issues` / parse-limit markers.
2. **Stage: container** — `check_dicm_marker` verifies bytes 128–131.
3. **Stage: structural** (requires container) — token-level checks:
   parse-limit hit, declared length past EOF, unclosed undefined-length
   element, odd-length string value, unexplained parse issues
   (`UNKNOWN`).
4. **Stages: transfer_syntax / semantic / encoding** (each requires
   structural to have produced no `fatal`) — transfer-syntax UID
   registry lookup (unknown/undetermined/unsupported/deflated/compressed
   without decoder), required image-storage attributes, pixel-data
   length vs `Rows × Columns × SamplesPerPixel × bytesPerSample ×
   frames` (including 1-bit packed and multi-frame), cross-field
   consistency (`BitsStored`/`BitsAllocated`/`HighBit`, photometric vs
   samples, …), and charset validity.
5. **Registry lookup** — `runner.validate` attaches the `FindingSpec`
   for every emitted code (raising on an unregistered code) and records
   `fatal` categories for gating.
6. **Report** — `report.verdict_for` maps severities to a verdict;
   `finding_to_dict` sanitizes evidence and joins registry prose
   (summary, likely causes, next step). The MCP tool returns
   `{file, verdict, findings[], skipped_stages[]}`; the agent explains
   those findings to the user.

## Why a custom tokenizer?

pydicom (with `force=True`) repairs or tolerates exactly the damage this
tool exists to diagnose, and does not report byte offsets. Our tokenizer
keeps exact offsets and stops loudly, which is what makes
`ELEMENT_LENGTH_OVERRUN at offset 552` possible. The tokenizer is
cross-checked element-for-element against DCMTK `dcmdump`
(`scripts/crosscheck_dcmdump.py`, `docs/crosscheck.md`) and pydicom is
used as a differential reader in `compare_readers`, not as the parser.
