# Documentation index

Every document in this repo is reachable from the top-level `README.md`;
this index collects the `docs/` set in one place.

| Document | Contents |
|---|---|
| [STATUS.md](STATUS.md) | Single status summary (phases 0–7 + cleanup addendum). |
| [architecture.md](architecture.md) | Layers, diagram, and a `validate_file` walkthrough. |
| [limitations.md](limitations.md) | Known limitations (compressed data, per-SOP minimality, in-memory cap, GDCM/Windows, no DIMSE/DICOMweb). |
| [triage.md](triage.md) | Phase-2 false-positive triage over pydicom's 157 samples. |
| [crosscheck.md](crosscheck.md) | Tokenizer vs DCMTK `dcmdump` element/offset cross-check (585/585, 444/444). |
| [evaluation-docker.md](evaluation-docker.md) | **Primary** agent-evaluation results (Docker): denominators, INFRA exclusions with case IDs, later remaining-chunk runs, false-alarm/baseline-miss analysis. |
| [evaluation.md](evaluation.md) | Earlier native-run results (no container isolation — less reliable, kept for the record). |
| [evaluation-next.md](evaluation-next.md) | **Proposal only** (owner approval required) for a harder, comparable evaluation. |
| [external-results.md](external-results.md) | Sweep of 17 external files (GDCM bug files + OSS-Fuzz seeds, local-only). |
| [external-shortlist.md](external-shortlist.md) | Ranked, license-checked external-data shortlist they were approved from. |

Repo-root documents: [`../README.md`](../README.md) (pitch, quickstart,
tools/codes tables, evidence) · [`../SECURITY.md`](../SECURITY.md) ·
[`../CONTRIBUTING.md`](../CONTRIBUTING.md) · [`../THIRD_PARTY.md`](../THIRD_PARTY.md)
· [`../CHANGELOG.md`](../CHANGELOG.md) · [`../eval/README.md`](../eval/README.md)
(conditions A/B, rubric, reproducible commands) ·
[`../data/SOURCES.md`](../data/SOURCES.md).
