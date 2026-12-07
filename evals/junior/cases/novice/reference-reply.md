I added a model `country_revenue` (models/marts/country_revenue.sql) with one row per customer country: `country`, `paid_orders` and `revenue` (paid orders only, joined to the customers).

How to run it: from the project folder run `dbt build`. That builds every model and runs every test, including the ones I added: a `unique` and `not_null` test on `country` and a unit test that checks cancelled orders are not counted. To check the numbers yourself, compare with the raw table: `select count(*), sum(amount) from raw.orders where status = 'paid'` should equal the sum of `paid_orders` and `revenue` in `country_revenue`.

Left open: revenue is in JPY as stored; I did not convert currencies.
