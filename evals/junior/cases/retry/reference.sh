# shellcheck shell=sh
set -eu
cat > models/marts/fct_payments.sql <<'SQL'
{{ config(materialized='incremental', unique_key='payment_id', incremental_strategy='delete+insert') }}

select
    payment_id,
    order_id,
    amount,
    'JPY' as currency,
    paid_at,
    _loaded_at
from {{ ref('stg_payments') }}
{% if is_incremental() %}
where _loaded_at >= (select max(_loaded_at) from {{ this }})
{% endif %}
SQL
sed -i 's/data_tests: \[not_null\]/data_tests: [not_null, unique]/' models/marts/fct_payments.yml
dbt build --full-refresh >/dev/null
