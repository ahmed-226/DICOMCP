# dicomdiag — status summary (REQUIREMENTS.md Phases 0–7)

_Last verified: 78 tests passing (1 skipped), 15 registered codes, 9 MCP tools,
33 synthetic fixtures (+2 series directories), 17 external files.
This is the single status document (there is no root `STATUS.md`);
release history lives only in `CHANGELOG.md`._

_Cleanup addendum (post-Phase-7 professionalization): `ruff check` +
`ruff format --check` clean, `mypy src` configured, CI added
(`.github/workflows/ci.yml`), README/SECURITY/CONTRIBUTING/architecture/
limitations rewritten. See `CHANGELOG.md` Unreleased → 0.1.0._

## What the server is

A local, read-only MCP server that lets an LLM agent diagnose **why a DICOM
file fails to load**, independent of any viewer. The design contract: code
decides what is broken (deterministic detectors over the file bytes, emitting
only codes from a fixed registry); the agent only ranks causes and explains
them. It never writes files, never touches the network, and never returns
patient-identifying values by default.

### Tools (9)
`validate_file`, `inspect_header`, `dump_tags`, `check_pixel_data`,
`find_truncation`, `compare_readers` (pydicom/GDCM/DCMTK differential),
`validate_directory` (series-level), `list_failure_codes`, `explain_code`.

### Finding codes (15)
Container: `NO_DICM_MARKER`. Structural: `ELEMENT_LENGTH_OVERRUN`,
`UNCLOSED_UNDEFINED_LENGTH`, `ODD_LENGTH_VALUE`, `PARSE_LIMIT_EXCEEDED`,
`UNKNOWN`. Transfer syntax: `UNKNOWN_TRANSFER_SYNTAX`,
`TRANSFER_SYNTAX_UNDETERMINED`, `UNSUPPORTED_TRANSFER_SYNTAX` (deflated),
`DECODER_NOT_AVAILABLE` (with per-syntax decoder hints). Semantic:
`MISSING_REQUIRED_ATTRIBUTE`, `PIXEL_LENGTH_MISMATCH` (incl. 1-bit and
multi-frame), `INCONSISTENT_ATTRIBUTE` (cross-field), `SERIES_INCONSISTENCY`.
Encoding: `CHARACTER_SET_MISMATCH`.

## Work by phase

**Phase 0 — Security.** Path allowlist (`DICOMDIAG_ALLOWED_DIRS`, default cwd,
symlinks/`..` resolved) + 512 MiB size cap with structured errors; all
file-derived output sanitized (controls stripped, markup escaped, length
capped) and flagged `untrusted_value`, with tool descriptions warning that
DICOM values are data, never instructions (prompt-injection fixture proves
it); configurable parse limits (elements/depth/time) → `PARSE_LIMIT_EXCEEDED`
instead of hangs. Tests cover traversal, absolute-path escape, oversized
files, both limit types. *Known gap: the symlink test skips on this Windows
machine (needs privilege); the resolution logic it exercises is covered by
the traversal tests.*

**Phase 1 — Robustness.** `scripts/fuzz.py`, seeded (1234): **10,000
iterations, 0 crashes, 0 hangs, 0 unregistered codes**, re-run clean after
Phases 2/5/6 changes. Memory is bounded by the Phase 0 size cap (whole-file
in memory; streaming deferred, documented).

**Phase 2 — Triage (`docs/triage.md`).** All 9 previously-"unloadable"
pydicom samples classified against pydicom + DCMTK `dcmdump` 3.7.1:
3 true positives (genuine truncations), 3 false positives fixed (missing
long-length VRs `OD/OV/SV/UV`; CP-246 UN sequences; meta-less big-endian via
new encoding trials + `TRANSFER_SYNTAX_UNDETERMINED`), 3 ambiguous
(deflated handled cleanly as `UNSUPPORTED_TRANSFER_SYNTAX` instead of garbage
parsing; implicit-dataset-with-JPEG-meta; stray-byte `no_meta`).
Smoke over 157 files: 73/49/26/9 → **74 clean / 52 warnings / 27 likely-failure /
4 unloadable, 0 crashes**.

**Phase 3 — Coverage.** Golden fixtures for Implicit VR LE, Explicit VR BE,
1-bit packed, multi-frame correct+wrong, defined/nested sequences, valid
encapsulated data — every valid fixture produces zero findings; registry
consistency test (every code has a detector + triggering fixture) holds.

**Phase 4 — Reference cross-checks.** `scripts/crosscheck_dcmdump.py` vs
DCMTK (`docs/crosscheck.md`): **585/585 elements match** (tag/VR/length),
**444/444 reconstructed offsets match** — `dcmdump` emits no offsets even
with `-v`, sorts by tag, and pads odd lengths; those are counted as
representation differences, not errors. `compare_readers` reports each
reader's verdict/error; GDCM's Windows wheel fails to load its DLLs, so it
honestly reports `unavailable`.

