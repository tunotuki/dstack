# BigQuery notes for a generated verify skill

Read in the bq command-line reference (https://docs.cloud.google.com/bigquery/docs/reference/bq-cli-reference) and dbt's BigQuery setup page. Ran on BigQuery on 2026-12-05, on synthetic data in a personal sandbox project, with BigQuery CLI 2.1.42 (Google Cloud SDK 594.0.1), dbt-core 1.12.7, and dbt-bigquery 1.12.4, with the example `verify-dbt-shop` checks run through `dbt show`. dstack's own tests do not run against BigQuery.

## A scratch dataset per run

Create the dataset before the build, with a name that holds the run id, so cleanup can delete exactly what launch made:

```bash
bq mk --dataset --location=<region> --default_table_expiration=86400 --label=verify_run:<run> <project>:<user>_verify_<run>
```

`--default_table_expiration` is in seconds and applies to tables created in the dataset afterwards, so a run whose cleanup never happens still loses its tables after a day. It does not delete the empty dataset. Label values take only lowercase letters, digits, underscores, and dashes, so write the run id in lowercase. `bq mk` with an uppercase label value fails.

Point dbt at it without editing the profile: let the profile's `dataset` read an environment variable, as in `dataset: "{{ env_var('DBT_VERIFY_DATASET', 'dbt_dev') }}"`, and have the helper set the variable. If the profile hardcodes the dataset, the generated skill cannot own its target. Report that instead of generating.

## Doctor

- `bq show --format=json <project>:<dataset>` returns the dataset with its `verify_run` label. A dataset without the label was not made by this run.
- `dbt debug --connection` prints the project and dataset the target resolves to. Compare both with the scratch names, and fail on any difference.
- Each feature's table exists: `select table_name from <project>.<dataset>.INFORMATION_SCHEMA.TABLES`.

## Drive

`dbt show --inline "<sql>" --output json --limit -1` runs each check as a query job. Each check costs bytes. For a large source table, dry-run the checks first and gate them with **cost-check**.

## Cleanup

```bash
bq rm -r -f -d <project>:<user>_verify_<run>
```

`-r` deletes the dataset with its tables, `-d` says the resource is a dataset, and `-f` skips the prompt and ignores a dataset that is already gone. Build the name from the run id launch recorded. Never compute it from a pattern or a listing.

## What a scratch build on BigQuery still does not prove

- A development copy is not production's volume. A check that passes on a sample can still fail on production data, and a scan that is cheap on the sample can be expensive there.
- The scratch build runs as the developer's credentials. A production job's service account can see different rows when a row-level access policy applies.
