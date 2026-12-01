select
  line_id,
  order_id,
  product,
  quantity,
  unit_price
from {{ ref('raw_order_lines') }}
