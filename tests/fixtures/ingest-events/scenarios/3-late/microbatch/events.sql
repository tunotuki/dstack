{{ config(
    materialized='incremental',
    incremental_strategy='microbatch',
    event_time='event_date',
    batch_size='day',
    begin='2026-03-01',
    lookback=3,
    full_refresh=false
) }}

select event_id, event_date, amount, _loaded_at
from {{ source('raw', 'events') }}
