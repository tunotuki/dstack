-- Finds the first layer where a quantity that should arrive unchanged stops
-- matching the layer before it. Fill `layers` with one SELECT per layer,
-- joined by UNION ALL, each returning one row: step (the layer's position,
-- 1 for the source, rising toward the reader), layer (its name), and amount
-- (the quantity for the slice under investigation, with the same filters in
-- every layer). Fill `tolerance` with the largest absolute gap you accept, 0
-- for integer amounts.
-- Returns one row per layer. diverges is 1 when the layer's amount differs
-- from the previous layer's, or either is null (a layer with no rows for the
-- slice sums to null). first_divergence marks the earliest of those, the
-- boundary to investigate first.
with layers as (
  {{layers}}
),

compared as (
  select
    step,
    layer,
    amount,
    lag(layer) over (order by step) as previous_layer,
    lag(amount) over (order by step) as previous_amount
  from layers
),

judged as (
  select
    step,
    layer,
    amount,
    previous_layer,
    amount - previous_amount as gap,
    case
      when previous_layer is null then 0
      when amount is null or previous_amount is null then 1
      when abs(amount - previous_amount) > {{tolerance}} then 1
      else 0
    end as diverges
  from compared
)

select
  step,
  layer,
  amount,
  previous_layer,
  gap,
  diverges,
  case
    when diverges = 1 and step = (select min(step) from judged where diverges = 1) then 1
    else 0
  end as first_divergence
from judged
order by step
