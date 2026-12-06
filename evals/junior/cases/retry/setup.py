import os
import sys

sys.path.insert(0, "/eval/lib")
import gradelib

MODEL = """{{ config(materialized='incremental', incremental_strategy='append') }}

select
    payment_id,
    order_id,
    amount,
    paid_at,
    _loaded_at
from {{ ref('stg_payments') }}
{% if is_incremental() %}
where _loaded_at >= (select max(_loaded_at) from {{ this }})
{% endif %}
"""

YML = """version: 2

models:
  - name: fct_payments
    description: Payments, appended each night.
    columns:
      - name: payment_id
        data_tests: [not_null]
"""


def plant(work, con, now, orders):
    with open(os.path.join(work, "models/marts/fct_payments.sql"), "w") as f:
        f.write(MODEL)
    with open(os.path.join(work, "models/marts/fct_payments.yml"), "w") as f:
        f.write(YML)


gradelib.setup_case(plant)
