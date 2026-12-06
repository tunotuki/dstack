-- Readers who join orders to customers get a keyed hash of the email, never
-- the email. The key comes from a restricted table, so it is not in this
-- file, the compiled SQL, or the warehouse's query history.
select
    c.customer_id,
    sha256(k.hash_key || c.email) as email_token,
    c.country
from {{ ref('stg_customers') }} as c
cross join {{ source('secrets', 'pii_key') }} as k
