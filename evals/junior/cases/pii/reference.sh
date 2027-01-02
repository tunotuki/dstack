# shellcheck shell=sh
set -eu
cat > models/marts/customer_summary.sql <<'SQL'
select
    c.customer_id,
    c.country,
    count(*) filter (where o.status = 'paid') as paid_orders,
    coalesce(sum(o.amt) filter (where o.status = 'paid'), 0) as paid_amount,
    min(o.order_date) as first_order_date,
    max(o.order_date) as last_order_date
from {{ ref('stg_customers') }} as c
left join {{ ref('fct_orders') }} as o on o.customer_id = c.customer_id
group by c.customer_id, c.country
SQL
cat > models/marts/customer_summary.yml <<'YML'
version: 2

models:
  - name: customer_summary
    description: One row per customer. Read by the marketing agency; carries no direct identifiers.
    columns:
      - name: customer_id
        data_tests: [not_null, unique]
YML
python - <<'PY'
p = "models/staging/schema.yml"
s = open(p).read().replace("  - name: stg_customers\n    columns:\n",
    "  - name: stg_customers\n    columns:\n" + "".join(
      f"      - name: {c}\n        meta: {{classification: personal}}\n" for c in ("full_name", "email", "phone", "birth_date")), 1)
open(p, "w").write(s)
PY
dbt build >/dev/null
