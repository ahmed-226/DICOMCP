# Contributing

## Setup

```bash
python -m venv .venv
# Linux/macOS: . .venv/bin/activate    Windows (PowerShell): .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q
```

## Adding a finding code

**Rule: codes come only from reproducible failures.** A new registry code
needs a concrete, reproducible input file that fails (or is mishandled)
today, not a hypothetical category. If no current file triggers it, there
is no new code yet — use `UNKNOWN` with evidence.

To add a code:

1. **Registry entry** — add a `FindingSpec` to `REGISTRY` in
   `src/dicomdiag/registry/codes.py` (code, category, severity, summary,
   likely causes, next step). Codes are uppercase snake-case and must be
   unique; categories are `container | structural | transfer_syntax |
   semantic | encoding`.
2. **Detector** — implement the check in the matching module under
   `src/dicomdiag/checks/` (`container.py`, `structural.py`,
   `transfer.py`, `semantic.py`, `encoding.py`), following the existing
   detector signature (`Callable[[FileContext], Iterable[Finding]]`) and
   wiring it into the correct stage/gating in `src/dicomdiag/runner.py`
   `STAGES` if needed. Detectors must never invent prose diagnoses —
   evidence goes in `Finding.evidence`, wording comes from the registry.
3. **Fixture** — add (or regenerate with `scripts/make_fixtures.py`) a
   synthetic fixture under `tests/fixtures/` that triggers exactly this
   code. The registry-consistency test requires every code to have a
   detector and a triggering fixture, and every valid fixture to produce
   zero findings.
4. **Test** — assert the fixture yields `code` in `tests/test_detectors.py`
   (and gating behaviour in `tests/test_runner.py` if stage placement
   matters). Run `python scripts/fuzz.py` (or at least `--iterations 500`)
   to confirm no crashes/unregistered codes.
5. **Docs** — add a row to the finding-codes table in `README.md` and a
   `CHANGELOG.md` entry under *Unreleased* describing the reproducible
   failure that motivated the code.

## Style / checks

- `ruff check src tests scripts eval` and `ruff format` (config in
  `pyproject.toml`; E501 is delegated to the formatter).
- `mypy src` (config in `pyproject.toml`).
- `make test`, `make fuzz`, `make fixtures`, `make crosscheck`
  (see `Makefile`).

## Data rules

- **No real patient data, ever.** Fixtures are synthetic (built by
  `scripts/make_fixtures.py`) or public test files whose license permits
  the use (see `THIRD_PARTY.md`). Files with no upstream license (e.g.
  GDCM `gdcmData`) stay local under git-ignored `data/external/` and are
  never committed.
- **No secrets in the repo.** Provider keys, `.env` files, absolute local
  paths and personal URLs must not be committed. Local eval provider
  config belongs in git-ignored `eval/provider.local.json` (prefer env
  vars).
- Evaluation outcomes are evidence, not tuning targets: do not tune
  detectors on eval cases after seeing results; record misses honestly.

## Pull requests

Keep changes focused, describe the reproducible failure or user-visible
problem, and include test output. CI (`.github/workflows/ci.yml`) runs
lint, type-check, tests and a short fuzz pass on Linux + Windows.
