-- Checks the receipts of one stream (one source, one entity) against what its
-- raw table holds, one row per delivery. Fill `receipts` with a SELECT that
-- returns, one row per delivery the extractor says it made: delivery_id,
-- seq (the extractor's own counter, +1 per delivery, or null when it has
-- none), window_start and window_end (the source-side range the delivery
-- covers; ISO text or timestamps that sort), expected_rows (the count the
-- source or its manifest reported, not the count the loader saw), and
-- content_hash (a hash of the delivered bytes). Fill `raw` with a SELECT that
-- returns delivery_id for every row in the raw table, so a delivery of 400
-- rows returns 400 rows. Apply the same stream filter to both.
-- Returns delivery_id, receipt (0 when the raw table holds rows of a delivery
-- that has no receipt), expected_rows, landed_rows, count_ok (1 when the two
-- match), seq_gap (1 when seq jumped by more than 1 from the previous
-- delivery), window_gap (1 when the window starts after the previous window
-- ended, so source time between them was never extracted; "previous window" means the latest end among all earlier windows, so a long window followed by short ones inside it is no gap), resent (1 when an
-- earlier delivery had the same content_hash), and ok. ok is 1 when a receipt
-- exists, count_ok is 1, and neither gap is set. A resent delivery is
-- reported, not failed: the raw table keeps it, and ingest-patterns decides
-- what a repeat does to the model.
-- A delivery with a null content_hash is never reported as resent (APIs and
-- streams often carry no hash). seq_gap only catches a jump forward; a seq
-- that repeats or goes backwards is out of scope here.
-- An overlapping window is not a gap: a lookback re-extracts rows on purpose.
-- No rows at all means the stream has no receipt and no raw row in the
-- window. Treat that as a failure: a check over no rows proves nothing.
with receipts as (
  {{receipts}}
),

raw_rows as (
  {{raw}}
),

landed as (
  select delivery_id, count(*) as landed_rows
  from raw_rows
  group by delivery_id
),

ordered as (
  select
    delivery_id,
    seq,
    window_start,
    expected_rows,
    lag(seq) over (order by window_start, delivery_id) as prev_seq,
    max(window_end) over (order by window_start, delivery_id rows between unbounded preceding and 1 preceding) as prev_window_end,
    case when content_hash is null then null else row_number() over (partition by content_hash order by window_start, delivery_id) end as copy_no
  from receipts
),

joined as (
  select
    coalesce(ordered.delivery_id, landed.delivery_id) as delivery_id,
    case when ordered.delivery_id is null then 0 else 1 end as receipt,
    ordered.expected_rows as expected_rows,
    coalesce(landed.landed_rows, 0) as landed_rows,
    case when ordered.seq is not null and ordered.prev_seq is not null and ordered.seq - ordered.prev_seq > 1 then 1 else 0 end as seq_gap,
    case when ordered.prev_window_end is not null and ordered.window_start > ordered.prev_window_end then 1 else 0 end as window_gap,
    case when ordered.copy_no > 1 then 1 else 0 end as resent
  from ordered
  full outer join landed
    on landed.delivery_id = ordered.delivery_id
)

select
  delivery_id,
  receipt,
  expected_rows,
  landed_rows,
  case when receipt = 1 and expected_rows = landed_rows then 1 else 0 end as count_ok,
  seq_gap,
  window_gap,
  resent,
  case when receipt = 1 and expected_rows = landed_rows and seq_gap = 0 and window_gap = 0 then 1 else 0 end as ok
from joined
order by delivery_id
