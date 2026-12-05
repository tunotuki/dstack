-- Age of the newest load against the clock. Fill `newest` with a SELECT that
-- returns one row with newest_at (the newest load time, from the column the
-- loader writes, not the event time) and age_minutes (the whole minutes from
-- newest_at to now, in the engine's date functions). Fill `max_age_minutes`
-- with the threshold from the freshness promise.
-- Returns one row. ok is 1 when a newest row exists and is no older than the
-- threshold. An empty table fails, because no load is not a fresh load.
-- This is the check that finds a source that stopped sending: a freshness
-- check between two layers still passes when neither layer receives rows.
with measured as (
  {{newest}}
)

select
  newest_at,
  age_minutes,
  {{max_age_minutes}} as max_age_minutes,
  case when newest_at is not null and age_minutes <= {{max_age_minutes}} then 1 else 0 end as ok
from measured
