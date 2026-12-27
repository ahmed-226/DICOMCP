# Phase 5 — external failure-data shortlist (proposal, awaiting approval)

Nothing below has been downloaded yet. Each item needs explicit approval
before retrieval to `data/external/` (git-ignored, with `data/SOURCES.md`).

| # | Collection | URL | Size | License (verified) | Contents / value | De-identified? |
|---|---|---|---|---|---|---|
| 1 | **GDCM test data (`gdcmData`)** | https://github.com/malaterre/gdcmdata (git clone or https://github.com/malaterre/gdcmdata/archive/refs/heads/master.zip) | Repo ≈177 MB, flat files; selective per-file raw downloads available | **None detected** by GitHub API (`license: null`) — treat as all-rights-reserved; do not redistribute, test locally only | Best malformed/edge-case variety: `Bug*`, `AMIInvalid*`, `*BogusIOP*`, `*UndefItemWrongVL*`, private-icon sequence bugs, Clunie compression samples (`D_CLUNIE_*`), DICOMDIRs | GDCM test data originates from public bug reports shared for testing; still verify headers per file before any use beyond local diagnosis |
| 2 | **OSS-Fuzz DCMTK seed corpus generator** | https://github.com/google/oss-fuzz/tree/master/projects/dcmtk (`make_seed_corpus.py`, 8 KB) | <100 KB generated | Apache-2.0 (script); seeds are synthetic | 10 generator-made seeds: BE/implicit datasets, latin-1 charset names, US/UL extremes, private tags, meta without group length. Independent authorship, but still synthetic — medium value | Synthetic, yes |
| 3 | **pydicom bundled test files** (already used) | ships with the installed `pydicom` wheel (`pydicom/data/test_files`, 157 files) | already local | BSD-3-Clause (pydicom) | Already triaged/smoke-run in Phase 2; includes truncated/badVR/compressed cases | Yes (test fixtures) |
| 4 | **DCMTK official sample images** | https://dicom.offis.de/dcmtk/ (site bot-walls automated fetches: HTTP 403 observed) | unknown (manual browser download) | DCMTK code is BSD-style; sample-image terms unverified | Mostly valid + compressed-transcoding samples; useful as valid baselines | Sample images commonly de-identified; verify |
| 5 | **TCIA / NBIA single-series downloads** | https://www.cancerimagingarchive.net/collections/ (NBIA API per-series) | per series, typically 10s–100s MB | TCIA Data Use Policy (research use, attribution) | Real clinical *valid* series only — for measuring false-positive rates on real files, not failures | Yes, de-identified by TCIA |

## Recommendation

Approve **#1 selective files** (Bug*/Invalid*/Bogus* patterns, a few MB
total via raw URLs, not the full 177 MB) plus **#2** (tiny, Apache-2.0).
#3 is done. #4 needs a manual browser download by the project owner.
#5 only if real-file false-positive rates are wanted later.

## Viewer-error mapping (Step 4 template)

Bring broken fixtures (e.g. `truncated_overrun.dcm`,
`pixel_length_mismatch.dcm`, `deflated.dcm`) to Weasis or 3D Slicer and
record, per file, what the viewer actually says:

| Broken file | Viewer message (screenshot/text) | Our code | Our explanation |
|---|---|---|---|
| `truncated_overrun.dcm` | *(awaiting viewer)* | `ELEMENT_LENGTH_OVERRUN` | PixelData declares 24 bytes, 19 remain |
| `pixel_length_mismatch.dcm` | *(awaiting viewer)* | `PIXEL_LENGTH_MISMATCH` | Rows edited to 2, pixel bytes still for 4 |
| `deflated.dcm` | *(awaiting viewer)* | `UNSUPPORTED_TRANSFER_SYNTAX` | Our limitation: deflated dataset not inflated |
| `valid.dcm` | *(awaiting viewer — negative control)* | — | No findings |
