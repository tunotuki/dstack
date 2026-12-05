{{ config(materialized='incremental', incremental_strategy='merge', unique_key='event_id') }}

select event_id, event_date, amount, _loaded_at
from {{ source('raw', 'events') }}
{% if is_incremental() %}
where _loaded_at >= (select max(_loaded_at) from {{ this }})
{% endif %}
