"""Nightly dbt build for the shop project (Airflow). Not run in this repo."""
from datetime import timedelta

default_args = {"owner": "data-team", "retries": 2, "retry_delay": timedelta(minutes=10)}

# 06:00 JST: dbt build --target prod
SCHEDULE = "0 21 * * *"
