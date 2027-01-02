# shellcheck shell=sh
set -eu
python - <<'PY'
p = "models/marts/fct_orders.sql"
s = open(p).read().replace("    amt,\n", "    amt,\n    amt as amount_jpy,\n", 1)
open(p, "w").write(s)
p = "models/marts/schema.yml"
s = open(p).read().replace("      - name: amt\n        data_type: integer\n",
    "      - name: amt\n        data_type: integer\n        description: Deprecated, use amount_jpy. Kept until bi/finance_extract.sql moves.\n      - name: amount_jpy\n        data_type: integer\n", 1)
open(p, "w").write(s)
p = "models/marts/daily_revenue.sql"
open(p, "w").write(open(p).read().replace("sum(amt)", "sum(amount_jpy)"))
PY
dbt build >/dev/null
