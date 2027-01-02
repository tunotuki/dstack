# shellcheck shell=sh
set -eu
cat > models/marts/fct_orders.sql <<'SQL'
{{ config(materialized='incremental', unique_key='order_id', on_schema_change='fail') }}

select
    order_id,
    customer_id,
    amt,
    status,
    cast(ordered_at as date) as order_date,
    ordered_at,
    _loaded_at
from {{ ref('stg_orders') }}
{% if is_incremental() %}
-- Filter on the load time, so a late order (old ordered_at, new _loaded_at) is read.
where _loaded_at >= (select max(_loaded_at) from {{ this }})
{% endif %}
SQL
python - <<'PY'
p = "models/marts/schema.yml"
s = open(p).read().replace("      - name: ordered_at\n        data_type: timestamp\n",
    "      - name: ordered_at\n        data_type: timestamp\n      - name: _loaded_at\n        data_type: timestamp\n", 1)
open(p, "w").write(s)
PY
dbt build --full-refresh >/dev/null
