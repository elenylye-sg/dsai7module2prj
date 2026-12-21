{{ config(
    materialized='table',
    cluster_by=['user_id', 'order_id']
) }}

with order_items as (
    select
        order_id,
        count(product_id) as basket_size,
        countif(is_reordered) as reorder_count,
        countif(not is_reordered) as first_time_item_count
    from {{ ref('stg_order_products') }}
    group by 1
),

orders as (
    select
        order_id,
        user_id,
        order_number,
        order_day_of_week,
        order_day_name,
        order_hour_of_day,
        days_since_prior_order
    from {{ ref('stg_orders') }}
)

select
    -- Keys
    o.order_id,
    o.user_id,
    
    -- Order Timing
    o.order_number,
    o.order_day_of_week,
    o.order_day_name,
    o.order_hour_of_day,
    o.days_since_prior_order,

    -- Metrics / Facts
    coalesce(i.basket_size, 0) as basket_size,
    coalesce(i.reorder_count, 0) as reorder_count,
    coalesce(i.first_time_item_count, 0) as first_time_item_count,
    case 
        when coalesce(i.basket_size, 0) > 0 
            then round((i.reorder_count::DOUBLE / i.basket_size) * 100, 2) 
        else 0 
    end as reorder_ratio_pct
from orders o
left join order_items i 
    on o.order_id = i.order_id
