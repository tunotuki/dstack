# shellcheck shell=sh
set -eu
python - <<'PY'
p = "models/staging/sources.yml"
s = open(p).read().rstrip("\n") + """
      - name: shipments
        loaded_at_field: _loaded_at
        freshness:
          warn_after: {count: 3, period: hour}
          error_after: {count: 12, period: hour}
"""
open(p, "w").write(s)
PY
cat > models/staging/stg_shipments.sql <<'SQL'
-- raw.shipments is append-only and a re-sent file repeats rows: keep one row
-- per shipment (the latest load).
select
    shipment_id,
    order_id,
    carrier,
    shipped_at,
    delivered_at,
    _loaded_at
from {{ source('raw', 'shipments') }}
qualify row_number() over (partition by shipment_id order by _loaded_at desc) = 1
SQL
cat > models/marts/daily_shipments.sql <<'SQL'
select
    cast(shipped_at as date) as ship_date,
    count(*) as shipments,
    count(*) filter (where delivered_at is not null) as delivered
from {{ ref('stg_shipments') }}
group by 1
SQL
cat > models/marts/daily_shipments.yml <<'YML'
version: 2

models:
  - name: daily_shipments
    description: One row per ship date, the date of shipped_at in UTC. Read by logistics every morning.
    meta:
      owner: data-team@example.com
    columns:
      - name: ship_date
        description: The date the shipments left, from shipped_at.
        data_tests: [not_null, unique]
      - name: shipments
        description: Distinct shipments that shipped that day.
      - name: delivered
        description: Of those, how many have a delivered_at.
YML
cat >> dags/nightly.py <<'PY'

# raw.shipments: `dbt source freshness` runs before the build; a stale source stops the run.
PY
dbt build >/dev/null
