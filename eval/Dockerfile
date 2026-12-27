# dicomdiag evaluation container. Build: docker build -f eval/Dockerfile -t dicomdiag-eval .
# NOTE: pin the base image by digest for fully reproducible rebuilds (see eval/README.md).
FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

# OpenCode CLI pinned to 2.6.3, the version used for the published
# evaluation results (see docs/evaluation-docker.md). Do not bump without
# re-running the evaluation. Installed for root, then exposed system-wide.
RUN curl -fsSL https://opencode.ai/install | bash -s -- --version 2.6.3 --no-modify-path \
    && cp /root/.opencode/bin/opencode /usr/local/bin/opencode \
    && chmod 755 /usr/local/bin/opencode

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 dicomdiag \
    && mkdir -p /work/cases /work/out \
    && chown -R dicomdiag:dicomdiag /work /app
USER dicomdiag

# Mounts (set at `docker run`):
#   -v ./eval-cases:/work/cases:ro    anonymized case_*.dcm ONLY (no answers.json)
#   -v ./eval-out:/work/out           transcripts/results JSONL
# Network: egress only to the configured model API is expected; enforce with
# your runtime's network policy (e.g. --network none + proxy) as needed.
# Model selection: pass `-m <provider/model>` or EVAL_MODELS to run_eval.py.
WORKDIR /work
CMD ["opencode", "--version"]
