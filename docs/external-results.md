# Phase 5 Step 3 — external sweep results

Files: 17. Verdicts: likely_load_failure=1, no_issues_found=12, unloadable=2, warnings_only=2.

## Per-file results

| File | Verdict | Codes | Readers | Disagreement notes |
|---|---|---|---|---|
| `AMIInvalidPrivateDefinedLengthSQasUN.dcm` (gdcmdata) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `Bug_Siemens_PrivateIconNoItem.dcm` (gdcmdata) | unloadable | UNCLOSED_UNDEFINED_LENGTH | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=error | ours=unloadable but pydicom(force) reads it; dcmdump also rejects — likely true positive |
| `BugGDCM2_UndefItemWrongVL.dcm` (gdcmdata) | warnings_only | UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `CT-MONO2-16-brain.dcm` (gdcmdata) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `CT-SIEMENS-MissingPixelDataInIconSQ.dcm` (gdcmdata) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `D_CLUNIE_CT1_RLE.dcm` (gdcmdata) | warnings_only | DECODER_NOT_AVAILABLE | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `DMCPACS_ExplicitImplicit_BogusIOP.dcm` (gdcmdata) | unloadable | ELEMENT_LENGTH_OVERRUN | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=error | ours=unloadable but pydicom(force) reads it; dcmdump also rejects — likely true positive |
| `seed-charset-latin1.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-exp-be.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-exp-le.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-impl-le.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-pixel-ob.dcm` (oss-fuzz-dcmtk) | likely_load_failure | MISSING_REQUIRED_ATTRIBUTE | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-private.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-sq-undef.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-ul-us-max.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-un-bytes.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |
| `seed-zero-odd.dcm` (oss-fuzz-dcmtk) | no_issues_found | — | pydicom_strict=ok, pydicom_force=ok, gdcm=unavailable, dcmdump=ok |  |

## UNKNOWN findings

- `data/external/gdcmdata/BugGDCM2_UndefItemWrongVL.dcm` evidence={'kind': 'delimiter_length_nonzero', 'offset': 938, 'declared_length': 4294967295}
- `data/external/gdcmdata/BugGDCM2_UndefItemWrongVL.dcm` evidence={'kind': 'delimiter_length_nonzero', 'offset': 1050, 'declared_length': 4294967295}
- `data/external/gdcmdata/BugGDCM2_UndefItemWrongVL.dcm` evidence={'kind': 'delimiter_length_nonzero', 'offset': 1162, 'declared_length': 4294967295}
- `data/external/gdcmdata/BugGDCM2_UndefItemWrongVL.dcm` evidence={'kind': 'delimiter_length_nonzero', 'offset': 1170, 'declared_length': 4294967295}
- `data/external/gdcmdata/BugGDCM2_UndefItemWrongVL.dcm` evidence={'kind': 'delimiter_length_nonzero', 'offset': 1288, 'declared_length': 4294967295}
- `data/external/gdcmdata/BugGDCM2_UndefItemWrongVL.dcm` evidence={'kind': 'delimiter_length_nonzero', 'offset': 1296, 'declared_length': 4294967295}

## Disagreements (ours vs reference readers)

- `data/external/gdcmdata/Bug_Siemens_PrivateIconNoItem.dcm` verdict=unloadable codes=['UNCLOSED_UNDEFINED_LENGTH']: ours=unloadable but pydicom(force) reads it; dcmdump also rejects — likely true positive
- `data/external/gdcmdata/DMCPACS_ExplicitImplicit_BogusIOP.dcm` verdict=unloadable codes=['ELEMENT_LENGTH_OVERRUN']: ours=unloadable but pydicom(force) reads it; dcmdump also rejects — likely true positive

## Classification of disagreements

- `Bug_Siemens_PrivateIconNoItem.dcm`, `DMCPACS_ExplicitImplicit_BogusIOP.dcm`: **true positives** — dcmdump also rejects both; pydicom is tolerant. No fix.
- `BugGDCM2_UndefItemWrongVL.dcm` (resolved during sweep): GDCM 1.0 wrote file meta in Implicit VR and item/sequence delimiters with length 0xFFFFFFFF. Both are now tolerated like reference readers; diagnosis is `warnings_only` with `UNKNOWN/delimiter_length_nonzero` findings. Regression fixtures: `implicit_meta.dcm`, `bad_delimiter_length.dcm`.
