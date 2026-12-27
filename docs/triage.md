# Phase 2 triage: the 9 "unloadable" pydicom samples

Method: for each file we recorded (1) our verdict/findings, (2) pydicom
strict and `force=True`, (3) DCMTK 3.7.1 `dcmdump` (exit code + stderr).
Our verdicts below are the pre-fix state (157-file smoke run:
73 clean / 49 warnings-only / 26 likely-load-failure / 9 unloadable).

| File | Ours (pre-fix) | pydicom | dcmdump | Verdict |
|---|---|---|---|---|
| `ExplVR_BigEndNoMeta.dcm` | unloadable: `ELEMENT_LENGTH_OVERRUN` at first element (read as LE) | strict: reject (no meta); force: OK (24 elements, BE) | rc 0, warning "Could not determine Transfer Syntax" | **False positive** — valid Explicit VR BE dataset without meta. Fix §2.2: encoding trials parse it cleanly as BE. |
| `image_dfl.dcm` | unloadable: garbage-tag overrun (deflate stream parsed as elements) | OK (29 elements, TS 1.2.840.10008.1.2.1.99) | rc 0, OK | **Ambiguous** — file is valid; deflated dataset is a tool limitation. Fix §2.3: registry entry, clean "unsupported" report, no garbage parsing. |
| `MR_truncated.dcm` | unloadable: `ELEMENT_LENGTH_OVERRUN`, PixelData 8192 declared / 8130 remain | OK (tolerant: silently accepts truncated pixels) | rc 1: "PixelData larger than remaining bytes" | **True positive** — genuinely truncated; dcmdump agrees. Keep. |
| `no_meta.dcm` | unloadable: overrun on first element | strict: reject; force: reads 1 element then stops | rc 1: same first-element overrun as ours | **Ambiguous** — meta-less dataset with a stray leading byte; readers disagree (an LE trial happens to re-align and reach EOF, but its first "element" is fake). After §2.2 it reports `TRANSFER_SYNTAX_UNDETERMINED` instead of a confident encoding claim. |
| `rtplan_truncated.dcm` | unloadable: element length overrun near EOF | OK (tolerant) | rc 1: premature end of stream | **True positive** — genuinely truncated. Keep. |
| `SC_rgb_jpeg.dcm` | unloadable: garbage-tag overrun at offset 364 | OK with warning "Expected explicit VR, but found implicit VR" | rc 1: parse error in sequence item | **Ambiguous** — dataset is actually Implicit VR while meta declares JPEG (Explicit). Non-conformant but readable by tolerant readers. Fix §2.2 generalised: trial encodings find the clean Implicit parse and report the mismatch as a warning, not "unloadable". |
| `UN_sequence.dcm` | unloadable: unclosed UN sequence + overrun | OK | rc 0 with CP-246 warning: UN undefined-length content read as implicit-LE sequence | **False positive** — legacy CP-246 encoding is legal-ish and both reference readers handle it. Fix: parse UN undefined-length content as Implicit VR LE items. |
| `emri_small_jpeg_2k_lossless_too_short.dcm` | unloadable: `UNCLOSED_UNDEFINED_LENGTH` (encapsulated PixelData) | OK with warning "EOF reached before delimiter" | rc 1: sequence delimitation error | **True positive** — file is truncated inside encapsulated data (name says so); both readers complain. Keep. |
| `parametric_map_double_float.dcm` | unloadable: garbage-tag overrun after `(7FE0,0009)` | OK (52 elements) | rc 0, OK | **False positive — our bug**: `OD` (and `OV`/`SV`/`UV`) missing from our long-length VR set, so DoubleFloatPixelData was read with a 2-byte length and the parser derailed into float data. Fix: complete long-length VR set + regression fixture. |

## Fixes applied (Phase 2)

- Long-length VR set completed (`OB OD OF OL OW OV SQ UC UN UR UT SV UV`).
- UN undefined-length sequences parsed as Implicit VR LE items (CP-246).
- Encoding trials (§2.2): when the declared/default parse is not clean, or
  no file-meta transfer syntax exists, Explicit LE / Explicit BE /
  Implicit LE are tried; a uniquely clean parse is adopted and reported
  via `TRANSFER_SYNTAX_UNDETERMINED` (warning). "Clean" requires reaching
  EOF with no overrun/unclosed/limit and only known VRs.
- Deflated Explicit VR (§2.3): registered; dataset parsing stops cleanly
  after file meta and `UNSUPPORTED_TRANSFER_SYNTAX` is reported.
  (Inflating was rejected: finding offsets would refer to the inflated
  buffer, not the file, breaking this tool's byte-offset contract.)

## After fixes

Re-run over all 157 pydicom samples (cache dir added to the allowlist for
the run): **74 clean / 52 warnings-only / 27 likely-load-failure /
4 unloadable, 0 crashes** (before: 73 / 49 / 26 / 9).

Fixed outright: `ExplVR_BigEndNoMeta` (BE trial), `UN_sequence` (CP-246),
`parametric_map_double_float` (OD long-length VR), `SC_rgb_jpeg`
(implicit trial adopted, mismatch warning), `image_dfl` (clean
`UNSUPPORTED_TRANSFER_SYNTAX` warning).

Still `unloadable`, correctly: `MR_truncated`, `rtplan_truncated`,
`emri_..._too_short` (all truncated; dcmdump also fails), and `no_meta`
(ambiguous; dcmdump also fails on the same first element — ours now also
reports `TRANSFER_SYNTAX_UNDETERMINED` with the trial evidence).
