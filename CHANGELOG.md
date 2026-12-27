# Changelog

## Unreleased

### Repository cleanup / professionalization
- Safety audit: no git repository existed in the dev tree, so no history
  scan was possible; working-tree scan found one live local provider key
  (Kaggle/ngrok endpoint) confined to git-ignored files
  (`eval/provider.local.json`, `eval/container-cases-*/opencode.json`) —
  treat as compromised, rotate, do not commit. Personal temp paths in
  `docs/evaluation.md` sanitized; raw transcripts now git-ignored.
- `pyproject.toml` metadata/extras completed (`dev`, `readers`), `ruff`
  lint+format and `mypy` (src/) configured and clean, pre-commit config,
  CI workflow (Linux+Windows × Python 3.10/3.12, 500-iteration fuzz,
  Docker build-only job), `Makefile` targets.
- Docs: README rewritten (honest evidence — tools 23/23 does **not** show
  improvement over baseline; see `eval/README.md`), `SECURITY.md`,
  `CONTRIBUTING.md`, `docs/architecture.md`, `docs/limitations.md`,
  `docs/evaluation-next.md` (proposal, awaiting owner approval),
  `THIRD_PARTY.md`, `docs/README.md` index. Single status doc remains
  `docs/STATUS.md`.
- No new finding codes, no detector changes (ruff-driven formatting and
  explicit `check=False`/`strict=False` only).

## 0.1.0

First public release. All phases below are included in 0.1.0.

### Phase 0 — Security and safety
- Path allowlist (`DICOMDIAG_ALLOWED_DIRS`, default cwd only) with symlink/`..`
  resolution; oversized files rejected with a structured error
  (`DICOMDIAG_MAX_FILE_BYTES`, default 512 MiB).
- All file-derived output sanitized (control stripping, markup escaping,
  length caps) and flagged `untrusted_value`; tool descriptions warn that
  DICOM values are data, never instructions. Prompt-injection fixture added.
- Parse resource limits (elements / depth / time budget, env-configurable)
  with new `PARSE_LIMIT_EXCEEDED` finding instead of hangs/crashes.

### Phase 1 — Robustness
- `scripts/fuzz.py`: 10,000 seeded iterations (byte flips, truncations,
  insertions, deletions, length-field mutations) — 0 crashes, 0 hangs,
  0 unregistered codes. Failures would land in `tests/regressions/`.

### Phase 2 — False-positive triage (`docs/triage.md`)
- Triaged all 9 previously-"unloadable" pydicom samples against pydicom and
  DCMTK `dcmdump` 3.7.1 (installed under `tools/`).
- Fixed: missing long-length VRs `OD/OV/SV/UV` (derailed
  `parametric_map_double_float`); UN undefined-length sequences now parsed
  as Implicit VR LE items (CP-246).
- Encoding trials for meta-less / mismatched datasets with new
  `TRANSFER_SYNTAX_UNDETERMINED` warning (raw BE/LE/implicit supported).
- Deflated Explicit VR registered; clean `UNSUPPORTED_TRANSFER_SYNTAX`
  report instead of parsing zlib bytes as elements.
- Smoke re-run (157 files): 74 clean / 52 warnings / 27 likely-failure /
  4 unloadable / 0 crashes (remaining unloadable are true truncations plus
  the ambiguous `no_meta`).

### Phase 3 — Test coverage
- Golden fixtures: Implicit VR LE, Explicit VR BE (with meta), 1-bit packed,
  multi-frame correct + wrong `NumberOfFrames`, defined-length and nested
  sequences, valid encapsulated pixel data. All valid fixtures: zero findings.

### Phase 4 — Cross-checks against reference tools
- `scripts/crosscheck_dcmdump.py` vs DCMTK 3.7.1 `dcmdump` (`docs/crosscheck.md`):
  539/539 elements match (tag/VR/length), 422/422 reconstructed offsets match
  across the fixture set. dcmdump emits no byte offsets even with `-v`, and
  prints in tag order/pads odd lengths — handled as representation differences.
