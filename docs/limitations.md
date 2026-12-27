# Limitations

What DICOMCP does not do — so you don't lean on the wrong thing.

- **Compressed pixel data is detected, not decoded.** JPEG, JPEG-LS,
  JPEG 2000 and RLE files are reported as `DECODER_NOT_AVAILABLE`.
  Deflated datasets are likewise reported, not inflated.
- **Required-attribute checks are minimal.** They cover a small set of
  image attributes. DICOMCP is not a full conformance validator, and
  cross-field inconsistencies are warnings — some viewers tolerate them.
- **Files are read whole into memory** (up to the 512 MiB default cap).
  Lower `DICOMCP_MAX_FILE_BYTES` on small machines.
- **GDCM is unavailable on Windows.** The Python wheel fails to load
  there, so `compare_readers` reports GDCM as `unavailable` instead of
  failing. `dcmdump` is optional too — set `DICOMCP_DCMDUMP` to use one.
- **Files without a usable file-meta header** get their encoding guessed
  from trial parses (Explicit LE/BE, Implicit LE) and are flagged
  `TRANSFER_SYNTAX_UNDETERMINED`. Truly ambiguous files may be misjudged.
- **No network protocols.** DICOMCP inspects local files only over MCP
  stdio. DIMSE (network DICOM) and DICOMweb are out of scope.
- **Findings describe the file, not a specific viewer.** A file flagged
  as a likely load failure may still open in a tolerant viewer.
