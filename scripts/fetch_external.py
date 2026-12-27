"""Download the approved Phase 5 shortlist items into data/external/ (git-ignored).

Items (see docs/external-shortlist.md):
- Selective GDCM test-data bug/edge files from malaterre/gdcmData (raw GitHub).
  NOTE: that repository carries no license file upstream; files are used
  locally for diagnostics testing only and are never redistributed.
- Google OSS-Fuzz DCMTK seed-corpus generator (Apache-2.0) plus generated seeds.

Re-running is idempotent: existing files are kept.
"""

from __future__ import annotations

import subprocess
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXTERNAL = REPO_ROOT / "data" / "external"

GDCM_FILES = [
    "BugGDCM2_UndefItemWrongVL.dcm",
    "AMIInvalidPrivateDefinedLengthSQasUN.dcm",
    "Bug_Siemens_PrivateIconNoItem.dcm",
    "DMCPACS_ExplicitImplicit_BogusIOP.dcm",
    "CT-SIEMENS-MissingPixelDataInIconSQ.dcm",
    "CT-MONO2-16-brain.dcm",  # valid control
    "D_CLUNIE_CT1_RLE.dcm",  # valid compressed control
]
GDCM_BASE = "https://raw.githubusercontent.com/malaterre/gdcmdata/master/"
OSS_FUZZ_GENERATOR = (
    "https://raw.githubusercontent.com/google/oss-fuzz/master/projects/dcmtk/make_seed_corpus.py"
)


def download(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"keep  {dest.name} ({dest.stat().st_size} bytes)")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"fetch {url} -> {dest.relative_to(REPO_ROOT)}")
    req = urllib.request.Request(url, headers={"User-Agent": "dicomdiag-fetcher"})
    with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as fh:
        while chunk := resp.read(1 << 16):
            fh.write(chunk)
    print(f"  saved {dest.stat().st_size} bytes")


def main() -> int:
    EXTERNAL.mkdir(parents=True, exist_ok=True)
    for name in GDCM_FILES:
        download(GDCM_BASE + name, EXTERNAL / "gdcmdata" / name)

    gen_dest = EXTERNAL / "oss-fuzz-dcmtk" / "make_seed_corpus.py"
    download(OSS_FUZZ_GENERATOR, gen_dest)
    seeds_dir = EXTERNAL / "oss-fuzz-dcmtk" / "seeds"
    if not sorted(seeds_dir.glob("*.dcm")):
        patched = gen_dest.parent / "make_seed_corpus_patched.py"
        source = gen_dest.read_text(encoding="utf-8").replace(
            "out_dir = '/tmp/dcmtk_seeds'",
            f"out_dir = r'{seeds_dir}'",
        )
        patched.write_text(source, encoding="utf-8")
        zip_target = gen_dest.parent / "dcmtk_seeds.zip"
        proc = subprocess.run(
            [sys.executable, str(patched), str(zip_target)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc.returncode != 0:
            print("seed generation FAILED:", proc.stderr[-2000:])
            return 1
        print(f"generated {len(sorted(seeds_dir.glob('*.dcm')))} OSS-Fuzz seeds")

    sources = REPO_ROOT / "data" / "SOURCES.md"
    sources.parent.mkdir(parents=True, exist_ok=True)
    if not sources.exists():
        sources.write_text(
            "# External data sources\n\n"
            "Files under `data/external/` are downloaded by `scripts/fetch_external.py` "
            "and are git-ignored. They are used locally for diagnostics testing only.\n\n"
            "| Item | Source | License | Notes |\n|---|---|---|---|\n"
            "| GDCM test data (selective files) | https://github.com/malaterre/gdcmdata | "
            "none detected upstream — local testing only, do not redistribute | "
            "Bug/edge-case DICOM files from GDCM's test corpus |\n"
            "| DCMTK OSS-Fuzz seed generator + seeds | https://github.com/google/oss-fuzz/tree/master/projects/dcmtk | "
            "Apache-2.0 | Synthetic seeds (explicit/implicit/BE/charset/extremes) |\n",
            encoding="utf-8",
        )
        print(f"wrote {sources.relative_to(REPO_ROOT)}")
    total = sum(p.stat().st_size for p in EXTERNAL.rglob("*.dcm"))
    count = len(list(EXTERNAL.rglob("*.dcm")))
    print(f"external DICOM files: {count}, total {total / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
