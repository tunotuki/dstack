-- One row per violation of a type 2 history, none when the history holds:
--   more than one current row   a key has two or more rows marked current
--   overlapping ranges          a row of a key is still valid when the key's next row starts
-- Placeholders: history is the snapshot or history model, key its business key,
-- valid_from and valid_to its validity columns, and is_current the condition on
-- `valid_to` that marks a current row: `valid_to is null` for a dbt snapshot by
-- default, or `valid_to = <the value>` when dbt_valid_to_current is set.
-- As a dbt singular test, put a ref() to the history model in place of history.
with versions as (
  select
    customer_id as history_key,
    dbt_valid_from as valid_from,
    dbt_valid_to as valid_to,
    lead(dbt_valid_from) over (partition by customer_id order by dbt_valid_from) as next_valid_from
  from {{ ref('snap_shop__customers') }}
),
too_many_current as (
  select 'more than one current row' as problem, history_key, min(valid_from) as valid_from
  from versions
  where valid_to is null
  group by history_key
  having count(*) > 1
),
overlapping as (
  select 'overlapping ranges' as problem, history_key, valid_from
  from versions
  where next_valid_from is not null
    and (valid_to is null or valid_to > next_valid_from)
)
select problem, history_key, valid_from from too_many_current
union all
select problem, history_key, valid_from from overlapping