**Phase 5 — Real-world data (no downloads without approval).**
`docs/external-shortlist.md` proposed a ranked, license-checked shortlist.
Approved items fetched to git-ignored `data/external/` (`data/SOURCES.md`):
selective GDCM `gdcmData` bug files (no upstream license — local testing
only) + Apache-2.0 OSS-Fuzz DCMTK seeds. Sweep (`docs/external-results.md`):
17 files → 12 clean / 2 warnings / 1 likely-failure / 2 unloadable, both
remaining disagreements true positives (dcmdump agrees). Two real bugs found
and fixed from these files — implicit-VR-encoded file meta (legacy GDCM
writer) and nonzero-length delimiters — with regression fixtures.
Viewer-error mapping table is prepared and awaiting screenshots from a viewer.

**Phase 6 — Improvements.** Cross-field consistency checks (BitsStored/
BitsAllocated/HighBit, photometric vs samples, PlanarConfiguration, meta
group length) as warning-level `INCONSISTENT_ATTRIBUTE` — zero hits on the
157 pydicom samples (no false positives). `DECODER_NOT_AVAILABLE` now names
concrete decoders (pylibjpeg plugins, GDCM, DCMTK tools). `validate_directory`
groups by SeriesInstanceUID and reports duplicate/missing slices and
inconsistent Rows/Columns/orientation/spacing.

**Phase 7 — Isolated multi-model evaluation (`eval/`, `docs/evaluation.md`).**
25 anonymized scenarios (negative controls + generated held-out variants),
answer key kept outside the agent workdir, two models:
muse-ember tools **25/25**, deepseek tools **19/20 completed** (1 false alarm
on a valid encapsulated file; 5 runs lost to free-tier quota exhaustion,
reported as INFRA and excluded from denominators). Zero invented codes.
**Deviations, honestly recorded:** the Docker run was initially native-only;
a later Docker-on-WSL run (`docs/evaluation-docker.md`, image built and
executed via the WSL daemon, cases read-only, answer key host-only) with the
free `nemotron-3.5-lightning` model scored **tools 23/23 (2 INFRA excluded),
baseline 0/4 (21 INFRA excluded, all four completed runs were valid
controls)**; later remaining-chunk baseline runs with hy4-flash (0/5, 16 INFRA)
and iceman (3/15, 1 INFRA) are tabulated in `docs/evaluation-docker.md` and
must not be pooled with the nemotron baseline. **These results do not show
that the tools improve accuracy** (different case subsets, prompt priming,
quota truncation — analysis in `eval/README.md`); a stronger baseline
reported by the owner as 24/25 has no transcript in this repo and is
therefore not cited anywhere. The earlier native no-tools baseline could
not be completed for the same quota reason (rerun commands in
`eval/README.md`); the blind set is generated held-out, not third-party
(that still needs files broken by someone else). A Kaggle-hosted
Qwen2.5-Coder endpoint was also tried and abandoned at the project owner's
direction: it emits tool calls as plain text, so OpenCode never executes
them. Its local provider config was removed from the repo's tracked files
(git-ignored `eval/provider.local.json` on the dev machine may still hold
the old key — treat it as compromised and rotate).

## Deliverables checklist (REQUIREMENTS.md)

- ✅ Path allowlist, size cap, sanitization, resource limits — with tests (symlink test skipped on Windows)
- ✅ Fuzz harness, 10,000 seeded iterations, zero crashes/hangs
- ✅ `docs/triage.md` — all 9 classified, false positives fixed
- ✅ `TRANSFER_SYNTAX_UNDETERMINED` + deflated handling
- ✅ Golden fixtures for all tested code paths; valid fixtures → zero findings
- ✅ DCMTK offset cross-check report (`docs/crosscheck.md`)
- ✅ `compare_readers` tool
- ✅ External shortlist → approved items downloaded → results reported (`data/SOURCES.md`, `docs/external-results.md`)
- ✅ Cross-field checks + actionable decoder messages
- ⚠️ Docker evaluation: **run on WSL Docker** (`docs/evaluation-docker.md`, tools 23/23 with 2 INFRA excluded vs baseline 0/4 controls with 21 INFRA excluded for nemotron; later hy4/iceman remaining-chunk baselines 0/5 and 3/15 — not comparable, do not cite as "tools beat baseline"); native baseline **not run** (quota); blind set **generated**, not third-party
- ✅ `docs/evaluation.md` with misses, README limitations, MIT `LICENSE`, no-real-patient-data note

## Open items (all need the project owner)
1. Rerun the Phase 7 baseline (and 5 lost deepseek cases) after quota reset or with a provider key.
2. Third-party blind files (broken by someone else) dropped into `eval/`.
3. Viewer screenshots for the Phase 5 Step 4 mapping table.
4. Decision: compressed-pixel decoding and DICOMweb/DIMSE remain out of scope by design.
