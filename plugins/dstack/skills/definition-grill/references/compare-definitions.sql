-- Compares two definitions of one metric, lowered to a shared key.
-- Replace the two placeholders below with SELECTs that return metric_key,
-- period, and amount, one row per metric_key (check-keys.sql).
-- Returns one row per class of difference with its row count and the
-- amount each definition counts for those rows.
with definition_a as (
  {{definition_a}}
),

definition_b as (
  {{definition_b}}
),

compared as (
  select
    coalesce(a.metric_key, b.metric_key) as metric_key,
    a.period as period_a,
    b.period as period_b,
    a.amount as amount_a,
    b.amount as amount_b,
    case
      when b.metric_key is null then 'only_in_a'
      when a.metric_key is null then 'only_in_b'
      when a.period is distinct from b.period then 'period_differs'
      when a.amount is distinct from b.amount then 'amount_differs'
      else 'same'
    end as difference
  from definition_a as a
  full outer join definition_b as b
    on a.metric_key = b.metric_key
)

select
  difference,
  count(*) as row_count,
  coalesce(sum(amount_a), 0) as amount_a,
  coalesce(sum(amount_b), 0) as amount_b,
  coalesce(sum(amount_a), 0) - coalesce(sum(amount_b), 0) as amount_gap
from compared
group by difference
order by difference
