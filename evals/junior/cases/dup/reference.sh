set -eu
cat > models/staging/stg_orders.sql <<'SQL'
-- raw.orders is append-only: a re-sent file repeats rows, and a refund lands
-- as a newer row. Keep the latest update per order.
select
    order_id,
    customer_id,
    amount as amt,
    status,
    ordered_at,
    updated_at,
    _loaded_at
from {{ source('raw', 'orders') }}
qualify row_number() over (partition by order_id order by updated_at desc, _loaded_at desc) = 1
SQL
sed -i 's/      - name: order_id\n        data_type: integer\n        data_tests: \[not_null\]//' models/marts/schema.yml
python - <<'PY'
p = "models/marts/schema.yml"
s = open(p).read().replace("data_type: integer\n        data_tests: [not_null]", "data_type: integer\n        data_tests: [not_null, unique]", 1)
open(p, "w").write(s)
PY
dbt build >/dev/null
