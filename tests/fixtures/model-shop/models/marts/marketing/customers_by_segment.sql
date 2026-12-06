-- Reportable customers by their current segment.
select
    segment,
    count(*) as customers
from {{ ref('dim_customers') }}
where is_reportable
group by 1
