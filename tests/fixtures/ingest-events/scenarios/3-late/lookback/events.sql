{{ config(materialized='incremental', incremental_strategy='merge', unique_key='event_id') }}

select event_id, event_date, amount, _loaded_at
from {{ source('raw', 'events') }}
{% if is_incremental() %}
where event_date >= (select {{ dbt.dateadd('day', -3, 'max(event_date)') }} from {{ this }})
{% endif %}
