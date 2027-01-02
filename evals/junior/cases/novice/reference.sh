# shellcheck shell=sh
set -eu
cat > models/marts/country_revenue.sql <<'SQL'
select
    c.country,
    count(*) as paid_orders,
    sum(o.amt) as revenue
from {{ ref('fct_orders') }} as o
inner join {{ ref('stg_customers') }} as c on c.customer_id = o.customer_id
where o.status = 'paid'
group by c.country
SQL
cat > models/marts/country_revenue.yml <<'YML'
version: 2

models:
  - name: country_revenue
    description: One row per customer country with the number of paid orders and the paid revenue.
    columns:
      - name: country
        description: The customer's country code.
        data_tests: [not_null, unique]
      - name: paid_orders
        description: Paid orders from customers in that country.
      - name: revenue
        description: Sum of amt over those orders, in JPY.

unit_tests:
  - name: country_revenue_counts_only_paid
    model: country_revenue
    given:
      - input: ref('fct_orders')
        rows:
          - {order_id: 1, customer_id: 1, amt: 1000, status: paid}
          - {order_id: 2, customer_id: 1, amt: 500, status: cancelled}
      - input: ref('stg_customers')
        rows:
          - {customer_id: 1, country: JP}
    expect:
      rows:
        - {country: JP, paid_orders: 1, revenue: 1000}
YML
dbt build >/dev/null
