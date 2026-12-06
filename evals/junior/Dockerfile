# Junior-role evaluation image: dbt Core with the DuckDB adapter (the same
# pins as tests/dbt) plus the Claude Code CLI, run as a non-root user so
# bypassPermissions is allowed. The case project and the plugin are mounted
# at run time; credentials are mounted read-only, never baked in.
#   docker build -t dstack-junior -f evals/junior/Dockerfile .
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ARG CLAUDE_CODE_VERSION=2.1.333
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl git jq ripgrep procps \
    && rm -rf /var/lib/apt/lists/*
COPY tests/dbt/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --root-user-action=ignore -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt
ENV DBT_SEND_ANONYMOUS_USAGE_STATS=false
# Bind-mounted work trees are owned by the host user.
RUN git config --system safe.directory "*" && useradd -m -s /bin/bash junior
USER junior
RUN curl -fsSL https://claude.ai/install.sh | bash -s "$CLAUDE_CODE_VERSION"
ENV PATH=/home/junior/.local/bin:$PATH
WORKDIR /work
