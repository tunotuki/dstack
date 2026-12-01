# dbt lineage commands

Checked against dbt Core 1.12.7 with dbt-duckdb 1.11.1 on dstack's test project.

## Downstream of one model

```bash
dbt ls --select fct_orders+ --resource-type model exposure
```

On the test project this prints the model itself, the daily revenue model that reads it, and the dashboard exposure declared on that model:

```
dbt_shop.marts.fct_daily_revenue
dbt_shop.marts.fct_orders
exposure:dbt_shop.daily_revenue_dashboard
```

Without `--resource-type`, the list also holds the data tests and unit tests on those models. `fct_orders+2` stops two levels down. `+fct_orders+` adds the parents.

## Changed models and their readers

Compare against the manifest of the production build (the `target/manifest.json` that build wrote, kept in its own directory):

```bash
dbt ls --select state:modified+ --state prod-manifest/ --resource-type model exposure
dbt build --select state:modified+ --defer --state prod-manifest/
```

`--defer` reads the unchanged parents from the production build instead of building them. On the test project, `state:modified+` after the shipping fix selects the same three nodes as `fct_orders+`.

## Exposures

An exposure is the only way dbt knows about a dashboard, an application, or a notebook. Declare one for every consumer you find outside dbt, so the next change finds it with `dbt ls`:

```yaml
exposures:
  - name: daily_revenue_dashboard
    type: dashboard
    owner:
      name: Analytics
      email: analytics@example.com
    depends_on:
      - ref('fct_daily_revenue')
```

## Columns

dbt's graph is per model, not per column. To find which readers use a changed column, search the compiled SQL of the downstream models (`target/compiled/`) for the column name, and check each exposure's consumer by hand. A reader that selects `*` uses every column.