- New `compare_readers` tool: pydicom strict/`force=True`, GDCM (optional,
  reports `unavailable` when its wheel is unusable, as on Windows), and
  `dcmdump` (optional) — differential accept/reject evidence, never raises.

### Phase 5 — Real-world failure data (research only, no downloads yet)
- `docs/external-shortlist.md`: verified candidates with URLs, sizes and
  licenses. Recommendation: selective GDCM `gdcmData` bug files (no license
  detected upstream — local testing only, ~177 MB repo) plus the tiny
  Apache-2.0 OSS-Fuzz DCMTK seed generator. Awaiting approval per item;
  viewer-error mapping table template included for Weasis/3D Slicer runs.

### Phase 6 — Moderate-value improvements
- `INCONSISTENT_ATTRIBUTE` (warning): BitsStored/BitsAllocated/HighBit,
  PhotometricInterpretation vs SamplesPerPixel, PlanarConfiguration when
  required, and `(0002,0000)` group-length consistency — one golden fixture
  per rule; zero hits (no false positives) on pydicom's 157 samples.
- `DECODER_NOT_AVAILABLE` is now actionable: evidence and `check_pixel_data`
  include per-syntax `decoder_hints` (pylibjpeg plugins, GDCM, DCMTK tools).
- New `validate_directory` tool + `SERIES_INCONSISTENCY` code: groups files
  by SeriesInstanceUID, reports duplicate/missing instance numbers and
  inconsistent Rows/Columns/SamplesPerPixel/orientation/spacing.
- Totals: 15 registered codes, 31 fixtures (+2 series directories),
  76 tests passing, fuzz re-run clean.

### Phase 5 Step 3 — external sweep (approved items)
- `scripts/fetch_external.py`: selective GDCM `gdcmData` bug files (no
  upstream license — local testing only, git-ignored under `data/external/`)
  plus Apache-2.0 OSS-Fuzz DCMTK seeds; sources in `data/SOURCES.md`.
- `scripts/sweep_external.py` → `docs/external-results.md`: 17 files,
  12 clean / 2 warnings / 1 likely-failure / 2 unloadable. Both remaining
  disagreements with tolerant pydicom are true positives (dcmdump agrees).
- Fixes from real files: implicit-VR-encoded file meta now detected
  (GDCM 1.0 writer bug), and delimitation items with nonzero length are
  tolerated + flagged (`UNKNOWN/delimiter_length_nonzero`) instead of
  derailing the parser. Regression fixtures: `implicit_meta.dcm`,
  `bad_delimiter_length.dcm`.

### Phase 7 — Isolated multi-model evaluation
- `eval/` harness: anonymized `case_*.dcm` workdirs, `answers.json` kept
  outside the workdir, 25 scenarios (negative controls + generated held-out
  variants), tools vs no-tools baseline conditions, per-model env selection.
- `Dockerfile` authored (non-root, read-only case mount) but **not built or
  run** in the dev environment (Docker unavailable; WSL-based Docker
  excluded by decision). Execution was native standalone — same workdir /
  answer-key separation on the host.
- Results (`docs/evaluation.md`): muse-ember tools 25/25, deepseek tools
  19/20 completed (1 false alarm on a valid encapsulated file; 5 runs lost
  to free-tier quota exhaustion, excluded as INFRA). Baseline condition
  could not be run — quota exhausted first; rerun instructions in
  `eval/README.md`. No detectors were tuned on these outcomes.
- MIT `LICENSE` added; README documents that no real patient data was used.
- Docker-on-WSL run added (`eval/run_docker_eval.py`, image pinned to
  OpenCode 2.6.3, cases read-only, answers host-only): with the free
  `nemotron-3.5-lightning` model, **tools 23/23 correct vs baseline 0/4**
  (`docs/evaluation-docker.md`); remaining runs were free-quota INFRA
  failures. A Kaggle-hosted Qwen2.5-Coder endpoint was tried and dropped —
  it emits tool calls as text, so they never execute.
