# Known limitations

What dicomdiag does **not** do, stated plainly. See also `SECURITY.md`
and the "Known limitations" section of `README.md`.

- **Compressed pixel data is detected, not decoded.** JPEG, JPEG-LS,
  JPEG 2000 and RLE files are reported as `DECODER_NOT_AVAILABLE`
  (warning) with per-syntax decoder hints; pixel bytes are never
  decoded. Deflated Explicit VR datasets are not inflated either
  (`UNSUPPORTED_TRANSFER_SYNTAX`) — byte offsets would otherwise refer
  to the inflated buffer, not the file.
- **Per-SOP-class rules are minimal.** Required-attribute and
  consistency checks cover a small image-storage set
  (`MISSING_REQUIRED_ATTRIBUTE`, `INCONSISTENT_ATTRIBUTE` at warning
  level). This is not a full IOD/conformance validator (compare
  `dciodvfy`/DVTk); viewer tolerance for attribute inconsistencies
  varies, so warnings are advisory.
- **Whole file in memory under the size cap.** Files up to
  `DICOMDIAG_MAX_FILE_BYTES` (default 512 MiB) are read entirely into
  memory. Streaming is deferred; lower the cap on constrained hosts.
- **GDCM is best-effort and unavailable on Windows.** The PyPI `gdcm`
  wheel currently fails to load its native DLLs on Windows, so
  `compare_readers` honestly reports `gdcm: unavailable` there instead
  of failing. DCMTK `dcmdump` is likewise optional (local `tools/`
  install or `$DICOMDIAG_DCMDUMP`).
- **Meta-less / mismatched encodings are inferred.** Without a usable
  file-meta transfer syntax, Explicit LE/BE and Implicit LE parses are
  tried and the cleanest is adopted, reported as
  `TRANSFER_SYNTAX_UNDETERMINED` (warning). Truly ambiguous files (e.g.
  pydicom's `no_meta.dcm`) may be misjudged; see `docs/triage.md`.
- **No network protocols.** DIMSE and DICOMweb are out of scope.
  dicomdiag inspects local files only, read-only, over MCP stdio.
- **No viewer-specific logic.** Findings describe the file, not any
  particular viewer's tolerance. A file flagged `likely_load_failure`
  may still open in a tolerant viewer, and vice versa.
- **Series checks are shallow.** `validate_directory` compares
  instance numbers, Rows/Columns/SamplesPerPixel, orientation and
  spacing per `SeriesInstanceUID`; it does not verify slice ordering
  geometry beyond those fields, and it is non-recursive (max 10,000
  files).
- **Evaluation coverage is limited.** The published agent evaluation
  used free-tier models, generated (not third-party) held-out variants,
  and quota-truncated baseline runs. See `docs/evaluation-docker.md`
  and `docs/evaluation-next.md` for exactly what was and was not shown.
