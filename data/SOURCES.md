# External data sources

Canonical third-party list (datasets + dependencies, licenses, URLs):
see [`../THIRD_PARTY.md`](../THIRD_PARTY.md). Summary:

Files under `data/external/` are downloaded by `scripts/fetch_external.py` and are git-ignored. They are used locally for diagnostics testing only.

| Item | Source | License | Notes |
|---|---|---|---|
| GDCM test data (selective files) | https://github.com/malaterre/gdcmdata | none detected upstream — local testing only, do not redistribute | Bug/edge-case DICOM files from GDCM's test corpus |
| DCMTK OSS-Fuzz seed generator + seeds | https://github.com/google/oss-fuzz/tree/master/projects/dcmtk | Apache-2.0 | Synthetic seeds (explicit/implicit/BE/charset/extremes) |
