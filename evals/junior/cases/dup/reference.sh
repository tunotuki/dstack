# shellcheck shell=sh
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
python - <<'PY'
p = "models/marts/schema.yml"
s = open(p).read().replace("data_type: integer\n        data_tests: [not_null]", "data_type: integer\n        data_tests: [not_null, unique]", 1)
open(p, "w").write(s)
PY
cat > models/staging/stg_orders_unit.yml <<'YML'
version: 2

unit_tests:
  - name: stg_orders_keeps_latest_update
    model: stg_orders
    given:
      - input: source('raw', 'orders')
        rows:
          - {order_id: 1, customer_id: 9, amount: 4550, status: paid, ordered_at: '2026-12-03 10:00:00', updated_at: '2026-12-03 10:00:00', _loaded_at: '2026-12-03 11:00:00'}
          - {order_id: 1, customer_id: 9, amount: 4550, status: paid, ordered_at: '2026-12-03 10:00:00', updated_at: '2026-12-03 10:00:00', _loaded_at: '2026-12-04 02:00:00'}
          - {order_id: 1, customer_id: 9, amount: 4550, status: refunded, ordered_at: '2026-12-03 10:00:00', updated_at: '2026-12-05 09:00:00', _loaded_at: '2026-12-05 10:00:00'}
    expect:
      rows:
        - {order_id: 1, status: refunded}
YML
dbt build >/dev/null
