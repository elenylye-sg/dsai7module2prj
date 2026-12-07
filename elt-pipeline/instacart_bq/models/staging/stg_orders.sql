with source as (
    select * from {{ source('instacart', 'orders') }}
)

select
    cast(order_id as integer) as order_id,
    cast(user_id as integer) as user_id,
    cast(eval_set as string) as eval_set,
    cast(order_number as integer) as order_number,
    cast(order_dow as integer) as order_day_of_week,
    case cast(order_dow as integer)
        when 0 then 'Saturday'
        when 1 then 'Sunday'
        when 2 then 'Monday'
        when 3 then 'Tuesday'
        when 4 then 'Wednesday'
        when 5 then 'Thursday'
        when 6 then 'Friday'
        else 'Unknown'
    end as order_day_name,
    cast(order_hour_of_day as integer) as order_hour_of_day,
    cast(safe_cast(trim(cast(days_since_prior_order as string)) as float64) as int64) as days_since_prior_order
from source
where order_id IS NOT NULL
