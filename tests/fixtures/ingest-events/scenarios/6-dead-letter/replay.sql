insert into raw.orders_landed (order_id, status, amount, updated_at, _loaded_at)
select order_id, status, amount, updated_at, timestamp '{{loaded_at}}'
from dev.orders_dead_letter_open
where reject_reason = '{{reason}}'
