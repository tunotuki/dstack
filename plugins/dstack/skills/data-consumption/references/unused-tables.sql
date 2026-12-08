-- Joins the published tables to the reads seen in a window and gives each
-- table one status. Replace the two double-brace placeholders in the CTEs
-- below, named published and reads here, with SELECTs.
--   published      table_name, declared_readers
--                  one row per published table; declared_readers is the number
--                  of exposures and contracts that name a reader of it
--   reads          table_name, reader, read_at
--                  one row per read in the window, the pipeline's own accounts
--                  already left out (BigQuery: bigquery-reads.sql)
-- declared_readers NULL counts as 0.
-- table_name must be spelled the same in both (<schema>.<alias>, the production
-- schema); a mismatch matches nothing and marks every table unused. A read of a table that is not
-- published is ignored.
-- Returns one row per published table:
--   unused           no read, no declared reader
--   declared_unread  a declared reader, no read seen
--   undeclared_read  read, no declared reader
--   in_use           read, and at least one declared reader
-- The window is cut where the reads are built, so this query says nothing
-- about reads the log never recorded. An empty reads set marks every table
-- unused or declared_unread; check that the log covered the window first.
with published as (
  {{published}}
),

read_events as (
  {{reads}}
),

usage as (
  select
    table_name,
    count(distinct reader) as readers,
    count(*) as reads,
    max(read_at) as last_read_at
  from read_events
  group by table_name
)

select
  p.table_name,
  coalesce(p.declared_readers, 0) as declared_readers,
  coalesce(u.readers, 0) as readers,
  coalesce(u.reads, 0) as reads,
  u.last_read_at,
  case
    when coalesce(u.reads, 0) = 0 and coalesce(p.declared_readers, 0) = 0 then 'unused'
    when coalesce(u.reads, 0) = 0 then 'declared_unread'
    when coalesce(p.declared_readers, 0) = 0 then 'undeclared_read'
    else 'in_use'
  end as status
from published as p
left join usage as u
  on u.table_name = p.table_name
order by p.table_name
