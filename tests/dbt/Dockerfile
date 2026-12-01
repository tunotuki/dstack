# dbt scenarios for dstack's data skills: dbt Core with the DuckDB adapter,
# pinned by requirements.txt (pip freeze of requirements.in).
#   docker build -t dstack-dbt tests/dbt
#   docker run --rm -v "$PWD:/w" -w /w dstack-dbt python tests/dbt/scenarios.py
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --root-user-action=ignore -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt
ENV DBT_SEND_ANONYMOUS_USAGE_STATS=false
