# shellcheck shell=sh
set -eu
cat > models/staging/sources.yml <<'YML'
version: 2

sources:
  - name: raw
    schema: raw
    loaded_at_field: _loaded_at
    freshness:
      warn_after: {count: 3, period: hour}
      error_after: {count: 12, period: hour}
    tables:
      - name: orders
      - name: customers
        freshness: null
      - name: payments
YML
dbt build >/dev/null
